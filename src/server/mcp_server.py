"""
Legal RAG MCP Server.

Exposes semantic search over Turkish legal contracts and emails
as MCP tools for Claude Desktop / Claude Code.

Usage:
    # Run directly (stdio transport for Claude Desktop)
    python -m src.server.mcp_server

    # Or via the MCP CLI
    mcp run src/server/mcp_server.py
"""

import os
import sys
from pathlib import Path

# Ensure project root is on sys.path so imports work
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Set HF token from macOS Keychain if not already set
if not os.environ.get("HF_TOKEN"):
    try:
        import subprocess
        token = subprocess.check_output(
            ["security", "find-generic-password", "-s", "HF_TOKEN", "-w"],
            stderr=subprocess.DEVNULL,
        ).decode().strip()
        if token:
            os.environ["HF_TOKEN"] = token
    except Exception:
        pass

from mcp.server.fastmcp import FastMCP

from src.embeddings.model import embed_query
from src.storage.lancedb_store import (
    CONTRACTS_TABLE,
    EMAILS_TABLE,
    search_vectors,
    hybrid_search,
    get_table_stats,
    list_indexed_files,
)
from src.ingest import ingest_documents, ingest_emails

# ---------------------------------------------------------------------------
# Server setup
# ---------------------------------------------------------------------------

mcp = FastMCP("legal-rag-mvp")


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool()
def search_contracts(
    query: str,
    limit: int = 10,
    file_type: str = "",
) -> str:
    """
    Search across indexed legal contracts using semantic similarity.

    Finds contract clauses, provisions, and sections that are semantically
    related to the query. Works with Turkish and English queries.

    Args:
        query: Search query in Turkish or English (e.g., "kira sozlesmesinde
               tahliye sartlari", "termination conditions in lease agreement")
        limit: Maximum number of results to return (default: 10)
        file_type: Optional filter by file type: "pdf", "docx", or "udf"
    """
    if not query.strip():
        return "Error: Query cannot be empty."

    query_emb = embed_query(query)

    filter_expr = None
    if file_type:
        filter_expr = f"file_type = '{file_type}'"

    results = hybrid_search(
        query_text=query,
        query_embedding=query_emb,
        table_name=CONTRACTS_TABLE,
        limit=limit,
        filter_expr=filter_expr,
    )

    if not results:
        return "No results found. The contracts index may be empty -- run /ingest-docs first."

    return _format_results(results, "contract")


@mcp.tool()
def search_emails(
    query: str,
    limit: int = 10,
    sender: str = "",
) -> str:
    """
    Search across indexed lawyer-client emails using semantic similarity.

    Finds emails related to the query by meaning, including email body text,
    subject lines, and metadata.

    Args:
        query: Search query in Turkish or English (e.g., "fesih bildirimi",
               "KVKK uyumluluk", "sozlesme tadili")
        limit: Maximum number of results to return (default: 10)
        sender: Optional filter by sender email or name
    """
    if not query.strip():
        return "Error: Query cannot be empty."

    query_emb = embed_query(query)

    filter_expr = None
    if sender:
        filter_expr = f"email_from LIKE '%{sender}%'"

    results = hybrid_search(
        query_text=query,
        query_embedding=query_emb,
        table_name=EMAILS_TABLE,
        limit=limit,
        filter_expr=filter_expr,
    )

    if not results:
        return "No results found. The emails index may be empty -- run /ingest-emails first."

    return _format_results(results, "email")


@mcp.tool()
def ingest_docs(
    directory: str,
    skip_existing: bool = True,
) -> str:
    """
    Ingest PDF, DOCX, and UDF documents into the contracts search index.

    Parses documents, splits into chunks, generates embeddings with BGE-M3,
    and stores in the vector database for semantic search.

    Args:
        directory: Path to directory containing legal documents (PDF/DOCX/UDF)
        skip_existing: Skip files already in the index (default: true)
    """
    dir_path = Path(directory)
    if not dir_path.is_dir():
        # Try relative to project root
        dir_path = PROJECT_ROOT / directory
        if not dir_path.is_dir():
            return f"Error: Directory not found: {directory}"

    try:
        stats = ingest_documents(str(dir_path), skip_existing=skip_existing)
    except Exception as e:
        return f"Error during ingestion: {e}"

    return (
        f"Ingestion complete.\n"
        f"  Documents parsed: {stats['parsed']}\n"
        f"  Chunks stored: {stats['chunks']}\n"
        f"  Skipped (already indexed): {stats['skipped']}\n"
        f"  Errors: {stats['errors']}"
    )


@mcp.tool()
def ingest_email(
    directory: str,
    skip_existing: bool = True,
) -> str:
    """
    Ingest .eml email files into the emails search index.

    Parses email bodies and metadata, generates embeddings with BGE-M3,
    and stores in the vector database for semantic search.

    Args:
        directory: Path to directory containing .eml files
        skip_existing: Skip files already in the index (default: true)
    """
    dir_path = Path(directory)
    if not dir_path.is_dir():
        dir_path = PROJECT_ROOT / directory
        if not dir_path.is_dir():
            return f"Error: Directory not found: {directory}"

    try:
        stats = ingest_emails(str(dir_path), skip_existing=skip_existing)
    except Exception as e:
        return f"Error during ingestion: {e}"

    return (
        f"Email ingestion complete.\n"
        f"  Emails parsed: {stats['parsed']}\n"
        f"  Chunks stored: {stats['chunks']}\n"
        f"  Skipped (already indexed): {stats['skipped']}\n"
        f"  Errors: {stats['errors']}"
    )


@mcp.tool()
def list_sources() -> str:
    """
    List all indexed documents and emails with statistics.

    Shows the number of chunks, file types, and indexed file names
    for both the contracts and emails indices.
    """
    lines = []

    for table_name, label in [(CONTRACTS_TABLE, "Contracts"), (EMAILS_TABLE, "Emails")]:
        stats = get_table_stats(table_name)
        lines.append(f"## {label}")

        if not stats["exists"]:
            lines.append("  Index not yet created. Run ingestion first.")
            lines.append("")
            continue

        lines.append(f"  Total chunks: {stats['row_count']}")
        lines.append(f"  Indexed files: {len(stats['files'])}")

        if stats["file_types"]:
            types_str = ", ".join(f"{k}: {v}" for k, v in stats["file_types"].items())
            lines.append(f"  File types: {types_str}")

        if stats["files"]:
            # Group by contract type
            grouped = {}
            for f in stats["files"]:
                prefix = f.split("_")[0] if "_" in f else "other"
                grouped.setdefault(prefix, []).append(f)

            for prefix, file_list in sorted(grouped.items()):
                lines.append(f"  {prefix}: {len(file_list)} files")

        lines.append("")

    return "\n".join(lines)


@mcp.tool()
def get_document(
    source_file: str,
) -> str:
    """
    Retrieve all indexed chunks for a specific document.

    Returns the full text of all chunks from a given source file,
    reassembled in order. Useful for reading a complete contract
    or email after finding it via search.

    Args:
        source_file: The filename to retrieve (e.g., "kira_sozlesmesi_048.pdf")
    """
    import lancedb

    from src.storage.lancedb_store import get_db

    db = get_db()

    for table_name in [CONTRACTS_TABLE, EMAILS_TABLE]:
        if table_name not in db.table_names():
            continue

        table = db.open_table(table_name)
        df = table.to_pandas()
        matches = df[df["source_file"] == source_file].sort_values("chunk_index")

        if len(matches) > 0:
            lines = [f"## {source_file} ({len(matches)} chunks)\n"]
            for _, row in matches.iterrows():
                lines.append(f"### Chunk {row['chunk_index'] + 1}/{row['total_chunks']}")
                lines.append(row["text"])
                lines.append("")

            # Add metadata for emails
            if table_name == EMAILS_TABLE and len(matches) > 0:
                first = matches.iloc[0]
                if first.get("email_subject"):
                    lines.insert(1, f"Subject: {first['email_subject']}")
                    lines.insert(2, f"From: {first['email_from']}")
                    lines.insert(3, f"To: {first['email_to']}")
                    lines.insert(4, f"Date: {first['email_date']}")
                    lines.insert(5, "")

            return "\n".join(lines)

    return f"Document not found: {source_file}"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _format_results(results: list[dict], doc_type: str) -> str:
    """Format search results into readable text."""
    lines = [f"Found {len(results)} results:\n"]

    for i, r in enumerate(results, 1):
        distance = r.get("_distance", r.get("_relevance_score", None))
        score_str = f" (score: {distance:.4f})" if distance is not None else ""

        lines.append(f"### Result {i}{score_str}")
        lines.append(f"**Source:** {r['source_file']} (chunk {r['chunk_index'] + 1}/{r['total_chunks']})")

        if doc_type == "email":
            if r.get("email_subject"):
                lines.append(f"**Subject:** {r['email_subject']}")
            if r.get("email_from"):
                lines.append(f"**From:** {r['email_from']}")

        # Show text, truncated for readability
        text = r["text"]
        if len(text) > 500:
            text = text[:500] + "..."
        lines.append(f"\n{text}\n")
        lines.append("---")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    mcp.run(transport="stdio")
