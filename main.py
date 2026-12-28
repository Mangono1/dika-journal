
import os
import hmac
from datetime import datetime, date, timezone
from contextlib import contextmanager

import streamlit as st
import pandas as pd

from sqlalchemy import (
    create_engine, Column, Integer, String, Text,
    DateTime, Date, select, desc
)
from sqlalchemy.orm import declarative_base, sessionmaker
from google import genai


# ============================================================
# DIKA JOURNAL v3 - MULTI MODEL AI
# ============================================================

st.set_page_config(
    page_title="DIKA JOURNAL",
    page_icon="📔",
    layout="wide",
    initial_sidebar_state="expanded"
)

APP_NAME = "DIKA JOURNAL"
APP_VERSION = "3.0.0"

Base = declarative_base()


# ============================================================
# CONFIGURATION
# ============================================================

def config(key, default=None):
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass

    return os.getenv(key, default)


DATABASE_URL = config("DATABASE_URL")
JOURNAL_PASSWORD = config("JOURNAL_PASSWORD")
GEMINI_API_KEY = config("GEMINI_API_KEY")

DEFAULT_MODEL = config(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

# Model pilihan manual tambahan.
# Model yang tidak tersedia akan diabaikan.
PREFERRED_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3-flash",
    "gemini-helium",
    "gemini-2.5-flash-lite"
]


# ============================================================
# DATABASE
# ============================================================

class Journal(Base):
    __tablename__ = "journals"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(250), nullable=False)
    content = Column(Text, nullable=False)
    category = Column(String(100), default="Pribadi")
    mood = Column(String(100), default="😊")
    tags = Column(Text, default="")
    journal_date = Column(Date, default=date.today)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )


class AIHistory(Base):
    __tablename__ = "ai_history"

    id = Column(Integer, primary_key=True, index=True)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    model = Column(String(150), default="")
    mode = Column(String(50), default="Automatic")
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )


@st.cache_resource
def get_engine(url):
    if url.startswith("postgres://"):
        url = url.replace(
            "postgres://",
            "postgresql+psycopg://",
            1
        )
    elif url.startswith("postgresql://"):
        url = url.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1
        )

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300,
        connect_args={"connect_timeout": 15}
    )


@st.cache_resource
def get_session_factory(url):
    engine = get_engine(url)
    Base.metadata.create_all(bind=engine)

    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False
    )


@contextmanager
def db_session():
    factory = get_session_factory(DATABASE_URL)
    db = factory()

    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ============================================================
# GEMINI CLIENT
# ============================================================

@st.cache_resource
def get_gemini_client(api_key):
    return genai.Client(api_key=api_key)


def normalize_model_name(name):
    name = str(name or "").strip()

    if name.startswith("models/"):
        name = name[len("models/"):]

    return name


def discover_models(force=False):
    """
    Mengambil daftar model langsung dari Gemini API.
    Hanya model yang mendukung generateContent yang digunakan.
    """

    if not GEMINI_API_KEY:
        return []

    if force:
        st.cache_data.clear()

    return _discover_models_cached(GEMINI_API_KEY)


@st.cache_data(ttl=1800, show_spinner=False)
def _discover_models_cached(api_key):
    client = get_gemini_client(api_key)
    available = []

    try:
        for model in client.models.list():
            name = normalize_model_name(
                getattr(model, "name", "")
            )

            actions = (
                getattr(model, "supported_actions", None)
                or []
            )

            if not name:
                continue

            if "generateContent" not in actions:
                continue

            available.append(name)

    except Exception as error:
        raise RuntimeError(
            f"Gagal mengambil daftar model Gemini: {error}"
        )

    # Prioritaskan model dari daftar pilihan pengguna.
    ordered = []

    for preferred in PREFERRED_MODELS:
        if preferred in available:
            ordered.append(preferred)

    for model in sorted(available):
        if model not in ordered:
            ordered.append(model)

    return ordered


# ============================================================
# AUTOMATIC MODEL FALLBACK
# ============================================================

def classify_api_error(error):
    """
    Menentukan apakah error bersifat sementara,
    error model, atau error konfigurasi.
    """

    message = str(error).lower()

    permanent_patterns = [
        "api key not valid",
        "invalid api key",
        "api_key_invalid",
        "permission denied",
        "unauthenticated",
        "authentication",
        "billing",
        "api key expired"
    ]

    if any(x in message for x in permanent_patterns):
        return "permanent"

    temporary_patterns = [
        "429",
        "resource_exhausted",
        "quota",
        "rate limit",
        "too many requests",
        "500",
        "502",
        "503",
        "504",
        "internal error",
        "unavailable",
        "deadline exceeded",
        "timeout"
    ]

    if any(x in message for x in temporary_patterns):
        return "temporary"

    # Model tidak ditemukan atau tidak tersedia.
    model_patterns = [
        "404",
        "not found",
        "unsupported",
        "not supported",
        "invalid model"
    ]

    if any(x in message for x in model_patterns):
        return "model"

    return "unknown"


def generate_with_fallback(
    prompt,
    selected_model="AUTO",
    show_progress=True
):
    """
    AUTO:
      Mencoba model berdasarkan prioritas.
      Jika model gagal, mencoba model berikutnya.

    MANUAL:
      Menggunakan model yang dipilih pengguna saja.
    """

    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY belum dikonfigurasi."
        )

    models = discover_models()

    if not models:
        raise RuntimeError(
            "Tidak ditemukan model Gemini yang mendukung "
            "generateContent pada API key ini."
        )

    if selected_model == "AUTO":
        candidates = list(models)
        mode = "Automatic"
    else:
        selected_model = normalize_model_name(selected_model)

        if selected_model not in models:
            raise RuntimeError(
                f"Model {selected_model} tidak tersedia "
                "atau tidak mendukung generateContent."
            )

        candidates = [selected_model]
        mode = "Manual"

    client = get_gemini_client(GEMINI_API_KEY)

    failures = []

    for index, model in enumerate(candidates):

        if show_progress:
            st.caption(
                f"Mencoba model {index + 1}/{len(candidates)}: "
                f"`{model}`"
            )

        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt
            )

            answer = getattr(response, "text", None)

            if not answer or not answer.strip():
                raise RuntimeError(
                    "Model memberikan respons kosong."
                )

            return {
                "answer": answer,
                "model": model,
                "mode": mode,
                "attempts": index + 1,
                "failures": failures
            }

        except Exception as error:
            error_type = classify_api_error(error)

            failures.append({
                "model": model,
                "type": error_type,
                "message": str(error)[:500]
            })

            if error_type == "permanent":
                raise RuntimeError(
                    "Kesalahan autentikasi atau konfigurasi "
                    f"Gemini: {error}"
                )

            if mode == "Manual":
                raise RuntimeError(
                    f"Model {model} gagal: {error}"
                )

            # AUTO: lanjut ke model berikutnya.
            continue

    details = "\n".join(
        [
            f"- {item['model']}: {item['message']}"
            for item in failures
        ]
    )

    raise RuntimeError(
        "Semua model Gemini gagal memberikan jawaban.\n\n"
        + details
    )


# ============================================================
# MODEL SELECTOR
# ============================================================

def model_selector(key):
    st.subheader("🤖 Mesin AI")

    mode = st.radio(
        "Cara memilih model",
        ["Otomatis", "Manual"],
        horizontal=True,
        key=f"mode_{key}"
    )

    try:
        models = discover_models()

    except Exception as error:
        st.error(str(error))
        return None

    if not models:
        st.warning(
            "Tidak ada model yang berhasil ditemukan."
        )
        return None

    st.caption(
        f"{len(models)} model mendukung generateContent."
    )

    if mode == "Otomatis":
        st.info(
            "Sistem akan mencoba model secara berurutan. "
            "Jika gagal, sistem berpindah ke model berikutnya."
        )
        return "AUTO"

    selected = st.selectbox(
        "Pilih model Gemini",
        models,
        key=f"selected_{key}"
    )

    return selected


# ============================================================
# JOURNAL OPERATIONS
# ============================================================

def create_journal(
    title, content, category, mood, tags, journal_date
):
    with db_session() as db:
        db.add(
            Journal(
                title=title,
                content=content,
                category=category,
                mood=mood,
                tags=tags,
                journal_date=journal_date
            )
        )


def update_journal(
    journal_id, title, content, category,
    mood, tags, journal_date
):
    with db_session() as db:
        item = db.get(Journal, journal_id)

        if not item:
            raise ValueError("Jurnal tidak ditemukan.")

        item.title = title
        item.content = content
        item.category = category
        item.mood = mood
        item.tags = tags
        item.journal_date = journal_date


def delete_journal(journal_id):
    with db_session() as db:
        item = db.get(Journal, journal_id)

        if item:
            db.delete(item)


def get_journals(search=""):
    with db_session() as db:
        items = db.scalars(
            select(Journal).order_by(
                desc(Journal.journal_date),
                desc(Journal.id)
            )
        ).all()

        if search:
            word = search.lower()

            items = [
                x for x in items
                if word in (x.title or "").lower()
                or word in (x.content or "").lower()
                or word in (x.category or "").lower()
                or word in (x.tags or "").lower()
            ]

        return items


def get_ai_history():
    with db_session() as db:
        return db.scalars(
            select(AIHistory).order_by(
                desc(AIHistory.id)
            ).limit(200)
        ).all()


def save_ai_history(question, answer, model, mode):
    with db_session() as db:
        db.add(
            AIHistory(
                question=question,
                answer=answer,
                model=model,
                mode=mode
            )
        )


# ============================================================
# AUTHENTICATION
# ============================================================

def verify_password(password):
    if not JOURNAL_PASSWORD:
        return False

    return hmac.compare_digest(
        str(password),
        str(JOURNAL_PASSWORD)
    )


def login_page():
    st.markdown(
        "<h1 style='text-align:center'>📔 DIKA JOURNAL</h1>",
        unsafe_allow_html=True
    )

    st.markdown(
        "<p style='text-align:center'>"
        "Ruang pribadi untuk menyimpan perjalanan hidup."
        "</p>",
        unsafe_allow_html=True
    )

    _, center, _ = st.columns([1, 1.2, 1])

    with center:
        with st.form("login_form"):
            password = st.text_input(
                "Password",
                type="password"
            )

            submitted = st.form_submit_button(
                "Masuk",
                use_container_width=True
            )

            if submitted:
                if verify_password(password):
                    st.session_state.authenticated = True
                    st.rerun()
                else:
                    st.error("Password salah.")


# ============================================================
# DASHBOARD
# ============================================================

def dashboard_page():
    st.title("📊 Dashboard")

    entries = get_journals()

    today_count = sum(
        1 for x in entries
        if x.journal_date == date.today()
    )

    categories = set(
        x.category for x in entries
        if x.category
    )

    a, b, c = st.columns(3)

    a.metric("Total Jurnal", len(entries))
    b.metric("Hari Ini", today_count)
    c.metric("Kategori", len(categories))

    st.divider()
    st.subheader("Jurnal Terbaru")

    if not entries:
        st.info("Belum ada jurnal.")
        return

    for item in entries[:5]:
        with st.container(border=True):
            st.markdown(
                f"**{item.mood} {item.title}**"
            )
            st.caption(
                f"{item.journal_date} · {item.category}"
            )
            st.write((item.content or "")[:300])


# ============================================================
# CREATE JOURNAL
# ============================================================

def new_journal_page():
    st.title("✍️ Tulis Jurnal")

    categories = [
        "Pribadi", "Pekerjaan", "Keluarga",
        "Pendidikan", "Bisnis", "Teknologi",
        "Penelitian", "Kesehatan", "Perjalanan",
        "Ide", "Lainnya"
    ]

    moods = [
        "😊 Bahagia",
        "😐 Biasa saja",
        "😔 Sedih",
        "😡 Marah",
        "😴 Lelah",
        "🤔 Berpikir",
        "🔥 Semangat",
        "❤️ Bersyukur",
        "😰 Cemas"
    ]

    with st.form("new_journal"):
        title = st.text_input("Judul")

        journal_date = st.date_input(
            "Tanggal",
            value=date.today()
        )

        category = st.selectbox(
            "Kategori",
            categories
        )

        mood = st.selectbox(
            "Suasana hati",
            moods
        )

        tags = st.text_input(
            "Tag",
            placeholder="pekerjaan, ide, harian"
        )

        content = st.text_area(
            "Isi jurnal",
            height=300
        )

        submitted = st.form_submit_button(
            "💾 Simpan Jurnal",
            use_container_width=True
        )

        if submitted:
            if not title.strip() or not content.strip():
                st.error(
                    "Judul dan isi jurnal wajib diisi."
                )
            else:
                try:
                    create_journal(
                        title.strip(),
                        content.strip(),
                        category,
                        mood,
                        tags.strip(),
                        journal_date
                    )
                    st.success("Jurnal tersimpan.")
                    st.rerun()
                except Exception as error:
                    st.error(str(error))


# ============================================================
# ALL JOURNALS
# ============================================================

def journal_list_page():
    st.title("📚 Semua Jurnal")

    search = st.text_input(
        "Cari jurnal",
        placeholder="Judul, isi, kategori, atau tag..."
    )

    entries = get_journals(search)

    st.caption(f"{len(entries)} jurnal ditemukan.")

    categories = [
        "Pribadi", "Pekerjaan", "Keluarga",
        "Pendidikan", "Bisnis", "Teknologi",
        "Penelitian", "Kesehatan", "Perjalanan",
        "Ide", "Lainnya"
    ]

    for item in entries:
        with st.expander(
            f"{item.mood} {item.title} — {item.journal_date}"
        ):
            st.caption(
                f"{item.category} · {item.tags or '-'}"
            )

            st.write(item.content)

            with st.form(f"edit_{item.id}"):
                title = st.text_input(
                    "Judul",
                    value=item.title
                )

                journal_date = st.date_input(
                    "Tanggal",
                    value=item.journal_date
                )

                category = st.selectbox(
                    "Kategori",
                    categories,
                    index=(
                        categories.index(item.category)
                        if item.category in categories else 0
                    )
                )

                mood = st.text_input(
                    "Suasana hati",
                    value=item.mood or ""
                )

                tags = st.text_input(
                    "Tag",
                    value=item.tags or ""
                )

                content = st.text_area(
                    "Isi jurnal",
                    value=item.content,
                    height=200
                )

                if st.form_submit_button("Simpan perubahan"):
                    try:
                        update_journal(
                            item.id, title, content,
                            category, mood, tags, journal_date
                        )
                        st.success("Jurnal diperbarui.")
                        st.rerun()
                    except Exception as error:
                        st.error(str(error))

            if st.button(
                "🗑️ Hapus",
                key=f"delete_{item.id}"
            ):
                st.session_state.confirm_delete = item.id
                st.rerun()

            if st.session_state.get("confirm_delete") == item.id:
                st.warning("Yakin ingin menghapus jurnal ini?")

                col1, col2 = st.columns(2)

                with col1:
                    if st.button(
                        "Ya, hapus",
                        key=f"yes_{item.id}"
                    ):
                        delete_journal(item.id)
                        st.session_state.confirm_delete = None
                        st.rerun()

                with col2:
                    if st.button(
                        "Batal",
                        key=f"no_{item.id}"
                    ):
                        st.session_state.confirm_delete = None
                        st.rerun()


# ============================================================
# JOURNAL CONTEXT FOR AI
# ============================================================

def journal_context(entries):
    if not entries:
        return "Belum ada catatan jurnal."

    result = []

    for item in entries:
        result.append(
            f"""
Tanggal: {item.journal_date}
Judul: {item.title}
Kategori: {item.category}
Suasana hati: {item.mood}
Tag: {item.tags}

Isi:
{item.content}
"""
        )

    return "\n\n".join(result)


def run_ai(prompt, selected_model):
    result = generate_with_fallback(
        prompt,
        selected_model=selected_model
    )

    save_ai_history(
        prompt[:10000],
        result["answer"],
        result["model"],
        result["mode"]
    )

    return result


# ============================================================
# AI ANALYSIS
# ============================================================

def ai_analysis_page():
    st.title("🧠 Analisis Jurnal AI")

    entries = get_journals()

    if not entries:
        st.warning("Belum ada jurnal untuk dianalisis.")
        return

    selected_model = model_selector("analysis")

    if not selected_model:
        return

    analysis_type = st.selectbox(
        "Jenis analisis",
        [
            "Analisis keseluruhan",
            "Perkembangan diri",
            "Suasana hati",
            "Pekerjaan dan aktivitas",
            "Ide dan pemikiran",
            "Kebiasaan",
            "Masalah dan solusi",
            "Pola kehidupan"
        ]
    )

    additional = st.text_area(
        "Instruksi tambahan",
        placeholder="Apa yang ingin diperhatikan oleh AI?"
    )

    if st.button(
        "🔍 Mulai Analisis",
        type="primary",
        use_container_width=True
    ):
        prompt = f"""
Kamu adalah DIKA JOURNAL AI, asisten analisis jurnal pribadi.

Analisis hanya berdasarkan data yang tersedia.
Jangan mengarang fakta.
Bedakan fakta, interpretasi, dan dugaan.
Jika informasi tidak cukup, katakan dengan jujur.

Jenis analisis:
{analysis_type}

Instruksi tambahan:
{additional}

CATATAN JURNAL:
{journal_context(entries[:50])}

Susun jawaban:

1. Ringkasan
2. Tema yang sering muncul
3. Pola aktivitas dan pemikiran
4. Perkembangan dari waktu ke waktu
5. Hal positif
6. Tantangan
7. Temuan menarik
8. Saran yang relevan

Gunakan bahasa Indonesia yang alami dan jelas.
"""

        try:
            with st.spinner(
                "AI sedang membaca dan menganalisis jurnal..."
            ):
                result = run_ai(prompt, selected_model)

            st.success(
                f"Analisis berhasil menggunakan {result['model']}"
            )

            if result["mode"] == "Automatic":
                st.caption(
                    f"Jumlah percobaan model: {result['attempts']}"
                )

            st.markdown(result["answer"])

        except Exception as error:
            st.error(str(error))


# ============================================================
# AI CHAT
# ============================================================

def ai_chat_page():
    st.title("💬 Tanya Jurnal")

    entries = get_journals()

    if not entries:
        st.warning("Belum ada jurnal.")
        return

    selected_model = model_selector("chat")

    if not selected_model:
        return

    question = st.text_area(
        "Pertanyaan",
        placeholder=(
            "Apa perkembangan saya selama beberapa bulan terakhir?"
        ),
        height=120
    )

    if st.button(
        "Kirim pertanyaan",
        type="primary",
        use_container_width=True
    ):
        if not question.strip():
            st.warning("Pertanyaan belum diisi.")
            return

        prompt = f"""
Kamu adalah asisten pribadi DIKA JOURNAL.

Jawab pertanyaan berdasarkan jurnal berikut.
Jangan mengarang fakta.
Jika informasi tidak tersedia, katakan dengan jujur.
Bedakan fakta dengan interpretasi.

JURNAL:
{journal_context(entries[:50])}

PERTANYAAN:
{question}

Jawab menggunakan bahasa Indonesia yang jelas.
"""

        try:
            with st.spinner("Menghubungi Gemini..."):
                result = run_ai(prompt, selected_model)

            st.success(
                f"Model yang menjawab: {result['model']}"
            )

            st.markdown(result["answer"])

        except Exception as error:
            st.error(str(error))


# ============================================================
# AI HISTORY
# ============================================================

def ai_history_page():
    st.title("🗂️ Riwayat AI")

    histories = get_ai_history()

    if not histories:
        st.info("Belum ada riwayat AI.")
        return

    for item in histories:
        with st.expander(
            f"{item.model} · {item.created_at}"
        ):
            st.caption(
                f"Mode: {item.mode}"
            )

            st.markdown("**Instruksi / Pertanyaan**")
            st.write(item.question)

            st.divider()

            st.markdown("**Jawaban**")
            st.markdown(item.answer)


# ============================================================
# MODEL LABORATORY
# ============================================================

def model_laboratory_page():
    st.title("🔬 Gemini Model Laboratory")

    st.write(
        "Halaman untuk melihat model yang benar-benar "
        "tersedia pada API key Gemini."
    )

    if st.button(
        "🔄 Perbarui daftar model",
        use_container_width=True
    ):
        try:
            models = discover_models(force=True)
            st.success(
                f"Ditemukan {len(models)} model."
            )
        except Exception as error:
            st.error(str(error))

    try:
        models = discover_models()

        if not models:
            st.warning("Tidak ada model yang ditemukan.")
            return

        st.metric(
            "Model tersedia",
            len(models)
        )

        df = pd.DataFrame({
            "No": range(1, len(models) + 1),
            "Model API": models
        })

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            "Daftar ini hanya mencakup model yang API-nya "
            "menyatakan mendukung generateContent. "
            "Kuota dan keberhasilan pemanggilan tetap "
            "bergantung pada akun serta status model."
        )

    except Exception as error:
        st.error(str(error))


# ============================================================
# STATISTICS
# ============================================================

def statistics_page():
    st.title("📈 Statistik Jurnal")

    entries = get_journals()

    if not entries:
        st.info("Belum ada data.")
        return

    df = pd.DataFrame([
        {
            "Tanggal": item.journal_date,
            "Kategori": item.category or "Lainnya",
            "Suasana hati": item.mood or "Tidak diketahui"
        }
        for item in entries
    ])

    st.subheader("Kategori")

    st.bar_chart(
        df["Kategori"].value_counts()
    )

    st.subheader("Aktivitas harian")

    st.line_chart(
        df.groupby("Tanggal").size()
    )

    st.subheader("Suasana hati")

    st.bar_chart(
        df["Suasana hati"].value_counts()
    )


# ============================================================
# EXPORT
# ============================================================

def export_page():
    st.title("📥 Ekspor Data")

    entries = get_journals()

    if not entries:
        st.info("Belum ada jurnal.")
        return

    df = pd.DataFrame([
        {
            "Tanggal": str(x.journal_date),
            "Judul": x.title,
            "Isi": x.content,
            "Kategori": x.category,
            "Suasana Hati": x.mood,
            "Tag": x.tags
        }
        for x in entries
    ])

    st.download_button(
        "⬇️ Download CSV",
        data=df.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="dika_journal.csv",
        mime="text/csv",
        use_container_width=True
    )

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# SETTINGS
# ============================================================

def settings_page():
    st.title("⚙️ Pengaturan")

    st.subheader("Informasi aplikasi")

    st.write("Nama:", APP_NAME)
    st.write("Versi:", APP_VERSION)
    st.write("Framework: Streamlit")
    st.write("Database: Neon PostgreSQL")
    st.write("AI: Google Gemini Multi-Model")

    st.divider()

    st.subheader("Status konfigurasi")

    st.write(
        "Database:",
        "Terkonfigurasi" if DATABASE_URL else "Belum diatur"
    )

    st.write(
        "Gemini API:",
        "Terkonfigurasi" if GEMINI_API_KEY else "Belum diatur"
    )

    st.write(
        "Password:",
        "Terkonfigurasi" if JOURNAL_PASSWORD else "Belum diatur"
    )

    st.divider()

    st.subheader("Model Gemini")

    try:
        models = discover_models()

        st.success(
            f"{len(models)} model terdeteksi."
        )

        for model in models:
            st.write(f"• {model}")

    except Exception as error:
        st.error(str(error))


# ============================================================
# MAIN
# ============================================================

def main():

    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if not DATABASE_URL:
        st.error("DATABASE_URL belum dikonfigurasi.")
        st.stop()

    if not JOURNAL_PASSWORD:
        st.error("JOURNAL_PASSWORD belum dikonfigurasi.")
        st.stop()

    if not st.session_state.authenticated:
        login_page()
        st.stop()

    try:
        get_session_factory(DATABASE_URL)
    except Exception as error:
        st.error(
            f"Koneksi database gagal: {error}"
        )
        st.stop()

    with st.sidebar:
        st.markdown("# 📔 DIKA JOURNAL")

        st.caption(
            f"Personal Journal System v{APP_VERSION}"
        )

        st.divider()

        menu = st.radio(
            "Navigasi",
            [
                "Dashboard",
                "Tulis Jurnal",
                "Semua Jurnal",
                "Analisis AI",
                "Tanya Jurnal",
                "Riwayat AI",
                "Model Laboratory",
                "Statistik",
                "Ekspor Data",
                "Pengaturan"
            ]
        )

        st.divider()

        st.caption("Neon PostgreSQL")

        st.caption(
            "Gemini Multi-Model AI"
        )

        if st.button(
            "Keluar",
            use_container_width=True
        ):
            st.session_state.authenticated = False
            st.rerun()

    try:
        if menu == "Dashboard":
            dashboard_page()

        elif menu == "Tulis Jurnal":
            new_journal_page()

        elif menu == "Semua Jurnal":
            journal_list_page()

        elif menu == "Analisis AI":
            ai_analysis_page()

        elif menu == "Tanya Jurnal":
            ai_chat_page()

        elif menu == "Riwayat AI":
            ai_history_page()

        elif menu == "Model Laboratory":
            model_laboratory_page()

        elif menu == "Statistik":
            statistics_page()

        elif menu == "Ekspor Data":
            export_page()

        elif menu == "Pengaturan":
            settings_page()

    except Exception as error:
        st.error(
            f"Terjadi kesalahan aplikasi: {error}"
        )

    st.divider()

    st.caption(
        "DIKA JOURNAL · Catatan hari ini, "
        "jejak perjalanan hidup."
    )


if __name__ == "__main__":
    main()
