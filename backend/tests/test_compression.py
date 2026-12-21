import asyncio

from app.services.context_comp import _estimate_tokens, prune_context


def test_compression_respects_token_budget():
    long_text = (
        "Project RelayLM uses FastAPI and Pydantic contracts. "
        "Decision: keep handoff capsules strictly scoped to the active workspace. "
    ) * 40

    target_tokens = 80
    compressed = asyncio.run(prune_context(long_text, target_tokens))

    assert compressed.strip()
    assert _estimate_tokens(compressed) <= target_tokens + 15
    assert len(compressed) < len(long_text)