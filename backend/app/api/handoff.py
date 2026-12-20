"""Cross-model handoff creation, topic ingestion, and retrieval routes."""

from datetime import datetime, timezone
import re
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from app.db.store import HandoffSession, memory_store
from app.models.schemas import (
    HandoffCreateRequest,
    HandoffCreateResponse,
    HandoffSessionResponse,
    Provider,
)
from app.services.context_comp import create_handoff, get_handoff

router = APIRouter(tags=["handoff"])

TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "gsoc": ("gsoc", "summer of code", "aossie", "deepchem", "ml4sci", "apidash"),
    "internships": ("internship", "intern", "offer", "stipend", "recruiter", "hr"),
    "hackathons": ("hackathon", "unstop", "devpost", "submission", "demo"),
    "projects": ("relaylm", "parallax", "fastapi", "docker", "pytest", "repo"),
    "jobs": ("sde", "backend", "resume", "interview", "bangalore", "role"),
}


class HandoffIngestRequest(BaseModel):
    """Pasted transcript payload partitioned into topic-scoped capsules."""

    model_config = ConfigDict(extra="forbid")

    transcript: str = Field(min_length=1, description="Conversation transcript to partition.")
    source_provider: Provider = "gemini"
    source_model: str = Field(default="gemini-2.5-flash", min_length=1)
    target_provider: Provider = "anthropic"
    target_model: str = Field(default="claude-sonnet-4-5", min_length=1)


class HandoffIngestResponse(BaseModel):
    """Result of partitioning a transcript into topic capsules."""

    model_config = ConfigDict(extra="forbid")

    handoff_id: str
    topics: list[str]
    created_at: datetime


class HandoffTopicsResponse(BaseModel):
    """Available topic buckets for a stored handoff session."""

    model_config = ConfigDict(extra="forbid")

    handoff_id: str
    topics: list[str]


def _partition_transcript(transcript: str) -> dict[str, str]:
    """Bucket lines/paragraphs into topic capsules so handoffs stay scoped."""
    buckets: dict[str, list[str]] = {topic: [] for topic in TOPIC_KEYWORDS}
    buckets["general"] = []

    blocks = [b.strip() for b in re.split(r"\n\s*\n", transcript) if b.strip()]
    if not blocks:
        blocks = [transcript.strip()]

    for block in blocks:
        lower = block.lower()
        matched_topics = [
            topic for topic, words in TOPIC_KEYWORDS.items() if any(w in lower for w in words)
        ]
        if not matched_topics:
            buckets["general"].append(block)
        else:
            for topic in matched_topics:
                buckets[topic].append(block)

    return {
        topic: "\n\n".join(items)
        for topic, items in buckets.items()
        if items
    }


@router.post(
    "/handoff",
    response_model=HandoffCreateResponse,
)
async def start_handoff(request: HandoffCreateRequest) -> HandoffCreateResponse:
    """Summarize a conversation and create a retrievable handoff session."""
    try:
        return await create_handoff(request)
    except NotImplementedError as error:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENT_ED,
            detail=str(error),
        ) from error


@router.post(
    "/handoff/ingest",
    response_model=HandoffIngestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ingest_handoff_transcript(request: HandoffIngestRequest) -> HandoffIngestResponse:
    """Partition a pasted transcript into topic-scoped capsules and store it."""
    capsules = _partition_transcript(request.transcript)
    handoff_id = f"ho_{uuid4().hex[:10]}"
    now = datetime.now(timezone.utc)
    summary = "\n\n".join(
        f"[{topic}]\n{content[:400]}" for topic, content in capsules.items()
    )

    session = HandoffSession(
        handoff_id=handoff_id,
        summary=summary,
        source_provider=request.source_provider,
        source_model=request.source_model,
        target_provider=request.target_provider,
        target_model=request.target_model,
        created_at=now,
        topics=capsules,
    )
    await memory_store.save_handoff(session)

    return HandoffIngestResponse(
        handoff_id=handoff_id,
        topics=list(capsules.keys()),
        created_at=now,
    )


@router.get(
    "/handoff/{handoff_id}/topics",
    response_model=HandoffTopicsResponse,
)
async def list_handoff_topics(handoff_id: str) -> HandoffTopicsResponse:
    """Return all topic keys available for a handoff session."""
    session = await memory_store.get_handoff(handoff_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Handoff not found.",
        )
    return HandoffTopicsResponse(
        handoff_id=handoff_id,
        topics=list(session.topics.keys()),
    )


@router.get(
    "/handoff/{handoff_id}",
    response_model=HandoffSessionResponse,
)
async def read_handoff(
    handoff_id: str,
    topic: str | None = Query(default=None, description="Optional topic capsule to retrieve."),
) -> HandoffSessionResponse:
    """Load a previously created handoff session, optionally scoped to one topic."""
    if topic is not None:
        session = await memory_store.get_handoff(handoff_id)
        if session is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Handoff not found.",
            )
        normalized = topic.strip().lower()
        capsule = session.topics.get(normalized)
        if capsule is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Topic '{normalized}' not found in handoff.",
            )
        return HandoffSessionResponse(
            handoff_id=session.handoff_id,
            summary=capsule,
            source_provider=session.source_provider,  # type: ignore[arg-type]
            source_model=session.source_model,
            target_provider=session.target_provider,  # type: ignore[arg-type]
            target_model=session.target_model,
            created_at=session.created_at,
        )

    try:
        return await get_handoff(handoff_id)
    except NotImplementedError as error:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENT_ED,
            detail=str(error),
        ) from error