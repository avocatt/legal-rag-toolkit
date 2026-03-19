"""
Email parser for .eml files.
Extracts text, metadata, and attachment info.
"""

import email
from email import policy
from pathlib import Path

from bs4 import BeautifulSoup


def parse_eml(filepath: str) -> dict:
    """Parse an .eml file, extracting body text and metadata."""
    path = Path(filepath)

    with open(str(path), "r", encoding="utf-8") as f:
        msg = email.message_from_file(f, policy=policy.default)

    # Extract headers
    headers = {
        "from": str(msg.get("From", "")),
        "to": str(msg.get("To", "")),
        "subject": str(msg.get("Subject", "")),
        "date": str(msg.get("Date", "")),
        "message_id": str(msg.get("Message-ID", "")),
        "in_reply_to": str(msg.get("In-Reply-To", "")),
        "references": str(msg.get("References", "")),
    }

    # Extract body text
    body = ""
    plain_part = msg.get_body(preferencelist=("plain",))
    if plain_part:
        body = plain_part.get_content()
    else:
        # Fall back to HTML
        html_part = msg.get_body(preferencelist=("html",))
        if html_part:
            html_content = html_part.get_content()
            soup = BeautifulSoup(html_content, "html.parser")
            body = soup.get_text(separator="\n")

    # Extract attachment info (not content -- that goes through document parser)
    attachments = []
    for part in msg.walk():
        if part.get_content_disposition() == "attachment":
            attachments.append({
                "filename": part.get_filename() or "unknown",
                "content_type": part.get_content_type(),
                "size": len(part.get_payload(decode=True) or b""),
            })

    # Build a searchable text combining subject + body
    searchable_text = f"Konu: {headers['subject']}\n"
    searchable_text += f"Gonderen: {headers['from']}\n"
    searchable_text += f"Alici: {headers['to']}\n"
    searchable_text += f"Tarih: {headers['date']}\n\n"
    searchable_text += body.strip()

    return {
        "text": searchable_text,
        "body": body.strip(),
        "headers": headers,
        "attachments": attachments,
        "source_file": path.name,
        "file_type": "eml",
    }
