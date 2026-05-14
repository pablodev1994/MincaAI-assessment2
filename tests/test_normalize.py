"""Normalization edge cases required by the brief."""

import pytest

from app.normalize import parse_value_mxn, parse_year


def test_usd_amount_converts_to_mxn_with_warning() -> None:
    val, w = parse_value_mxn('"$28,000 USD"')
    assert val == pytest.approx(28000 * 17.5)
    assert "usd_converted_to_mxn" in w


def test_two_digit_year_infers_century() -> None:
    y, w = parse_year("'20")
    assert y == 2020
    assert "year_two_digit_inferred" in w


def test_year_from_iso_date_cell() -> None:
    y, w = parse_year("2020-01-01")
    assert y == 2020
    assert "year_from_date_cell" in w
