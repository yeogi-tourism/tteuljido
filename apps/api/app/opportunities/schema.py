"""요청·응답 스키마 (`docs/spec/api-contract.md` 1장, TTJ023·TTJ024·TTJ025).

`GET /api/opportunities`(TTJ023) · `POST /api/opportunities/{id}/read`(TTJ025, 요청
본문도 응답 본문도 없어 `204 No Content` — 여기 모델 없음) · `POST /api/opportunities/
{id}/to-proposal`(TTJ024, 아래 `ToProposalResponse`)를 다룬다.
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


# ================================================================== TTJ024 (to-proposal)


class PeriodOut(BaseModel):
    nights: int
    days: int


class ConditionsOut(BaseModel):
    """`api-contract.md` 2장 `conditions` 스키마와 동일 shape (TTJ034 `parse` 응답과 필드가 같다).

    카드에는 대응 정보가 없는 필드(`period`·`target`)는 `null` + `unresolvedFields`에
    나열한다 — TTJ035 "불명확 필드는 null + unresolvedFields, 추론으로 채우지 않는다"
    원칙을 그대로 따랐다(`functional-spec.md` 853줄). `theme`은 F-O2(테마) 카드만 값이
    있고(`[card.theme]`), F-O3(분산) 카드는 `[]` — 이 경우는 "몰라서 비움"이 아니라
    "이 카드엔 테마 개념 자체가 없음"(`data-model.md` OPPORTUNITY_CARD.theme 주석)이라
    `unresolvedFields`엔 넣지 않는다("확인 못 했어요" 경고를 보여줄 대상이 없어서).

    `mustInclude`/`mustExclude`는 항상 `[]` — 카드의 `evidencePlaces`를 여기로 옮기지
    않는다. 근거: (1) 최대 15곳(`THEME_EVIDENCE_LIMIT`)에 달하는 근거 장소 전부를
    "필수 포함"으로 강제하면 실제 코스 길이(5~8곳, `screen-design.md` S5)를 훨씬 넘어서고,
    (2) 근거 장소의 최대 75%가 `place_id` 미매칭(TTJ009·013)이라 TTJ028의 완료 기준
    ("필수 조건을 어긴 장소가 결과에 없음 — SQL 조인 제약으로 보장")을 만족시킬 방법이
    없다 — 매칭 안 된 이름을 강제 조건으로 넣으면 지킬 수도, 어긴 걸 검출할 수도 없는
    조건이 생긴다. 대신 근거는 `sourceCardId`(FK, `data-model.md` PROPOSAL.source_card_id)
    로 유지한다 — "완료 기준: 선제형 근거가 최종 상품에도 유지된다"는 이 링크로
    충족시키는 설계다(상세는 `functional-spec.md` F-O4 "TTJ024 구현" 절).
    """

    regionCode: str
    period: PeriodOut | None
    theme: list[str]
    target: str | None
    mustInclude: list[str]
    mustExclude: list[str]
    unresolvedFields: list[str]


class SourceCardOut(BaseModel):
    """`to-proposal` 응답에만 있는 부가 정보 — `screen-design.md` S4 "기회 카드 경유 진입"
    배너("춘천시 웰니스 기회 카드에서 시작 — 근거 3건 유지됨")를 프론트가 별도 조회 없이
    바로 그릴 수 있게 한다. `conditions`와 분리한 이유: `conditions`는 팀원2가 그대로
    `POST /api/proposals`에 실어 보낼 요청 바디이고, 이 블록은 화면 표시 전용 참고정보라
    같은 객체에 섞으면 어느 필드가 요청 스키마인지 불명확해진다.
    """

    regionName: str
    theme: str | None
    productFormat: str
    reason: str
    evidencePlaceCount: int
    evidencePlaces: list[OpportunityPlaceOut]


class ToProposalResponse(BaseModel):
    """`POST /api/opportunities/{id}/to-proposal` 응답. TTJ024.

    **`sourceCardId`는 이번 세션(팀원1 몫)이 만드는 선까지만이다** — `POST
    /api/proposals`(팀원2 소유, `app/proposals/router.py` 여전히 빈 파일)가 이 값을 요청
    바디 어느 필드로 받을지(`conditions` 안에 얹을지, 별도 최상위 필드로 받을지)는 정하지
    않았다. **팀원2 확인 필요** — `docs/checklist-team1.md` TTJ024 절 참고.
    """

    sourceCardId: str
    conditions: ConditionsOut
    sourceCard: SourceCardOut
