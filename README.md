# RelayLM

RelayLM is a full-stack prompt engineering, document-context, and cross-model handoff system built with **FastAPI**, **Pydantic**, **Next.js**, a browser **extension**, and **MCP (Model Context Protocol)** tooling. It moves beyond UI-only wrappers by enforcing strict request/response contracts, TTL-backed document storage, automatic secret/token redaction, topic-scoped handoff capsules, and persistent workspace history.

## Core Capabilities

- **Prompt Optimization (`/optimize`)**: Shapes raw prompts for target providers (`openai`, `anthropic`, `gemini`), models, optional system prompts, and reasoning effort levels (`low`, `medium`, `high`).
- **Document Indexing & Public Plain-Text Links (`/upload`, `/doc/{doc_id}`, `/d/{doc_id}`)**: Indexes uploaded documents into chunks with TTL expiration, secret/token redaction, and optional `?q=` snippet filtering for external fetchers.
- **Context Compression (`/compress-context`)**: Trims long transcripts or context blocks to a requested token budget.
- **Topic-Scoped Model Handoff (`/handoff`, `/handoff/ingest`, `/handoff/{handoff_id}/topics`)**: Partitions transcripts into scoped capsules (`gsoc`, `internships`, `hackathons`, `projects`, `jobs`, `general`) so destination models only pull the relevant topic.
- **Unified MCP Server Bundle**: Exposes `optimize_prompt`, `query_doc_link`, `prune_context`, and `handoff_by_topic` with workflow instructions for agents and MCP clients.
- **Persistent Workspace UI (`web/`)**: Fixed sidebar (`100vh` layout, main pane scrolls), `+ New Workspace` hard reset that archives sessions into `localStorage` history, `EffortSelector`, and `LinkPreviewCard`.

## Testing & Performance Benchmarks

Validated with an automated **9-test suite** (`pytest`, `pytest-asyncio`, `httpx`, `pytest-benchmark`) covering REST contracts, secret redaction corpus checks, token-budget enforcement, TTL eviction, and microbenchmarks:

| Component | Verification | Measured Performance (Median / Mean) | Throughput |
| :--- | :--- | :--- | :--- |
| **Secret Redaction (`_redact_text`)** | Corpus validation + synthetic payload benchmark | **1.23 ms** / 1.35 ms | ~742 ops/s |
| **Context Trim (`_trim_to_budget`)** | Token-budget boundary test + benchmark | **0.67 ms** / 0.78 ms | ~1,280 ops/s |
| **TTL Document Store (`InMemoryStore`)** | Deterministic expiry & memory cleanup test | Automatic eviction on expiry | — |
| **REST & Handoff API (`app/main.py`)** | End-to-end contract tests (`optimize`, `upload/doc`, `compress`, `handoff`) | 4/4 endpoints verified | — |

## Architecture & Folder Structure

```text
relaylm/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── context.py
│   │   │   ├── documents.py
│   │   │   ├── handoff.py
│   │   │   └── optimize.py
│   │   ├── db/
│   │   │   └── store.py
│   │   ├── models/
│   │   │   └── schemas.py
│   │   ├── services/
│   │   │   ├── context_comp.py
│   │   │   ├── pdf_rag.py
│   │   │   └── prompt_engine.py
│   │   ├── config.py
│   │   └── main.py
│   ├── tests/
│   │   ├── fixtures/
│   │   │     └── secrets_corpus
│   │   ├── test_api.py
│   │   ├── test_benchmarks.py
│   │   ├── test_compression.py
│   │   ├── test_redaction.py
│   │   └── test_store_ttl.py
│   ├── .env.example
│   ├── mcp_server.py
│   └── requirements.txt
├── docs/
│   └── SRS.md
├── extension/
│   ├── content.js
│   ├── manifest.json
│   ├── popup.html
│   └── popup.js
├── mcp-server/
│   ├── requirements.txt
│   └── server.py
├── web/
│   ├── src/
│   │   ├── app/
│   │   │   ├── globals.css
│   │   │   ├── layout.tsx
│   │   │   └── page.tsx
│   │   └── components/
│   │       ├── EffortSelector.tsx
│   │       └── LinkPreviewCard.tsx
│   ├── AGENTS.md
│   ├── next-env.d.ts
│   ├── package-lock.json
│   ├── package.json
│   ├── README.md
│   └── tsconfig.json
├── .gitignore
└── README.md
```

## Quick Start

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Run the full test suite and benchmarks:

```bash
cd backend
pytest -v
```

Run functional tests only (skipping benchmark rounds):

```bash
pytest -v --benchmark-disable
```

### 2. Frontend (Next.js)

```bash
cd web
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000` in your Next.js environment configuration (`.env.local`) so the UI connects to the FastAPI backend.

### 3. MCP Server Bundle

Primary backend MCP entrypoint (`backend/mcp_server.py`):

```bash
cd backend
python -c "import mcp_server; print('mcp_server imported OK')"
python mcp_server.py
```

Standalone MCP server directory (`mcp-server/server.py` — see `mcp-server/requirements.txt` for its dependencies):

```bash
cd mcp-server
python server.py
```

### 4. Browser Extension

Load the `extension/` folder as an unpacked extension in your Chromium-based browser (`manifest.json`, `content.js`, `popup.html`, `popup.js`).

## MCP Tools & API Reference

### MCP Tools (`backend/mcp_server.py`)

- `optimize_prompt(prompt, provider="gemini", model="gemini-2.5-flash", reasoning_effort="medium")`: Calls `POST /optimize`.
- `query_doc_link(doc_id, query=None)`: Fetches redacted plain text from `GET /d/{doc_id}` with optional `?q=`.
- `prune_context(context, target_tokens=800)`: Calls `POST /compress-context`.
- `handoff_by_topic(handoff_id, topic=None)`: Calls `GET /handoff/{handoff_id}` with optional `?topic=`.

### REST Endpoints (`backend/app/main.py`)

- `GET /health`: Health check (`{"status": "ok"}`).
- `POST /optimize`: Validates with `OptimizeRequest` (`extra="forbid"`) and returns `OptimizeResponse`.
- `POST /upload`: Uploads a document for chunking/indexing and returns `DocumentUploadResponse`.
- `GET /doc/{doc_id}?query=...`: Returns matching `DocumentSection` entries (`DocumentQueryResponse`).
- `GET /d/{doc_id}?q=...`: Returns redacted `text/plain` document content with TTL enforcement.
- `POST /compress-context`: Compresses context to `target_tokens` (`CompressContextResponse`).
- `POST /handoff`: Creates a handoff session (`HandoffCreateResponse`).
- `POST /handoff/ingest`: Partitions a pasted transcript into topic capsules (`201 Created`).
- `GET /handoff/{handoff_id}/topics`: Lists available topic keys for a handoff.
- `GET /handoff/{handoff_id}?topic=...`: Retrieves a handoff session, optionally scoped to one topic.
