"""Resume type detection by magic bytes and in-memory text extraction (TDD §9, FR-02).

Bytes are parsed in memory and never written or executed; DOCX macros are ignored.
"""

import io
import zipfile
from typing import Literal

import docx
import pymupdf

DocType = Literal["pdf", "docx"]


class UnreadableDocument(ValueError):
    """Not a PDF/DOCX, or no extractable text (scanned image) -> resume_unreadable."""


def sniff(data: bytes) -> DocType | None:
    """`%PDF-` for PDF; a ZIP holding `word/document.xml` for DOCX; else None."""
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if "word/document.xml" in z.namelist():
                    return "docx"
        except zipfile.BadZipFile:
            return None
    return None


def extract_text(data: bytes) -> str:
    """Plain text of a PDF or DOCX. Raises UnreadableDocument."""
    kind = sniff(data)
    try:
        if kind == "pdf":
            with pymupdf.open(stream=data, filetype="pdf") as pdf:  # type: ignore[no-untyped-call]
                text = "\n".join(page.get_text() for page in pdf)
        elif kind == "docx":
            doc = docx.Document(io.BytesIO(data))
            cells = [c.text for t in doc.tables for row in t.rows for c in row.cells]
            text = "\n".join([p.text for p in doc.paragraphs] + cells)
        else:
            raise UnreadableDocument("not a PDF or DOCX")
    except UnreadableDocument:
        raise
    except Exception as exc:  # corrupt files raise library-specific errors
        raise UnreadableDocument(f"could not parse {kind}") from exc
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if not text:
        raise UnreadableDocument("no extractable text (scanned image?)")
    return text
