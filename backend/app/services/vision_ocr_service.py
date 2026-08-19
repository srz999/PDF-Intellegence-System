"""
Optional OCR fallback for scanned/image-only PDFs, using Google Gemini.

This module is entirely opt-in and isolated from the rest of the app: it's
only ever called from one place (`_process_pdf_async` in `api/pdfs.py`) and
only when `pdf_service.extract_text` came back empty — i.e. the PDF has no
real text layer at all, most likely because it's a scanned document. If
GEMINI_API_KEY isn't set, or this call fails for any reason, the caller
falls back to the pre-existing "no_text" behavior. Nothing about documents
that already have extractable text is affected by this module.

Gemini is used here (rather than adding a second OpenAI code path) because
it can read a PDF's pages natively from raw bytes — no separate page-to-image
rendering step or extra system dependency (like poppler) is needed — and
because Google's free tier covers this use case without requiring the
project's OpenAI billing to absorb the extra cost of vision/image tokens.
"""
import logging

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

OCR_PROMPT = """You are transcribing a scanned or image-based PDF document so its content can be \
searched and summarized. Read every page and output the text content in reading order.

Rules:
- Transcribe all readable text exactly as it appears: headings, paragraphs, labels, footnotes, page \
numbers, etc.
- For tables, transcribe the data row by row in plain text, keeping column values grouped with their \
row so the structure is still understandable (e.g. "Row: Name=Acme Corp, Amount=$4,200, Date=2026-01-15").
- For charts, diagrams, photos, logos, or any other non-text visual content, add a short bracketed \
description in-line, e.g. "[Chart: bar graph showing quarterly revenue rising from $1M to $4M]".
- If a page is blank or contains no meaningful content, skip it silently.
- Output only the transcribed content — no preamble, no commentary, no "Here is the transcription"."""


def is_configured() -> bool:
    return bool(settings.GEMINI_API_KEY)


def try_extract_via_vision(file_bytes: bytes) -> str | None:
    """Best-effort OCR/transcription of a PDF via Gemini's native document
    understanding. Returns the transcribed text, or None if unavailable or
    unsuccessful (never raises — callers should treat None as "fall back to
    existing no-text handling")."""
    if not is_configured():
        return None

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_VISION_MODEL,
            contents=[
                types.Part.from_bytes(data=file_bytes, mime_type="application/pdf"),
                OCR_PROMPT,
            ],
        )
        text = (response.text or "").strip()
        return text or None
    except Exception:
        logger.exception("Gemini vision OCR fallback failed")
        return None
