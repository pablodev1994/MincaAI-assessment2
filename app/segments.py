"""Heuristic splitting of one physical file into multiple logical tables."""

from __future__ import annotations

from typing import List, Tuple


def split_csv_segments(all_rows: List[List[str]]) -> List[Tuple[int, List[List[str]]]]:
    """
    Each segment is (line_1based_of_first_row, rows).
    Splits on common broker 'page' delimiter rows.
    """
    break_idxs: List[int] = []
    for i, row in enumerate(all_rows):
        joined = " ".join(str(c) for c in row)
        if "---" in joined and ("Página" in joined or "Page" in joined):
            break_idxs.append(i)

    if not break_idxs:
        return [(1, all_rows)]

    out: List[Tuple[int, List[List[str]]]] = []
    cursor = 0
    for b in break_idxs:
        if b > cursor:
            # 1-based line of rows[cursor] is cursor + 1
            out.append((cursor + 1, all_rows[cursor:b]))
        cursor = b + 1
    if cursor < len(all_rows):
        out.append((cursor + 1, all_rows[cursor:]))
    return out
