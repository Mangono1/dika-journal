
"""
DIKA JOURNAL PWA
Database Connection Module

Menggunakan database Neon PostgreSQL yang sama
dengan aplikasi Streamlit DIKA JOURNAL v3.1.

Tidak membuat, mengubah, atau menghapus tabel.
"""

import os
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker


# ============================================================
# CONFIGURATION
# ============================================================

def get_database_url():
    """
    Membaca DATABASE_URL dari environment.
    Jangan menulis connection string langsung di kode.
    """

    url = os.getenv("DATABASE_URL")

    if not url:
        raise RuntimeError(
            "DATABASE_URL belum dikonfigurasi."
        )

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

    return url


# ============================================================
# ENGINE
# ============================================================

DATABASE_URL = get_database_url()

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=300,
    pool_size=3,
    max_overflow=2,
    connect_args={
        "connect_timeout": 15
    }
)


# ============================================================
# SESSION FACTORY
# ============================================================

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False
)


# ============================================================
# DATABASE SESSION
# ============================================================

def get_db():
    """
    Dependency untuk FastAPI.
    """

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


@contextmanager
def db_session():
    """
    Session untuk pemakaian langsung.
    """

    db = SessionLocal()

    try:
        yield db
        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# ============================================================
# CONNECTION TEST
# ============================================================

def test_connection():
    """
    Menguji koneksi tanpa mengubah database.
    """

    try:
        with engine.connect() as connection:

            result = connection.execute(
                text("SELECT 1")
            )

            return {
                "success": result.scalar() == 1,
                "message": "Database connected"
            }

    except Exception:
        return {
            "success": False,
            "message": "Database connection failed"
        }
