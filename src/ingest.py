"""
Document ingestion pipeline.
Parses documents/emails, chunks text, generates embeddings, stores in LanceDB.

Usage:
    # Ingest contracts
    python -m src.ingest contracts test-data/contracts/

    # Ingest emails
    python -m src.ingest emails test-data/emails/

    # Ingest both
    python -m src.ingest all test-data/

    # Show stats
    python -m src.ingest stats
"""

import sys
import time
from pathlib import Path

from src.parsers.document import parse_document
from src.parsers.email_parser import parse_eml
from src.parsers.chunker import chunk_document
from src.embeddings.model import embed_texts
from src.storage.lancedb_store import (
    CONTRACTS_TABLE,
    EMAILS_TABLE,
    insert_chunks,
    create_fts_index,
    get_table_stats,
    list_indexed_files,
)

SUPPORTED_DOC_EXTENSIONS = {".pdf", ".docx", ".udf"}
SUPPORTED_EMAIL_EXTENSIONS = {".eml"}


def ingest_documents(directory: str, skip_existing: bool = True) -> dict:
    """
    Ingest all supported documents from a directory into the contracts table.

    Args:
        directory: Path to directory containing documents.
        skip_existing: Skip files that are already indexed.

    Returns:
        Summary dict with counts.
    """
    dir_path = Path(directory)
    if not dir_path.is_dir():
        raise ValueError(f"Not a directory: {directory}")

    # Find all supported files
    files = []
    for ext in SUPPORTED_DOC_EXTENSIONS:
        files.extend(dir_path.glob(f"*{ext}"))
    files.sort()

    if not files:
        print(f"No documents found in {directory}")
        return {"parsed": 0, "chunks": 0, "skipped": 0, "errors": 0}

    # Check which files are already indexed
    existing = set()
    if skip_existing:
        existing = set(list_indexed_files(CONTRACTS_TABLE))

    stats = {"parsed": 0, "chunks": 0, "skipped": 0, "errors": 0}

    # Process in batches for efficient embedding
    batch_chunks = []
    batch_size = 32  # embed this many chunks at once

    for i, filepath in enumerate(files):
        if filepath.name in existing:
            stats["skipped"] += 1
            continue

        print(f"  [{i+1}/{len(files)}] Parsing {filepath.name}...", end=" ", flush=True)

        try:
            parsed = parse_document(str(filepath))
            chunks = chunk_document(parsed)
            batch_chunks.extend(chunks)
            stats["parsed"] += 1
            print(f"{len(chunks)} chunks")
        except Exception as e:
            stats["errors"] += 1
            print(f"ERROR: {e}")
            continue

        # Flush batch when it's large enough
        if len(batch_chunks) >= batch_size:
            _flush_batch(batch_chunks, CONTRACTS_TABLE, stats)
            batch_chunks = []

    # Flush remaining
    if batch_chunks:
        _flush_batch(batch_chunks, CONTRACTS_TABLE, stats)

    # Create FTS index for hybrid search
    print("Creating full-text search index...")
    create_fts_index(CONTRACTS_TABLE)

    return stats


def ingest_emails(directory: str, skip_existing: bool = True) -> dict:
    """
    Ingest all .eml files from a directory into the emails table.

    Args:
        directory: Path to directory containing .eml files.
        skip_existing: Skip files that are already indexed.

    Returns:
        Summary dict with counts.
    """
    dir_path = Path(directory)
    if not dir_path.is_dir():
        raise ValueError(f"Not a directory: {directory}")

    files = sorted(dir_path.glob("*.eml"))

    if not files:
        print(f"No .eml files found in {directory}")
        return {"parsed": 0, "chunks": 0, "skipped": 0, "errors": 0}

    existing = set()
    if skip_existing:
        existing = set(list_indexed_files(EMAILS_TABLE))

    stats = {"parsed": 0, "chunks": 0, "skipped": 0, "errors": 0}
    batch_chunks = []
    batch_size = 64  # emails are smaller, can batch more

    for i, filepath in enumerate(files):
        if filepath.name in existing:
            stats["skipped"] += 1
            continue

        if (i + 1) % 20 == 0 or i == 0:
            print(f"  [{i+1}/{len(files)}] Parsing emails...", flush=True)

        try:
            parsed = parse_eml(str(filepath))
            chunks = chunk_document(parsed)
            batch_chunks.extend(chunks)
            stats["parsed"] += 1
        except Exception as e:
            stats["errors"] += 1
            continue

        if len(batch_chunks) >= batch_size:
            _flush_batch(batch_chunks, EMAILS_TABLE, stats)
            batch_chunks = []

    if batch_chunks:
        _flush_batch(batch_chunks, EMAILS_TABLE, stats)

    print("Creating full-text search index...")
    create_fts_index(EMAILS_TABLE)

    return stats


def _flush_batch(chunks: list[dict], table_name: str, stats: dict) -> None:
    """Embed a batch of chunks and insert into LanceDB."""
    texts = [c["text"] for c in chunks]
    print(f"  Embedding {len(texts)} chunks...", end=" ", flush=True)
    t0 = time.time()
    embeddings = embed_texts(texts)
    t1 = time.time()
    print(f"done ({t1-t0:.1f}s)", end=" ", flush=True)

    n = insert_chunks(chunks, embeddings, table_name)
    stats["chunks"] += n
    print(f"-> stored {n} chunks")


def show_stats() -> None:
    """Print statistics about indexed data."""
    for name, label in [(CONTRACTS_TABLE, "Contracts"), (EMAILS_TABLE, "Emails")]:
        s = get_table_stats(name)
        print(f"\n{label} ({name}):")
        if not s["exists"]:
            print("  Not yet created")
            continue
        print(f"  Total chunks: {s['row_count']}")
        print(f"  Indexed files: {len(s['files'])}")
        if s["file_types"]:
            types_str = ", ".join(f"{k}: {v}" for k, v in s["file_types"].items())
            print(f"  File types: {types_str}")
        if s["files"]:
            print(f"  Files: {', '.join(s['files'][:10])}", end="")
            if len(s["files"]) > 10:
                print(f" ... and {len(s['files']) - 10} more")
            else:
                print()


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    command = sys.argv[1]

    if command == "stats":
        show_stats()
        return

    if len(sys.argv) < 3:
        print(f"Usage: python -m src.ingest {command} <directory>")
        sys.exit(1)

    directory = sys.argv[2]
    t_start = time.time()

    if command == "contracts":
        print(f"Ingesting contracts from {directory}...")
        stats = ingest_documents(directory)

    elif command == "emails":
        print(f"Ingesting emails from {directory}...")
        stats = ingest_emails(directory)

    elif command == "all":
        base = Path(directory)
        contracts_dir = base / "contracts" if (base / "contracts").is_dir() else base
        emails_dir = base / "emails" if (base / "emails").is_dir() else base

        print(f"Ingesting contracts from {contracts_dir}...")
        c_stats = ingest_documents(str(contracts_dir))

        print(f"\nIngesting emails from {emails_dir}...")
        e_stats = ingest_emails(str(emails_dir))

        stats = {
            "parsed": c_stats["parsed"] + e_stats["parsed"],
            "chunks": c_stats["chunks"] + e_stats["chunks"],
            "skipped": c_stats["skipped"] + e_stats["skipped"],
            "errors": c_stats["errors"] + e_stats["errors"],
        }
    else:
        print(f"Unknown command: {command}")
        print("Commands: contracts, emails, all, stats")
        sys.exit(1)

    elapsed = time.time() - t_start
    print(f"\nDone in {elapsed:.1f}s")
    print(f"  Parsed: {stats['parsed']}")
    print(f"  Chunks stored: {stats['chunks']}")
    print(f"  Skipped (already indexed): {stats['skipped']}")
    print(f"  Errors: {stats['errors']}")


if __name__ == "__main__":
    main()
