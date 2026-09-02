"""근거 패키지 조립 — **팀원1↔팀원2의 유일한 창구** (`functional-spec.md` F-R6, TTJ031).

팀원2는 이 파일의 함수만 부른다. 청킹·임베딩·검색·리랭킹은 몰라도 된다.

    from app.rag.evidence import build_evidence_package
    package = build_evidence_package(db, EvidenceRequest(regionCode="46720", barrierFree=True))

**구현보다 시그니처가 먼저다** (`checklist-team1.md` 3장). 실검색(P6)이 끝나기 전에도
팀원2가 TTJ034~042 를 끝까지 만들 수 있도록, 아래 `build_mock_evidence_package` 가
같은 타입의 진짜같은 데이터를 돌려준다. 팀원2는 처음부터 `build_evidence_package` 를
호출하면 되고, P6 완료 시 **호출부 수정 없이** 실데이터로 바뀐다.

왜 이 경계가 중요한가: 팀원2가 공공API나 `PLACE` 테이블을 직접 만지기 시작하면
"LLM 생성 장소 금지"(TTJ032, TTJ058)를 보장할 수 없다. 생성에 쓸 수 있는 장소는
**이 함수가 돌려준 것뿐**이라는 규칙이 곧 심사기준 '데이터 활용 적절성'의 근거다.
"""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.rag.schema import (
    EvidencePackage,
    EvidencePlace,
    EvidenceRequest,
    EvidenceUnavailable,
)
from app.shared.evidence_schema import Evidence

__all__ = [
    "build_evidence_package",
    "get_replacement_candidates",
    "build_mock_evidence_package",
]


# ---------------------------------------------------------------------------
# 계약 (팀원2가 부르는 것)
# ---------------------------------------------------------------------------


def build_evidence_package(
    db: Session,
    request: EvidenceRequest,
) -> EvidencePackage | EvidenceUnavailable:
    """조건에 맞는 장소를 찾아 근거 패키지로 조립한다. **상품 생성의 유일한 입력.**

    처리 순서 (`functional-spec.md` F-R3 → F-R4 → F-R5 → F-R6):

    1. **필수 조건으로 후보 제한** — 지역·반려동물·무장애·언어를 SQL `WHERE` 로 배제.
       위반 장소는 결과에 절대 포함되지 않는다 (TTJ028 완료 조건)
    2. **하이브리드 검색** — 키워드(FTS) + 벡터 유사도를 RRF 결합 (F-R4)
    3. **리랭킹** — 조건적합도·테마적합도·연결성·데이터충족도 가중합 (F-R5)
    4. **패키지 조립** — 같은 장소의 여러 청크는 요약 병합, 토큰 예산 초과 시
       `rerankScore` 하위부터 제거 (F-R6)

    Returns:
        `EvidencePackage` — 후보가 1건 이상일 때.
        `EvidenceUnavailable` — 후보가 0건일 때. **빈 패키지를 주지 않는다** —
        빈 패키지를 받은 LLM은 장소를 지어내기 때문이다.

    Note:
        호출자는 반환 타입을 **반드시 분기**해야 한다. `EvidenceUnavailable` 을
        받으면 생성을 중단하고 사용자에게 조건 완화를 안내한다 (F-P1 `unresolvedFields` 와 별개).

    Warning:
        ⚠️ **3단계(`search.py::rerank`)가 `RERANK_LOG` 행을 `db.add()`+`db.flush()`
        까지만 하고 커밋하지 않는다** — 요청 하나의 트랜잭션 경계를 그 함수가 임의로
        끊지 않기 위해서다. 이 함수는 읽기 전용 흐름이라 **호출부가 아무것도 커밋하지
        않으면 세션이 닫힐 때 그 로그가 조용히 롤백된다** — 에러도 안 난다. 그러면
        F-R5 완료 조건("결과 순서와 각 항목 점수를 평가 로그로 저장", TTJ061 입력)이
        실질적으로 무효가 된다. 이 함수를 구현할 때(TTJ031) **로그 커밋 책임을 어디에
        둘지 반드시 정할 것** — 호출부가 커밋하게 하거나, 감사 로그이므로 별도 세션에
        서 독립 커밋하거나 둘 중 하나다.
    """
    raise NotImplementedError(
        "P6 에서 구현한다. 그전까지 팀원2는 build_mock_evidence_package 를 쓴다 "
        "— 단, 호출부는 이 함수 기준으로 작성해 두면 교체 시 수정이 없다."
    )


def get_replacement_candidates(
    db: Session,
    place_id: str,
    request: EvidenceRequest,
    limit: int = 5,
) -> list[EvidencePlace]:
    """코스 편집 시 교체 후보를 돌려준다 (`functional-spec.md` F-E1, TTJ045).

    규칙은 F-E1 그대로다 — **같은 `category`** 의 장소만, 같은 지역,
    `rerankScore` 상위 `limit` 개, 현재 코스에 이미 있는 장소는 제외
    (`request.excludePlaceIds`).

    교체 후보에도 근거·확인사항이 붙는다 (TTJ045 완료 조건) — 그래서 반환 타입이
    `EvidencePlace` 다. 교체했더니 근거가 사라지는 일이 없어야 한다.

    Args:
        place_id: 교체 대상 장소. 이 장소의 `category` 가 후보의 조건이 된다.
    """
    raise NotImplementedError("P6 에서 구현한다.")


# ---------------------------------------------------------------------------
# Mock (P6 완료 전까지 팀원2가 쓰는 것)
# ---------------------------------------------------------------------------

_MOCK_FETCHED_AT = datetime(2026, 8, 16, 9, 0, 0, tzinfo=timezone.utc)


def build_mock_evidence_package(request: EvidenceRequest) -> EvidencePackage:
    """실검색 없이 같은 타입의 데이터를 돌려준다. **DB 를 건드리지 않는다.**

    실데이터에서 실제로 마주칠 상황을 일부러 섞어놨다 — 이걸로 개발하면
    P6 교체 시점에 놀랄 일이 줄어든다:

    - `constraints` 가 빈 장소와 있는 장소 (TTJ048 '확인 필요' 렌더링 확인용)
    - `concentrationRisk` 가 `None` 인 장소 (**0 과 다르게 처리해야 함** — R4)
    - `isCentralPlace` / `isDispersionCandidate` 가 갈리는 장소 (F-P2 세 안의 선택 규칙 확인용)
    - 카테고리 혼합 (F-P3 슬롯 배치 규칙 확인용 — 숙박은 저녁, 음식점은 오전 금지)
    """
    places = [
        EvidencePlace(
            contentId="126508",
            name="죽녹원",
            category="관광지",
            summary="대나무 숲 산책로. 완만한 경사와 데크길이 있어 이동이 비교적 편하다.",
            themes=["걷기", "무장애"],
            lat=35.3253,
            lng=127.1503,
            sourceApi="국문 관광정보",
            fetchedAt=_MOCK_FETCHED_AT,
            constraints=[],
            rerankScore=0.91,
            dataCompleteness=0.95,
            isCentralPlace=True,
            isDispersionCandidate=False,
            concentrationRisk=1.62,  # 집중률 높음 → 방문 분산형에서는 1곳 제한 대상
            evidences=[
                Evidence(
                    evidenceId="ev-mock-001",
                    sourceApi="국문 관광정보",
                    fetchedAt=_MOCK_FETCHED_AT,
                ),
                Evidence(
                    evidenceId="ev-mock-002",
                    sourceApi="관광지 집중률 방문자 추이 예측 정보",
                    fetchedAt=_MOCK_FETCHED_AT,
                    note="예측값 — 실제 방문자 수와 다를 수 있음",
                ),
            ],
        ),
        EvidencePlace(
            contentId="2733967",
            name="섬진강 기차마을",
            category="관광지",
            summary="증기기관차 체험과 장미공원. 주차장에서 매표소까지 무장애 동선이 확보돼 있다.",
            themes=["무장애"],
            lat=35.2820,
            lng=127.2921,
            sourceApi="무장애 여행 정보",
            fetchedAt=_MOCK_FETCHED_AT,
            constraints=["운영시간 미확인 — 담당자 확인 필요"],
            rerankScore=0.84,
            dataCompleteness=0.78,
            isCentralPlace=True,
            isDispersionCandidate=False,
            concentrationRisk=1.10,
            evidences=[
                Evidence(
                    evidenceId="ev-mock-003",
                    sourceApi="무장애 여행 정보",
                    fetchedAt=_MOCK_FETCHED_AT,
                    note="무장애 등급 세부 항목은 미제공",
                ),
            ],
        ),
        EvidencePlace(
            contentId="2612345",
            name="곡성 침실습지",
            category="관광지",
            summary="섬진강변 습지 생태 탐방로. 방문객이 적어 혼잡도가 낮다.",
            themes=["걷기"],
            lat=35.2447,
            lng=127.2698,
            sourceApi="국문 관광정보",
            fetchedAt=_MOCK_FETCHED_AT,
            constraints=["무장애 여부 미확인", "반려동물 동반 가능 여부 미확인"],
            rerankScore=0.67,
            dataCompleteness=0.52,
            isCentralPlace=False,
            isDispersionCandidate=True,  # 방문 분산형이 우선 선택
            concentrationRisk=None,  # 집중률 데이터 없음 — 0 이 아니다 (R4)
            evidences=[
                Evidence(
                    evidenceId="ev-mock-004",
                    sourceApi="국문 관광정보",
                    fetchedAt=_MOCK_FETCHED_AT,
                    note="집중률 예측 데이터 없음 — 혼잡도 판단 불가",
                ),
            ],
        ),
        EvidencePlace(
            contentId="2598765",
            name="곡성 한옥마을 스테이",
            category="숙박",
            summary="한옥 독채 숙소. 마당이 있어 반려동물 동반이 가능하다.",
            themes=["반려동물"],
            lat=35.2801,
            lng=127.2915,
            sourceApi="반려동물 동반여행 서비스",
            fetchedAt=_MOCK_FETCHED_AT,
            constraints=["동반 가능 체중 제한 미확인"],
            rerankScore=0.73,
            dataCompleteness=0.66,
            isCentralPlace=False,
            isDispersionCandidate=False,
            concentrationRisk=None,
            evidences=[
                Evidence(
                    evidenceId="ev-mock-005",
                    sourceApi="반려동물 동반여행 서비스",
                    fetchedAt=_MOCK_FETCHED_AT,
                ),
            ],
        ),
        EvidencePlace(
            contentId="2587654",
            name="섬진강 재첩국집",
            category="음식점",
            summary="섬진강 재첩을 쓰는 향토 음식점.",
            themes=[],
            lat=35.2786,
            lng=127.2880,
            sourceApi="국문 관광정보",
            fetchedAt=_MOCK_FETCHED_AT,
            constraints=["휴무일 미확인", "가격 정보 없음"],
            rerankScore=0.58,
            dataCompleteness=0.41,
            isCentralPlace=False,
            isDispersionCandidate=True,
            concentrationRisk=None,
            evidences=[
                Evidence(
                    evidenceId="ev-mock-006",
                    sourceApi="국문 관광정보",
                    fetchedAt=_MOCK_FETCHED_AT,
                    note="영업 정보 미확인 — 방문 전 확인 필요",
                ),
            ],
        ),
    ]

    # 실함수와 동일하게 필수 조건을 적용한다 — mock 이라고 느슨하면
    # 팀원2가 "무장애만 요청했는데 아닌 곳이 온다"를 P6 에서야 발견하게 된다.
    if request.barrierFree:
        places = [p for p in places if "무장애" in p.themes]
    if request.petAllowed:
        places = [p for p in places if "반려동물" in p.themes]
    if request.excludePlaceIds:
        places = [p for p in places if p.contentId not in request.excludePlaceIds]

    total = len(places)
    places = sorted(places, key=lambda p: p.rerankScore, reverse=True)[: request.limit]

    return EvidencePackage(
        places=places,
        evidenceIds=[e.evidenceId for p in places for e in p.evidences],
        totalCandidates=total,
        truncated=total > len(places),
        estimatedTokens=len(places) * 120,  # 실제 토큰 계산은 P6 에서
    )
