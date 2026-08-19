"""
Shared FastAPI dependencies: DB session, current-user resolution, and PDF
access control.

Access model:
- The owner of a PDF is identified via a JWT bearer token (Authorization
  header) and must match `pdf.owner_id`.
- An invited/guest user is identified via the `X-Share-Token` header, which
  must match the PDF's `share_token` (set only once the owner has generated
  a share link — Feature 4). Guests never need an account.

Every endpoint that touches a PDF (viewing, commenting, chatting) goes
through `get_pdf_access`, so access control is enforced in exactly one place
rather than re-implemented per route.
"""
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException, Path, status
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.database import get_db
from app.db.models import PDFDocument, User


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    user = _user_from_authorization(authorization, db)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return user


def get_current_user_optional(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Optional[User]:
    return _user_from_authorization(authorization, db)


def _user_from_authorization(authorization: Optional[str], db: Session) -> Optional[User]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    return db.get(User, user_id)


@dataclass
class PDFAccess:
    pdf: PDFDocument
    user: Optional[User]  # set when the requester is the authenticated owner
    is_guest: bool

    @property
    def viewer_label(self) -> str:
        return self.user.name if self.user else "Guest"


def get_pdf_access(
    pdf_id: str = Path(...),
    authorization: Optional[str] = Header(default=None),
    x_share_token: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> PDFAccess:
    pdf = db.get(PDFDocument, pdf_id)
    if not pdf:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF not found")

    user = _user_from_authorization(authorization, db)
    if user and pdf.owner_id == user.id:
        return PDFAccess(pdf=pdf, user=user, is_guest=False)

    if x_share_token and pdf.share_token and x_share_token == pdf.share_token:
        return PDFAccess(pdf=pdf, user=None, is_guest=True)

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You don't have access to this PDF")
