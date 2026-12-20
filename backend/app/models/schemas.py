"""Validated API request and response schemas for RelayLM features."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Provider = Literal["openai", "anthropic", "gemini"]
ReasoningEffort = Literal["low", "medium", "high"]


class APIModel(BaseModel):
    """Shared Pydantic v2 configuration for API schemas."""

    model_config = ConfigDict(extra="forbid")


class OptimizeRequest(APIModel):
    """Input prompt and requested optimization target."""

    prompt: str = Field(min_length=1, description="Prompt text to optimize.")
    provider: Provider
    model: str = Field(min_length=1, description="Provider-specific model identifier.")
    reasoning_effort: ReasoningEffort = "medium"
    system_prompt: str | None = None


class OptimizeResponse(APIModel):
    """Optimized prompt and the target configuration used."""

    original_prompt: str
    optimized_prompt: str
    provider: Provider
    model: str
    reasoning_effort: ReasoningEffort


class DocumentUploadResponse(APIModel):
    """Identifier and indexing summary returned after a document upload."""

    doc_id: str
    filename: str
    chunk_count: int = Field(ge=0)


class DocumentSection(APIModel):
    """A retrieved passage with its source location in the document."""

    text: str
    page_number: int = Field(ge=1)
    section_title: str | None = None
    relevance_score: float | None = Field(default=None, ge=0, le=1)


class DocumentQueryResponse(APIModel):
    """Relevant document passages returned for a targeted query."""

    doc_id: str
    query: str
    sections: list[DocumentSection]


class CompressContextRequest(APIModel):
    """Context and requested maximum token budget."""

    context: str = Field(min_length=1)
    target_tokens: int = Field(gt=0)


class CompressContextResponse(APIModel):
    """Compressed context produced for the requested token budget."""

    compressed_context: str
    target_tokens: int = Field(gt=0)


class HandoffCreateRequest(APIModel):
    """Conversation state and destination model for a handoff."""

    conversation: str = Field(min_length=1)
    source_provider: Provider
    source_model: str = Field(min_length=1)
    target_provider: Provider
    target_model: str = Field(min_length=1)


class HandoffCreateResponse(APIModel):
    """New handoff identifier and summary."""

    handoff_id: str
    summary: str
    source_provider: Provider
    source_model: str
    target_provider: Provider
    target_model: str
    created_at: datetime


class HandoffSessionResponse(APIModel):
    """Persisted handoff details returned by the retrieval route."""

    handoff_id: str
    summary: str
    source_provider: Provider
    source_model: str
    target_provider: Provider
    target_model: str
    created_at: datetime
