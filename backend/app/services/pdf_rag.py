"""PDF parsing, chunking, and targeted retrieval service using pypdf."""

from dataclasses import dataclass
from io import BytesIO
import re
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader

from app.db.store import DocumentChunk, memory_store
from app.models.schemas import (
    DocumentQueryResponse,
    DocumentSection,
    DocumentUploadResponse,
)


@dataclass(frozen=True)
class ParsedPage:
    """Text extracted from one PDF page before it is split into retrieval chunks."""

    page_number: int
    text: str


async def parse_pdf(pdf_bytes: bytes) -> list[ParsedPage]:
    """Extract page text from PDF bytes using pypdf."""
    if not pdf_bytes:
        raise ValueError("Uploaded PDF file is empty.")

    try:
        reader = PdfReader(BytesIO(pdf_bytes))
    except Exception as exc:
        raise ValueError("Invalid or unreadable PDF file.") from exc

    pages: list[ParsedPage] = []
    for index, page in enumerate(reader.pages, start=1):
        try:
            raw_text = page.extract_text() or ""
        except Exception:
            raw_text = ""
        cleaned = raw_text.strip()
        if cleaned:
            pages.append(ParsedPage(page_number=index, text=cleaned))

    return pages


def _detect_heading(paragraph: str) -> str | None:
    first_line = paragraph.strip().splitlines()[0].strip() if paragraph.strip() else ""
    if not first_line or len(first_line) > 90:
        return None
    if first_line.isupper() and len(first_line) > 3:
        return first_line.title()
    if re.match(r"^(\d+(\.\d+)*|[A-Z])\s+[-:.)]?\s+\w+", first_line):
        return first_line
    return None


def _split_text_windows(text: str, max_chars: int = 800, overlap: int = 120) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    windows: list[str] = []
    start = 0
    step = max(1, max_chars - overlap)
    while start < len(cleaned):
        end = min(len(cleaned), start + max_chars)
        window = cleaned[start:end].strip()
        if window:
            windows.append(window)
        if end >= len(cleaned):
            break
        start += step
    return windows


async def semantic_chunk_pages(pages: list[ParsedPage]) -> list[DocumentChunk]:
    """Split parsed PDF pages into overlapping text chunks for retrieval."""
    chunks: list[DocumentChunk] = []
    for page in pages:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", page.text) if p.strip()]
        current_section: str | None = None
        buffer: list[str] = []

        for para in paragraphs:
            heading = _detect_heading(para)
            if heading:
                if buffer:
                    for win in _split_text_windows("\n".join(buffer)):
                        chunks.append(
                            DocumentChunk(
                                chunk_id=str(uuid4()),
                                doc_id="",
                                text=win,
                                page_number=page.page_number,
                                section_title=current_section,
                            )
                        )
                    buffer = []
                current_section = heading
            buffer.append(para)

        if buffer:
            for win in _split_text_windows("\n".join(buffer)):
                chunks.append(
                    DocumentChunk(
                        chunk_id=str(uuid4()),
                        doc_id="",
                        text=win,
                        page_number=page.page_number,
                        section_title=current_section,
                    )
                )

    return chunks


async def section_chunk_pages(pages: list[ParsedPage]) -> list[DocumentChunk]:
    """Split parsed PDF pages grouped by detected section headings."""
    chunks: list[DocumentChunk] = []
    for page in pages:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", page.text) if p.strip()]
        sections: list[tuple[str | None, list[str]]] = []
        active_title: str | None = None
        active_paras: list[str] = []

        for para in paragraphs:
            heading = _detect_heading(para)
            if heading and active_paras:
                sections.append((active_title, active_paras))
                active_title = heading
                active_paras = [para]
            else:
                if heading and not active_paras:
                    active_title = heading
                active_paras.append(para)

        if active_paras:
            sections.append((active_title, active_paras))

        for title, paras in sections:
            combined = "\n".join(paras)
            for win in _split_text_windows(combined):
                chunks.append(
                    DocumentChunk(
                        chunk_id=str(uuid4()),
                        doc_id="",
                        text=win,
                        page_number=page.page_number,
                        section_title=title,
                    )
                )

    return chunks


def _score_chunk(query_terms: list[str], chunk: DocumentChunk) -> float:
    if not query_terms:
        return 0.0
    haystack = f"{chunk.section_title or ''} {chunk.text}".lower()
    phrase = " ".join(query_terms)

    matches = sum(1 for term in query_terms if term in haystack)
    coverage = matches / len(query_terms)
    phrase_bonus = 0.25 if len(query_terms) > 1 and phrase in haystack else 0.0
    return min(1.0, round(coverage * 0.75 + phrase_bonus, 4))


async def retrieve_relevant_chunks(
    doc_id: str,
    query: str,
    limit: int = 5,
) -> list[DocumentChunk]:
    """Retrieve the most relevant chunks for a document query."""
    stored_chunks = await memory_store.get_document_chunks(doc_id)
    if stored_chunks is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{doc_id}' not found.",
        )

    terms = [t.lower() for t in re.findall(r"\w+", query) if len(t) > 1]
    if not terms:
        return stored_chunks[:limit]

    scored: list[tuple[float, DocumentChunk]] = []
    for chunk in stored_chunks:
        score = _score_chunk(terms, chunk)
        scored.append((score, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    matched = [chunk for score, chunk in scored if score > 0][:limit]
    return matched if matched else [chunk for _, chunk in scored[:limit]]


async def process_pdf_upload(file: UploadFile) -> DocumentUploadResponse:
    """Validate, parse, and index an uploaded PDF document."""
    filename = file.filename or "uploaded.pdf"
    if not filename.lower().endswith(".pdf") and file.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported.",
        )

    pdf_bytes = await file.read()
    try:
        pages = await parse_pdf(pdf_bytes)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    raw_chunks = await section_chunk_pages(pages)
    if not raw_chunks and pages:
        raw_chunks = await semantic_chunk_pages(pages)

    doc_id = str(uuid4())
    indexed_chunks = [
        DocumentChunk(
            chunk_id=chunk.chunk_id,
            doc_id=doc_id,
            text=chunk.text,
            page_number=chunk.page_number,
            section_title=chunk.section_title,
        )
        for chunk in raw_chunks
    ]

    await memory_store.save_document_chunks(doc_id, indexed_chunks)

    return DocumentUploadResponse(
        doc_id=doc_id,
        filename=filename,
        chunk_count=len(indexed_chunks),
    )


async def query_document(doc_id: str, query: str) -> DocumentQueryResponse:
    """Return document sections selected for a targeted query."""
    chunks = await retrieve_relevant_chunks(doc_id=doc_id, query=query, limit=5)
    terms = [t.lower() for t in re.findall(r"\w+", query) if len(t) > 1]

    sections = [
        DocumentSection(
            text=chunk.text,
            page_number=chunk.page_number,
            section_title=chunk.section_title,
            relevance_score=_score_chunk(terms, chunk) if terms else 0.5,
        )
        for chunk in chunks
    ]

    return DocumentQueryResponse(
        doc_id=doc_id,
        query=query,
        sections=sections,
    )