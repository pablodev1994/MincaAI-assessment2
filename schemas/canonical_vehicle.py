"""Canonical vehicle fields returned in each record's `data` object."""

from typing import Optional

from pydantic import BaseModel, Field, field_validator


class CanonicalVehicleData(BaseModel):
    """Seven canonical fields from the take-home brief."""

    vin: Optional[str] = Field(
        None, description="17-char VIN, uppercase, no spaces. May be missing."
    )
    plate: Optional[str] = Field(
        None, description="License plate, uppercase, no spaces. May be missing."
    )
    brand: str = Field(..., description='e.g. "TOYOTA", "NISSAN". Uppercase.')
    model: str = Field(..., description='e.g. "HILUX", "VERSA". Free text, trimmed.')
    year: int = Field(..., description="4-digit year. Reject anything outside 1980–2027.")
    value_mxn: Optional[float] = Field(
        None,
        description="Insured value in MXN. Convert from USD at 17.5 MXN/USD if needed and flag the conversion.",
    )
    use: Optional[str] = Field(
        None, description='e.g. "PARTICULAR", "CARGA", "PASAJEROS".'
    )

    @field_validator("year")
    @classmethod
    def _validate_year(cls, v: int) -> int:
        if v < 1980 or v > 2027:
            raise ValueError(f"year out of range: {v}")
        return v
