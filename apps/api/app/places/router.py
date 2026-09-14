"""코스 편집에서 사용하는 실제 장소 검색 API."""

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.auth.deps import CurrentUser, DbSession
from app.proposals.course_editing import search_place_options
from app.proposals.schema import Conditions, PlaceSearchResponse
from app.regions.models import Region
from app.shared.exceptions import NotFound

places_router = APIRouter(tags=["places"])


@places_router.get("", response_model=PlaceSearchResponse)
def search_places(
    ctx: CurrentUser,
    db: DbSession,
    regionCode: str = Query(min_length=5, max_length=5, pattern=r"^\d{5}$"),
    q: str = Query(default="", max_length=100),
    category: str | None = None,
    exclude: str | None = Query(default=None, max_length=1000),
    limit: int = Query(default=20, ge=1, le=50),
) -> PlaceSearchResponse:
    # CurrentUser 의 존재 자체가 인증 경계다. 장소는 공용 마스터이고 기획 데이터는 아니다.
    del ctx
    region = db.scalar(select(Region).where(Region.ldong_code == regionCode))
    if region is None:
        raise NotFound("찾을 수 없는 지역입니다.")
    conditions = Conditions(
        ldongCode=region.ldong_code,
        regionLabel=f"{region.area_name} {region.sigungu_name}",
        nights=0,
        days=1,
    )
    return PlaceSearchResponse(
        places=search_place_options(
            db,
            conditions,
            query=q,
            category=category,
            exclude_content_ids={item for item in (exclude or "").split(",") if item},
            limit=limit,
        )
    )
