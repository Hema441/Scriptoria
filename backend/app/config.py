from datetime import timedelta
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Application configuration loaded from environment variables."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-in-production")
    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    PORT = int(os.getenv("PORT", "5000"))

    # Flask Session & Cookie Security
    SESSION_COOKIE_NAME = os.getenv("SESSION_COOKIE_NAME", "scriptoria_session")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_COOKIE_SECURE = (
        os.getenv("SESSION_COOKIE_SECURE", "false").strip().lower() == "true"
    )
    PERMANENT_SESSION_LIFETIME = timedelta(
        days=int(os.getenv("SESSION_LIFETIME_DAYS", "7"))
    )

    # CORS
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,https://scriptoria-sigma.vercel.app",
        ).split(",")
        if origin.strip()
    ]

    # SQLite3 (local default) / PostgreSQL (production via DATABASE_URL)
    SQLITE_DB_PATH = os.getenv(
        "SQLITE_DB_PATH", str(BASE_DIR / "data" / "scriptoria.db")
    )
    _raw_db_url = os.getenv("DATABASE_URL", "").strip()
    if _raw_db_url.startswith("postgres://"):
        _raw_db_url = "postgresql://" + _raw_db_url[len("postgres://"):]
    DATABASE_URL = _raw_db_url
    DB_URI_OR_PATH = DATABASE_URL or SQLITE_DB_PATH

    # Groq Cloud API
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    # Vector Databases (ChromaDB & FAISS)
    CHROMA_PERSIST_DIR = os.getenv(
        "CHROMA_PERSIST_DIR", str(BASE_DIR / "vector_store" / "chroma")
    )
    FAISS_INDEX_DIR = os.getenv(
        "FAISS_INDEX_DIR", str(BASE_DIR / "vector_store" / "faiss")
    )

    # Hugging Face Embeddings
    HF_EMBEDDING_MODEL = os.getenv(
        "HF_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )

    # Gmail SMTP (Email OTP Password Reset)
    SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM = os.getenv("SMTP_FROM", "")

    # VFX Video Upload & Storage
    VFX_UPLOAD_DIR = os.getenv(
        "VFX_UPLOAD_DIR", str(BASE_DIR / "uploads" / "vfx")
    )
    MAX_CONTENT_LENGTH = int(
        os.getenv("MAX_UPLOAD_BYTES", str(100 * 1024 * 1024))
    )
    VFX_MAX_DURATION_SECONDS = int(
        os.getenv("VFX_MAX_DURATION_SECONDS", "600")
    )
    VFX_ALLOWED_EXTENSIONS = {".mp4", ".mov", ".webm"}

    # Sarvam AI Translation & Telugu Text-to-Speech
    SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")
    SARVAM_TRANSLATE_MODEL = os.getenv("SARVAM_TRANSLATE_MODEL", "mayura:v1")
    SARVAM_TTS_MODEL = os.getenv("SARVAM_TTS_MODEL", "bulbul:v4-flash")
    SARVAM_TRANSLATE_MAX_CHARS = 1000
    SARVAM_TTS_MAX_CHARS = 2500
