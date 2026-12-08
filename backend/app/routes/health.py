import os
from flask import Blueprint, current_app, jsonify
from app.db import _is_postgres_target, db_session

health_bp = Blueprint("health", __name__)


@health_bp.get("/api/health")
def health_check():
    """Verify API and configured database connectivity."""
    db_path = current_app.config["SQLITE_DB_PATH"]
    pg_env = os.getenv("DATABASE_URL", "").strip()
    target = pg_env if (pg_env and not str(db_path).endswith(".db")) else db_path
    backend_name = "postgresql" if _is_postgres_target(target) else "sqlite3"

    db_conn_status = "ok"
    try:
        with db_session(db_path) as conn:
            conn.execute("SELECT 1;")
    except Exception:
        db_conn_status = "error"

    status_code = 200 if db_conn_status == "ok" else 503
    return (
        jsonify(
            {
                "status": "ok" if db_conn_status == "ok" else "error",
                "service": "scriptoria-backend",
                "database": backend_name,
                "database_backend": backend_name,
                "database_connection": db_conn_status,
                "llm_provider": "groq",
                "vector_stores": ["chromadb", "faiss"],
                "embeddings": "huggingface",
            }
        ),
        status_code,
    )
