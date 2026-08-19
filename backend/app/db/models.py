import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    # Password reset flow: only a hash of the reset token is ever stored (like
    # a password) so reading this row alone doesn't hand someone a usable
    # reset link. Cleared once used or once a new one is issued.
    reset_token_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    reset_token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    pdfs: Mapped[list["PDFDocument"]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class PDFDocument(Base):
    __tablename__ = "pdf_documents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)

    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(1000), nullable=False)  # local path or storage object key
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)

    full_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # extracted text, reused for chat/summary
    char_count: Mapped[int] = mapped_column(Integer, default=0)

    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    summary_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|completed|failed

    is_chunked: Mapped[bool] = mapped_column(default=False)  # True once RAG chunks/embeddings are built

    share_token: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True, index=True)

    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    owner: Mapped["User"] = relationship(back_populates="pdfs")
    comments: Mapped[list["Comment"]] = relationship(back_populates="pdf", cascade="all, delete-orphan")
    chunks: Mapped[list["PDFChunk"]] = relationship(back_populates="pdf", cascade="all, delete-orphan")
    chat_messages: Mapped[list["ChatMessage"]] = relationship(back_populates="pdf", cascade="all, delete-orphan")


class PDFChunk(Base):
    """A chunk of extracted PDF text + its embedding, used for RAG retrieval
    on documents too long to fit in a single LLM context window."""

    __tablename__ = "pdf_chunks"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    pdf_id: Mapped[str] = mapped_column(ForeignKey("pdf_documents.id"), nullable=False, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Stored as a plain JSON list of floats. At this project's scale (a handful
    # of PDFs, tens of chunks each) an in-Postgres vector column (pgvector)
    # would be overkill; similarity is computed in Python at query time.
    embedding: Mapped[list] = mapped_column(JSON, nullable=False)

    pdf: Mapped["PDFDocument"] = relationship(back_populates="chunks")


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    pdf_id: Mapped[str] = mapped_column(ForeignKey("pdf_documents.id"), nullable=False, index=True)

    author_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)
    author_name: Mapped[str] = mapped_column(String(255), nullable=False)  # display name (owner name or guest name)
    is_guest: Mapped[bool] = mapped_column(default=False)

    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    pdf: Mapped["PDFDocument"] = relationship(back_populates="comments")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    pdf_id: Mapped[str] = mapped_column(ForeignKey("pdf_documents.id"), nullable=False, index=True)
    # Identifies a conversation thread: "user:<user_id>" for authenticated
    # owners, "guest:<guest_id>" for invited users (guest_id is a random id
    # the frontend generates and persists in localStorage per browser).
    conversation_key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # "user" | "assistant"
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    pdf: Mapped["PDFDocument"] = relationship(back_populates="chat_messages")


__all__ = ["User", "PDFDocument", "PDFChunk", "Comment", "ChatMessage"]
