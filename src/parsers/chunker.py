"""
Text chunker for legal documents and emails.
Recursive character splitting with overlap, respecting paragraph boundaries.
"""


def recursive_chunk(
    text: str,
    chunk_size: int = 1500,
    chunk_overlap: int = 200,
    separators: list[str] | None = None,
) -> list[str]:
    """
    Split text into chunks using recursive character splitting.

    Tries to split on paragraph boundaries first, then sentences, then words.
    Each chunk has `chunk_overlap` characters of overlap with the previous chunk.

    Args:
        text: The text to split.
        chunk_size: Target chunk size in characters.
        chunk_overlap: Overlap between consecutive chunks.
        separators: Ordered list of separators to try. Defaults to paragraph/sentence/word.

    Returns:
        List of text chunks.
    """
    if separators is None:
        separators = ["\n\n", "\n", ". ", " "]

    if len(text) <= chunk_size:
        return [text.strip()] if text.strip() else []

    # Find the best separator that produces splits
    chunks = []
    for sep in separators:
        if sep in text:
            chunks = _split_with_separator(text, sep, chunk_size, chunk_overlap)
            if chunks:
                return chunks

    # Fallback: hard split at chunk_size
    return _hard_split(text, chunk_size, chunk_overlap)


def _split_with_separator(
    text: str, separator: str, chunk_size: int, chunk_overlap: int
) -> list[str]:
    """Split text by separator, merging pieces to fit within chunk_size."""
    pieces = text.split(separator)
    chunks = []
    current = ""

    for piece in pieces:
        piece = piece.strip()
        if not piece:
            continue

        candidate = (current + separator + piece).strip() if current else piece

        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current)
                # Start new chunk with overlap from the end of the previous chunk
                overlap_text = current[-chunk_overlap:] if len(current) > chunk_overlap else current
                current = (overlap_text + separator + piece).strip()
                # If the overlapped version is still too long, just use the piece
                if len(current) > chunk_size * 1.5:
                    current = piece
            else:
                # Single piece is larger than chunk_size; add it anyway
                chunks.append(piece)
                current = ""

    if current.strip():
        chunks.append(current.strip())

    return chunks


def _hard_split(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Hard split at chunk_size boundaries with overlap."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end - chunk_overlap
    return chunks


def chunk_document(parsed_doc: dict, chunk_size: int = 1500, chunk_overlap: int = 200) -> list[dict]:
    """
    Chunk a parsed document into pieces with metadata.

    Args:
        parsed_doc: Output from document/email parser.
        chunk_size: Target chunk size.
        chunk_overlap: Overlap between chunks.

    Returns:
        List of chunk dicts with text and metadata.
    """
    text = parsed_doc["text"]
    chunks = recursive_chunk(text, chunk_size, chunk_overlap)

    result = []
    for i, chunk_text in enumerate(chunks):
        chunk_meta = {
            "text": chunk_text,
            "chunk_index": i,
            "total_chunks": len(chunks),
            "source_file": parsed_doc["source_file"],
            "file_type": parsed_doc["file_type"],
        }

        # Copy email headers if present
        if "headers" in parsed_doc:
            chunk_meta["email_subject"] = parsed_doc["headers"].get("subject", "")
            chunk_meta["email_from"] = parsed_doc["headers"].get("from", "")
            chunk_meta["email_to"] = parsed_doc["headers"].get("to", "")
            chunk_meta["email_date"] = parsed_doc["headers"].get("date", "")

        result.append(chunk_meta)

    return result
