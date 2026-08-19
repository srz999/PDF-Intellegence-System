from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


# ---------- Auth ----------
class SignupRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class ResetPasswordResponse(BaseModel):
    message: str


# ---------- PDFs ----------
class PDFSummaryStatus(BaseModel):
    id: str
    summary_status: str
    summary: Optional[str] = None


class PDFOut(BaseModel):
    id: str
    filename: str
    uploaded_at: datetime
    summary: Optional[str] = None
    summary_status: str
    share_token: Optional[str] = None
    share_url: Optional[str] = None
    is_owner: bool = True
    model_config = {"from_attributes": True}


class PDFListResponse(BaseModel):
    items: list[PDFOut]
    total: int


class ShareResponse(BaseModel):
    share_token: str
    share_url: str


# ---------- Comments ----------
class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    guest_name: Optional[str] = Field(default=None, max_length=255)


class CommentOut(BaseModel):
    id: str
    author_name: str
    is_guest: bool
    content: str
    created_at: datetime
    model_config = {"from_attributes": True}


# ---------- Chat ----------
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    guest_id: Optional[str] = Field(default=None, max_length=100)


class ChatMessageOut(BaseModel):
    role: str
    content: str
    created_at: datetime
    model_config = {"from_attributes": True}


class ChatResponse(BaseModel):
    reply: str
    history: list[ChatMessageOut]
