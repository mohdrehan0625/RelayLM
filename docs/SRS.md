# RelayLM Software Requirements Specification

## 1. Purpose and scope

RelayLM is a software project for preparing and moving useful language-model
context between tools and providers. The initial system has four feature areas:
prompt optimization, targeted document retrieval, context compression, and
cross-model handoff.

This specification describes the intended product boundaries and the starter
API. It does not claim that provider integrations, retrieval quality, or
production storage are implemented. The current scaffold exposes typed routes
and service interfaces; feature routes return `501 Not Implemented` until
their corresponding services are completed.

## 2. Product overview

### 2.1 Design principle: single brain, multiple doors

The FastAPI backend is the single source of truth for feature behavior,
configuration, and persistence. The Next.js web app, browser extension, and
MCP server are interfaces and API clients. They must not implement independent
prompt transformation, document retrieval, compression, or handoff logic.

### 2.2 System components

| Component | Responsibility |
| --- | --- |
| FastAPI backend | HTTP API, validation, feature orchestration, and storage integration |
| Web dashboard | Browser UI for selecting and invoking RelayLM features |
| Browser extension | `@relay` entry point and local connection preferences |
| MCP server | Tool protocol adapter that forwards requests to the backend |
| Storage adapter | Persist uploaded-document chunks and handoff sessions when configured |

The scaffold includes an in-memory implementation of the storage interface.
It is process-local and non-durable. Redis and filesystem settings are
configuration placeholders until a persistent adapter is implemented.

## 3. Users and operating assumptions

The intended users are people working with more than one language-model
provider or moving between chat tools. A deployment must select and configure
its own provider credentials, model identifiers, storage implementation, and
security controls.

The API is the trusted integration boundary. Browser-facing deployments must
configure allowed CORS origins and should deploy behind transport security and
appropriate authentication before exposing sensitive documents or prompts.
Authentication and authorization are not part of this initial scaffold.

## 4. Functional requirements

### FR-1: Prompt Optimizer

The backend shall accept prompt text together with a provider, model
identifier, and reasoning-effort selection. It shall return the original and
optimized prompt and identify the requested target configuration. An optional
system prompt may be included in the request.

The service implementation should validate provider requirements, avoid
unrequested changes to user intent, and surface provider failures explicitly.
Provider calls are not implemented in the scaffold.

### FR-2: Smart Doc Links

The backend shall accept PDF uploads, assign a document identifier, parse
page-level text, create retrieval chunks, and allow a targeted query to return
relevant passages with source page and optional section information.

Implementations may provide semantic and section-aware chunking strategies.
The query interface shall identify the requested document and query in its
response. Upload limits, file validation, document access control, and durable
storage must be decided and enforced before production use. Parsing,
chunking, indexing, and retrieval are not implemented in the scaffold.

### FR-3: Context Pruner

The backend shall accept conversation context and a positive target token
budget and return a reduced context with the requested budget recorded in the
response. The implementation should preserve information needed for the
intended downstream task and should not represent an unmeasured token count as
a verified result.

The scaffold defines the request and response contracts but does not implement
tokenization, pruning, or summarization.

### FR-4: Model Handoff

The backend shall accept conversation state and source and target provider
model identifiers. It shall produce a handoff summary, assign a handoff
identifier, and support later retrieval of that handoff.

Implementations should retain task goals, relevant decisions, constraints, and
open questions when useful, while avoiding unsupported claims about content
that was not present in the source conversation. Summary generation and
handoff persistence are not implemented in the scaffold.

## 5. API contracts

All routes are served by the FastAPI backend. Schemas reject undeclared fields.
Provider values are `openai`, `anthropic`, or `gemini`; effort values are
`low`, `medium`, or `high`. The routes below describe intended request and
response shapes. Except for `GET /health`, feature routes currently return
HTTP `501`.

### 5.1 Health

`GET /health`

Successful response:

```json
{"status": "ok"}
```

This endpoint reports API process responsiveness only. It does not verify
provider credentials, storage, or downstream service availability.

### 5.2 Prompt optimization

`POST /optimize`

Request:

```json
{
  "prompt": "Explain the migration plan.",
  "provider": "openai",
  "model": "provider-model-id",
  "reasoning_effort": "medium",
  "system_prompt": null
}
```

Response:

```json
{
  "original_prompt": "Explain the migration plan.",
  "optimized_prompt": "An implementation-generated prompt",
  "provider": "openai",
  "model": "provider-model-id",
  "reasoning_effort": "medium"
}
```

### 5.3 Document upload and query

`POST /upload` accepts a multipart form field named `file` containing a PDF.

Intended response:

```json
{
  "doc_id": "document-identifier",
  "filename": "guide.pdf",
  "chunk_count": 0
}
```

`GET /doc/{doc_id}?query=...` retrieves passages relevant to a non-empty
query.

Intended response:

```json
{
  "doc_id": "document-identifier",
  "query": "Where is the deployment process described?",
  "sections": [
    {
      "text": "Retrieved source passage",
      "page_number": 1,
      "section_title": "Deployment",
      "relevance_score": null
    }
  ]
}
```

`relevance_score` is optional and, when provided, is constrained to the
inclusive range from zero to one. The scaffold does not calculate this score.

### 5.4 Context compression

`POST /compress-context`

Request:

```json
{
  "context": "Conversation context to reduce.",
  "target_tokens": 2000
}
```

Intended response:

```json
{
  "compressed_context": "Implementation-generated reduced context",
  "target_tokens": 2000
}
```

The response echoes the requested budget; it does not claim a measured token
count.

### 5.5 Handoff

`POST /handoff`

Request:

```json
{
  "conversation": "Conversation or task state to hand off.",
  "source_provider": "openai",
  "source_model": "source-model-id",
  "target_provider": "anthropic",
  "target_model": "target-model-id"
}
```

Intended response:

```json
{
  "handoff_id": "handoff-identifier",
  "summary": "Implementation-generated handoff summary",
  "source_provider": "openai",
  "source_model": "source-model-id",
  "target_provider": "anthropic",
  "target_model": "target-model-id",
  "created_at": "2026-01-01T00:00:00Z"
}
```

`GET /handoff/{handoff_id}` returns the same handoff fields. The date above is
an example of the ISO 8601 representation, not an implementation result.

## 6. Non-functional requirements

### NFR-1: Separation of responsibilities

All feature behavior and authoritative persistence shall reside behind the
backend API. Web, extension, and MCP clients shall call HTTP endpoints and
shall not maintain separate feature implementations.

### NFR-2: Input validation and error reporting

The API shall validate request shapes and constraints at its boundary. Errors
from provider, parsing, retrieval, and storage integrations should be
observable to callers and operators rather than silently converted into
successful responses. The scaffold reports unimplemented routes explicitly
with HTTP `501`.

### NFR-3: Data handling

Prompts, documents, and summaries may contain sensitive information. A
production deployment should define retention, access control, encryption,
logging redaction, and deletion policies before accepting user data. The
in-memory fallback is ephemeral but is not a substitute for access controls.

### NFR-4: Availability and persistence

The API should distinguish process health from dependency readiness. The
current `/health` response is liveness-only. Deployments requiring persistence
must use and verify a durable store; the bundled in-memory store loses data
when its process exits.

### NFR-5: Configuration

Provider credentials and service endpoints shall be supplied through runtime
configuration, not committed source files. Suggested model identifiers must
be checked against current provider catalogs and account availability.

### NFR-6: Browser integration

The extension shall target the listed chat domains and avoid unsafe HTML
insertion for user-controlled text. Chat page markup may change; selector
behavior must be validated against each supported site.

## 7. Security and privacy considerations

The initial scaffold does not include authentication, authorization, rate
limiting, upload-size limits, or production-ready secret management. These
controls are required design and implementation work before exposing the API
to untrusted networks. Uploaded PDF content and model prompts should not be
written to logs by default. Cross-origin access should be limited to known
application origins in deployment configuration.

## 8. Acceptance criteria for the scaffold

- The repository contains backend, web, MCP server, extension, and
  documentation areas described above.
- The backend exposes `/health` and the feature route paths with typed Pydantic
  request and response models.
- Feature routes clearly report that the underlying service behavior is not
  implemented yet.
- The in-memory store provides async operations for document chunks and
  handoff sessions and documents its non-durable behavior.
- The web app, extension, and MCP server are clients or UI shells; they do not
  duplicate backend feature processing.
- Dependencies are declared but are not installed as part of creating this
  scaffold.
