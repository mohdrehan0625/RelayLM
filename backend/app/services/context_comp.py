"""Context pruning and cross-model handoff service."""

from datetime import datetime, timezone
import os
import re
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import HTTPException, status
from google import genai
from google.genai import errors

from app.db.store import HandoffSession, memory_store
from app.models.schemas import (
    HandoffCreateRequest,
    HandoffCreateResponse,
    HandoffSessionResponse,
)

load_dotenv()

MODEL_CANDIDATES: list[str] = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
]


def _estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 characters per token)."""
    return max(1, (len(text) + 3) // 4)


def _max_chars_for_tokens(target_tokens: int) -> int:
    """Convert target token budget into a safe character ceiling."""
    return max(40, target_tokens * 4)


def _trim_to_budget(text: str, target_tokens: int) -> str:
    """Trim text cleanly to fit within target_tokens."""
    max_chars = _max_chars_for_tokens(target_tokens)
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= max_chars:
        return cleaned

    cutoff = max(20, max_chars - 3)
    snippet = cleaned[:cutoff]
    last_space = snippet.rfind(" ")
    if last_space > cutoff // 2:
        snippet = snippet[:last_space]
    return f"{snippet.rstrip()}..."


async def _generate_with_fallback(prompt: str) -> str | None:
    """Call Gemini across candidate models; return None if unavailable."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None

    client = genai.Client(api_key=api_key)
    for model_name in MODEL_CANDIDATES:
        try:
            response = await client.aio.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            if response.text and response.text.strip():
                return response.text.strip()
        except errors.APIError as exc:
            if exc.code in (429, 500, 502, 503, 504):
                continue
            return None
        except Exception:
            continue
    return None


async def prune_context(context: str, target_tokens: int) -> str:
    """Reduce context while preserving key facts within target_tokens."""
    if target_tokens <= 0:
        raise ValueError("target_tokens must be greater than 0.")

    cleaned_context = context.strip()
    if not cleaned_context:
        return ""

    if _estimate_tokens(cleaned_context) <= target_tokens:
        return _trim_to_budget(cleaned_context, target_tokens)

    prompt = (
        "Compress the following context so it fits tightly within "
        f"approximately {target_tokens} tokens (around {_max_chars_for_tokens(target_tokens)} characters max).\n"
        "Preserve essential facts, decisions, constraints, identifiers, and technical details.\n"
        "Return ONLY the compressed context with no intro or markdown fences.\n\n"
        f"Context:\n{cleaned_context}"
    )

    llm_result = await _generate_with_fallback(prompt)
    if llm_result:
        return _trim_to_budget(llm_result, target_tokens)

    # Deterministic fallback if LLM is unavailable
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned_context) if s.strip()]
    kept: list[str] = []
    max_chars = _max_chars_for_tokens(target_tokens)
    current_len = 0

    for sentence in sentences:
        addition = len(sentence) + (1 if kept else 0)
        if current_len + addition <= max_chars:
            kept.append(sentence)
            current_len += addition
        else:
            break

    if kept:
        return _trim_to_budget(" ".join(kept), target_tokens)
    return _trim_to_budget(cleaned_context, target_tokens)


async def summarize_handoff(request: HandoffCreateRequest) -> str:
    """Summarize conversation state for a target provider/model."""
    prompt = (
        "Create a concise, structured handoff summary so another model can continue "
        "this conversation seamlessly without losing context.\n"
        f"Source: {request.source_provider} ({request.source_model})\n"
        f"Target: {request.target_provider} ({request.target_model})\n\n"
        "Include:\n"
        "- Goal & current state\n"
        "- Key decisions & technical details\n"
        "- Open tasks or next steps\n\n"
        "Return plain, clear text only.\n\n"
        f"Conversation:\n{request.conversation.strip()}"
    )

    llm_summary = await _generate_with_fallback(prompt)
    if llm_summary:
        return llm_summary

    # Deterministic fallback if LLM is unavailable
    lines = [line.strip() for line in request.conversation.strip().splitlines() if line.strip()]
    preview = " | ".join(lines[:4]) if lines else request.conversation.strip()
    return (
        f"Handoff from {request.source_provider}/{request.source_model} "
        f"to {request.target_provider}/{request.target_model}: "
        f"{_trim_to_budget(preview, 220)}"
    )


async def create_handoff(request: HandoffCreateRequest) -> HandoffCreateResponse:
    """Summarize and persist a handoff session."""
    summary = await summarize_handoff(request)
    handoff_id = str(uuid4())
    created_at = datetime.now(timezone.utc)

    session = HandoffSession(
        handoff_id=handoff_id,
        summary=summary,
        source_provider=request.source_provider,
        source_model=request.source_model,
        target_provider=request.target_provider,
        target_model=request.target_model,
        created_at=created_at,
    )
    await memory_store.save_handoff(session)

    return HandoffCreateResponse(
        handoff_id=session.handoff_id,
        summary=session.summary,
        source_provider=session.source_provider,
        source_model=session.source_model,
        target_provider=session.target_provider,
        target_model=session.target_model,
        created_at=session.created_at,
    )


async def get_handoff(handoff_id: str) -> HandoffSessionResponse:
    """Load a persisted handoff session by identifier."""
    session = await memory_store.get_handoff(handoff_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Handoff session '{handoff_id}' not found.",
        )

    return HandoffSessionResponse(
        handoff_id=session.handoff_id,
        summary=session.summary,
        source_provider=session.source_provider,
        source_model=session.source_model,
        target_provider=session.target_provider,
        target_model=session.target_model,
        created_at=session.created_at,
    )