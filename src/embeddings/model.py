"""
BGE-M3 embedding model wrapper using sentence-transformers.
Generates dense embeddings for text chunks.
"""

import numpy as np

_model = None


def get_model():
    """Lazy-load the BGE-M3 model. Cached after first call."""
    global _model
    if _model is None:
        print("Loading BGE-M3 model (first load downloads ~2.2GB)...")
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer("BAAI/bge-m3")
        print(f"BGE-M3 loaded on {_model.device}")
    return _model


def embed_texts(texts: list[str], batch_size: int = 16) -> np.ndarray:
    """
    Generate dense embeddings for a list of texts.

    Args:
        texts: List of text strings to embed.
        batch_size: Batch size for inference.

    Returns:
        numpy array of shape (len(texts), 1024) with dense embeddings.
    """
    model = get_model()
    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=len(texts) > 50,
        normalize_embeddings=True,
    )
    return np.array(embeddings)


def embed_query(query: str) -> np.ndarray:
    """
    Generate embedding for a single query.

    Args:
        query: Query text.

    Returns:
        numpy array of shape (1024,) with the query embedding.
    """
    embeddings = embed_texts([query])
    return embeddings[0]
