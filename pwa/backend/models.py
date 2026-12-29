
"""
DIKA JOURNAL PWA
Database Models

Mengikuti struktur tabel PostgreSQL Neon.
Tidak membuat atau mengubah tabel secara otomatis.
"""

from datetime import datetime, date, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Date,
    DateTime,
    Time
)

from sqlalchemy.orm import declarative_base


# ============================================================
# BASE MODEL
# ============================================================

Base = declarative_base()


# ============================================================
# JOURNAL MODEL
# Tabel: journals
# ============================================================

class Journal(Base):

    __tablename__ = "journals"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True,
        index=True
    )

    title = Column(
        String,
        nullable=False
    )

    content = Column(
        Text,
        nullable=False
    )

    category = Column(
        String,
        nullable=True,
        default="Pribadi"
    )

    mood = Column(
        String,
        nullable=True,
        default="😊"
    )

    # Jam pencatatan jurnal
    journal_time = Column(
        Time,
        nullable=True
    )

    # Kondisi fisik saat menulis jurnal
    physical_condition = Column(
        String(100),
        nullable=True
    )

    tags = Column(
        Text,
        nullable=True,
        default=""
    )

    journal_date = Column(
        Date,
        nullable=True,
        default=date.today
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=True,
        default=lambda: datetime.now(timezone.utc)
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=True,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )


# ============================================================
# AI HISTORY MODEL
# Tabel: ai_history
# ============================================================

class AIHistory(Base):

    __tablename__ = "ai_history"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True,
        index=True
    )

    question = Column(
        Text,
        nullable=False
    )

    answer = Column(
        Text,
        nullable=False
    )

    model = Column(
        String,
        nullable=True,
        default=""
    )

    mode = Column(
        String,
        nullable=True,
        default="Automatic"
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=True,
        default=lambda: datetime.now(timezone.utc)
    )
