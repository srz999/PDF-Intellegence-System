# PDF Intelligence & Collaboration System

A web application for uploading PDFs, getting AI-generated summaries, asking an LLM questions about
a document's content, sharing PDFs via a link, and collaborating through comments.

Built as a take-home assignment. This README covers setup, architecture, the AI approach, and
deployment.

## Live demo

- App: https://frontend-tau-ashen-28.vercel.app
- API: https://pdf-intel-backend.onrender.com
- Live link: https://frontend-tau-ashen-28.vercel.app/
- Test account: sign up directly on the live app — there's no seeded demo account.

## Table of contents

1. [Features](#features)
2. [Tech stack](#tech-stack)
3. [Architecture](#architecture)
4. [AI approach](#ai-approach)
5. [Local setup](#local-setup)
6. [Deployment](#deployment)
7. [Security notes](#security-notes)
8. [Scope, trade-offs, and known limitations](#scope-trade-offs-and-known-limitations)

## Features

All "must-have" features from the assignment are implemented:

- **Auth** — signup/login with name, email, password. Passwords are hashed with bcrypt; sessions are
  stateless JWTs.
- **Upload** — authenticated users upload PDFs; the server validates the file is actually a parseable
  PDF (not just a `.pdf` extension) before accepting it.
- **Dashboard** — lists the current user's PDFs, searchable by filename, each card showing filename,
  upload date, and AI summary (or a "Summarizing..." state while it's generating in the background).
- **File sharing** — owners generate a unique, unguessable share link per PDF. Anyone with the link can
  view the PDF and comment — no account required.
- **Invited-user access & comments** — the shared-PDF page renders the same PDF viewer, AI chat, and
  comments sidebar for guests, gated purely by the link token (see [Security notes](#security-notes)).
- **AI summary** — on upload, text is extracted and sent to OpenAI with a prompt designed to avoid
  generic restatement; the summary appears on both the dashboard card and the PDF viewer page.
- **AI chat** — a conversational Q&A panel in the PDF viewer, grounded in the document's actual content,
  with conversation memory and a retrieval strategy for documents too long to fit in one context window
  (see [AI approach](#ai-approach)).
- **Access control** — every PDF-related endpoint (view, file bytes, comments, chat) is gated by either
  JWT ownership or a valid share token; there is no route that leaks another user's PDF.
- **Responsive UI** — the dashboard and PDF workspace (viewer + summary + tabs for chat/comments) adapt
  from mobile to desktop.

One "good-to-have" is also implemented:

- **Password reset** — a "Forgot password?" link on the login page emails a time-limited, single-use
  reset link. The reset token is stored only as a hash (like a password), and the request endpoint
  always returns the same response whether or not the email has an account, so it can't be used to
  check who's signed up.

  Note: the reset email isn't currently being delivered — the email provider is intermittently
  blocking the request. Reliable alternatives are paid, so this wasn't pursued further; the rest of
  the flow (token generation, validation, expiry) works correctly end-to-end.

The rest (email-on-share, threaded/rich-text comments, semantic dashboard search, streaming responses)
were intentionally **not** implemented — see
[Scope, trade-offs, and known limitations](#scope-trade-offs-and-known-limitations) for why.

## Tech stack

| Layer            | Choice                                                                 |
|-------------------|-------------------------------------------------------------------------|
| Backend           | Python, FastAPI, SQLAlchemy 2.0                                        |
| Frontend          | React 19, TypeScript, Vite, Tailwind CSS v4, react-pdf, react-router    |
| Database          | PostgreSQL (Supabase in production; SQLite works out of the box for local dev) |
| File storage      | Supabase Storage in production; local disk for local dev (pluggable backend, see `backend/app/services/storage_service.py`) |
| LLM               | OpenAI (`gpt-4o-mini` for summary/chat, `text-embedding-3-small` for retrieval embeddings) |
| Auth              | JWT (HS256) + bcrypt password hashing                                  |
| Deployment        | Render (backend), Vercel (frontend), Supabase (DB + storage)           |

## Architecture

```
┌────────────────┐        HTTPS         ┌──────────────────┐        ┌───────────────┐
│  React (Vite)   │ ───────────────────▶ │  FastAPI backend  │ ─────▶ │  PostgreSQL    │
│  Vercel         │ ◀─────────────────── │  Render            │ ◀───── │  (Supabase)    │
└────────────────┘                       └──────────────────┘        └───────────────┘
                                                   │  │
                                                   │  └──────────▶ Supabase Storage (PDF bytes)
                                                   │
                                                   ▼
                                             OpenAI API
                                     (chat completions + embeddings)
```

Backend layout (`backend/app/`):

- `api/` — FastAPI routers: `auth.py`, `pdfs.py`, `comments.py`, `chat.py`, and `deps.py` (shared
  auth/access-control dependencies).
- `services/` — all external-facing logic lives here, isolated from the routers: `pdf_service.py`
  (text extraction), `llm_service.py` (all OpenAI calls + prompt templates), `rag_service.py`
  (chunking + retrieval for long documents), `storage_service.py` (pluggable local/Supabase file
  storage).
- `db/models.py` — SQLAlchemy models (`User`, `PDFDocument`, `PDFChunk`, `Comment`, `ChatMessage`).
- `core/` — settings (`config.py`) and security helpers (`security.py`: password hashing, JWT).

Frontend layout (`frontend/src/`):

- `pages/` — route-level components (`LoginPage`, `SignupPage`, `DashboardPage`, `PdfOwnerPage`,
  `SharedPdfPage`).
- `components/` — `PdfWorkspace` (the shared viewer+summary+sidebar layout used by both the owner and
  guest routes), `PdfCanvas` (react-pdf rendering), `ChatPanel`, `CommentsPanel`, `ShareDialog`.
- `api/` — thin fetch wrappers per resource (`auth.ts`, `pdfs.ts`, `comments.ts`, `chat.ts`) plus
  `client.ts` for the shared axios instance and token/guest-id storage.
- `context/AuthContext.tsx` — auth state, backed by a JWT in `localStorage`.

**Access model.** Every PDF-scoped endpoint goes through a single dependency
(`app/api/deps.py::get_pdf_access`) rather than re-implementing checks per route. It resolves the
caller to exactly one of: the authenticated owner (`Authorization: Bearer <jwt>` matching
`pdf.owner_id`), or a guest presenting the correct `X-Share-Token` header (matching
`pdf.share_token`, which is `null` until the owner explicitly generates a share link). Anyone else
gets a 403. This means a PDF is private by default and only becomes accessible to non-owners once a
share link exists — exactly as the assignment specifies.

**Guest identity.** Invited users never create accounts. The frontend generates a random UUID on
first visit to a share link (stored in `localStorage`) that identifies their chat conversation
thread, and asks for a display name the first time they post a comment. This keeps chat history and
comment attribution sane for anonymous visitors without requiring signup.

## AI approach

### Summarization (Feature 6)

On upload, the PDF's text is extracted server-side (`pypdf`) and handed to `gpt-4o-mini` with a
prompt (`backend/app/services/llm_service.py::SUMMARY_SYSTEM_PROMPT` /
`_build_summary_user_prompt`) that explicitly asks for:

- the document's type/purpose (contract, invoice, resume, report, etc.), not a generic "this
  document is about...";
- the key parties, subject matter, or entities;
- the most decision-relevant specifics — terms, obligations, dates, amounts, findings — whatever
  actually matters for *that* document;
- 3–5 sentences, grounded strictly in the given text.

This runs as a background task right after upload so the upload request itself returns instantly; the
dashboard and viewer poll a lightweight `/summary-status` endpoint every few seconds until it's ready.

### Chat (Feature 7)

The chat endpoint (`POST /api/pdfs/{id}/chat`) does the following on every message:

1. Loads the last `CHAT_HISTORY_TURNS` (default 5) turns for that conversation (keyed by user id, or
   by the guest's browser-generated id for invited users) so follow-up questions ("what about
   section 2?") resolve correctly.
2. Retrieves the document context to ground the answer in (see **long-document handling** below).
3. Sends a system prompt (`CHAT_SYSTEM_PROMPT`) that instructs the model to answer *only* from the
   given excerpts, say plainly when the document doesn't cover something rather than guessing, and
   use conversation history only to resolve references — not as a source of facts.
4. Stores both the user's message and the model's reply, and returns the full updated history.

### Long-document handling

Short documents (extracted text under `FULL_CONTEXT_CHAR_THRESHOLD`, default 24,000 characters — well
within `gpt-4o-mini`'s context window with room for history and the prompt) are passed to the model in
full on every turn. This is simplest and most accurate when the whole document fits.

Longer documents are chunked once, at upload time, in the background:

- split into ~3,000-character chunks with a 300-character overlap (`rag_service.chunk_text`), so a
  fact that happens to sit on a chunk boundary isn't lost;
- each chunk is embedded with `text-embedding-3-small` and stored (`PDFChunk` rows, with the raw
  embedding as a JSON array — see note below on why not pgvector);
- at question time, the question itself is embedded and compared against every chunk via cosine
  similarity; the top `RETRIEVAL_TOP_K` (default 6) chunks are re-sorted back into document order and
  concatenated as the grounding context for that turn.

This keeps the per-request token cost roughly constant regardless of document length, instead of
either truncating the document (losing information) or stuffing the entire text into every chat turn
(expensive and eventually impossible once the doc exceeds the context window).

*Why plain JSON embeddings instead of pgvector:* at this project's scale (a handful of PDFs per user,
tens of chunks each), computing cosine similarity in Python at query time is simple, has zero extra
infrastructure, and is fast enough. The `PDFChunk` model and `rag_service.retrieve_context` are the
only places this would need to change to swap in `pgvector` (or a dedicated vector DB) for a
larger-scale deployment — the rest of the app is unaffected.

**Verification note:** the chunking/threshold/retrieval-ranking logic above was verified directly
with a scripted test (a synthetic 187KB document with one fact planted in the middle; the retrieval
step correctly ranked the chunk containing that fact first for a targeted question) in addition to
manual end-to-end testing against the live OpenAI API. Prompt wording was iterated by hand against
real documents during development.

### Summarizing documents that exceed the threshold

Rather than simply truncating an oversized document to the first N characters (which would silently
drop everything after the cutoff — often including conclusions, totals, or signatures),
`truncate_for_summary` samples the **head, a middle slice, and the tail** of the document within the
character budget, since the opening usually establishes what the document is and the ending often
carries the conclusion.

### Optional: vision OCR fallback for scanned PDFs

`pypdf` can't extract text from a scanned document (every page is just a photo), which the app
detects and reports as a `no_text` status rather than pretending to summarize an empty document. If
`GEMINI_API_KEY` is set (`backend/app/services/vision_ocr_service.py`), those documents are sent to
Gemini as a fallback to transcribe the text before giving up; the result flows into the same
summarization/chunking pipeline as normal extracted text. This is an optional, isolated addition —
leave the key unset and behavior is unchanged.

## Local setup

### Prerequisites

- Python 3.11+
- Node.js 20+
- An OpenAI API key ([platform.openai.com](https://platform.openai.com))

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# edit .env: at minimum set OPENAI_API_KEY. Everything else has a working
# local default (SQLite + local-disk file storage — no external services
# required to run this locally).
uvicorn app.main:app --reload --port 8000
```

The API is now at `http://localhost:8000` (interactive docs at `/docs`).

### Frontend

```bash
cd frontend
npm install
cp .env.example .env   # default already points at http://localhost:8000
npm run dev
```

The app is now at `http://localhost:5173`.

### Environment variables

See `backend/.env.example` and `frontend/.env.example` for the full list with inline comments. The
important ones:

| Variable | Where | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | backend | Required for summary + chat. Never sent to the frontend. |
| `GEMINI_API_KEY` | backend | Optional. Enables the vision OCR fallback for scanned PDFs. Leave unset to skip. |
| `JWT_SECRET` | backend | Sign/verify auth tokens. Use a long random value in production. |
| `DATABASE_URL` | backend | `sqlite:///./dev.db` locally, or a Postgres URL in production. |
| `STORAGE_BACKEND` | backend | `local` (disk) or `supabase` (object storage). |
| `VITE_API_BASE_URL` | frontend | Where the frontend sends API requests. |

## Deployment

The deployed topology is: **Vercel** (frontend, static build) + **Render** (backend, FastAPI) +
**Supabase** (Postgres database + file storage bucket). Any Postgres-compatible host and any
container/PaaS host would also work — nothing here is Render/Vercel-specific beyond the two config
files below.

### 1. Supabase (database + storage)

1. Create a free project at [supabase.com](https://supabase.com).
2. **Database:** Project Settings → Database → Connection string → URI. Copy it (swap in the DB
   password you set at project creation) — this becomes `DATABASE_URL`. Use the direct connection
   (port 5432), since the backend is a normal long-running server, not serverless.
3. **Storage:** Project Settings → API. Copy the **Project URL** (`SUPABASE_URL`) and the
   **`service_role` secret key** (`SUPABASE_SERVICE_ROLE_KEY` — not the `anon` key; the backend needs
   privileged access to read/write the private PDF bucket). The app creates its storage bucket
   (`pdfs`, private) automatically on first startup — no manual bucket setup needed.
4. **One-time schema update for password reset:** `init_db()` only creates tables that don't exist yet
   (see comment in `db/database.py`) — it won't add new columns to a `users` table that's already
   running in production. If you're updating an existing deployment (not a brand-new Supabase project),
   run this once in Supabase's SQL Editor before redeploying the backend, or every request that touches
   a user (including login) will fail:
   ```sql
   ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_token_hash VARCHAR(64);
   ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_token_expires_at TIMESTAMPTZ;
   CREATE INDEX IF NOT EXISTS ix_users_reset_token_hash ON users (reset_token_hash);
   ```
   A brand-new project doesn't need this — `init_db()` creates the table with these columns already
   included the first time it runs.

### 2. Backend (Render)

1. Push this repo to GitHub.
2. In Render: New → Blueprint → select the repo. Render reads `render.yaml` at the repo root and
   pre-fills a Python web service rooted at `backend/`.
3. Fill in the secret env vars Render prompts for (everything marked `sync: false` in `render.yaml`):
   `JWT_SECRET` (generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`),
   `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `OPENAI_API_KEY`. Leave
   `FRONTEND_BASE_URL` for step 4 (`CORS_ORIGINS` already defaults to `*` — see **Security notes**
   for why that's fine here).
4. Deploy. Note the resulting URL (e.g. `https://pdf-intel-backend.onrender.com`).

### 3. Frontend (Vercel)

1. In Vercel: New Project → import the same repo → set **Root Directory** to `frontend`.
2. Framework preset: Vite (auto-detected). Build command `npm run build`, output directory `dist`
   (defaults are correct).
3. Add env var `VITE_API_BASE_URL` = your Render backend URL from step 2.4.
4. Deploy. Note the resulting URL (e.g. `https://your-app.vercel.app`).

### 4. Wire the two together

Go back to Render → your service → Environment, and set `FRONTEND_BASE_URL` to your Vercel URL (this
is only used to build the links returned by the "share" feature, so they point at the right place).
Redeploy the backend for the change to take effect. Done — visit the Vercel URL.

## Security notes

- Passwords are hashed with bcrypt (via `passlib`) before storage; plaintext passwords are never
  logged or stored.
- Sessions are JWTs signed with `JWT_SECRET`, sent as `Authorization: Bearer <token>` from the
  frontend and verified on every request; there is no server-side session store to keep in sync.
- Sessions expire after `JWT_EXPIRE_MINUTES` (5 minutes by default) — a deliberately short window for
  this app. When a request comes back 401 because the token expired, the frontend clears it and drops
  the user back to the login page (with a "your session expired" note) rather than surfacing a raw
  error. Guests on a share link never hold a JWT at all (see **Access model**), so this doesn't affect
  them. On every fresh page load (a new tab, a restored tab, a refresh, a typed URL), an owner is sent
  to the dashboard rather than resuming a specific PDF/chat page they had open before — deep links into
  a specific PDF are intentionally not persisted across page loads for this app.
- Password reset tokens are single-use, expire after `PASSWORD_RESET_EXPIRE_MINUTES`, and only a SHA-256
  hash of the token is stored — the same principle as password storage, so reading the `users` table
  directly doesn't hand out a usable reset link. `/api/auth/forgot-password` always returns the same
  response whether or not the email has an account, so it can't be used to enumerate registered users.
- The OpenAI API key lives only in backend environment variables — it is never sent to the browser
  and is excluded from the repo via `.gitignore` (`.env` is ignored; only `.env.example` with
  placeholder values is committed).
- PDF access, comment access, and chat access all route through the same access-control dependency
  (see **Access model** above) rather than being checked ad hoc per endpoint, so there's a single
  place to audit for authorization bugs.
- Share tokens are generated with `secrets.token_urlsafe(24)` (128+ bits of entropy) — not guessable
  by iterating IDs.
- CORS defaults to allowing any origin (`CORS_ORIGINS=*`). This is intentional, not an oversight:
  auth here is a bearer token attached manually in the `Authorization` header, not a cookie, so the
  browser never auto-attaches credentials cross-origin — there's nothing for a permissive CORS policy
  to leak (`allow_credentials` is correspondingly off). Set `CORS_ORIGINS` to a comma-separated list
  of specific origins instead if you want to lock this down further for a real production deployment.

## Scope, trade-offs, and known limitations

In the interest of "depth over breadth," the following good-to-have features were deliberately left
out rather than half-implemented:

- **Email notification on share** — left out; the assignment's core sharing requirement (a working
  link, accessible without an account) doesn't depend on it, and it would need the same transactional
  email setup as password reset below without being asked for.
- **Threaded/rich-text comments** — the comments sidebar is intentionally a flat, chronological list;
  threading and bold/italic/bullets were cut to keep the commenting flow simple and reliable.
- **Semantic (embedding-based) dashboard search** — dashboard search is filename substring matching.
  Note this is a *different* thing from the embedding-based retrieval used in the chat feature, which
  *is* implemented (see [AI approach](#ai-approach)) — that one was required for handling long
  documents in chat; the dashboard version was a separate "good-to-have" left out by scope choice.
- **Streaming chat responses** — the chat endpoint returns the full answer in one response rather than
  token-by-token streaming. The UI shows a "Thinking..." state while waiting instead.
