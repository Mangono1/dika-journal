
"""
DIKA JOURNAL PWA
Database Connection Module

Menggunakan database Neon PostgreSQL yang sama
dengan aplikasi Streamlit DIKA JOURNAL v3.1.

Tidak membuat, mengubah, atau menghapus tabel.
"""

import os
from contextlib import contextmanager

from dotenv import load_dotenv

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker


# ============================================================
# LOAD ENVIRONMENT VARIABLES
# ============================================================

# Membaca file .env jika tersedia.
# Environment variables dari server tetap dapat digunakan.
load_dotenv()


# ============================================================
# CONFIGURATION
# ============================================================

def get_database_url():
    """
    Membaca DATABASE_URL dari environment.

    Mendukung:
    - postgres://
    - postgresql://
    - postgresql+psycopg://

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
# DATABASE ENGINE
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
# FASTAPI DATABASE DEPENDENCY
# ============================================================

def get_db():
    """
    Dependency untuk FastAPI.

    Membuka session ketika endpoint dijalankan
    dan menutupnya setelah request selesai.
    """

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


# ============================================================
# DATABASE SESSION CONTEXT MANAGER
# ============================================================

@contextmanager
def db_session():
    """
    Session untuk pemakaian langsung.

    Otomatis commit jika berhasil.
    Otomatis rollback jika terjadi kesalahan.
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
# DATABASE CONNECTION TEST
# ============================================================

def test_connection():
    """
    Menguji koneksi database menggunakan SELECT 1.

    Operasi ini hanya membaca dan tidak mengubah
    data maupun struktur database.
    """

    try:
        with engine.connect() as connection:

            result = connection.execute(
                text("SELECT 1")
            )

            success = result.scalar() == 1

            return {
                "success": success,
                "message": (
                    "Database connected"
                    if success
                    else "Database connection failed"
                )
            }

    except Exception:
        return {
            "success": False,
            "message": "Database connection failed"
        }


# ============================================================
# DATABASE ENGINE DISPOSAL
# ============================================================

def close_database():
    """
    Menutup seluruh koneksi dalam connection pool.
    """

    engine.dispose()
