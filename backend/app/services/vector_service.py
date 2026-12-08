from pathlib import Path
import chromadb


def get_chroma_client(persist_dir: str) -> chromadb.PersistentClient:
    """Return a persistent ChromaDB client."""
    Path(persist_dir).mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=persist_dir)


def ensure_faiss_dir(faiss_dir: str) -> Path:
    """Ensure the FAISS index storage directory exists."""
    path = Path(faiss_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path
