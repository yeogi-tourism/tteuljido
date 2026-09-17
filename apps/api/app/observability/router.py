from datetime import date, timedelta

from fastapi import APIRouter, Query

from app.auth.deps import CurrentAdmin, DbSession
from app.observability.schema import UsageResponse
from app.observability.service import usage_summary
from app.shared.exceptions import ValidationFailed

observability_router = APIRouter()


@observability_router.get("/usage", response_model=UsageResponse)
def get_usage(
    ctx: CurrentAdmin,
    db: DbSession,
    start_date: date = Query(default_factory=lambda: date.today() - timedelta(days=6), alias="startDate"),
    end_date: date = Query(default_factory=date.today, alias="endDate"),
) -> UsageResponse:
    if start_date > end_date:
        raise ValidationFailed("startDate는 endDate보다 늦을 수 없습니다.", field="startDate")
    if (end_date - start_date).days >= 366:
        raise ValidationFailed("사용량 조회 기간은 366일 이하여야 합니다.", field="startDate")
    return UsageResponse.model_validate(usage_summary(db, ctx.org_id, start_date, end_date))
