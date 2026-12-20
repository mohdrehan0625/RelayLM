"""Document upload, targeted query, and public plain-text routes."""

import re

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import PlainTextResponse

from app.db.store import memory_store
from app.models.schemas import DocumentQueryResponse, DocumentUploadResponse
from app.services.pdf_rag import process_pdf_upload, query_document

router = APIRouter(tags=["documents"])

_SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._-]{12,}"),
)


def _redact_text(text: str) -> str:
    """Redact common API keys and bearer tokens before public exposure."""
    redacted = text
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub(r"\1[REDACTED]" if r"\1" in pattern.pattern else "[REDACTED]", redacted)
    return redacted


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(file: UploadFile = File(...)) -> DocumentUploadResponse:
    """Accept a PDF upload for parsing and indexing."""
    try:
        return await process_pdf_upload(file)
    except NotImplementedError as error:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=str(error),
        ) from error


@router.get(
    "/doc/{doc_id}",
    response_model=DocumentQueryResponse,
)
async def get_document_section(
    doc_id: str,
    query: str = Query(min_length=1, description="Question or topic to retrieve from the document."),
) -> DocumentQueryResponse:
    """Retrieve document sections relevant to a targeted query."""
    try:
        return await query_document(doc_id, query)
    except NotImplementedError as error:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=str(error),
        ) from error


@router.get("/d/{doc_id}", response_class=PlainTextResponse)
async def get_public_document(
    doc_id: str,
    q: str | None = Query(default=None, description="Optional keyword filter for compact text."),
) -> PlainTextResponse:
    """Serve an indexed document as clean plain text with TTL and redaction."""
    chunks = await memory_store.get_document_chunks(doc_id)
    if not chunks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found or expired.",
        )

    lines: list[str] = []
    for chunk in chunks:
        heading = f"[Page {chunk.page_number}"
        if chunk.section_title:
            heading += f" - {chunk.section_title}"
        heading += "]"
        lines.append(f"{heading}\n{chunk.text.strip()}")

    full_text = _redact_text("\n\n".join(lines))

    if q and q.strip():
        needle = q.strip().lower()
        matched_blocks = [block for block in full_text.split("\n\n") if needle in block.lower()]
        body = "\n\n".join(matched_blocks) if matched_blocks else full_text[:2000]
    else:
        body = full_text[:4000]

    return PlainTextResponse(content=body)