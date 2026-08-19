"""
Retrieval strategy for the chat feature on long PDFs.

Short documents (extracted text under FULL_CONTEXT_CHAR_THRESHOLD characters)
are passed to the LLM in full on every chat turn — simplest and most
accurate when it fits.

Longer documents are split into overlapping character-based chunks at upload
time, each embedded once (OpenAI text-embedding-3-small) and stored in the
`pdf_chunks` table. At question time we embed the user's question and rank
stored chunks by cosine similarity, taking the top-K as context. This keeps
answers grounded and keeps the per-request token cost roughly constant
regardless of document length (unlike stuffing the whole document text into
every request).
"""
import numpy as np
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import PDFChunk, PDFDocument
from app.services.llm_service import embed_texts

settings = get_settings()


def chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    if not text:
        return []
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end == n:
            break
        start = end - overlap  # step forward, keeping a small overlap for context continuity
    return chunks


def needs_chunking(text: str) -> bool:
    return len(text) > settings.FULL_CONTEXT_CHAR_THRESHOLD


def build_chunks_for_pdf(db: Session, pdf: PDFDocument) -> None:
    """Chunk + embed a long document's text and persist it. Called once at
    upload time (in the background) for documents that exceed the
    full-context threshold. No-op for short documents."""
    if not pdf.full_text or not needs_chunking(pdf.full_text):
        return

    pieces = chunk_text(pdf.full_text, settings.CHUNK_SIZE_CHARS, settings.CHUNK_OVERLAP_CHARS)
    if not pieces:
        return

    embeddings = embed_texts(pieces)

    for idx, (content, embedding) in enumerate(zip(pieces, embeddings)):
        db.add(PDFChunk(pdf_id=pdf.id, chunk_index=idx, content=content, embedding=embedding))

    pdf.is_chunked = True
    db.add(pdf)
    db.commit()


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1e-9
    return float(np.dot(a, b) / denom)


def retrieve_context(db: Session, pdf: PDFDocument, question: str) -> str:
    """Return the text to ground the LLM's answer in for this question.

    Short documents: the full extracted text.
    Long documents: the top-K most relevant chunks by embedding similarity
    to the question, concatenated in their original document order (so the
    model sees them roughly as they appear in the source).
    """
    if not pdf.full_text:
        return ""

    if not needs_chunking(pdf.full_text):
        return pdf.full_text

    chunks = db.query(PDFChunk).filter(PDFChunk.pdf_id == pdf.id).order_by(PDFChunk.chunk_index).all()
    if not chunks:
        # Fallback: chunks weren't built yet (e.g. still processing) — use a
        # truncated slice rather than failing the chat request.
        return pdf.full_text[: settings.FULL_CONTEXT_CHAR_THRESHOLD]

    [question_embedding] = embed_texts([question])
    q_vec = np.array(question_embedding)

    scored = [
        (chunk, _cosine_similarity(q_vec, np.array(chunk.embedding)))
        for chunk in chunks
    ]
    scored.sort(key=lambda pair: pair[1], reverse=True)
    top = scored[: settings.RETRIEVAL_TOP_K]
    # Re-sort selected chunks back into document order for readability.
    top_sorted = sorted(top, key=lambda pair: pair[0].chunk_index)

    return "\n\n---\n\n".join(c.content for c, _score in top_sorted)
