"""FastAPI application entry point and top-level route registration."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import context, documents, handoff, optimize
from app.config import get_settings

settings = get_settings()

app = FastAPI(
    title="RelayLM API",
    description="Backend API for RelayLM's prompt, document, context, and handoff features.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(optimize.router)
app.include_router(documents.router)
app.include_router(context.router)
app.include_router(handoff.router)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Report that the API process is responsive."""
    return {"status": "ok"}
