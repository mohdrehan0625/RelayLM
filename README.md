# RelayLM 

RelayLM is a full-stack prompt engineering, document-context, and cross-model handoff system built with **FastAPI**, **Pydantic**, **Next.js**, a browser **extension**, and **MCP (Model Context Protocol)** tooling. It moves beyond UI-only wrappers by enforcing strict request/response contracts, TTL-backed document storage, secret redaction, topic-scoped handoff capsules, and persistent workspace history.

## Core Capabilities

- **Prompt Optimization (`/optimize`)**: Shapes raw prompts for target providers (`openai`, `anthropic`, `gemini`), models, optional system prompts, and reasoning effort levels (`low`, `medium`, `high`).
- **Document Indexing & Public Plain-Text Links (`/upload`, `/doc/{doc_id}`, `/d/{doc_id}`)**: Indexes uploaded documents into chunks with TTL expiration, secret/token redaction, and optional `?q=` snippet filtering for external fetchers.
- **Context Compression (`/compress-context`)**: Trims long transcripts or context blocks to a requested token budget.
- **Topic-Scoped Model Handoff (`/handoff`, `/handoff/ingest`, `/handoff/{handoff_id}/topics`)**: Partitions transcripts into scoped capsules (`gsoc`, `internships`, `hackathons`, `projects`, `jobs`, `general`) so destination models only pull the relevant topic.
- **Unified MCP Server Bundle**: Exposes `optimize_prompt`, `query_doc_link`, `prune_context`, and `handoff_by_topic` with workflow instructions for agents and MCP clients.
- **Persistent Workspace UI (`web/`)**: Fixed sidebar (`100vh` layout, main pane scrolls), `+ New Workspace` hard reset that archives sessions into `localStorage` history, `EffortSelector`, and `LinkPreviewCard`.

## Architecture & Folder Structure

```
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
│   │   └── test_api.py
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

cd C:\Users\user\Desktop\relaylm\backend
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env -ErrorAction SilentlyContinue
.venv\Scripts\uvicorn app.main:app --reload --port 8000

Run tests:

cd C:\Users\user\Desktop\relaylm\backend
.venv\Scripts\python -m pytest

### 2. Frontend (Next.js)

cd C:\Users\user\Desktop\relaylm\web
npm install
npm run dev

Set `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000` in your Next.js environment configuration so the UI connects to the FastAPI backend.

### 3. MCP Server Bundle

Primary backend MCP entrypoint (`backend/mcp_server.py`):

cd C:\Users\user\Desktop\relaylm\backend
.venv\Scripts\python -c "import mcp_server; print('mcp_server imported OK')"
.venv\Scripts\python mcp_server.py

Standalone MCP server directory (`mcp-server/server.py` — see `mcp-server/requirements.txt` for its dependencies):

cd C:\Users\user\Desktop\relaylm\mcp-server
python server.py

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
