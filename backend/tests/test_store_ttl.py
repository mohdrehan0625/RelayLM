import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from app.db.store import DocumentChunk, InMemoryStore


def test_document_ttl_expires_and_cleans_up():
    async def _run():
        store = InMemoryStore(default_ttl_hours=1)
        chunks = [
            DocumentChunk(
                doc_id="doc-1",
                chunk_id="chunk-0",
                page_number=1,
                text="RelayLM TTL check",
            )
        ]

        await store.save_document_chunks("doc-1", chunks, ttl_hours=1)
        assert await store.get_document_chunks("doc-1") is not None

        # Force expiry in memory so the test stays fast and deterministic.
        record = store._documents["doc-1"]
        store._documents["doc-1"] = replace(
            record,
            expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),
        )

        assert await store.get_document_chunks("doc-1") is None
        assert "doc-1" not in store._documents

    asyncio.run(_run())