"""기회 카드 목록/필터 엔드포인트 (`docs/spec/api-contract.md` 1장, TTJ023).

`trends/router.py`(TTJ017)와 동일 패턴 — 로그인만 확인(`CurrentUser`), `org_id` 격리 없음
(`OPPORTUNITY_CARD`도 `METRIC_SNAPSHOT`·`REGION`과 마찬가지로 전 회사 공용 데이터,
`team-conventions.md` 4장). **읽기 전용** — `service.py::list_cards()`는 재계산하지 않는다
(TTJ022가 채운 캐시를 조회만 함, `data-model.md` 4.3 결정).

`POST /api/opportunities/{id}/read`(TTJ025)가 2026-08-29 에 추가됐다 — 목록과 달리
**상태를 바꾸는** 유일한 요청이다. `POST /api/opportunities/{id}/to-proposal`(TTJ024,
2026-09-01)도 같은 이유로 조회가 아니지만, DB 를 바꾸지는 않는다(읽기 전용 변환) —
`service.build_proposal_conditions()` 참고.
"""

import uuid

from fastapi import APIRouter, Query, status

from app.auth.deps import CurrentUser, DbSession
from app.opportunities import service
from app.opportunities.schema import OpportunityListResponse, ToProposalResponse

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
            user_id=ctx.user.id,
        )
    )


@opportunities_router.post("/{card_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_read(card_id: uuid.UUID, ctx: CurrentUser, db: DbSession) -> None:
    """읽음 처리 (TTJ025, `api-contract.md` — `204 No Content`).

    **`{card_id}`는 알림 id 가 아니라 기회 카드 id 다** — `screen-design.md` S1 이 알림
    목록을 `GET /api/opportunities?unreadOnly=true`(카드 목록)로 그리므로 프론트가 손에
    쥔 id 는 카드 id 뿐이다. 카드와 그 카드의 미읽음 알림이 함께 읽음 처리된다
    (`service.mark_card_read()`).

    `card_id`가 UUID 형식이 아니면 FastAPI 가 `400 VALIDATION_FAILED`(공통 핸들러),
    형식은 맞지만 없는 카드면 `404 NOT_FOUND`. 이미 읽은 카드도 `204`(멱등).
    """
    service.mark_card_read(db, card_id, ctx.org_id, ctx.user.id)


@opportunities_router.post("/{card_id}/to-proposal", response_model=ToProposalResponse)
def to_proposal(card_id: uuid.UUID, ctx: CurrentUser, db: DbSession) -> ToProposalResponse:
    """"이 아이디어로 상품 만들기" (TTJ024, `api-contract.md`). 기회 카드 근거를
    `POST /api/proposals`가 받는 사전 채움 `conditions` 객체로 변환한다.

    **팀원1 몫만** — `app/proposals/`(팀원2 소유)는 건드리지 않는다. 이 응답은
    `sourceCardId`를 `conditions`와 별도 필드로 노출할 뿐, `POST /api/proposals`가
    그 값을 어떻게 받을지는 정하지 않았다(`service.build_proposal_conditions()`
    독스트링 "완료 기준을 충족시키는 법" 참고).

    없는 카드 id → `404 NOT_FOUND`, UUID 형식이 아님 → `400 VALIDATION_FAILED`
    (`POST /{id}/read`와 같은 원칙), 미로그인 → `401 UNAUTHENTICATED`.
    """
    return ToProposalResponse(**service.build_proposal_conditions(db, card_id))
