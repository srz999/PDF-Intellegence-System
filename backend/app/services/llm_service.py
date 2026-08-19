"""
Thin wrapper around the OpenAI API for the two AI features:

1. `generate_summary`  — one-shot document summarization (Feature 6).
2. `answer_question`   — grounded conversational Q&A over a document (Feature 7).
3. `embed_texts`       — embeddings used for retrieval on long documents.

Keeping all LLM calls behind this module means prompt design lives in one
place and the rest of the app never touches the OpenAI SDK directly.
"""
from openai import OpenAI

from app.core.config import get_settings

settings = get_settings()

_client: OpenAI | None = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        if not settings.OPENAI_API_KEY:
            raise RuntimeError(
                "OPENAI_API_KEY is not set. Add it to backend/.env (see .env.example)."
            )
        _client = OpenAI(api_key=settings.OPENAI_API_KEY)
    return _client


# ---------------------------------------------------------------------------
# Summarization
# ---------------------------------------------------------------------------

SUMMARY_SYSTEM_PROMPT = """You are a precise document analyst. You write summaries that a busy \
professional can act on without opening the file. You never write generic filler like \
"This document discusses..." or "This is a document about...". You state concretely what the \
document IS and what matters in it."""


def _build_summary_user_prompt(document_text: str) -> str:
    return f"""Read the document text below (extracted from a PDF; formatting/line breaks may be \
imperfect) and write a summary in EXACTLY 3 to 5 sentences.

Your summary must:
- Identify the document's type/purpose (e.g. contract, invoice, research paper, resume, report, letter).
- Name the key parties, subject matter, or entities involved, if present.
- Surface the most important specifics: key terms, obligations, dates, amounts, findings, or \
conclusions — whatever is most decision-relevant for this particular document.
- Be written in plain, concrete language. No generic restating of "the document contains...".
- Be strictly grounded in the text given — do not invent facts that aren't present.

Document text:
---
{document_text}
---

Write only the summary, as 3-5 sentences of prose. No headings, no bullet points, no preamble."""


def truncate_for_summary(text: str, max_chars: int) -> str:
    """If the document is too long to comfortably send in one call, sample
    the beginning, middle, and end rather than blindly cutting off the tail.

    Rationale: the opening usually establishes what the document is (title,
    parties, intro) while the ending often carries conclusions, totals, or
    signatures — both are more informative for a summary than an arbitrary
    truncation point would be.
    """
    if len(text) <= max_chars:
        return text

    head_budget = int(max_chars * 0.5)
    tail_budget = int(max_chars * 0.25)
    mid_budget = max_chars - head_budget - tail_budget

    head = text[:head_budget]
    tail = text[-tail_budget:]
    mid_start = max(head_budget, (len(text) - mid_budget) // 2)
    mid = text[mid_start : mid_start + mid_budget]

    return f"{head}\n\n[... middle excerpt ...]\n{mid}\n\n[... document continues ...]\n{tail}"


def generate_summary(document_text: str) -> str:
    text_for_prompt = truncate_for_summary(document_text, settings.FULL_CONTEXT_CHAR_THRESHOLD)
    client = get_client()
    resp = client.chat.completions.create(
        model=settings.OPENAI_CHAT_MODEL,
        temperature=0.2,
        messages=[
            {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
            {"role": "user", "content": _build_summary_user_prompt(text_for_prompt)},
        ],
    )
    return (resp.choices[0].message.content or "").strip()


# ---------------------------------------------------------------------------
# Chat / Q&A
# ---------------------------------------------------------------------------

CHAT_SYSTEM_PROMPT = """You are a document assistant. You answer questions ONLY using the document \
excerpts provided to you in each user message. Rules:
- Ground every answer strictly in the provided excerpts. Do not use outside knowledge about the \
subject matter, and do not guess.
- If the excerpts don't contain the answer, say plainly that the document doesn't appear to cover \
that, rather than inventing an answer.
- Be concise and direct. Prefer short, clear answers over long ones, but include specific figures, \
dates, names, or clauses from the document when they're relevant to the question.
- You may use the recent conversation history to resolve follow-up questions (e.g. "what about \
section 2?" referring to the previous answer), but the factual basis for your answer must always be \
the excerpts given in the current message."""


def build_chat_messages(history: list[dict], context: str, question: str) -> list[dict]:
    """Assemble the message list sent to the chat model.

    `history` is a list of {"role": "user"|"assistant", "content": str} for
    the last few turns (already trimmed by the caller to CHAT_HISTORY_TURNS).
    Fresh retrieval context is injected alongside the *current* question only
    — history turns are passed as plain prior dialogue so the model has
    conversational continuity without re-sending stale context every turn.
    """
    messages = [{"role": "system", "content": CHAT_SYSTEM_PROMPT}]
    messages.extend(history)
    messages.append(
        {
            "role": "user",
            "content": f"""Relevant excerpts from the document:
---
{context}
---

Question: {question}""",
        }
    )
    return messages


def answer_question(history: list[dict], context: str, question: str) -> str:
    client = get_client()
    messages = build_chat_messages(history, context, question)
    resp = client.chat.completions.create(
        model=settings.OPENAI_CHAT_MODEL,
        temperature=0.2,
        messages=messages,
    )
    return (resp.choices[0].message.content or "").strip()


# ---------------------------------------------------------------------------
# Embeddings (used by rag_service for long documents)
# ---------------------------------------------------------------------------


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    client = get_client()
    resp = client.embeddings.create(model=settings.OPENAI_EMBEDDING_MODEL, input=texts)
    return [d.embedding for d in resp.data]
