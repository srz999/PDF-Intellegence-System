import logging
import secrets

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import PDFAccess, get_current_user, get_db, get_pdf_access
from app.core.config import get_settings
from app.db.models import PDFDocument, User
from app.schemas.schemas import PDFListResponse, PDFOut, ShareResponse
from app.services.llm_service import generate_summary
from app.services.pdf_service import extract_text, is_valid_pdf
from app.services.rag_service import build_chunks_for_pdf, needs_chunking
from app.services.storage_service import get_storage
from app.services.vision_ocr_service import try_extract_via_vision
from app.db.database import SessionLocal

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter(prefix="/api/pdfs", tags=["pdfs"])


def _to_out(pdf: PDFDocument, is_owner: bool) -> PDFOut:
    share_url = f"{settings.FRONTEND_BASE_URL}/shared/{pdf.share_token}" if pdf.share_token else None
    return PDFOut(
        id=pdf.id,
        filename=pdf.filename,
        uploaded_at=pdf.uploaded_at,
        summary=pdf.summary,
        summary_status=pdf.summary_status,
        share_token=pdf.share_token if is_owner else None,
        share_url=share_url if is_owner else None,
        is_owner=is_owner,
    )


def _process_pdf_async(pdf_id: str) -> None:
    """Runs in a background task after upload: generate the AI summary and,
    for long documents, build the chunk/embedding index used for chat
    retrieval. Uses its own DB session since it runs outside the request
    lifecycle."""
    db = SessionLocal()
    try:
        pdf = db.get(PDFDocument, pdf_id)
        if not pdf:
            return

        if not pdf.full_text or not pdf.full_text.strip():
            # No extractable text layer at all — most likely a scanned/
            # image-only PDF. Try an optional vision-based OCR fallback
            # (Gemini) before giving up; if it's not configured or fails,
            # this behaves exactly as it did before that fallback existed.
            ocr_text = None
            try:
                file_bytes = get_storage().load(pdf.storage_key)
                ocr_text = try_extract_via_vision(file_bytes)
            except Exception:
                logger.exception("Vision OCR fallback errored for pdf_id=%s", pdf_id)

            if ocr_text:
                pdf.full_text = ocr_text
                pdf.char_count = len(ocr_text)
                db.add(pdf)
                db.commit()
                # Falls through to the normal summary/chunking flow below,
                # exactly as if this text had been extracted normally.
            else:
                # Don't waste an LLM call summarizing nothing; say so plainly
                # instead of storing a misleading model response as if it
                # were a real summary.
                pdf.summary_status = "no_text"
                db.add(pdf)
                db.commit()
                return

        try:
            pdf.summary = generate_summary(pdf.full_text)
            pdf.summary_status = "completed"
            db.add(pdf)
            db.commit()
        except Exception:
            logger.exception("Summary generation failed for pdf_id=%s", pdf_id)
            pdf.summary_status = "failed"
            db.add(pdf)
            db.commit()

        try:
            if needs_chunking(pdf.full_text):
                build_chunks_for_pdf(db, pdf)
        except Exception:
            logger.exception("Chunk/embedding build failed for pdf_id=%s", pdf_id)
    finally:
        db.close()


@router.post("/upload", response_model=PDFOut, status_code=status.HTTP_201_CREATED)
def upload_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if file.content_type not in ("application/pdf", "application/x-pdf") and not (
        file.filename or ""
    ).lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    file_bytes = file.file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if not is_valid_pdf(file_bytes):
        raise HTTPException(status_code=400, detail="File is not a valid PDF")

    storage = get_storage()
    storage_key = storage.save(file_bytes, file.filename or "document.pdf")
    text = extract_text(file_bytes)

    pdf = PDFDocument(
        owner_id=current_user.id,
        filename=file.filename or "document.pdf",
        storage_key=storage_key,
        file_size_bytes=len(file_bytes),
        full_text=text,
        char_count=len(text),
        summary_status="pending",
    )
    db.add(pdf)
    db.commit()
    db.refresh(pdf)

    background_tasks.add_task(_process_pdf_async, pdf.id)

    return _to_out(pdf, is_owner=True)


@router.get("", response_model=PDFListResponse)
def list_pdfs(
    search: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(PDFDocument).filter(PDFDocument.owner_id == current_user.id)
    if search:
        query = query.filter(PDFDocument.filename.ilike(f"%{search}%"))
    items = query.order_by(PDFDocument.uploaded_at.desc()).all()
    return PDFListResponse(items=[_to_out(p, is_owner=True) for p in items], total=len(items))


@router.get("/{pdf_id}", response_model=PDFOut)
def get_pdf(access: PDFAccess = Depends(get_pdf_access)):
    return _to_out(access.pdf, is_owner=not access.is_guest)


@router.get("/{pdf_id}/file")
def get_pdf_file(access: PDFAccess = Depends(get_pdf_access)):
    storage = get_storage()
    file_bytes = storage.load(access.pdf.storage_key)
    return Response(
        content=file_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{access.pdf.filename}"'},
    )


@router.get("/{pdf_id}/summary-status", response_model=PDFOut)
def get_summary_status(access: PDFAccess = Depends(get_pdf_access)):
    return _to_out(access.pdf, is_owner=not access.is_guest)


@router.post("/{pdf_id}/share", response_model=ShareResponse)
def create_share_link(
    pdf_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pdf = db.get(PDFDocument, pdf_id)
    if not pdf or pdf.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="PDF not found")

    if not pdf.share_token:
        pdf.share_token = secrets.token_urlsafe(24)
        db.add(pdf)
        db.commit()

    return ShareResponse(
        share_token=pdf.share_token, share_url=f"{settings.FRONTEND_BASE_URL}/shared/{pdf.share_token}"
    )


@router.delete("/{pdf_id}/share", status_code=status.HTTP_204_NO_CONTENT)
def revoke_share_link(
    pdf_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pdf = db.get(PDFDocument, pdf_id)
    if not pdf or pdf.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="PDF not found")
    pdf.share_token = None
    db.add(pdf)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{pdf_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pdf(
    pdf_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pdf = db.get(PDFDocument, pdf_id)
    if not pdf or pdf.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="PDF not found")
    db.delete(pdf)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Public "shared" lookup — resolves a share token to a PDF id without
# requiring any auth. The frontend's /shared/:token page calls this first,
# then uses the returned pdf id + the token (as X-Share-Token) for all
# subsequent calls (file, comments, chat), which go through get_pdf_access.
# ---------------------------------------------------------------------------
shared_router = APIRouter(prefix="/api/shared", tags=["shared"])


@shared_router.get("/{token}", response_model=PDFOut)
def resolve_share_token(token: str, db: Session = Depends(get_db)):
    pdf = db.query(PDFDocument).filter(PDFDocument.share_token == token).first()
    if not pdf:
        raise HTTPException(status_code=404, detail="This share link is invalid or has been revoked")
    return _to_out(pdf, is_owner=False)
