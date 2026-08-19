"""
Centralized application configuration.

All configurable values are read from environment variables (see .env.example
at the repo root of `backend/`). Nothing secret is hard-coded here.
"""
from functools import lru_cache
from typing import List, Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # --- General ---
    APP_NAME: str = "PDF Intelligence & Collaboration System"
    ENV: Literal["development", "production"] = "development"

    # --- Auth / JWT ---
    JWT_SECRET: str = "change-me-in-env"  # MUST be overridden via env var in real deployments
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 5  # session length; short by design (see README Security notes)

    # --- Database ---
    # Standard SQLAlchemy-compatible URL, e.g.:
    #   sqlite:///./dev.db  (fastest for local hacking)
    #   postgresql+psycopg2://user:pass@host:5432/dbname  (Supabase / any Postgres)
    DATABASE_URL: str = "sqlite:///./dev.db"

    # --- File storage ---
    # "local" writes PDFs to disk under STORAGE_LOCAL_DIR (good for local dev).
    # "supabase" uploads PDFs to a Supabase Storage bucket (used in production).
    STORAGE_BACKEND: Literal["local", "supabase"] = "local"
    STORAGE_LOCAL_DIR: str = "./uploaded_pdfs"
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "pdfs"

    # --- LLM (OpenAI) ---
    OPENAI_API_KEY: str = ""
    OPENAI_CHAT_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"

    # --- Vision fallback for scanned/image-only PDFs (optional) ---
    # If pypdf can't find any text at all in an uploaded PDF (most likely a
    # scanned document), and this key is set, the document is sent to Gemini
    # (which reads the PDF natively, no page-rendering step needed) as a
    # fallback so the summary/chat features still work. Entirely optional —
    # if unset, that document just gets the existing "no_text" status,
    # exactly as before this feature existed. Kept on a separate provider
    # from the main OpenAI-based features so it can run on Gemini's free
    # tier without requiring the user's OpenAI billing to cover it.
    GEMINI_API_KEY: str = ""
    GEMINI_VISION_MODEL: str = "gemini-2.5-flash"

    # --- Password reset email (optional) ---
    # If unset, /api/auth/forgot-password still behaves correctly (same
    # generic response either way, so it never leaks which emails have
    # accounts) but no email actually goes out — see services/email_service.py.
    # Uses Brevo: free tier (300/day, no card required) that can send to any
    # recipient once a single sender email is verified — no need to own or
    # verify a custom domain.
    BREVO_API_KEY: str = ""
    BREVO_FROM_EMAIL: str = ""
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30

    # --- RAG / long document handling ---
    # If the extracted PDF text is shorter than this many characters, the full
    # text is sent to the LLM directly. Otherwise the document is chunked and
    # embedding-based retrieval is used instead (see services/rag_service.py).
    FULL_CONTEXT_CHAR_THRESHOLD: int = 24000
    CHUNK_SIZE_CHARS: int = 3000
    CHUNK_OVERLAP_CHARS: int = 300
    RETRIEVAL_TOP_K: int = 6
    CHAT_HISTORY_TURNS: int = 5  # number of (user, assistant) turn-pairs kept as context

    # --- CORS ---
    CORS_ORIGINS: str = "http://localhost:5173"

    # --- Frontend URL (used to build shareable links returned by the API) ---
    FRONTEND_BASE_URL: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
