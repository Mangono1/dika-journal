
"""
DIKA JOURNAL PWA
FastAPI Backend
Version: 1.1.0

Features:
- Neon PostgreSQL
- Authentication
- Journal Management
- Journal Statistics
- VENLA AI
- AI Conversation History
- CSV Export
- Excel Export with Multiple Sheets

Database menggunakan tabel yang sudah ada.
Tidak menjalankan migrasi atau create_all().
"""

import csv
import io
import logging
import os

from datetime import date, datetime, time, timezone

from typing import Optional

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    status,
    Query
)

from fastapi.middleware.cors import CORSMiddleware

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from fastapi.responses import StreamingResponse

from pydantic import BaseModel, Field

from sqlalchemy import select, desc, func
from sqlalchemy.orm import Session

from excel_export import build_journal_workbook

from database import get_db, test_connection
from models import Journal, AIHistory

from auth import (
    verify_password,
    create_access_token,
    verify_access_token,
    validate_auth_config
)

import ai


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

APP_NAME = "DIKA JOURNAL PWA"
APP_VERSION = "1.1.0"

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger("dika_journal")

app = FastAPI(
    title=APP_NAME,
    description="Personal Journal API with VENLA AI",
    version=APP_VERSION
)


# ============================================================
# CORS CONFIGURATION
# ============================================================

cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:8000,http://127.0.0.1:8000"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "DELETE",
        "OPTIONS"
    ],
    allow_headers=[
        "Authorization",
        "Content-Type"
    ]
)


# ============================================================
# AUTHENTICATION
# ============================================================

security = HTTPBearer(auto_error=False)


def require_auth(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(
        security
    )
):

    if credentials is None:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Silakan login terlebih dahulu.",
            headers={
                "WWW-Authenticate": "Bearer"
            }
        )

    payload = verify_access_token(
        credentials.credentials
    )

    if payload is None:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token tidak valid atau sudah kedaluwarsa.",
            headers={
                "WWW-Authenticate": "Bearer"
            }
        )

    return payload


# ============================================================
# PYDANTIC SCHEMAS
# ============================================================

class LoginRequest(BaseModel):

    password: str = Field(
        min_length=1,
        max_length=500
    )


class JournalCreate(BaseModel):

    title: str = Field(
        min_length=1,
        max_length=250
    )

    content: str = Field(
        min_length=1
    )

    category: Optional[str] = "Pribadi"

    mood: Optional[str] = "😊"

    journal_time: Optional[time] = None

    physical_condition: Optional[str] = Field(
        default=None,
        max_length=100
    )

    tags: Optional[str] = ""

    journal_date: date = Field(
        default_factory=date.today
    )


class JournalUpdate(BaseModel):

    title: str = Field(
        min_length=1,
        max_length=250
    )

    content: str = Field(
        min_length=1
    )

    category: Optional[str] = "Pribadi"

    mood: Optional[str] = "😊"

    journal_time: Optional[time] = None

    physical_condition: Optional[str] = Field(
        default=None,
        max_length=100
    )

    tags: Optional[str] = ""

    journal_date: date


class AIAnalysisRequest(BaseModel):

    analysis_type: str = "Analisis keseluruhan"

    additional: str = ""

    selected_model: str = "AUTO"


class AIQuestionRequest(BaseModel):

    question: str = Field(
        min_length=1,
        max_length=10000
    )

    selected_model: str = "AUTO"


# ============================================================
# SERIALIZATION
# ============================================================

def serialize_journal(item):

    return {
        "id": item.id,
        "title": item.title,
        "content": item.content,
        "category": item.category,
        "mood": item.mood,

        "journal_time": (
            item.journal_time.isoformat(
                timespec="minutes"
            )
            if item.journal_time else None
        ),

        "physical_condition": item.physical_condition,

        "tags": item.tags,

        "journal_date": (
            item.journal_date.isoformat()
            if item.journal_date else None
        ),

        "created_at": (
            item.created_at.isoformat()
            if item.created_at else None
        ),

        "updated_at": (
            item.updated_at.isoformat()
            if item.updated_at else None
        )
    }


def serialize_ai_history(item):

    return {
        "id": item.id,
        "question": item.question,
        "answer": item.answer,
        "model": item.model,
        "mode": item.mode,
        "created_at": (
            item.created_at.isoformat()
            if item.created_at else None
        )
    }


# ============================================================
# JOURNAL CONTEXT
# ============================================================

def get_journal_context(db: Session):

    statement = (
        select(Journal)
        .order_by(
            desc(Journal.journal_date),
            desc(Journal.id)
        )
        .limit(50)
    )

    entries = db.execute(
        statement
    ).scalars().all()

    return [
        {
            "id": item.id,
            "title": item.title,
            "content": item.content,
            "category": item.category,
            "mood": item.mood,
            "journal_time": item.journal_time,
            "physical_condition": item.physical_condition,
            "tags": item.tags,
            "journal_date": item.journal_date
        }
        for item in entries
    ]


# ============================================================
# VENLA CONVERSATION MEMORY
# ============================================================

def get_ai_history_context(
    db: Session,
    limit: int = 8
):

    statement = (
        select(AIHistory)
        .order_by(desc(AIHistory.id))
        .limit(limit)
    )

    history_items = db.execute(
        statement
    ).scalars().all()

    histories = []

    for item in reversed(history_items):

        histories.append({
            "question": item.question or "",
            "answer": item.answer or "",
            "created_at": (
                item.created_at.isoformat()
                if item.created_at else None
            )
        })

    return histories


# ============================================================
# ROOT
# ============================================================

@app.get("/")
def root():

    return {
        "application": APP_NAME,
        "version": APP_VERSION,
        "status": "running",
        "ai_identity": "VENLA",
        "message": "DIKA JOURNAL API with VENLA is ready."
    }


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/health")
def health_check():

    database = test_connection()

    return {
        "application": APP_NAME,
        "status": (
            "healthy"
            if database["success"]
            else "degraded"
        ),
        "database": database,
        "ai": ai.ai_health()
    }


# ============================================================
# AUTHENTICATION ENDPOINTS
# ============================================================

@app.post("/api/auth/login")
def login(data: LoginRequest):

    try:

        validate_auth_config()

    except RuntimeError as error:

        logger.error(
            "Authentication configuration error"
        )

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )

    if not verify_password(data.password):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Password salah."
        )

    return create_access_token()


@app.get("/api/auth/me")
def current_user(
    payload: dict = Depends(require_auth)
):

    return {
        "authenticated": True,
        "issued_at": payload["iat"],
        "expires_at": payload["exp"]
    }


# ============================================================
# JOURNAL: LIST
# ============================================================

@app.get("/api/journals")
def list_journals(
    search: Optional[str] = Query(
        default=None,
        max_length=200
    ),
    category: Optional[str] = None,
    limit: int = Query(
        default=100,
        ge=1,
        le=500
    ),
    offset: int = Query(
        default=0,
        ge=0
    ),
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):

    statement = select(Journal)

    if search:

        pattern = f"%{search.strip()}%"

        statement = statement.where(
            Journal.title.ilike(pattern)
            | Journal.content.ilike(pattern)
            | Journal.category.ilike(pattern)
            | Journal.tags.ilike(pattern)
        )

    if category:

        statement = statement.where(
            Journal.category == category
        )

    statement = (
        statement
        .order_by(
            desc(Journal.journal_date),
            desc(Journal.id)
        )
        .limit(limit)
        .offset(offset)
    )

    items = db.execute(
        statement
    ).scalars().all()

    return {
        "total_returned": len(items),
        "limit": limit,
        "offset": offset,
        "journals": [
            serialize_journal(item)
            for item in items
        ]
    }


# ============================================================
# JOURNAL: GET DETAIL
# ============================================================

@app.get("/api/journals/{journal_id}")
def get_journal(
    journal_id: int,
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):

    item = db.get(
        Journal,
        journal_id
    )

    if item is None:

        raise HTTPException(
            status_code=404,
            detail="Jurnal tidak ditemukan."
        )

    return serialize_journal(item)


# ============================================================
# JOURNAL: CREATE
# ============================================================

@app.post("/api/journals")
def create_journal(
    data: JournalCreate,
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):

    item = Journal(
        title=data.title.strip(),
        content=data.content.strip(),
        category=data.category,
        mood=data.mood,
        journal_time=data.journal_time,
        physical_condition=data.physical_condition,
        tags=data.tags,
        journal_date=data.journal_date,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )

    if not item.title or not item.content:

        raise HTTPException(
            status_code=400,
            detail="Judul dan isi jurnal wajib diisi."
        )

    try:

        db.add(item)
        db.commit()
        db.refresh(item)

        return {
            "success": True,
            "message": "Jurnal berhasil disimpan.",
            "journal": serialize_journal(item)
        }

    except Exception:

        db.rollback()

        logger.exception(
            "Journal creation failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Gagal menyimpan jurnal."
        )


# ============================================================
# JOURNAL: UPDATE
# ============================================================

@app.put("/api/journals/{journal_id}")
def update_journal(
    journal_id: int,
    data: JournalUpdate,
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):

    item = db.get(
        Journal,
        journal_id
    )

    if item is None:

        raise HTTPException(
            status_code=404,
            detail="Jurnal tidak ditemukan."
        )

    new_title = data.title.strip()
    new_content = data.content.strip()

    if not new_title or not new_content:

        raise HTTPException(
            status_code=400,
            detail="Judul dan isi jurnal wajib diisi."
        )

    item.title = new_title
    item.content = new_content
    item.category = data.category
    item.mood = data.mood
    item.journal_time = data.journal_time
    item.physical_condition = data.physical_condition
    item.tags = data.tags
    item.journal_date = data.journal_date
    item.updated_at = datetime.now(timezone.utc)

    try:

        db.commit()
        db.refresh(item)

        return {
            "success": True,
            "message": "Jurnal berhasil diperbarui.",
            "journal": serialize_journal(item)
        }

    except Exception:

        db.rollback()

        logger.exception(
            "Journal update failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Gagal memperbarui jurnal."
        )


# ============================================================
# JOURNAL: DELETE
# ============================================================

@app.delete("/api/journals/{journal_id}")
def delete_journal(
    journal_id: int,
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):

    item = db.get(
        Journal,
        journal_id
    )

    if item is None:

        raise HTTPException(
            status_code=404,
            detail="Jurnal tidak ditemukan."
        )

    try:

        db.delete(item)
        db.commit()

        return {
            "success": True,
            "message": "Jurnal berhasil dihapus."
        }

    except Exception:

        db.rollback()

        logger.exception(
            "Journal deletion failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Gagal menghapus jurnal."
        )


# ============================================================
# JOURNAL CATEGORIES
# ============================================================

@app.get("/api/categories")
def get_categories(
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):

    statement = (
        select(Journal.category)
        .where(Journal.category.is_not(None))
        .distinct()
        .order_by(Journal.category)
    )

    categories = db.execute(
        statement
    ).scalars().all()

    return {
        "categories": categories
    }


# ============================================================
# STATISTICS
# ============================================================

@app.get("/api/statistics")
def get_statistics(
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):

    total = db.scalar(
        select(func.count(Journal.id))
    ) or 0

    today_total = db.scalar(
        select(func.count(Journal.id))
        .where(Journal.journal_date == date.today())
    ) or 0

    category_rows = db.execute(
        select(
            Journal.category,
            func.count(Journal.id)
        )
        .group_by(Journal.category)
    ).all()

    mood_rows = db.execute(
        select(
            Journal.mood,
            func.count(Journal.id)
        )
        .group_by(Journal.mood)
    ).all()

    daily_rows = db.execute(
        select(
            Journal.journal_date,
            func.count(Journal.id)
        )
        .group_by(Journal.journal_date)
        .order_by(Journal.journal_date)
    ).all()

    return {
        "total_journals": total,
        "today_journals": today_total,

        "categories": [
            {
                "name": name or "Lainnya",
                "count": count
            }
            for name, count in category_rows
        ],

        "moods": [
            {
                "name": name or "Tidak diketahui",
                "count": count
            }
            for name, count in mood_rows
        ],

        "daily_activity": [
            {
                "date": (
                    journal_date.isoformat()
                    if journal_date else None
                ),
                "count": count
            }
            for journal_date, count in daily_rows
        ]
    }


# ============================================================
# AI: MODEL LIST
# ============================================================

@app.get("/api/ai/models")
def get_ai_models(
    force: bool = False,
    _: dict = Depends(require_auth)
):

    try:

        return ai.get_model_information(
            force=force
        )

    except Exception:

        logger.exception(
            "Gemini model discovery failed"
        )

        raise HTTPException(
            status_code=503,
            detail="Gagal mengambil daftar model Gemini."
        )


# ============================================================
# AI: SAVE HISTORY
# ============================================================

def save_ai_result(
    db: Session,
    question: str,
    result: dict
):

    history = AIHistory(
        question=question[:10000],
        answer=result["answer"],
        model=result["model"],
        mode=result["mode"],
        created_at=datetime.now(timezone.utc)
    )

    db.add(history)
    db.commit()
    db.refresh(history)

    return history


# ============================================================
# AI: ANALYSIS
# ============================================================

@app.post("/api/ai/analyze")
def analyze_journals(
    data: AIAnalysisRequest,
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):

    entries = get_journal_context(db)

    if not entries:

        raise HTTPException(
            status_code=400,
            detail="Belum ada jurnal untuk dianalisis."
        )

    histories = get_ai_history_context(
        db,
        limit=8
    )

    try:

        result = ai.analyze_journals(
            entries=entries,
            analysis_type=data.analysis_type,
            additional=data.additional,
            selected_model=data.selected_model,
            histories=histories
        )

        history = save_ai_result(
            db,
            (
                f"Analisis jurnal: {data.analysis_type}\n"
                f"{data.additional}"
            ),
            result
        )

        return {
            "success": True,
            "answer": result["answer"],
            "model": result["model"],
            "mode": result["mode"],
            "attempts": result["attempts"],
            "history_id": history.id,
            "ai_identity": "VENLA",
            "history_context_used": len(histories)
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:

        db.rollback()

        logger.exception(
            "VENLA journal analysis failed"
        )

        raise HTTPException(
            status_code=503,
            detail="Analisis VENLA gagal. Silakan coba lagi."
        )


# ============================================================
# AI: ASK JOURNAL
# ============================================================

@app.post("/api/ai/chat")
def ask_journals(
    data: AIQuestionRequest,
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):

    entries = get_journal_context(db)

    if not entries:

        raise HTTPException(
            status_code=400,
            detail="Belum ada jurnal untuk ditanyakan."
        )

    histories = get_ai_history_context(
        db,
        limit=8
    )

    try:

        result = ai.ask_journals(
            entries=entries,
            question=data.question,
            selected_model=data.selected_model,
            histories=histories
        )

        history = save_ai_result(
            db,
            data.question,
            result
        )

        return {
            "success": True,
            "answer": result["answer"],
            "model": result["model"],
            "mode": result["mode"],
            "attempts": result["attempts"],
            "history_id": history.id,
            "ai_identity": "VENLA",
            "history_context_used": len(histories)
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:

        db.rollback()

        logger.exception(
            "VENLA journal question failed"
        )

        raise HTTPException(
            status_code=503,
            detail="VENLA gagal menjawab. Silakan coba lagi."
        )


# ============================================================
# AI HISTORY
# ============================================================

@app.get("/api/ai/history")
def get_ai_history(
    limit: int = Query(
        default=100,
        ge=1,
        le=200
    ),
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):

    statement = (
        select(AIHistory)
        .order_by(desc(AIHistory.id))
        .limit(limit)
    )

    histories = db.execute(
        statement
    ).scalars().all()

    return {
        "total_returned": len(histories),
        "histories": [
            serialize_ai_history(item)
            for item in histories
        ]
    }


# ============================================================
# EXCEL EXPORT
# ============================================================

@app.get("/api/export/excel")
def export_excel(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    group_by: str = Query(
        default="month",
        pattern="^(day|month|year)$"
    ),
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):
    """
    Ekspor jurnal ke workbook Excel melalui excel_export.py.
    Workbook berisi Ringkasan, Data Jurnal, dan Rekap.
    """
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="Tanggal awal tidak boleh melewati tanggal akhir."
        )

    try:
        statement = select(Journal)

        if start_date:
            statement = statement.where(
                Journal.journal_date >= start_date
            )

        if end_date:
            statement = statement.where(
                Journal.journal_date <= end_date
            )

        statement = statement.order_by(
            Journal.journal_date.asc(),
            Journal.id.asc()
        )

        entries = db.execute(statement).scalars().all()

        output = build_journal_workbook(
            entries=entries,
            start_date=start_date,
            end_date=end_date,
            group_by=group_by
        )

        filename = (
            f"dika_journal_"
            f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        )

        return StreamingResponse(
            output,
            media_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            headers={
                "Content-Disposition":
                f'attachment; filename="{filename}"'
            }
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception("Excel export failed")
        raise HTTPException(
            status_code=500,
            detail="Gagal membuat file Excel. Silakan coba lagi."
        )


# ============================================================
# CSV EXPORT
# ============================================================

@app.get("/api/export/csv")
def export_csv(
    db: Session = Depends(get_db),
    _: dict = Depends(require_auth)
):

    entries = db.execute(
        select(Journal).order_by(
            desc(Journal.journal_date),
            desc(Journal.id)
        )
    ).scalars().all()

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow([
        "Tanggal",
        "Jam",
        "Judul",
        "Isi",
        "Kategori",
        "Suasana Hati",
        "Kondisi Fisik",
        "Tag"
    ])

    for item in entries:

        writer.writerow([
            item.journal_date.isoformat()
            if item.journal_date else "",

            item.journal_time.strftime("%H:%M")
            if item.journal_time else "",

            item.title or "",
            item.content or "",
            item.category or "",
            item.mood or "",
            item.physical_condition or "",
            item.tags or ""
        ])

    content = "\ufeff" + output.getvalue()

    output.close()

    return StreamingResponse(
        iter([content]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
            'attachment; filename="dika_journal.csv"'
        }
    )


# ============================================================
# STARTUP VALIDATION
# ============================================================

@app.on_event("startup")
def startup_event():

    logger.info(
        "%s version %s starting",
        APP_NAME,
        APP_VERSION
    )

    logger.info(
        "AI identity: VENLA"
    )

    logger.info(
        "Conversation memory: enabled, maximum 8 records"
    )

    logger.info(
        "Journal time and physical condition fields enabled."
    )

    logger.info(
        "Excel export enabled."
    )

    logger.info(
        "Database schema will not be modified automatically."
    )


# ============================================================
# SHUTDOWN
# ============================================================

@app.on_event("shutdown")
def shutdown_event():

    logger.info(
        "%s shutting down",
        APP_NAME
    )
