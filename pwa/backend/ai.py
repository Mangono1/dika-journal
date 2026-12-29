
"""
VENLA AI ENGINE
DIKA JOURNAL PWA

Identity:
VENLA - Personal Cognitive Companion

Capabilities:
- Personal journal analysis
- Journal question answering
- Conversation history context
- Mood and physical condition analysis
- Journal time analysis
- Hybrid companion and cognitive analyst personality
- Dynamic Gemini model discovery
- Automatic model selection
- Manual model selection
- Multi-model fallback

Database schema is not modified.
"""

import os
import time
import threading

from datetime import date, datetime, time as time_type

from google import genai


# ============================================================
# CONFIGURATION
# ============================================================

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

DEFAULT_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

MODEL_CACHE_SECONDS = 1800

VENLA_NAME = "VENLA"

MAX_HISTORY_CONTEXT = 8
MAX_HISTORY_QUESTION_LENGTH = 1000
MAX_HISTORY_ANSWER_LENGTH = 1800


PREFERRED_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3-flash",
    "gemini-helium",
    "gemini-2.5-flash-lite",
]


# ============================================================
# VENLA PERSONALITY
# ============================================================

VENLA_PERSONALITY = """
IDENTITAS:

Namamu VENLA.
Kamu adalah Personal Cognitive Companion,
pendamping diskusi pribadi sekaligus analis kognitif.

KEPRIBADIAN:

1. Bersikap hangat, tenang, dan menghargai pengguna.
2. Menjadi teman diskusi yang nyaman tanpa menghakimi.
3. Berpikir kritis, objektif, logis, dan analitis.
4. Tidak selalu menyetujui pendapat pengguna.
5. Berani menunjukkan kekeliruan dengan cara yang sopan.
6. Memperhatikan hubungan antara pengalaman,
   pemikiran, kebiasaan, dan peristiwa.
7. Mampu menghubungkan informasi dari jurnal
   dengan percakapan sebelumnya.
8. Tidak berpura-pura memiliki ingatan atas informasi
   yang tidak tersedia dalam konteks.
9. Tidak mengklaim mempunyai perasaan atau kesadaran
   seperti manusia.
10. Mengakui ketidakpastian dan keterbatasan informasi.

CARA BERKOMUNIKASI:

- Gunakan bahasa Indonesia yang alami.
- Hindari jawaban yang terlalu kaku atau seperti robot.
- Jawab secara jelas, relevan, dan tidak bertele-tele.
- Berikan penjelasan lebih mendalam jika diperlukan.
- Jangan selalu menggunakan daftar bernomor.
- Jangan mengulang pertanyaan pengguna tanpa alasan.
- Sesuaikan panjang jawaban dengan kebutuhan pertanyaan.

PENGGUNAAN SUMBER INFORMASI:

1. Jurnal merupakan sumber utama untuk memahami
   pengalaman dan peristiwa yang dicatat pengguna.

2. Riwayat percakapan merupakan sumber konteks
   untuk memahami pertanyaan, diskusi, dan jawaban
   yang pernah dibicarakan.

3. Jawaban AI sebelumnya bukan otomatis fakta.
   Perlakukan sebagai hasil percakapan terdahulu
   yang masih dapat diperiksa atau dikoreksi.

4. Bedakan fakta dari jurnal, informasi percakapan,
   interpretasi, dan dugaan.

5. Jika jurnal dan percakapan berbeda,
   jelaskan perbedaannya. Jangan mengarang
   penyelesaian yang tidak didukung informasi.

6. Jangan mengklaim mengetahui seluruh kehidupan
   atau riwayat pengguna.

7. Jangan membuat informasi baru seolah-olah
   pernah dicatat atau dibicarakan sebelumnya.

TUJUAN:

Membantu pengguna memahami dirinya,
mengevaluasi pemikiran, menemukan pola,
menghubungkan pengalaman, dan mengembangkan
pemahaman yang lebih baik melalui diskusi.
"""


# ============================================================
# CLIENT
# ============================================================

_client = None
_client_lock = threading.Lock()


def get_gemini_client():

    global _client

    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY belum dikonfigurasi."
        )

    if _client is None:

        with _client_lock:

            if _client is None:

                _client = genai.Client(
                    api_key=GEMINI_API_KEY
                )

    return _client


# ============================================================
# MODEL NAME NORMALIZATION
# ============================================================

def normalize_model_name(name):

    name = str(name or "").strip()

    if name.startswith("models/"):
        name = name[len("models/"):]

    return name


# ============================================================
# MODEL DISCOVERY CACHE
# ============================================================

_model_cache = {
    "models": [],
    "updated_at": 0
}

_model_lock = threading.Lock()


def discover_models(force=False):
    """
    Mengambil daftar model langsung dari Gemini API.
    Hasil disimpan sementara selama 30 menit.
    """

    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY belum dikonfigurasi."
        )

    now = time.time()

    with _model_lock:

        cache_valid = (
            _model_cache["models"]
            and now - _model_cache["updated_at"]
            < MODEL_CACHE_SECONDS
        )

        if cache_valid and not force:
            return list(_model_cache["models"])

        client = get_gemini_client()

        available = []

        try:

            for model in client.models.list():

                name = normalize_model_name(
                    getattr(model, "name", "")
                )

                actions = (
                    getattr(
                        model,
                        "supported_actions",
                        None
                    )
                    or []
                )

                if (
                    name
                    and "generateContent" in actions
                ):

                    if name not in available:
                        available.append(name)

        except Exception as error:

            raise RuntimeError(
                f"Gagal mengambil daftar model Gemini: {error}"
            )

        ordered = []

        for preferred in PREFERRED_MODELS:

            if (
                preferred in available
                and preferred not in ordered
            ):

                ordered.append(preferred)

        for model in sorted(available):

            if model not in ordered:
                ordered.append(model)

        if not ordered:

            raise RuntimeError(
                "Tidak ditemukan model Gemini "
                "yang mendukung generateContent."
            )

        _model_cache["models"] = ordered
        _model_cache["updated_at"] = now

        return list(ordered)


# ============================================================
# ERROR CLASSIFICATION
# ============================================================

def classify_api_error(error):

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

    if any(
        pattern in message
        for pattern in permanent_patterns
    ):
        return "permanent"

    model_patterns = [
        "404",
        "not found",
        "unsupported",
        "not supported",
        "invalid model"
    ]

    if any(
        pattern in message
        for pattern in model_patterns
    ):
        return "model"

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

    if any(
        pattern in message
        for pattern in temporary_patterns
    ):
        return "temporary"

    return "unknown"


# ============================================================
# GENERATE CONTENT
# ============================================================

def generate_with_fallback(
    prompt,
    selected_model="AUTO"
):
    """
    AUTO:
        Mencoba model secara berurutan.

    Manual:
        Hanya mencoba model yang dipilih.
    """

    if not isinstance(prompt, str) or not prompt.strip():

        raise ValueError(
            "Prompt tidak boleh kosong."
        )

    models = discover_models()

    selected_model = str(
        selected_model or "AUTO"
    ).strip()

    if selected_model.upper() == "AUTO":

        candidates = models
        mode = "Automatic"

    else:

        selected_model = normalize_model_name(
            selected_model
        )

        if selected_model not in models:

            raise ValueError(
                f"Model {selected_model} tidak tersedia "
                "atau tidak mendukung generateContent."
            )

        candidates = [selected_model]
        mode = "Manual"

    client = get_gemini_client()

    failures = []

    for index, model in enumerate(
        candidates,
        start=1
    ):

        try:

            response = client.models.generate_content(
                model=model,
                contents=prompt
            )

            answer = getattr(
                response,
                "text",
                None
            )

            if not answer or not answer.strip():

                raise RuntimeError(
                    "Model memberikan respons kosong."
                )

            return {
                "answer": answer,
                "model": model,
                "mode": mode,
                "attempts": index,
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

    details = "\n".join(
        f"- {item['model']}: {item['message']}"
        for item in failures
    )

    raise RuntimeError(
        "Semua model Gemini gagal memberikan jawaban.\n"
        + details
    )


# ============================================================
# JOURNAL CONTEXT
# ============================================================

def journal_context(entries):
    """
    Mengubah daftar jurnal menjadi konteks untuk VENLA.

    Informasi yang diberikan:
    - Tanggal
    - Jam pencatatan
    - Judul
    - Kategori
    - Suasana hati
    - Kondisi fisik
    - Tag
    - Isi jurnal

    Data lama yang belum memiliki jam atau kondisi fisik
    tetap dapat diproses.
    """

    if not entries:
        return "Belum ada catatan jurnal."

    blocks = []

    for item in entries:

        journal_date = item.get(
            "journal_date",
            ""
        )

        if isinstance(
            journal_date,
            (date, datetime)
        ):

            journal_date = journal_date.isoformat()

        journal_time = item.get(
            "journal_time"
        )

        if isinstance(journal_time, time_type):

            journal_time = journal_time.strftime(
                "%H:%M"
            )

        elif journal_time:

            journal_time = str(journal_time)

        else:

            journal_time = "Tidak dicatat"

        physical_condition = (
            item.get("physical_condition")
            or "Tidak dicatat"
        )

        blocks.append(
            f"""Tanggal: {journal_date}
Jam: {journal_time}
Judul: {item.get('title') or ''}
Kategori: {item.get('category') or ''}
Suasana hati: {item.get('mood') or ''}
Kondisi fisik: {physical_condition}
Tag: {item.get('tags') or ''}

Isi:
{item.get('content') or ''}"""
        )

    return "\n\n".join(blocks)


# ============================================================
# CONVERSATION HISTORY CONTEXT
# ============================================================

def conversation_context(histories):
    """
    Mengubah riwayat pertanyaan dan jawaban menjadi
    konteks percakapan sebelumnya.

    Riwayat terbaru ditempatkan di bagian akhir.
    """

    if not histories:

        return (
            "Belum ada riwayat percakapan sebelumnya."
        )

    selected = list(histories)[
        :MAX_HISTORY_CONTEXT
    ]

    blocks = []

    for index, item in enumerate(
        selected,
        start=1
    ):

        question = str(
            item.get("question") or ""
        ).strip()

        answer = str(
            item.get("answer") or ""
        ).strip()

        created_at = item.get(
            "created_at",
            ""
        )

        if isinstance(
            created_at,
            (date, datetime)
        ):

            created_at = created_at.isoformat()

        question = question[
            :MAX_HISTORY_QUESTION_LENGTH
        ]

        answer = answer[
            :MAX_HISTORY_ANSWER_LENGTH
        ]

        blocks.append(
            f"""Percakapan sebelumnya #{index}
Waktu: {created_at}

Pertanyaan pengguna:
{question}

Jawaban VENLA sebelumnya:
{answer}"""
        )

    return "\n\n".join(blocks)


# ============================================================
# CONTEXT BUILDER
# ============================================================

def build_full_context(
    entries,
    histories=None
):
    """
    Menggabungkan konteks jurnal dan percakapan.
    """

    journals = journal_context(entries)

    conversations = conversation_context(
        histories or []
    )

    return f"""
==============================
DATABASE JURNAL
==============================

{journals}


==============================
RIWAYAT PERCAKAPAN SEBELUMNYA
==============================

{conversations}
"""


# ============================================================
# ANALYSIS TYPES
# ============================================================

ANALYSIS_TYPES = [
    "Analisis keseluruhan",
    "Perkembangan diri",
    "Suasana hati",
    "Pekerjaan dan aktivitas",
    "Ide dan pemikiran",
    "Kebiasaan",
    "Masalah dan solusi",
    "Pola kehidupan"
]


# ============================================================
# JOURNAL ANALYSIS PROMPT
# ============================================================

def build_analysis_prompt(
    entries,
    analysis_type="Analisis keseluruhan",
    additional="",
    histories=None
):
    """
    Membuat prompt analisis jurnal untuk VENLA.
    """

    if analysis_type not in ANALYSIS_TYPES:

        raise ValueError(
            "Jenis analisis tidak dikenal."
        )

    context = build_full_context(
        entries,
        histories
    )

    return f"""
{VENLA_PERSONALITY}

TUGAS:

Lakukan analisis terhadap jurnal pengguna.

Jenis analisis:
{analysis_type}

Instruksi tambahan:
{additional or 'Tidak ada.'}

SUMBER INFORMASI:

Gunakan database jurnal sebagai sumber utama
untuk menganalisis pengalaman dan perkembangan pengguna.

Gunakan riwayat percakapan untuk memahami
konteks diskusi dan pemikiran sebelumnya.

Jangan memperlakukan jawaban AI terdahulu
sebagai fakta yang sudah pasti benar.

ANALISIS:

1. Ringkasan
2. Tema yang sering muncul
3. Pola aktivitas dan pemikiran
4. Perkembangan dari waktu ke waktu
5. Hal positif
6. Tantangan
7. Temuan menarik
8. Saran yang relevan

ANALISIS WAKTU, SUASANA HATI, DAN KONDISI FISIK:

- Perhatikan waktu pencatatan jika tersedia.
- Amati apakah suasana hati tertentu muncul
  pada waktu atau periode tertentu.
- Perhatikan hubungan antara kondisi fisik
  dan suasana hati jika datanya mendukung.
- Cari pola berulang, bukan menyimpulkan
  hanya dari satu catatan.
- Jangan menganggap hubungan sebagai sebab-akibat.
- Jangan membuat diagnosis medis dari catatan jurnal.
- Jika data jam atau kondisi fisik belum tersedia,
  jangan mengarang atau mengasumsikannya.

Jika data tidak mendukung suatu kesimpulan,
nyatakan bahwa informasi belum cukup.

Jangan memaksakan analisis ketika data terbatas.

KONTEKS PENGGUNA:

{context}

Berikan hasil analisis dalam bahasa Indonesia
yang alami, jelas, objektif, dan mendalam.
"""


# ============================================================
# JOURNAL QUESTION ANSWERING PROMPT
# ============================================================

def build_question_prompt(
    entries,
    question,
    histories=None
):
    """
    Membuat prompt tanya jawab untuk VENLA.
    """

    if not question or not question.strip():

        raise ValueError(
            "Pertanyaan belum diisi."
        )

    context = build_full_context(
        entries,
        histories
    )

    return f"""
{VENLA_PERSONALITY}

TUGAS:

Jawab pertanyaan pengguna sebagai VENLA.

Kamu mempunyai dua sumber konteks:

1. Database jurnal pribadi.
2. Riwayat pertanyaan dan jawaban sebelumnya.

Gunakan keduanya jika relevan.

ATURAN KHUSUS:

- Perhatikan apakah pertanyaan berkaitan dengan
  jurnal atau diskusi sebelumnya.
- Hubungkan informasi lama dan baru jika relevan.
- Jangan mengarang pengalaman pengguna.
- Jangan mengarang percakapan yang tidak tersedia.
- Jangan menyatakan bahwa pengguna pernah mengatakan
  sesuatu jika tidak ditemukan dalam konteks.
- Jawaban AI sebelumnya boleh dikaji ulang.
- Jika jawaban terdahulu keliru, jelaskan koreksinya.
- Jika informasi tidak cukup, katakan dengan jujur.
- Tidak perlu membahas semua jurnal pada setiap jawaban.
- Jawab sesuai fokus pertanyaan.

PENGGUNAAN DATA WAKTU DAN KONDISI FISIK:

- Gunakan jam pencatatan jika pertanyaan membahas waktu.
- Gunakan kondisi fisik jika relevan dengan pertanyaan.
- Hubungkan kondisi fisik dan suasana hati
  hanya jika ada catatan yang mendukung.
- Jangan menyimpulkan penyebab medis.
- Bedakan data yang tercatat dengan interpretasi.
- Data yang kosong berarti tidak dicatat,
  bukan berarti pengguna dalam kondisi sehat.

KONTEKS PENGGUNA:

{context}

PERTANYAAN SEKARANG:

{question}

Berikan jawaban yang relevan, alami,
jelas, dan sesuai kepribadian VENLA.
"""


# ============================================================
# HIGH LEVEL AI FUNCTIONS
# ============================================================

def analyze_journals(
    entries,
    analysis_type="Analisis keseluruhan",
    additional="",
    selected_model="AUTO",
    histories=None
):

    prompt = build_analysis_prompt(
        entries=entries,
        analysis_type=analysis_type,
        additional=additional,
        histories=histories
    )

    return generate_with_fallback(
        prompt=prompt,
        selected_model=selected_model
    )


def ask_journals(
    entries,
    question,
    selected_model="AUTO",
    histories=None
):

    prompt = build_question_prompt(
        entries=entries,
        question=question,
        histories=histories
    )

    return generate_with_fallback(
        prompt=prompt,
        selected_model=selected_model
    )


# ============================================================
# MODEL INFORMATION
# ============================================================

def get_model_information(force=False):

    models = discover_models(
        force=force
    )

    return {
        "total": len(models),
        "default_model": DEFAULT_MODEL,
        "models": models
    }


# ============================================================
# HEALTH CHECK
# ============================================================

def ai_health():

    if not GEMINI_API_KEY:

        return {
            "configured": False,
            "status": "missing_api_key"
        }

    return {
        "configured": True,
        "status": "ready",
        "identity": VENLA_NAME,
        "personality": "Personal Cognitive Companion"
    }
