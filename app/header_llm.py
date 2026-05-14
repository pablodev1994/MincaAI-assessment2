"""OpenAI-compatible JSON call for header row + column mapping."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.header_fallback import detect_header_fallback

LLM_TIMEOUT_S = 25.0

SYSTEM_PROMPT = """You help parse insurance fleet spreadsheets. Given the first rows of a CSV-like table (as JSON: array of rows, each row array of string cells), respond with ONLY valid JSON matching this schema:
{
  "header_row_index": <0-based index within the provided preview rows where the COLUMN HEADER row is>,
  "columns": [
    {"source_index": <0-based column index>, "canonical": "vin"|"plate"|"brand"|"model"|"year"|"value_mxn"|"use"}
  ],
  "confidence": <number 0-1>
}
Rules:
- header_row_index must be a row whose cells are labels (English/Spanish mix OK), not vehicle data.
- Map every column you can; omit columns that are junk or empty.
- Each canonical field at most once.
- If a column is clearly insured value in USD or MXN, map to value_mxn.
- confidence reflects how sure you are about the header row choice.
"""


def _extract_json_object(text: str) -> Optional[dict]:
    text = text.strip()
    m = re.search(r"\{[\s\S]*\}\s*$", text)
    if not m:
        m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def _validate_llm_payload(
    payload: dict, num_preview_rows: int, max_cols: int
) -> Optional[Tuple[int, Dict[str, int], float]]:
    try:
        hri = int(payload["header_row_index"])
        cols = payload["columns"]
        conf = float(payload.get("confidence", 0.7))
    except (KeyError, TypeError, ValueError):
        return None
    if hri < 0 or hri >= num_preview_rows:
        return None
    if not isinstance(cols, list) or not cols:
        return None
    mapping: Dict[str, int] = {}
    allowed = {"vin", "plate", "brand", "model", "year", "value_mxn", "use"}
    for c in cols:
        if not isinstance(c, dict):
            return None
        try:
            si = int(c["source_index"])
            name = str(c["canonical"])
        except (KeyError, TypeError, ValueError):
            return None
        if name not in allowed:
            return None
        if si < 0 or si >= max_cols:
            return None
        if name in mapping:
            return None
        mapping[name] = si
    if len(mapping) < 3:
        return None
    conf = max(0.0, min(1.0, conf))
    return hri, mapping, conf


def call_openai_header_detection(
    preview_rows: List[List[str]],
) -> Optional[Tuple[int, Dict[str, int], float]]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1/chat/completions")
    user_content = json.dumps({"preview_rows": preview_rows}, ensure_ascii=False)
    body: Dict[str, Any] = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    try:
        with httpx.Client(timeout=LLM_TIMEOUT_S) as client:
            r = client.post(url, headers=headers, json=body)
            r.raise_for_status()
            data = r.json()
        text = data["choices"][0]["message"]["content"]
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        return None

    payload = _extract_json_object(text)
    if not payload:
        return None
    max_cols = max((len(r) for r in preview_rows), default=0)
    return _validate_llm_payload(payload, len(preview_rows), max_cols)


def detect_header(
    segment_rows: List[List[str]], preview_limit: int = 22
) -> Tuple[int, Dict[str, int], float, str]:
    """
    Returns (header_row_index 0-based within segment, mapping, confidence, method).
    """
    preview = segment_rows[: min(preview_limit, len(segment_rows))]
    if not preview:
        fb = detect_header_fallback(segment_rows)
        if fb:
            return fb[0], fb[1], fb[2], "fallback"
        return 0, {}, 0.0, "fallback"

    try:
        llm = call_openai_header_detection(preview)
    except Exception:
        llm = None
    if llm:
        return llm[0], llm[1], llm[2], "llm"

    fb = detect_header_fallback(segment_rows)
    if fb:
        return fb[0], fb[1], fb[2], "fallback"
    return 0, {}, 0.2, "fallback"
