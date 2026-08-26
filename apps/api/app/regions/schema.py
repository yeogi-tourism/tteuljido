"""요청·응답 스키마 (`api-contract.md` 1장, TTJ002)."""

from pydantic import BaseModel


class RegionOut(BaseModel):
    ldongCode: str
    areaName: str
    sigunguName: str


class RegionListResponse(BaseModel):
    regions: list[RegionOut]
