
"""
DIKA JOURNAL PWA
Database Models

Model ini mengikuti struktur tabel Neon yang sudah ada.
Tidak melakukan migrasi atau perubahan struktur database.
"""

from datetime import datetime, date, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Date,
    DateTime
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
