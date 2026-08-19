from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import PDFAccess, get_db, get_pdf_access
from app.db.models import Comment
from app.schemas.schemas import CommentCreate, CommentOut

router = APIRouter(prefix="/api/pdfs/{pdf_id}/comments", tags=["comments"])


@router.get("", response_model=list[CommentOut])
def list_comments(access: PDFAccess = Depends(get_pdf_access), db: Session = Depends(get_db)):
    comments = (
        db.query(Comment)
        .filter(Comment.pdf_id == access.pdf.id)
        .order_by(Comment.created_at.asc())
        .all()
    )
    return [CommentOut.model_validate(c) for c in comments]


@router.post("", response_model=CommentOut, status_code=201)
def create_comment(
    payload: CommentCreate,
    access: PDFAccess = Depends(get_pdf_access),
    db: Session = Depends(get_db),
):
    if access.is_guest:
        guest_name = (payload.guest_name or "").strip()
        if not guest_name:
            raise HTTPException(status_code=400, detail="Please enter your name to comment")
        author_name = guest_name
        author_user_id = None
    else:
        author_name = access.user.name
        author_user_id = access.user.id

    comment = Comment(
        pdf_id=access.pdf.id,
        author_user_id=author_user_id,
        author_name=author_name,
        is_guest=access.is_guest,
        content=payload.content.strip(),
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return CommentOut.model_validate(comment)
