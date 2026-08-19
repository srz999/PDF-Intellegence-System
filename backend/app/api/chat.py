from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import PDFAccess, get_db, get_pdf_access
from app.core.config import get_settings
from app.db.models import ChatMessage
from app.schemas.schemas import ChatMessageOut, ChatRequest, ChatResponse
from app.services.llm_service import answer_question
from app.services.rag_service import retrieve_context

router = APIRouter(prefix="/api/pdfs/{pdf_id}/chat", tags=["chat"])
settings = get_settings()


def _conversation_key(access: PDFAccess, guest_id: str | None) -> str:
    if not access.is_guest:
        return f"user:{access.user.id}"
    if not guest_id:
        raise HTTPException(status_code=400, detail="Missing guest_id for anonymous chat session")
    return f"guest:{guest_id}"


@router.get("", response_model=list[ChatMessageOut])
def get_history(
    guest_id: str | None = None,
    access: PDFAccess = Depends(get_pdf_access),
    db: Session = Depends(get_db),
):
    key = _conversation_key(access, guest_id)
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.pdf_id == access.pdf.id, ChatMessage.conversation_key == key)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return [ChatMessageOut.model_validate(m) for m in messages]


@router.post("", response_model=ChatResponse)
def send_message(
    payload: ChatRequest,
    access: PDFAccess = Depends(get_pdf_access),
    db: Session = Depends(get_db),
):
    if not access.pdf.full_text or not access.pdf.full_text.strip():
        raise HTTPException(
            status_code=422,
            detail="No extractable text was found in this PDF (it may be a scanned image), so chat isn't available.",
        )

    key = _conversation_key(access, payload.guest_id)

    # Last N turns (user+assistant pairs) for conversational continuity.
    recent = (
        db.query(ChatMessage)
        .filter(ChatMessage.pdf_id == access.pdf.id, ChatMessage.conversation_key == key)
        .order_by(ChatMessage.created_at.desc())
        .limit(settings.CHAT_HISTORY_TURNS * 2)
        .all()
    )
    recent.reverse()
    history = [{"role": m.role, "content": m.content} for m in recent]

    try:
        context = retrieve_context(db, access.pdf, payload.message)
        reply = answer_question(history, context, payload.message)
    except Exception as exc:  # noqa: BLE001 - surface a clean error to the client
        raise HTTPException(
            status_code=502,
            detail="The AI service is currently unavailable. Please check the server's OpenAI API key/quota and try again.",
        ) from exc

    db.add(ChatMessage(pdf_id=access.pdf.id, conversation_key=key, role="user", content=payload.message))
    db.add(ChatMessage(pdf_id=access.pdf.id, conversation_key=key, role="assistant", content=reply))
    db.commit()

    full_history = (
        db.query(ChatMessage)
        .filter(ChatMessage.pdf_id == access.pdf.id, ChatMessage.conversation_key == key)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return ChatResponse(reply=reply, history=[ChatMessageOut.model_validate(m) for m in full_history])
