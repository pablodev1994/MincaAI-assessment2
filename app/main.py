"""FastAPI entrypoint for fleet CSV/XLSX extraction."""

from __future__ import annotations

import traceback
from typing import Union

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse

from app.extract_service import extract_from_bytes
from schemas.responses import ExtractErrorDetail, ExtractSuccessResponse

app = FastAPI(title="MincaAI Fleet Extract", version="1.0.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/extract")
async def extract(file: UploadFile = File(...)) -> Union[ExtractSuccessResponse, JSONResponse]:
    if not file.filename:
        return JSONResponse(
            status_code=400,
            content=ExtractErrorDetail(error="missing_filename", detail="No filename on upload.").model_dump(),
        )

    try:
        data = await file.read()
    except Exception as e:
        return JSONResponse(
            status_code=400,
            content=ExtractErrorDetail(
                error="read_failed", detail=str(e)
            ).model_dump(),
        )

    try:
        result = extract_from_bytes(file.filename, data)
    except Exception:
        return JSONResponse(
            status_code=422,
            content=ExtractErrorDetail(
                error="unexpected_processing_error",
                detail=traceback.format_exc(limit=3),
            ).model_dump(),
        )

    if isinstance(result, tuple):
        err_key, detail = result
        if err_key == "empty_file":
            return JSONResponse(
                status_code=400,
                content=ExtractErrorDetail(error="empty_file", detail=detail).model_dump(),
            )
        if err_key == "parse_error":
            return JSONResponse(
                status_code=422,
                content=ExtractErrorDetail(error="parse_error", detail=detail).model_dump(),
            )
        if err_key == "no_rows":
            return JSONResponse(
                status_code=422,
                content=ExtractErrorDetail(error="no_rows", detail=detail).model_dump(),
            )
        if err_key == "no_data_rows":
            return JSONResponse(
                status_code=422,
                content=ExtractErrorDetail(error="no_data_rows", detail=detail).model_dump(),
            )
        return JSONResponse(
            status_code=422,
            content=ExtractErrorDetail(error=err_key, detail=detail).model_dump(),
        )

    return result
