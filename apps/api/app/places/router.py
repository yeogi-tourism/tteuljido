"""코스 편집에서 사용하는 실제 장소 검색 API."""

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.auth.deps import CurrentUser, DbSession
from app.places.models import Place, PlaceTheme
from app.places.matching import normalize
from app.proposals.course_editing import search_place_options
from app.proposals.schema import (
    Conditions,
    PlaceSearchResponse,
    ThemeAvailability,
    ThemeAvailabilityResponse,
)
from app.regions.models import Region
from app.shared.exceptions import NotFound

places_router = APIRouter(tags=["places"])

# ConditionForm.tsx 의 ALLOWED_THEMES 와 순서·구성 그대로 — 무장애·반려동물처럼
# 하드 필터로 검증되는 것부터 웰니스·걷기·캠핑처럼 재랭킹 가중치로만 반영되는 것까지
# 전부 포함한다. 음식·체험·역사는 테마 선택지가 아니라 체크박스/미노출 영역이라 뺐다.
_SELECTABLE_THEMES = ["웰니스", "반려동물", "무장애", "걷기", "캠핑"]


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


@places_router.get("/theme-availability", response_model=ThemeAvailabilityResponse)
def theme_availability(
    ctx: CurrentUser,
    db: DbSession,
    regionCode: str = Query(min_length=5, max_length=5, pattern=r"^\d{5}$"),
) -> ThemeAvailabilityResponse:
    """이 지역에서 실제 근거로 쓸 수 있는 장소가 있는 테마만 프론트가 고를 수 있게 한다.

    `count`는 `PLACE_THEME.verified=true`이고 실제 `PLACE`에 연결된(place_id NOT NULL)
    행만 센다 — A7·A8처럼 PLACE에 안 붙는 출처는 애초에 RAG 검색·상품 생성에 근거로
    못 쓰이므로 있어도 0으로 잡는 게 맞다(`PlaceTheme` 모델 docstring 참고). 상품 생성
    최소 근거 기준(`candidate_generation.py`의 7곳)과 정확히 같은 수를 보장하진
    않는다 — 무장애·반려동물만 하드 필터고 나머지 셋은 재랭킹 가중치라, 이 값은
    "최소한 이만큼은 있다"는 하한선이지 "이러면 반드시 성공한다"는 보장은 아니다.
    """
    del ctx
    region = db.scalar(select(Region).where(Region.ldong_code == regionCode))
    if region is None:
        raise NotFound("찾을 수 없는 지역입니다.")
    rows = db.execute(
        select(PlaceTheme.theme, func.count(func.distinct(PlaceTheme.place_id)))
        .where(
            PlaceTheme.region_id == region.id,
            PlaceTheme.verified.is_(True),
            PlaceTheme.place_id.is_not(None),
            PlaceTheme.theme.in_(_SELECTABLE_THEMES),
        )
        .group_by(PlaceTheme.theme)
    ).all()
    counts = {theme: count for theme, count in rows}
    # 캠핑(A7)·걷기(A8)는 PLACE와 다른 원천 ID를 써 place_id가 비어 있다.
    # 지역과 정규화한 장소명이 일치하는 검증 테마도 선택지 개수에 포함한다.
    place_names = {
        normalize(name)
        for name in db.scalars(select(Place.name).where(Place.region_id == region.id)).all()
    }
    matched_theme_names: dict[str, set[str]] = {theme: set() for theme in ("걷기", "캠핑")}
    for theme_row in db.scalars(
        select(PlaceTheme).where(
            PlaceTheme.region_id == region.id,
            PlaceTheme.place_id.is_(None),
            PlaceTheme.verified.is_(True),
            PlaceTheme.theme.in_(("걷기", "캠핑")),
        )
    ):
        source_name = theme_row.source_name_normalized or ""
        if source_name in place_names:
            matched_theme_names[theme_row.theme].add(source_name)
    for theme, names in matched_theme_names.items():
        counts[theme] = counts.get(theme, 0) + len(names)
    return ThemeAvailabilityResponse(
        themes=[
            ThemeAvailability(theme=theme, count=counts.get(theme, 0))
            for theme in _SELECTABLE_THEMES
        ]
    )
