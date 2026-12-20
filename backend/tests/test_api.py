"""Automated integration tests for RelayLM core endpoints."""

from io import BytesIO
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.main import app

client = TestClient(app)


def _make_sample_pdf(text: str = "RelayLM FastAPI RAG test document.") -> bytes:
    """Create a minimal valid 1-page PDF in memory for upload tests."""
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_optimize_endpoint():
    with patch(
        "app.api.optimize.optimize_prompt",
        new=AsyncMock(
            return_value={
                "original_prompt": "explain fastapi",
                "optimized_prompt": "Optimized prompt text",
                "provider": "gemini",
                "model": "gemini-3.5-flash-lite",
                "reasoning_effort": "medium",
            }
        ),
    ):
        res = client.post(
            "/optimize",
            json={
                "prompt": "explain fastapi",
                "provider": "gemini",
                "model": "gemini-3.5-flash-lite",
            },
        )
    assert res.status_code == 200
    body = res.json()
    assert body["optimized_prompt"] == "Optimized prompt text"
    assert body["provider"] == "gemini"
    assert body["model"] == "gemini-3.5-flash-lite"


def test_upload_and_query_document():
    pdf_bytes = _make_sample_pdf()
    upload_res = client.post(
        "/upload",
        files={"file": ("sample.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_res.status_code == 200
    doc_id = upload_res.json()["doc_id"]

    query_res = client.get(f"/doc/{doc_id}", params={"query": "RelayLM"})
    assert query_res.status_code == 200
    assert query_res.json()["doc_id"] == doc_id


def test_compress_context_endpoint():
    res = client.post(
        "/compress-context",
        json={
            "context": "FastAPI builds fast Python APIs. RelayLM orchestrates LLMs across providers.",
            "target_tokens": 15,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["target_tokens"] == 15
    assert len(body["compressed_context"]) > 0


def test_handoff_create_and_read():
    create_res = client.post(
        "/handoff",
        json={
            "conversation": "User: Build RelayLM.\nAssistant: Backend endpoints are complete.",
            "source_provider": "gemini",
            "source_model": "gemini-3.5-flash-lite",
            "target_provider": "openai",
            "target_model": "gpt-4o",
        },
    )
    assert create_res.status_code == 200
    handoff_id = create_res.json()["handoff_id"]

    read_res = client.get(f"/handoff/{handoff_id}")
    assert read_res.status_code == 200
    assert read_res.json()["handoff_id"] == handoff_id