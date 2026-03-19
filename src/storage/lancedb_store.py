"""
LanceDB storage for document chunks and embeddings.
Handles table creation, insertion, and search.
"""

from pathlib import Path

import lancedb
import numpy as np
import pyarrow as pa

# Schema for the chunks table
SCHEMA = pa.schema([
    pa.field("id", pa.utf8()),
    pa.field("text", pa.utf8()),
    pa.field("vector", pa.list_(pa.float32(), 1024)),  # BGE-M3 dense = 1024 dims
    pa.field("source_file", pa.utf8()),
    pa.field("file_type", pa.utf8()),
    pa.field("chunk_index", pa.int32()),
    pa.field("total_chunks", pa.int32()),
    # Email-specific fields (empty string for non-email docs)
    pa.field("email_subject", pa.utf8()),
    pa.field("email_from", pa.utf8()),
    pa.field("email_to", pa.utf8()),
    pa.field("email_date", pa.utf8()),
])

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "lancedb"
CONTRACTS_TABLE = "contracts"
EMAILS_TABLE = "emails"


def get_db() -> lancedb.DBConnection:
    """Get or create the LanceDB database."""
    DB_PATH.mkdir(parents=True, exist_ok=True)
    return lancedb.connect(str(DB_PATH))


def _ensure_table(db: lancedb.DBConnection, table_name: str) -> lancedb.table.Table:
    """Get existing table or create empty one with schema."""
    if table_name in db.table_names():
        return db.open_table(table_name)
    return db.create_table(table_name, schema=SCHEMA)


def insert_chunks(
    chunks: list[dict],
    embeddings: np.ndarray,
    table_name: str,
) -> int:
    """
    Insert chunks with their embeddings into LanceDB.

    Args:
        chunks: List of chunk dicts from the chunker.
        embeddings: numpy array of shape (len(chunks), 1024).
        table_name: Which table to insert into.

    Returns:
        Number of rows inserted.
    """
    db = get_db()
    table = _ensure_table(db, table_name)

    rows = []
    for i, chunk in enumerate(chunks):
        row = {
            "id": f"{chunk['source_file']}::{chunk['chunk_index']}",
            "text": chunk["text"],
            "vector": embeddings[i].tolist(),
            "source_file": chunk["source_file"],
            "file_type": chunk["file_type"],
            "chunk_index": chunk["chunk_index"],
            "total_chunks": chunk["total_chunks"],
            "email_subject": chunk.get("email_subject", ""),
            "email_from": chunk.get("email_from", ""),
            "email_to": chunk.get("email_to", ""),
            "email_date": chunk.get("email_date", ""),
        }
        rows.append(row)

    if rows:
        table.add(rows)

    return len(rows)


def search_vectors(
    query_embedding: np.ndarray,
    table_name: str,
    limit: int = 10,
    filter_expr: str | None = None,
) -> list[dict]:
    """
    Search for similar chunks using vector similarity.

    Args:
        query_embedding: Query vector of shape (1024,).
        table_name: Which table to search.
        limit: Maximum number of results.
        filter_expr: Optional SQL filter (e.g., "file_type = 'pdf'").

    Returns:
        List of result dicts with text, metadata, and _distance.
    """
    db = get_db()
    if table_name not in db.table_names():
        return []

    table = db.open_table(table_name)
    query = table.search(query_embedding.tolist()).limit(limit)

    if filter_expr:
        query = query.where(filter_expr)

    results = query.to_pandas()

    return results.to_dict("records")


def create_fts_index(table_name: str) -> None:
    """Create a full-text search index on the text column for hybrid search."""
    db = get_db()
    if table_name not in db.table_names():
        return

    table = db.open_table(table_name)
    try:
        table.create_fts_index("text", replace=True)
    except Exception as e:
        print(f"Warning: Could not create FTS index on {table_name}: {e}")


def hybrid_search(
    query_text: str,
    query_embedding: np.ndarray,
    table_name: str,
    limit: int = 10,
    filter_expr: str | None = None,
) -> list[dict]:
    """
    Hybrid search combining vector similarity and full-text search.

    Uses LanceDB's reranker to combine dense vector and FTS results.

    Args:
        query_text: Original query text for FTS.
        query_embedding: Query vector for dense search.
        table_name: Which table to search.
        limit: Maximum number of results.
        filter_expr: Optional SQL filter.

    Returns:
        List of result dicts ranked by combined score.
    """
    db = get_db()
    if table_name not in db.table_names():
        return []

    table = db.open_table(table_name)

    query = (
        table.search(query_embedding.tolist(), query_type="hybrid")
        .text(query_text)
        .limit(limit)
    )

    if filter_expr:
        query = query.where(filter_expr)

    try:
        results = query.to_pandas()
        return results.to_dict("records")
    except Exception:
        # Fall back to vector-only search if FTS index doesn't exist
        return search_vectors(query_embedding, table_name, limit, filter_expr)


def get_table_stats(table_name: str) -> dict:
    """Get statistics about a table."""
    db = get_db()
    if table_name not in db.table_names():
        return {"exists": False, "row_count": 0, "files": []}

    table = db.open_table(table_name)
    df = table.to_pandas()

    return {
        "exists": True,
        "row_count": len(df),
        "files": sorted(df["source_file"].unique().tolist()),
        "file_types": df["file_type"].value_counts().to_dict(),
    }


def list_indexed_files(table_name: str) -> list[str]:
    """Get list of already-indexed source files."""
    db = get_db()
    if table_name not in db.table_names():
        return []

    table = db.open_table(table_name)
    df = table.to_pandas()
    return sorted(df["source_file"].unique().tolist())
