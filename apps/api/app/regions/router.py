"""지역 마스터 엔드포인트 (`api-contract.md` 1장, TTJ002).

로그인만 확인한다(`CurrentUser`). `REGION`은 회사 소유가 아니라 전 회사 공용 데이터라
`org_id` 격리를 걸지 않는다(`team-conventions.md` 4장).
"""

from fastapi import APIRouter

from app.auth.deps import CurrentUser, DbSession
from app.regions import service
from app.regions.schema import RegionListResponse

regions_router = APIRouter(tags=["regions"])


@regions_router.get("", response_model=RegionListResponse)
def list_regions(ctx: CurrentUser, db: DbSession) -> RegionListResponse:
    return RegionListResponse(regions=service.list_regions(db))
