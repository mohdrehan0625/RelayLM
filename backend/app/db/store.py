"""Storage interface and process-local fallback for documents and handoffs."""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Protocol


@dataclass(frozen=True)
class DocumentChunk:
    """A text passage indexed from a document."""

    chunk_id: str
    doc_id: str
    text: str
    page_number: int
    section_title: str | None = None


@dataclass(frozen=True)
class StoredDocument:
    """Stored document chunks with an expiration timestamp."""

    doc_id: str
    chunks: tuple[DocumentChunk, ...]
    created_at: datetime
    expires_at: datetime


@dataclass(frozen=True)
class HandoffSession:
    """A summarized conversation prepared for a destination model."""

    handoff_id: str
    summary: str
    source_provider: str
    source_model: str
    target_provider: str
    target_model: str
    created_at: datetime
    topics: dict[str, str] = field(default_factory=dict)


class RelayStore(Protocol):
    """Async storage operations required by document and handoff services."""

    async def save_document_chunks(
        self,
        doc_id: str,
        chunks: list[DocumentChunk],
        ttl_hours: int = 24,
    ) -> None: ...

    async def get_document_chunks(self, doc_id: str) -> list[DocumentChunk] | None: ...

    async def save_handoff(self, session: HandoffSession) -> None: ...

    async def get_handoff(self, handoff_id: str) -> HandoffSession | None: ...


class InMemoryStore:
    """Async-safe, process-local fallback store for development and tests.

    Data is lost when the process exits; use a persistent adapter for deployments
    that need documents or handoffs to survive a restart.
    """

    def __init__(self, default_ttl_hours: int = 24) -> None:
        self._default_ttl_hours = default_ttl_hours
        self._documents: dict[str, StoredDocument] = {}
        self._handoffs: dict[str, HandoffSession] = {}
        self._lock = asyncio.Lock()

    async def save_document_chunks(
        self,
        doc_id: str,
        chunks: list[DocumentChunk],
        ttl_hours: int | None = None,
    ) -> None:
        """Replace the chunks stored for a document identifier with a TTL."""
        now = datetime.now(timezone.utc)
        hours = self._default_ttl_hours if ttl_hours is None else max(1, ttl_hours)
        record = StoredDocument(
            doc_id=doc_id,
            chunks=tuple(chunks),
            created_at=now,
            expires_at=now + timedelta(hours=hours),
        )
        async with self._lock:
            self._documents[doc_id] = record

    async def get_document_chunks(self, doc_id: str) -> list[DocumentChunk] | None:
        """Return a copy of stored chunks, or None if missing or expired."""
        now = datetime.now(timezone.utc)
        async with self._lock:
            record = self._documents.get(doc_id)
            if record is None:
                return None
            if now >= record.expires_at:
                self._documents.pop(doc_id, None)
                return None
            return list(record.chunks)

    async def save_handoff(self, session: HandoffSession) -> None:
        """Store or replace a handoff session."""
        async with self._lock:
            self._handoffs[session.handoff_id] = session

    async def get_handoff(self, handoff_id: str) -> HandoffSession | None:
        """Return a handoff session, or None when the identifier is unknown."""
        async with self._lock:
            return self._handoffs.get(handoff_id)


memory_store = InMemoryStore()