"""Heuristic value parsing — insured amount and currency."""

import re
from typing import List, Optional, Tuple

MXN_PER_USD = 17.5


def strip_spaces_upper(s: Optional[str]) -> Optional[str]:
    if s is None:
        return None
    t = str(s).strip()
    if not t:
        return None
    return re.sub(r"\s+", "", t.upper())


def normalize_plate(s: Optional[str]) -> Optional[str]:
    return strip_spaces_upper(s)


def normalize_brand(s: Optional[str]) -> Optional[str]:
    return strip_spaces_upper(s)


def normalize_model(s: Optional[str]) -> Optional[str]:
    if s is None:
        return None
    t = str(s).strip()
    return t if t else ""


def normalize_use(s: Optional[str]) -> Optional[str]:
    return strip_spaces_upper(s)


def normalize_vin(s: Optional[str]) -> Optional[str]:
    v = strip_spaces_upper(s)
    if not v:
        return None
    return v


def parse_year(raw: Optional[str]) -> Tuple[Optional[int], List[str]]:
    warnings: List[str] = []
    if raw is None:
        return None, warnings
    s = str(raw).strip()
    if not s:
        return None, warnings

    m = re.match(r"^(\d{4})-\d{2}-\d{2}", s)
    if m:
        warnings.append("year_from_date_cell")
        y = int(m.group(1))
        if 1980 <= y <= 2027:
            return y, warnings
        return None, warnings + ["year_out_of_range"]

    m = re.match(r"^['`´]?\s*(\d{2})\s*$", s)
    if m:
        warnings.append("year_two_digit_inferred")
        yy = int(m.group(1))
        y = 2000 + yy if yy < 50 else 1900 + yy
        if 1980 <= y <= 2027:
            return y, warnings
        return None, warnings + ["year_out_of_range"]

    if re.match(r"^\d{4}\.0+$", s):
        y = int(float(s))
        if 1980 <= y <= 2027:
            return y, warnings
        return None, warnings + ["year_out_of_range"]

    m = re.match(r"^(\d{4})$", s)
    if m:
        y = int(m.group(1))
        if 1980 <= y <= 2027:
            return y, warnings
        return None, warnings + ["year_out_of_range"]

    return None, warnings + ["year_unparseable"]


def parse_value_mxn(raw: Optional[str]) -> Tuple[Optional[float], List[str]]:
    warnings: List[str] = []
    if raw is None:
        return None, warnings
    s = str(raw).strip()
    if not s:
        return None, warnings

    upper = s.upper()
    is_usd = "USD" in upper or "US$" in upper or bool(re.search(r"\bU\.?\s*S\.?\s*D\.?\b", upper))

    cleaned = re.sub(r"[\$,€£]", "", s)
    cleaned = cleaned.replace(",", "")
    cleaned = re.sub(r"\s*USD\s*$", "", cleaned, flags=re.I).strip()

    nums = re.findall(r"-?\d+(?:\.\d+)?", cleaned)
    if not nums:
        return None, warnings + ["value_unparseable"]
    try:
        val = float(nums[0])
    except ValueError:
        return None, warnings + ["value_unparseable"]

    if is_usd:
        warnings.append("usd_converted_to_mxn")
        return round(val * MXN_PER_USD, 2), warnings

    return round(val, 2), warnings
