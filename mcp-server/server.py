"""MCP tools that delegate RelayLM work to the FastAPI backend."""

import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

BACKEND_URL = os.environ.get("RELAYLM_BACKEND_URL", "http://localhost:8000").rstrip("/")
mcp = FastMCP("RelayLM")


async def _request_backend(
    method: str,
    path: str,
    *,
    json_body: dict[str, Any] | None = None,
    params: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Make one request to the backend and surface non-success responses."""
    async with httpx.AsyncClient(base_url=BACKEND_URL, timeout=30.0) as client:
        response = await client.request(method, path, json=json_body, params=params)
    if not response.is_success:
        raise RuntimeError(
            f"RelayLM backend returned HTTP {response.status_code}: {response.text}"
        )
    return response.json()


@mcp.tool()
async def optimize_prompt(
    prompt: str,
    provider: str,
    model: str,
    reasoning_effort: str = "medium",
) -> dict[str, Any]:
    """Ask the RelayLM API to optimize a prompt for a provider and model."""
    return await _request_backend(
        "POST",
        "/optimize",
        json_body={
            "prompt": prompt,
            "provider": provider,
            "model": model,
            "reasoning_effort": reasoning_effort,
        },
    )


@mcp.tool()
async def fetch_doc_section(doc_id: str, query: str) -> dict[str, Any]:
    """Retrieve relevant sections from an uploaded document through the API."""
    return await _request_backend(
        "GET",
        f"/doc/{doc_id}",
        params={"query": query},
    )


@mcp.tool()
async def load_handoff(handoff_id: str) -> dict[str, Any]:
    """Load a saved cross-model handoff from the RelayLM API."""
    return await _request_backend("GET", f"/handoff/{handoff_id}")


if __name__ == "__main__":
    mcp.run()
