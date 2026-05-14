"""Orchestrate file load, segmentation, header detection, normalization, and validation."""

from __future__ import annotations

import csv
import io
from typing import Dict, List, Literal, Tuple, Union, cast

import chardet
import pandas as pd
from pydantic import ValidationError

from app.header_fallback import detect_header_fallback, score_header_row
from app.header_llm import detect_header
from app.normalize import (
    normalize_brand,
    normalize_model,
    normalize_plate,
    normalize_use,
    normalize_vin,
    parse_value_mxn,
    parse_year,
)
from app.segments import split_csv_segments
from schemas.canonical_vehicle import CanonicalVehicleData
from schemas.responses import (
    ExtractSummary,
    ExtractSuccessResponse,
    HeaderDetectionResult,
    RecordStatus,
)


def decode_csv_bytes(data: bytes) -> str:
    if not data:
        return ""
    det = chardet.detect(data)
    enc = (det.get("encoding") or "utf-8").lower() if det else "utf-8"
    for candidate in (enc, "utf-8", "latin-1", "cp1252"):
        try:
            return data.decode(candidate)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def is_xlsx(data: bytes) -> bool:
    return len(data) >= 4 and data[:4] == b"PK\x03\x04"


def read_rows_csv(data: bytes) -> List[List[str]]:
    """
    Parse CSV row-by-row. Using the stdlib parser avoids pandas inferring a
    single-column layout from metadata lines that have no commas.
    """
    text = decode_csv_bytes(data)
    rows: List[List[str]] = []
    for row in csv.reader(io.StringIO(text, newline="")):
        rows.append(["" if c is None else str(c) for c in row])
    return rows


def read_rows_xlsx(data: bytes) -> List[List[str]]:
    df = pd.read_excel(io.BytesIO(data), header=None, dtype=str, engine="openpyxl")
    return df.fillna("").astype(str).values.tolist()


def _row_nonempty(row: List[str]) -> bool:
    return any(str(c).strip() for c in row)


def _sanitize_mapping(seg: List[List[str]], mapping: Dict[str, int]) -> Dict[str, int]:
    max_w = max((len(r) for r in seg), default=0)
    return {k: v for k, v in mapping.items() if isinstance(v, int) and 0 <= v < max_w}


def _record_confidence(header_conf: float, warnings: List[str], has_vin: bool) -> float:
    """Blend header certainty with row-level issues; clamp to [0.05, 1.0]."""
    c = 0.55 + 0.45 * max(0.0, min(1.0, header_conf))
    c -= 0.06 * len(warnings)
    if not has_vin:
        c -= 0.04
    return max(0.05, min(1.0, round(c, 3)))


def build_record(
    global_row: int,
    row: List[str],
    mapping: Dict[str, int],
    header_conf: float,
) -> RecordStatus:
    warnings: List[str] = []

    def get(field: str) -> str:
        if field not in mapping:
            return ""
        i = mapping[field]
        if i < 0 or i >= len(row):
            return ""
        return str(row[i])

    raw_brand = get("brand")
    raw_model = get("model")
    raw_plate = get("plate")
    raw_vin = get("vin")
    raw_year = get("year")
    raw_val = get("value_mxn")
    raw_use = get("use")

    brand = normalize_brand(raw_brand)
    plate = normalize_plate(raw_plate)
    vin = normalize_vin(raw_vin)

    if not brand and not plate and not vin:
        return RecordStatus(
            row_index=global_row,
            data=None,
            status="rejected",
            warnings=["no_identifier"],
            confidence=0.1,
        )

    model = normalize_model(raw_model) or ""
    year, yw = parse_year(raw_year)
    warnings.extend(yw)
    value_mxn, vw = parse_value_mxn(raw_val)
    warnings.extend(vw)
    use = normalize_use(raw_use)

    if not brand or not model or year is None:
        return RecordStatus(
            row_index=global_row,
            data=None,
            status="rejected",
            warnings=list(
                dict.fromkeys(
                    warnings
                    + [
                        "rejected_incomplete_record",
                    ]
                )
            ),
            confidence=0.12,
        )

    if vin and len(vin) != 17:
        warnings.append("vin_length_not_17")

    if not vin:
        warnings.append("missing_vin")

    try:
        data = CanonicalVehicleData(
            vin=vin,
            plate=plate,
            brand=brand,
            model=model,
            year=year,
            value_mxn=value_mxn,
            use=use,
        )
    except ValidationError:
        return RecordStatus(
            row_index=global_row,
            data=None,
            status="rejected",
            warnings=warnings + ["pydantic_validation_failed"],
            confidence=0.1,
        )

    has_vin = bool(data.vin and len(data.vin) == 17)
    conf = _record_confidence(header_conf, warnings, has_vin)
    # classify status from warnings / conversions
    norm_warnings = [w for w in warnings if w not in ("year_out_of_range", "year_unparseable")]
    if any(
        w
        in (
            "usd_converted_to_mxn",
            "missing_vin",
            "vin_length_not_17",
            "year_two_digit_inferred",
            "year_from_date_cell",
            "value_unparseable",
        )
        for w in norm_warnings
    ):
        status = cast(Literal["warning"], "warning")
    else:
        status = cast(Literal["valid"], "valid")

    return RecordStatus(
        row_index=global_row,
        data=data,
        status=status,
        warnings=sorted(set(norm_warnings)),
        confidence=conf,
    )


def summarize(records: List[RecordStatus]) -> ExtractSummary:
    v = w = r = 0
    for rec in records:
        if rec.status == "valid":
            v += 1
        elif rec.status == "warning":
            w += 1
        else:
            r += 1
    return ExtractSummary(total_rows=len(records), valid=v, warning=w, rejected=r)


def extract_from_bytes(filename: str, data: bytes) -> Union[ExtractSuccessResponse, Tuple[str, str]]:
    stripped = data.strip()
    if not stripped:
        return ("empty_file", "Uploaded file is empty.")

    ext = ""
    if "." in filename:
        ext = filename.rsplit(".", 1)[-1].lower()

    try:
        if ext == "xlsx" or is_xlsx(data):
            all_rows = read_rows_xlsx(data)
        else:
            all_rows = read_rows_csv(data)
    except Exception as e:
        return ("parse_error", f"Could not parse file: {e!s}")

    if not all_rows:
        return ("no_rows", "No rows found in file.")

    segments = split_csv_segments(all_rows)
    all_records: List[RecordStatus] = []
    header_results: List[HeaderDetectionResult] = []

    for base_line, seg in segments:
        if not seg:
            continue
        h_idx, mapping, h_conf, method = detect_header(seg)
        valid_map = _sanitize_mapping(seg, mapping)
        if len(valid_map) < 3:
            fb = detect_header_fallback(seg)
            if fb:
                h_idx, valid_map, h_conf = fb[0], _sanitize_mapping(seg, fb[1]), fb[2]
                method = "fallback"

        hdr = HeaderDetectionResult(
            row_index=base_line + h_idx,
            method="llm" if method == "llm" else "fallback",
            confidence=float(min(1.0, max(0.0, h_conf))),
        )
        header_results.append(hdr)

        data_start = h_idx + 1
        for r_i in range(data_start, len(seg)):
            row = seg[r_i]
            if not _row_nonempty(row):
                continue
            sc, mp = score_header_row([str(c) for c in row])
            if sc >= 4 and len(mp) >= 4:
                continue

            global_row = base_line + r_i
            all_records.append(build_record(global_row, list(row), valid_map, hdr.confidence))

    if not all_records:
        return ("no_data_rows", "No data rows could be extracted after header detection.")

    summary = summarize(all_records)
    if len(header_results) == 1:
        hd: Union[HeaderDetectionResult, List[HeaderDetectionResult]] = header_results[0]
    else:
        hd = header_results

    return ExtractSuccessResponse(header_detection=hd, records=all_records, summary=summary)
