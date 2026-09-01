"""요청·응답 스키마 (`docs/spec/api-contract.md` 1장, TTJ023·TTJ025).

`GET /api/opportunities`(TTJ023)와 `POST /api/opportunities/{id}/read`(TTJ025)를 다룬다 —
후자는 요청 본문도 응답 본문도 없어서(`204 No Content`) 여기 모델이 없다.
`POST /api/opportunities/{id}/to-proposal`(TTJ024)은 아직 범위 밖.
"""

from pydantic import BaseModel


class NotificationOut(BaseModel):
    """그 카드에서 가장 최근에 발생한 알림 1건 (TTJ025). 알림이 없으면 카드의 이 필드가 `null`.

    별도 알림 목록 엔드포인트는 만들지 않는다는 정본 결정(`api-contract.md`: "알림 =
    미읽음 기회 카드이므로 리소스가 같다")을 유지하되, `screen-design.md` S1 알림 줄이
    "새 기회"와 "점수가 크게 바뀐 기존 기회"를 구분해 보여줄 수 있도록 사유만 얹었다.
    미읽음 여부는 카드의 `read` 필드가 그대로 답한다(중복 필드를 두지 않는다).
    """

    reason: str  # new_card(그 조건의 카드가 처음 생김) | score_changed(F-O4 ±10 이상 변동)
    createdAt: str
    scoreDelta: float | None  # reason == "new_card" 면 null(비교 대상이 없다)


class OpportunityPlaceOut(BaseModel):
    """카드 근거 장소 1건. `OPPORTUNITY_PLACE` 컬럼을 거의 그대로 옮긴다.

    `placeId`는 `PLACE` 매칭 성공 시에만 값이 있다(TTJ009·013 실측: 매칭 상한 최대 75%) —
    `null`이어도 `name`은 항상 있어 화면에 표시할 수 있다(`models.py::OpportunityPlace`
    클래스독스트링 "place_id는 nullable" 절 그대로).
    """

    placeId: str | None
    name: str
    role: str  # 중심 관광지 | 연관 관광지
    sourceApi: str | None
    rank: int | None


class OpportunityCardOut(BaseModel):
    """`OPPORTUNITY_CARD` 1행 → 카드 1장. `api-contract.md` `/api/opportunities` 응답 예시와

    거의 1:1(TTJ022가 "2026-08-28 갱신" 각주에서 이미 예고한 대로) — `regionName`·
    `computedAt`·`pitch`/`pitchStatus`만 정본 예시에 없던 추가분이다(각 필드 주석 참고).
    """

    id: str
    regionCode: str
    regionName: str  # 정본 예시엔 없던 추가 — reason 문장 안에도 있지만(TTJ022 "춘천시 —…")
    # 별도 필드로 노출해야 프론트가 문자열 파싱 없이 지역명을 쓸 수 있다
    theme: str | None
    productFormat: str
    score: float
    reason: str
    evidencePlaces: list[OpportunityPlaceOut]
    reviewBy: str
    read: bool
    computedAt: str  # 정본 예시엔 없던 추가 — "최신 카드" 정렬·구분(TTJ023 완료 기준)의 근거

    # 정본에 없던 확장 (TTJ022가 컬럼만 만들어 두고 노출 여부는 TTJ023 몫으로 남김,
    # api-contract.md 해당 절). pitchStatus != "ok" 면 pitch 는 항상 null —
    # "참고용 LLM 설명"과 "검증된 reason"을 프론트가 구분해서 쓰라는 TTJ022 의도를 그대로 전달
    pitch: str | None
    pitchStatus: str | None

    # TTJ025 추가 — 이 카드에서 마지막으로 발생한 알림(없으면 null). 위 `read`가 미읽음
    # 여부이고, 이 필드는 "왜 알림이 났는가"다.
    notification: NotificationOut | None


class OpportunityListResponse(BaseModel):
    cards: list[OpportunityCardOut]
