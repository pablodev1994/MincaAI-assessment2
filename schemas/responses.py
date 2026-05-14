"""HTTP response models for POST /extract."""

from typing import List, Literal, Optional, Union

from pydantic import BaseModel, Field

from schemas.canonical_vehicle import CanonicalVehicleData


class HeaderDetectionResult(BaseModel):
    row_index: int = Field(..., description="1-based row index of the header in the file segment.")
    method: Literal["llm", "fallback"] = Field(...)
    confidence: float = Field(..., ge=0.0, le=1.0)


class RecordStatus(BaseModel):
    row_index: int
    data: Optional[CanonicalVehicleData] = Field(
        None,
        description="Populated when a canonical record could be built; null when rejected.",
    )
    status: Literal["valid", "warning", "rejected"]
    warnings: List[str] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)


class ExtractSummary(BaseModel):
    total_rows: int
    valid: int
    warning: int
    rejected: int


class ExtractSuccessResponse(BaseModel):
    header_detection: Union[HeaderDetectionResult, List[HeaderDetectionResult]]
    records: List[RecordStatus]
    summary: ExtractSummary


class ExtractErrorDetail(BaseModel):
    error: str
    detail: Optional[str] = None

