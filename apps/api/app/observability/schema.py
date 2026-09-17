from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class UsageItem(BaseModel):
    date: date
    feature: str
    calls: int
    inputTokens: int
    outputTokens: int
    estimatedCostUsd: Decimal
    p95LatencyMs: int
    errors: int
    retries: int
    duplicateCalls: int
    excessiveRetryRequests: int
    budgetExceeded: bool


class UsageResponse(BaseModel):
    startDate: date
    endDate: date
    items: list[UsageItem]
    alerts: list[dict]


class QualityResponse(BaseModel):
    scenario: str
    placeExistenceRate: float
    sourceAttributionRate: float
    requiredFieldRate: float
    scheduleConflictRate: float
    evidenceClass: str
    unsupportedCoreStatements: list[str]
    requiredFields: dict[str, bool]
    missingContentIds: list[str]
    invalidEvidenceIds: list[str]
