import os

from app.db.sqlite import db_session as _sqlite_db_session
from app.db.sqlite import init_db as _sqlite_init_db


def _is_postgres_target(target: str) -> bool:
    val = (target or os.getenv("DATABASE_URL", "")).strip().lower()
    return val.startswith("postgres://") or val.startswith("postgresql://")


def _normalize_pg_url(target: str) -> str:
    url = (target or os.getenv("DATABASE_URL", "")).strip()
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://"):]
    return url


def db_session(db_path: str):
    """Yield a SQLite or PostgreSQL session transparently based on target / DATABASE_URL."""
    pg_env = os.getenv("DATABASE_URL", "").strip()
    target = pg_env if (pg_env and not str(db_path).endswith(".db")) else db_path
    if _is_postgres_target(target):
        from app.db.postgres import postgres_db_session

        return postgres_db_session(_normalize_pg_url(target))
    return _sqlite_db_session(db_path)


def init_db(db_path: str) -> None:
    """Initialize SQLite or PostgreSQL schema idempotently."""
    pg_env = os.getenv("DATABASE_URL", "").strip()
    target = pg_env if (pg_env and not str(db_path).endswith(".db")) else db_path
    if _is_postgres_target(target):
        from app.db.postgres import init_postgres_db

        init_postgres_db(_normalize_pg_url(target))
        return
    _sqlite_init_db(db_path)
