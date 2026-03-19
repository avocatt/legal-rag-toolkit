"""
Document parser for PDF, DOCX, and UDF files.
Extracts text and metadata from legal documents.
"""

import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import fitz  # PyMuPDF
import pdfplumber
from docx import Document


def parse_pdf(filepath: str) -> dict:
    """Parse a PDF file, extracting text with PyMuPDF and tables with pdfplumber."""
    path = Path(filepath)
    doc = fitz.open(str(path))

    pages_text = []
    for page in doc:
        pages_text.append(page.get_text())

    full_text = "\n".join(pages_text)

    # Extract tables from pages that have them (pdfplumber)
    tables = []
    try:
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                page_tables = page.extract_tables()
                for table in page_tables:
                    # Convert table rows to text
                    rows = []
                    for row in table:
                        cells = [str(c).strip() if c else "" for c in row]
                        rows.append(" | ".join(cells))
                    tables.append("\n".join(rows))
    except Exception:
        pass  # pdfplumber can fail on some PDFs; PyMuPDF text is sufficient

    return {
        "text": full_text.strip(),
        "tables": tables,
        "page_count": len(doc),
        "source_file": path.name,
        "file_type": "pdf",
    }


def parse_docx(filepath: str) -> dict:
    """Parse a DOCX file, extracting text with structural metadata."""
    path = Path(filepath)
    doc = Document(str(path))

    paragraphs = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        paragraphs.append(text)

    # Extract tables
    tables = []
    for table in doc.tables:
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            rows.append(" | ".join(cells))
        tables.append("\n".join(rows))

    full_text = "\n".join(paragraphs)

    return {
        "text": full_text.strip(),
        "tables": tables,
        "page_count": max(1, len(full_text) // 3000),  # estimate
        "source_file": path.name,
        "file_type": "docx",
    }


def parse_udf(filepath: str) -> dict:
    """Parse a UDF file (UYAP document format: ZIP containing content.xml)."""
    path = Path(filepath)

    with zipfile.ZipFile(str(path), "r") as zf:
        content_xml = zf.read("content.xml")

    root = ET.fromstring(content_xml)

    # Extract metadata
    meta = root.find("metadata")
    metadata = {}
    if meta is not None:
        for child in meta:
            if child.tag == "parties":
                metadata["parties"] = [p.text for p in child.findall("party")]
            else:
                metadata[child.tag] = child.text

    # Extract content
    content_el = root.find("content")
    text = content_el.text.strip() if content_el is not None and content_el.text else ""

    return {
        "text": text,
        "tables": [],
        "page_count": max(1, len(text) // 3000),
        "source_file": path.name,
        "file_type": "udf",
        "udf_metadata": metadata,
    }


def parse_document(filepath: str) -> dict:
    """Parse any supported document format. Dispatches by file extension."""
    path = Path(filepath)
    ext = path.suffix.lower()

    if ext == ".pdf":
        return parse_pdf(filepath)
    elif ext == ".docx":
        return parse_docx(filepath)
    elif ext == ".udf":
        return parse_udf(filepath)
    else:
        raise ValueError(f"Unsupported file format: {ext}")
