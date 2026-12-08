from sentence_transformers import SentenceTransformer


def load_embedding_model(model_name: str) -> SentenceTransformer:
    """Load a Hugging Face SentenceTransformer model for embeddings."""
    return SentenceTransformer(model_name)
