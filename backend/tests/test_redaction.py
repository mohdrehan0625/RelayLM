import json
from pathlib import Path

from app.api.documents import _redact_text


def test_redaction_corpus():
    corpus = json.loads(Path("tests/fixtures/secrets_corpus.json").read_text(encoding="utf-8"))

    for item in corpus:
        output = _redact_text(item["text"])
        if item["has_secret"]:
            assert "[REDACTED]" in output, f"Missed secret in: {item['text']}"
        else:
            assert output == item["text"], f"False positive in: {item['text']}"