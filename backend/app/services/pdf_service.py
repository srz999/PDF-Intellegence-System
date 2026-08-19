"""PDF text extraction."""
import io

from pypdf import PdfReader


def extract_text(file_bytes: bytes) -> str:
    """Extract all text content from a PDF's raw bytes.

    Pages are joined with a form-feed-style separator so downstream chunking
    can still reason about page boundaries if useful. Extraction errors on
    individual pages are swallowed (scanned/image-only pages yield no text)
    so one bad page doesn't fail the whole document.
    """
    reader = PdfReader(io.BytesIO(file_bytes))
    pages_text = []
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        pages_text.append(text.strip())
    return "\n\n".join(t for t in pages_text if t)


def is_valid_pdf(file_bytes: bytes) -> bool:
    """Validate that the uploaded bytes are actually a parseable PDF, not
    just a file with a .pdf extension."""
    if not file_bytes.startswith(b"%PDF-"):
        return False
    try:
        PdfReader(io.BytesIO(file_bytes))
        return True
    except Exception:
        return False
