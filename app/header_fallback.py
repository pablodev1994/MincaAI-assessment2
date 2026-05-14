"""Heuristic header row and column mapping when the LLM is unavailable."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

# (canonical_field, patterns) — cell normalized: lower, stripped
COLUMN_SYNONYMS: List[Tuple[str, List[str]]] = [
    ("vin", ["vin", "niv", "serie", "serial", "chasis", "chassis"]),
    ("plate", ["plate", "placa", "plates", "license", "tags", "tag"]),
    ("brand", ["brand", "marca", "make", "fabricante"]),
    ("model", ["model", "modelo", "type"]),
    ("year", ["year", "año", "ano", "model year", "my"]),
    ("value_mxn", [
        "value",
        "valor",
        "insured",
        "asegurado",
        "suma",
        "amount",
        "mxn",
        "pesos",
    ]),
    ("use", ["use", "uso", "vehicle use", "tipo", "class"]),
]


def _norm_cell(cell: str) -> str:
    return re.sub(r"\s+", " ", str(cell).strip().lower())


def _cell_matches_synonym(normalized_cell: str, syn: str) -> bool:
    """Avoid false positives like matching 'year' inside 'model'."""
    if not normalized_cell or not syn:
        return False
    if normalized_cell == syn:
        return True
    # whole-word / token match in header-like text
    if re.search(rf"(?<![a-z0-9]){re.escape(syn)}(?![a-z0-9])", normalized_cell):
        return True
    return False


def score_header_row(row: List[str]) -> Tuple[int, Dict[str, int]]:
    """
    Score how much `row` looks like a header. Returns (score, mapping canonical -> col index).
    """
    mapping: Dict[str, int] = {}
    score = 0
    for col_idx, cell in enumerate(row):
        n = _norm_cell(cell)
        if not n:
            continue
        for field, synonyms in COLUMN_SYNONYMS:
            if field in mapping:
                continue
            for syn in synonyms:
                if _cell_matches_synonym(n, syn):
                    mapping[field] = col_idx
                    score += 1
                    break
    return score, mapping


def detect_header_fallback(
    rows: List[List[str]], max_scan: int = 40
) -> Optional[Tuple[int, Dict[str, int], float]]:
    """
    Pick the row in the first `max_scan` lines with the best synonym match.
    Returns (0-based row index within `rows`, canonical->source col index, confidence) or None.
    """
    best: Optional[Tuple[int, Dict[str, int], int]] = None
    limit = min(max_scan, len(rows))
    for i in range(limit):
        row = rows[i]
        sc, mp = score_header_row(row)
        if best is None or sc > best[2]:
            best = (i, mp, sc)
    if best is None or best[2] < 3:
        return None
    # confidence scales with how many of 7 fields we matched
    conf = min(1.0, best[2] / 7.0 + 0.15)
    return best[0], best[1], conf
