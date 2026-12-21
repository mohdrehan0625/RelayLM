from app.api.documents import _redact_text
from app.services.context_comp import _estimate_tokens, _trim_to_budget

SAMPLE_DOC = (
    "Token sk-test-1234567890abcdef and Bearer test_jwt_token_1234567890. "
    "RelayLM handoff capsule keeps workspace constraints intact. "
) * 120


def test_benchmark_redaction(benchmark):
    result = benchmark(_redact_text, SAMPLE_DOC)
    assert "[REDACTED]" in result


def test_benchmark_compression_trim(benchmark):
    result = benchmark(_trim_to_budget, SAMPLE_DOC, 120)
    assert _estimate_tokens(result) <= 135