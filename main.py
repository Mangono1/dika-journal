
import os
import html
import secrets
from datetime import datetime, timezone

from fastapi import FastAPI, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

from sqlalchemy import create_engine, String, Text, DateTime, Integer, select, or_, desc
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session, sessionmaker

# ==========================================
# DIKA JOURNAL - CONFIGURATION
# ==========================================

APP_NAME = "DIKA JOURNAL"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

DATABASE_URL = os.getenv("DATABASE_URL", "")
APP_SECRET_KEY = os.getenv("APP_SECRET_KEY", "")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL belum diatur!")

if not APP_SECRET_KEY:
    raise RuntimeError("APP_SECRET_KEY belum diatur!")

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgres://", "postgresql+psycopg://", 1
    )
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgresql://", "postgresql+psycopg://", 1
    )

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=300
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)

app = FastAPI(title=APP_NAME)

app.add_middleware(
    SessionMiddleware,
    secret_key=APP_SECRET_KEY,
    same_site="lax",
    https_only=True
)


# ==========================================
# DATABASE
# ==========================================

class Base(DeclarativeBase):
    pass


class Journal(Base):
    __tablename__ = "journal_entries"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    title: Mapped[str] = mapped_column(
        String(200), default="Tanpa judul"
    )

    content: Mapped[str] = mapped_column(Text)

    category: Mapped[str] = mapped_column(
        String(100), default="Pribadi"
    )

    tags: Mapped[str] = mapped_column(
        String(500), default=""
    )

    mood: Mapped[str] = mapped_column(
        String(50), default=""
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )


class AIHistory(Base):
    __tablename__ = "ai_history"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    question: Mapped[str] = mapped_column(Text)

    answer: Mapped[str] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )


@app.on_event("startup")
def initialize_database():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==========================================
# SECURITY
# ==========================================

def authenticated(request: Request):
    return request.session.get("logged_in") is True


def csrf_token(request: Request):
    if "csrf" not in request.session:
        request.session["csrf"] = secrets.token_urlsafe(32)
    return request.session["csrf"]


def verify_csrf(request: Request, token: str):
    expected = request.session.get("csrf", "")

    if not expected or not secrets.compare_digest(
        expected, token
    ):
        raise HTTPException(403, "Token keamanan tidak valid.")


def escape(value):
    return html.escape(str(value or ""))


def require_login(request: Request):
    if not authenticated(request):
        return RedirectResponse("/login", status_code=303)
    return None


# ==========================================
# HTML INTERFACE
# ==========================================

def layout(request: Request, content: str, title="DIKA JOURNAL"):
    nav = ""

    if authenticated(request):
        token = csrf_token(request)
        nav = f"""
        <nav>
            <a href="/">Beranda</a>
            <a href="/history">Riwayat AI</a>
            <form method="post" action="/logout">
                <input type="hidden" name="csrf" value="{token}">
                <button>Keluar</button>
            </form>
        </nav>
        """

    return f"""
    <!DOCTYPE html>
    <html lang="id">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport"
              content="width=device-width, initial-scale=1">

        <meta name="theme-color" content="#173d2e">

        <title>{escape(title)}</title>

        <link rel="manifest" href="/manifest.json">

        <style>
        * {{ box-sizing: border-box; }}

        body {{
            margin: 0;
            background: #f3f6f2;
            color: #24352b;
            font-family: Arial, sans-serif;
        }}

        header {{
            background: #173d2e;
            color: white;
            padding: 17px 5%;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
        }}

        header a {{
            color: white;
            text-decoration: none;
            margin-right: 12px;
        }}

        header button {{
            background: transparent;
            color: white;
            border: 0;
            cursor: pointer;
        }}

        main {{
            max-width: 950px;
            margin: 30px auto;
            padding: 0 16px;
        }}

        .card {{
            background: white;
            border-radius: 13px;
            padding: 22px;
            margin-bottom: 18px;
            box-shadow: 0 3px 12px #00000009;
        }}

        h1 {{ font-size: 28px; }}
        h2 {{ font-size: 21px; }}

        input, textarea, select {{
            width: 100%;
            padding: 13px;
            border: 1px solid #d8e0d8;
            border-radius: 8px;
            margin: 7px 0 15px;
            font-size: 15px;
        }}

        textarea {{
            min-height: 180px;
            resize: vertical;
        }}

        label {{
            font-weight: bold;
            font-size: 14px;
        }}

        .btn {{
            display: inline-block;
            background: #246348;
            color: white;
            border: none;
            padding: 12px 18px;
            border-radius: 8px;
            cursor: pointer;
            text-decoration: none;
            font-size: 14px;
        }}

        .btn-danger {{
            background: #a33d3d;
        }}

        .muted {{
            color: #77847b;
            font-size: 13px;
        }}

        .entry {{
            border-bottom: 1px solid #e5eae5;
            padding: 15px 0;
        }}

        .entry:last-child {{
            border-bottom: none;
        }}

        .entry-content {{
            white-space: pre-wrap;
            line-height: 1.7;
            overflow-wrap: anywhere;
        }}

        .tag {{
            color: #246348;
            font-size: 12px;
        }}

        .result {{
            white-space: pre-wrap;
            line-height: 1.8;
            overflow-wrap: anywhere;
        }}

        .grid {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 12px;
        }}

        footer {{
            text-align: center;
            padding: 30px;
            color: #829087;
            font-size: 12px;
        }}

        @media(max-width:600px) {{
            .grid {{ grid-template-columns: 1fr; }}
            h1 {{ font-size: 24px; }}
            header {{ padding: 15px; }}
        }}
        </style>
    </head>

    <body>

    <header>
        <strong>DIKA JOURNAL</strong>
        {nav}
    </header>

    <main>
        {content}
    </main>

    <footer>
        DIKA JOURNAL · Catatan kecil, jejak perjalanan.
    </footer>

    </body>
    </html>
    """


# ==========================================
# LOGIN
# ==========================================

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):

    token = csrf_token(request)

    content = f"""
    <div class="card">
        <h1>Selamat Datang</h1>
        <p>Masuk ke DIKA JOURNAL.</p>

        <form method="post" action="/login">

            <input type="hidden" name="csrf"
                   value="{token}">

            <label>Password</label>

            <input type="password" name="password"
                   required autofocus>

            <button class="btn">Masuk</button>

        </form>
    </div>
    """

    return layout(request, content, "Login")


@app.post("/login")
def login(
    request: Request,
    password: str = Form(...),
    csrf: str = Form(...)
):

    verify_csrf(request, csrf)

    correct = os.getenv("JOURNAL_PASSWORD", "")

    if not correct:
        raise HTTPException(
            503, "JOURNAL_PASSWORD belum diatur."
        )

    if not secrets.compare_digest(password, correct):
        raise HTTPException(401, "Password salah.")

    request.session.clear()
    request.session["logged_in"] = True
    csrf_token(request)

    return RedirectResponse("/", status_code=303)


@app.post("/logout")
def logout(
    request: Request,
    csrf: str = Form(...)
):

    verify_csrf(request, csrf)
    request.session.clear()

    return RedirectResponse("/login", status_code=303)


# ==========================================
# DASHBOARD
# ==========================================

@app.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    q: str = "",
    db: Session = Depends(get_db)
):

    if not authenticated(request):
        return RedirectResponse("/login", status_code=303)

    token = csrf_token(request)

    statement = select(Journal).order_by(
        desc(Journal.created_at)
    )

    if q.strip():
        keyword = f"%{q.strip()}%"

        statement = statement.where(
            or_(
                Journal.title.ilike(keyword),
                Journal.content.ilike(keyword),
                Journal.tags.ilike(keyword)
            )
        )

    entries = db.scalars(statement.limit(100)).all()

    count = db.scalar(
        select(Journal.id).limit(1)
    )

    total = len(
        db.scalars(select(Journal.id)).all()
    )

    entry_html = ""

    for entry in entries:

        entry_html += f"""
        <div class="entry">

            <div class="muted">
                {escape(entry.category)}
                · {entry.created_at.strftime('%d-%m-%Y %H:%M')}
            </div>

            <h2>{escape(entry.title)}</h2>

            <div class="entry-content">
                {escape(entry.content[:1000])}
            </div>

            <p class="tag">{escape(entry.tags)}</p>

            <a class="btn"
               href="/edit/{entry.id}">
               Edit
            </a>

            <form method="post"
                  action="/delete/{entry.id}"
                  style="display:inline"
                  onsubmit="return confirm('Hapus jurnal?')">

                <input type="hidden" name="csrf"
                       value="{token}">

                <button class="btn btn-danger">
                    Hapus
                </button>

            </form>

        </div>
        """

    if not entry_html:
        entry_html = """
        <p class="muted">
            Belum ada jurnal. Mulailah menulis sekarang.
        </p>
        """

    gemini_status = (
        "Terhubung" if os.getenv("GEMINI_API_KEY")
        else "Belum dikonfigurasi"
    )

    content = f"""
    <h1>Selamat Datang di DIKA JOURNAL</h1>

    <p class="muted">
        Catat perjalananmu kapan saja.
    </p>

    <div class="grid">

        <div class="card">
            <h2>{total}</h2>
            <p>Jumlah jurnal</p>
        </div>

        <div class="card">
            <h2>{gemini_status}</h2>
            <p>Status Gemini AI</p>
        </div>

    </div>

    <div class="card">

        <h2>Tulis Jurnal Baru</h2>

        <a class="btn" href="/new">
            + Tambah Jurnal
        </a>

    </div>

    <div class="card">

        <h2>Analisis Gemini AI</h2>

        <p class="muted">
            Menganalisis hingga 30 catatan terbaru.
        </p>

        <form method="post" action="/analyze">

            <input type="hidden" name="csrf"
                   value="{token}">

            <button class="btn">
                Analisis Jurnal
            </button>

        </form>

    </div>

    <div class="card">

        <h2>Tanyakan Arsip Jurnal</h2>

        <form method="post" action="/ask">

            <input type="hidden" name="csrf"
                   value="{token}">

            <textarea name="question"
                placeholder="Apa yang saya kerjakan minggu ini?"
                required></textarea>

            <button class="btn">
                Tanya Gemini
            </button>

        </form>

    </div>

    <div class="card">

        <h2>Arsip Jurnal</h2>

        <form method="get" action="/">
            <input name="q"
                   placeholder="Cari jurnal..."
                   value="{escape(q)}">

            <button class="btn">Cari</button>
        </form>

        {entry_html}

    </div>
    """

    return layout(request, content)


# ==========================================
# CREATE JOURNAL
# ==========================================

@app.get("/new", response_class=HTMLResponse)
def new_page(request: Request):

    if not authenticated(request):
        return RedirectResponse("/login", status_code=303)

    token = csrf_token(request)

    content = f"""
    <div class="card">

        <h1>Tulis Jurnal</h1>

        <form method="post" action="/save">

            <input type="hidden" name="csrf"
                   value="{token}">

            <label>Judul</label>
            <input name="title"
                   placeholder="Judul jurnal">

            <label>Kategori</label>
            <input name="category"
                   list="categories"
                   value="Pribadi">

            <datalist id="categories">
                <option value="Pribadi">
                <option value="Pekerjaan">
                <option value="Sekolah">
                <option value="BUMDes">
                <option value="Penelitian">
                <option value="Eksperimen">
                <option value="Tanaman">
                <option value="Ide">
            </datalist>

            <label>Suasana hati</label>
            <select name="mood">
                <option value="">Tidak dipilih</option>
                <option>Senang</option>
                <option>Tenang</option>
                <option>Bersemangat</option>
                <option>Biasa saja</option>
                <option>Lelah</option>
                <option>Sedih</option>
                <option>Penasaran</option>
            </select>

            <label>Isi Jurnal</label>
            <textarea name="content"
                      placeholder="Tuliskan ceritamu..."
                      required></textarea>

            <label>Tag</label>
            <input name="tags"
                   placeholder="ide, pekerjaan, penelitian">

            <button class="btn">Simpan Jurnal</button>

        </form>

    </div>
    """

    return layout(request, content)


@app.post("/save")
def save_journal(
    request: Request,
    title: str = Form(""),
    category: str = Form("Pribadi"),
    mood: str = Form(""),
    content: str = Form(...),
    tags: str = Form(""),
    csrf: str = Form(...),
    db: Session = Depends(get_db)
):

    if not authenticated(request):
        return RedirectResponse("/login", status_code=303)

    verify_csrf(request, csrf)

    if not content.strip():
        raise HTTPException(400, "Isi jurnal kosong.")

    journal = Journal(
        title=title.strip() or "Tanpa judul",
        category=category.strip() or "Pribadi",
        mood=mood.strip(),
        content=content.strip(),
        tags=tags.strip()
    )

    db.add(journal)
    db.commit()

    return RedirectResponse("/", status_code=303)


# ==========================================
# EDIT JOURNAL
# ==========================================

@app.get("/edit/{entry_id}", response_class=HTMLResponse)
def edit_page(
    request: Request,
    entry_id: int,
    db: Session = Depends(get_db)
):

    if not authenticated(request):
        return RedirectResponse("/login", status_code=303)

    journal = db.get(Journal, entry_id)

    if not journal:
        raise HTTPException(404, "Jurnal tidak ditemukan.")

    token = csrf_token(request)

    content = f"""
    <div class="card">

        <h1>Edit Jurnal</h1>

        <form method="post" action="/update/{entry_id}">

            <input type="hidden" name="csrf"
                   value="{token}">

            <label>Judul</label>
            <input name="title"
                   value="{escape(journal.title)}">

            <label>Kategori</label>
            <input name="category"
                   value="{escape(journal.category)}">

            <label>Suasana hati</label>
            <input name="mood"
                   value="{escape(journal.mood)}">

            <label>Isi</label>
            <textarea name="content"
                      required>{escape(journal.content)}</textarea>

            <label>Tag</label>
            <input name="tags"
                   value="{escape(journal.tags)}">

            <button class="btn">Simpan Perubahan</button>

        </form>

    </div>
    """

    return layout(request, content)


@app.post("/update/{entry_id}")
def update_journal(
    request: Request,
    entry_id: int,
    title: str = Form(""),
    category: str = Form("Pribadi"),
    mood: str = Form(""),
    content: str = Form(...),
    tags: str = Form(""),
    csrf: str = Form(...),
    db: Session = Depends(get_db)
):

    if not authenticated(request):
        return RedirectResponse("/login", status_code=303)

    verify_csrf(request, csrf)

    journal = db.get(Journal, entry_id)

    if not journal:
        raise HTTPException(404, "Jurnal tidak ditemukan.")

    journal.title = title.strip() or "Tanpa judul"
    journal.category = category.strip()
    journal.mood = mood.strip()
    journal.content = content.strip()
    journal.tags = tags.strip()

    db.commit()

    return RedirectResponse("/", status_code=303)


# ==========================================
# DELETE JOURNAL
# ==========================================

@app.post("/delete/{entry_id}")
def delete_journal(
    request: Request,
    entry_id: int,
    csrf: str = Form(...),
    db: Session = Depends(get_db)
):

    if not authenticated(request):
        return RedirectResponse("/login", status_code=303)

    verify_csrf(request, csrf)

    journal = db.get(Journal, entry_id)

    if journal:
        db.delete(journal)
        db.commit()

    return RedirectResponse("/", status_code=303)


# ==========================================
# GEMINI AI
# ==========================================

def ask_gemini(prompt: str):

    api_key = os.getenv("GEMINI_API_KEY", "")

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY belum diatur di Render."
        )

    from google import genai

    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt
    )

    return response.text or "Gemini tidak memberikan jawaban."


def get_journal_context(db: Session):

    entries = db.scalars(
        select(Journal)
        .order_by(desc(Journal.created_at))
        .limit(30)
    ).all()

    if not entries:
        return "Belum ada catatan jurnal."

    result = []

    for entry in reversed(entries):

        result.append(
            f"""
            Tanggal: {entry.created_at}
            Judul: {entry.title}
            Kategori: {entry.category}
            Isi: {entry.content}
            """
        )

    return "\n\n".join(result)


@app.post("/analyze", response_class=HTMLResponse)
def analyze(
    request: Request,
    csrf: str = Form(...),
    db: Session = Depends(get_db)
):

    if not authenticated(request):
        return RedirectResponse("/login", status_code=303)

    verify_csrf(request, csrf)

    context = get_journal_context(db)

    prompt = f"""
    Kamu adalah asisten analisis jurnal pribadi.

    Analisis catatan berikut secara objektif.

    Gunakan Bahasa Indonesia.

    Susun hasil menjadi:
    1. Ringkasan kegiatan.
    2. Tema yang sering muncul.
    3. Pola dan perkembangan.
    4. Hal yang perlu diperhatikan.
    5. Pertanyaan refleksi.

    Jangan mengarang informasi.
    Jangan membuat kesimpulan yang tidak didukung catatan.

    DATA JURNAL:

    {context}
    """

    try:
        result = ask_gemini(prompt)

        db.add(
            AIHistory(
                question="Analisis jurnal terbaru",
                answer=result
            )
        )

        db.commit()

        return layout(
            request,
            f"""
            <div class="card">
                <h1>Hasil Analisis Gemini</h1>
                <div class="result">{escape(result)}</div>
                <br>
                <a href="/" class="btn">Kembali</a>
            </div>
            """,
            "Analisis Gemini"
        )

    except Exception as error:

        return layout(
            request,
            f"""
            <div class="card">
                <h2>Analisis gagal</h2>
                <p>{escape(error)}</p>
                <a href="/" class="btn">Kembali</a>
            </div>
            """
        )


@app.post("/ask", response_class=HTMLResponse)
def ask_journal(
    request: Request,
    question: str = Form(...),
    csrf: str = Form(...),
    db: Session = Depends(get_db)
):

    if not authenticated(request):
        return RedirectResponse("/login", status_code=303)

    verify_csrf(request, csrf)

    context = get_journal_context(db)

    prompt = f"""
    Kamu adalah asisten pribadi pemilik jurnal.

    Jawab pertanyaan hanya berdasarkan catatan yang tersedia.

    Jika informasi tidak ditemukan, katakan dengan jujur.

    Gunakan Bahasa Indonesia.

    CATATAN:

    {context}

    PERTANYAAN:

    {question}
    """

    try:

        answer = ask_gemini(prompt)

        db.add(
            AIHistory(
                question=question,
                answer=answer
            )
        )

        db.commit()

        content = f"""
        <div class="card">
            <h1>Jawaban Gemini</h1>

            <h3>Pertanyaan:</h3>
            <p>{escape(question)}</p>

            <hr>

            <div class="result">{escape(answer)}</div>

            <br>
            <a href="/" class="btn">Kembali</a>
        </div>
        """

        return layout(request, content, "Tanya Gemini")

    except Exception as error:

        return layout(
            request,
            f"""
            <div class="card">
                <h2>Terjadi kesalahan</h2>
                <p>{escape(error)}</p>
                <a href="/" class="btn">Kembali</a>
            </div>
            """
        )


# ==========================================
# AI HISTORY
# ==========================================

@app.get("/history", response_class=HTMLResponse)
def ai_history(
    request: Request,
    db: Session = Depends(get_db)
):

    if not authenticated(request):
        return RedirectResponse("/login", status_code=303)

    records = db.scalars(
        select(AIHistory)
        .order_by(desc(AIHistory.created_at))
        .limit(100)
    ).all()

    items = ""

    for record in records:

        items += f"""
        <div class="entry">

            <div class="muted">
                {record.created_at.strftime('%d-%m-%Y %H:%M')}
            </div>

            <h3>{escape(record.question)}</h3>

            <div class="result">
                {escape(record.answer)}
            </div>

        </div>
        """

    if not items:
        items = "<p>Belum ada riwayat AI.</p>"

    return layout(
        request,
        f"""
        <div class="card">
            <h1>Riwayat Gemini AI</h1>
            {items}
        </div>
        """,
        "Riwayat AI"
    )


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/health")
def health():
    return {
        "status": "online",
        "application": "DIKA JOURNAL",
        "version": "0.1.0"
    }


@app.get("/manifest.json")
def manifest():
    return {
        "name": "DIKA JOURNAL",
        "short_name": "DIKA",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#f3f6f2",
        "theme_color": "#173d2e"
    }
