
"""
DIKA JOURNAL PWA
Gemini AI Engine

Memindahkan kemampuan Gemini dari Streamlit v3.1
ke backend FastAPI.

Fitur:
- Model discovery
- Automatic model selection
- Manual model selection
- Multi-model fallback
- Journal analysis
- Journal question answering

Tidak menyimpan API key di frontend.
"""

import os
import time
import threading

from datetime import date, datetime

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
    Menghasilkan jawaban Gemini.

    AUTO:
        Mencoba model secara berurutan.

    Nama model:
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
    Mengubah daftar jurnal menjadi konteks untuk Gemini.
    """

    if not entries:

        return "Belum ada catatan jurnal."

    blocks = []

    for item in entries:

        journal_date = item.get(
            "journal_date",
            ""
        )

        if isinstance(journal_date, (date, datetime)):

            journal_date = journal_date.isoformat()

        blocks.append(
            f"""Tanggal: {journal_date}
Judul: {item.get('title') or ''}
Kategori: {item.get('category') or ''}
Suasana hati: {item.get('mood') or ''}
Tag: {item.get('tags') or ''}

Isi:
{item.get('content') or ''}"""
        )

    return "\n\n".join(blocks)


# ============================================================
# JOURNAL ANALYSIS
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


def build_analysis_prompt(
    entries,
    analysis_type="Analisis keseluruhan",
    additional=""
):
    """
    Membuat prompt analisis berdasarkan jurnal.
    """

    if analysis_type not in ANALYSIS_TYPES:

        raise ValueError(
            "Jenis analisis tidak dikenal."
        )

    context = journal_context(entries)

    return f"""Kamu adalah DIKA JOURNAL AI,
asisten analisis jurnal pribadi.

Analisis hanya berdasarkan data yang tersedia.
Jangan mengarang fakta.
Bedakan fakta, interpretasi, dan dugaan.
Jika informasi tidak cukup, katakan dengan jujur.

Jenis analisis:
{analysis_type}

Instruksi tambahan:
{additional or 'Tidak ada.'}

CATATAN JURNAL:
{context}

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


# ============================================================
# JOURNAL QUESTION ANSWERING
# ============================================================

def build_question_prompt(
    entries,
    question
):
    """
    Membuat prompt tanya jawab berdasarkan jurnal.
    """

    if not question or not question.strip():

        raise ValueError(
            "Pertanyaan belum diisi."
        )

    context = journal_context(entries)

    return f"""Kamu adalah asisten pribadi DIKA JOURNAL.

Jawab pertanyaan berdasarkan jurnal berikut.

Aturan:
- Jangan mengarang fakta.
- Jika informasi tidak tersedia, katakan dengan jujur.
- Bedakan fakta dengan interpretasi.
- Gunakan tanggal jurnal jika relevan.
- Jangan menganggap dugaan sebagai kenyataan.
- Gunakan bahasa Indonesia yang jelas.

JURNAL:
{context}

PERTANYAAN:
{question}

Berikan jawaban yang relevan dan mudah dipahami.
"""


# ============================================================
# HIGH LEVEL AI FUNCTIONS
# ============================================================

def analyze_journals(
    entries,
    analysis_type="Analisis keseluruhan",
    additional="",
    selected_model="AUTO"
):

    prompt = build_analysis_prompt(
        entries=entries,
        analysis_type=analysis_type,
        additional=additional
    )

    return generate_with_fallback(
        prompt=prompt,
        selected_model=selected_model
    )


def ask_journals(
    entries,
    question,
    selected_model="AUTO"
):

    prompt = build_question_prompt(
        entries=entries,
        question=question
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
        "status": "ready"
    }
