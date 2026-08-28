"""기회 카드 목록/필터 엔드포인트 (`docs/spec/api-contract.md` 1장, TTJ023).

`trends/router.py`(TTJ017)와 동일 패턴 — 로그인만 확인(`CurrentUser`), `org_id` 격리 없음
(`OPPORTUNITY_CARD`도 `METRIC_SNAPSHOT`·`REGION`과 마찬가지로 전 회사 공용 데이터,
`team-conventions.md` 4장). **읽기 전용** — `service.py::list_cards()`는 재계산하지 않는다
(TTJ022가 채운 캐시를 조회만 함, `data-model.md` 4.3 결정).

`POST /api/opportunities/{id}/read`(TTJ025)·`POST /api/opportunities/{id}/to-proposal`
(TTJ024)은 이번 세션 범위 밖 — 계속 없다.
"""

from fastapi import APIRouter, Query

from app.auth.deps import CurrentUser, DbSession
from app.opportunities import service
from app.opportunities.schema import OpportunityListResponse

opportunities_router = APIRouter(tags=["opportunities"])


@opportunities_router.get("", response_model=OpportunityListResponse)
def list_opportunities(
    ctx: CurrentUser,
    db: DbSession,
    region_code: str | None = Query(None, alias="regionCode", description="법정동 시군구 5자리"),
    theme: str | None = Query(None, description="예: 웰니스·무장애·캠핑·걷기·반려동물"),
    format: str | None = Query(
        None, alias="format", description="체류시간 연장형 | 방문 분산형"
    ),
    min_score: float | None = Query(None, alias="minScore", ge=0, le=100),
    unread_only: bool = Query(False, alias="unreadOnly"),
    sort_by: str = Query(
        service.SORT_SCORE, alias="sortBy", description="score(기본, 높은 점수순) | reviewBy(임박순)"
    ),
) -> OpportunityListResponse:
    return OpportunityListResponse(
        **service.list_cards(
            db,
            region_code=region_code,
            theme=theme,
            product_format=format,
            min_score=min_score,
            unread_only=unread_only,
            sort_by=sort_by,
        )
    )
