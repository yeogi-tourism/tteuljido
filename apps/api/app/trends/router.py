"""지역 현황 대시보드 엔드포인트 (`docs/spec/api-contract.md` 1장, TTJ017).

로그인만 확인한다(`CurrentUser`) — `METRIC_SNAPSHOT`은 `REGION`과 마찬가지로 회사 소유가
아니라 전 회사 공용 데이터라 `org_id` 격리를 걸지 않는다(`regions/router.py`와 동일 판단,
`team-conventions.md` 4장).
"""

from fastapi import APIRouter, Query

from app.auth.deps import CurrentUser, DbSession
from app.trends import service
from app.trends.schema import CompareResponse, TrendsResponse

trends_router = APIRouter(tags=["trends"])


@trends_router.get("", response_model=TrendsResponse)
def get_trends(
    ctx: CurrentUser,
    db: DbSession,
    region_code: str = Query(..., alias="regionCode", description="법정동 시군구 5자리"),
) -> TrendsResponse:
    return TrendsResponse(**service.get_trends(db, region_code))


@trends_router.get("/compare", response_model=CompareResponse)
def get_trends_compare(
    ctx: CurrentUser,
    db: DbSession,
    region_codes: str = Query(
        ...,
        alias="regionCodes",
        description="쉼표로 구분한 법정동 시군구 5자리, 최대 3개 (예: 51110,12720,11140)",
    ),
) -> CompareResponse:
    codes = [c.strip() for c in region_codes.split(",") if c.strip()]
    return CompareResponse(**service.compare_regions(db, codes))
