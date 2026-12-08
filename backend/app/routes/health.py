from flask import Blueprint, current_app, jsonify
from app.db import db_session

health_bp = Blueprint("health", __name__)


@health_bp.get("/api/health")
def health_check():
    """Verify API and SQLite3 database connectivity."""
    db_path = current_app.config["SQLITE_DB_PATH"]
    with db_session(db_path) as conn:
        conn.execute("SELECT 1;")

    return jsonify(
        {
            "status": "ok",
            "service": "scriptoria-backend",
            "database": "sqlite3",
            "llm_provider": "groq",
            "vector_stores": ["chromadb", "faiss"],
            "embeddings": "huggingface",
        }
    )
