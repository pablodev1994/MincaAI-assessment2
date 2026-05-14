"""Regression: broker CSV with metadata lines and two tables must parse."""

from pathlib import Path

from app import extract_service


def test_hard_csv_parses_without_error() -> None:
    raw = Path(__file__).resolve().parents[1] / "sample_data" / "hard.csv"
    out = extract_service.extract_from_bytes("hard.csv", raw.read_bytes())
    assert not isinstance(out, tuple)
    assert out.summary.total_rows >= 1
    assert isinstance(out.header_detection, list)
