"""
File storage abstraction.

Two backends are supported, selected via STORAGE_BACKEND:

- "local": writes PDF bytes to disk under STORAGE_LOCAL_DIR. Simple and
  dependency-free — used for local development.
- "supabase": uploads PDF bytes to a Supabase Storage bucket. Used in
  production, where the backend runs on ephemeral/serverless-ish infra and
  can't rely on a persistent local disk.

Both backends are addressed by an opaque `storage_key` string that's saved
on the PDFDocument row; callers never need to know which backend produced it.
"""
import os
import uuid
from abc import ABC, abstractmethod

from app.core.config import get_settings

settings = get_settings()


class StorageBackend(ABC):
    @abstractmethod
    def save(self, file_bytes: bytes, original_filename: str) -> str:
        """Persist the file and return its storage_key."""

    @abstractmethod
    def load(self, storage_key: str) -> bytes:
        """Return the raw bytes for a previously saved file."""

    @abstractmethod
    def url_for(self, storage_key: str) -> str | None:
        """Optional direct/public URL for the file, if the backend supports one."""


class LocalStorageBackend(StorageBackend):
    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)

    def save(self, file_bytes: bytes, original_filename: str) -> str:
        key = f"{uuid.uuid4()}.pdf"
        path = os.path.join(self.base_dir, key)
        with open(path, "wb") as f:
            f.write(file_bytes)
        return key

    def load(self, storage_key: str) -> bytes:
        path = os.path.join(self.base_dir, storage_key)
        with open(path, "rb") as f:
            return f.read()

    def url_for(self, storage_key: str) -> str | None:
        return None  # served via a streaming API endpoint instead


class SupabaseStorageBackend(StorageBackend):
    def __init__(self, url: str, service_role_key: str, bucket: str):
        from supabase import create_client

        self.client = create_client(url, service_role_key)
        self.bucket = bucket
        try:
            self.client.storage.create_bucket(self.bucket, options={"public": False})
        except Exception:
            pass  # bucket already exists

    def save(self, file_bytes: bytes, original_filename: str) -> str:
        key = f"{uuid.uuid4()}.pdf"
        self.client.storage.from_(self.bucket).upload(
            key, file_bytes, {"content-type": "application/pdf"}
        )
        return key

    def load(self, storage_key: str) -> bytes:
        return self.client.storage.from_(self.bucket).download(storage_key)

    def url_for(self, storage_key: str) -> str | None:
        return None  # kept private; served via signed/streamed API endpoint


_backend: StorageBackend | None = None


def get_storage() -> StorageBackend:
    global _backend
    if _backend is not None:
        return _backend

    if settings.STORAGE_BACKEND == "supabase":
        _backend = SupabaseStorageBackend(
            settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY, settings.SUPABASE_STORAGE_BUCKET
        )
    else:
        _backend = LocalStorageBackend(settings.STORAGE_LOCAL_DIR)
    return _backend
