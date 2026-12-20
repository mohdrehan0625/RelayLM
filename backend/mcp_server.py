"""Unified MCP server bundle for RelayLM context transport tools."""

import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

API_BASE = os.getenv("RELAYLM_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

mcp = FastMCP(
    "RelayLM",
    instructions=(
        "RelayLM workflow skill: optimize raw prompts first with optimize_prompt, "
        "fetch compact document text via query_doc_link, trim long transcripts with "
        "prune_context, and retrieve only the requested topic capsule via handoff_by_topic."
    ),
)


async def _request(method: str, path: str, **kwargs: Any) -> Any:
    async with httpx.AsyncClient(base_url=API_BASE, timeout=30.0) as client:
        response = await client.request(method, path, **kwargs)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type:
            return response.json()
        return response.text


@mcp.tool()
async def optimize_prompt(
    prompt: str,
    provider: str = "gemini",
    model: str = "gemini-2.5-flash",
    reasoning_effort: str = "medium",
) -> dict[str, Any]:
    """Shape a raw prompt for a target provider and model."""
    return await _request(
        "POST",
        "/optimize",
        json={
            "prompt": prompt,
            "provider": provider,
            "model": model,
            "reasoning_effort": reasoning_effort,
        },
    )


@mcp.tool()
async def query_doc_link(doc_id: str, query: str | None = None) -> str:
    """Fetch clean plain-text document context from /d/{doc_id}."""
    params = {"q": query} if query else None
    result = await _request("GET", f"/d/{doc_id}", params=params)
    return result if isinstance(result, str) else str(result)


@mcp.tool()
async def prune_context(context: str, target_tokens: int = 800) -> dict[str, Any]:
    """Compress a long conversation or context block to fit a token budget."""
    return await _request(
        "POST",
        "/compress-context",
        json={"context": context, "target_tokens": target_tokens},
    )


@mcp.tool()
async def handoff_by_topic(handoff_id: str, topic: str | None = None) -> dict[str, Any]:
    """Load a handoff session, optionally scoped to one topic capsule."""
    params = {"topic": topic} if topic else None
    return await _request("GET", f"/handoff/{handoff_id}", params=params)


if __name__ == "__main__":
    mcp.run()