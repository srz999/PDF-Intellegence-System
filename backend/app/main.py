import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, chat, comments, pdfs
from app.core.config import get_settings
from app.db.database import init_db

logging.basicConfig(level=logging.INFO)
settings = get_settings()

app = FastAPI(title=settings.APP_NAME)

# Auth here is a bearer token sent manually in the Authorization header (not
# a cookie), so the browser never auto-attaches credentials cross-origin —
# there's nothing for a permissive CORS policy to leak. That means we don't
# need allow_credentials, and can safely allow any origin ("*") by default
# rather than requiring CORS_ORIGINS to exactly string-match the deployed
# frontend URL (origin, scheme, and trailing slash all have to match exactly
# for a restricted allowlist, which is a common source of deploy friction).
# Set CORS_ORIGINS to a comma-separated list of specific origins instead of
# "*" if you want to lock this down for a real production deployment.
cors_origins = settings.cors_origin_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.APP_NAME}


app.include_router(auth.router)
app.include_router(pdfs.router)
app.include_router(pdfs.shared_router)
app.include_router(comments.router)
app.include_router(chat.router)
