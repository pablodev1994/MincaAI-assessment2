"""When the LLM returns nothing, header detection must still succeed (fallback)."""

from pathlib import Path

import pytest

from app import extract_service


def test_llm_failure_uses_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(
        "app.header_llm.call_openai_header_detection",
        lambda preview: None,
    )

    data = Path(__file__).resolve().parents[1] / "sample_data" / "easy.csv"
    raw = data.read_bytes()
    out = extract_service.extract_from_bytes("easy.csv", raw)
    assert not isinstance(out, tuple)
    assert out.summary.total_rows >= 9
    assert out.summary.valid == out.summary.total_rows
    assert out.header_detection.method == "fallback"  # type: ignore[union-attr]


def test_llm_exception_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(_: object) -> None:
        raise RuntimeError("simulated provider outage")

    monkeypatch.setattr("app.header_llm.call_openai_header_detection", boom)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    data = Path(__file__).resolve().parents[1] / "sample_data" / "easy.csv"
    out = extract_service.extract_from_bytes("easy.csv", data.read_bytes())
    assert not isinstance(out, tuple)
    assert out.summary.valid + out.summary.warning + out.summary.rejected == out.summary.total_rows
