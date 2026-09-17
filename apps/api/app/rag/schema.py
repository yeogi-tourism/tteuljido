"""RAG 근거 패키지 스키마 — **팀원1↔팀원2 계약** (`functional-spec.md` F-R6, TTJ031
+ F-R7 생성 장소 존재 검증, TTJ032 + 장소별 출처 표시, TTJ033).

팀원2는 RAG 내부(청킹·임베딩·검색·리랭킹)를 알 필요가 없다.
`evidence.py`(생성 **전** 근거 조립) · `verification.py`(생성 **후** 장소 검증) ·
`attribution.py`(검증 **후** 화면 표시용 출처 조립) 의 함수를 부르고 **여기 정의된
객체만** 받는다.

> 이 파일을 바꾸면 팀원2의 코드가 깨진다. 변경은 합의 후.
> TTJ032 는 F-R7 블록(`GeneratedPlaceRef` 이하)만, TTJ033 은 그 아래 TTJ033 블록
> (`AttributionSource` 이하)만 **추가**했고 기존 정의는 한 글자도 바꾸지 않았다.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.shared.evidence_schema import Evidence

PlaceCategory = Literal["관광지", "문화시설", "축제공연행사", "숙박", "음식점", "레포츠", "쇼핑"]
ThemeName = Literal["웰니스", "반려동물", "무장애", "걷기", "캠핑"]


class EvidenceRequest(BaseModel):
    """근거 패키지를 만들기 위해 팀원2가 넘기는 조건.

    **필수(hard)와 선호(soft)를 나눈 것이 핵심이다** (`functional-spec.md` F-R3 / TTJ028).
    필수 조건은 SQL `WHERE` 로 배제해 **위반 장소가 결과에 절대 들어가지 않는다.**
    선호 조건은 배제하지 않고 리랭킹 가산점으로만 쓴다.
    """

    # --- 필수(hard) — 위반 시 후보에서 제외 ---
    regionCode: str = Field(
        min_length=5,
        max_length=5,
        pattern=r"^\d{5}$",
        description=(
            "**법정동 시군구 5자리.** 예: '46720'(곡성군), '51110'(춘천시). "
            "구 TourAPI 표기('38/7')는 쓰지 않는다 — `external-api-spec.md` 5장"
        ),
    )
    petAllowed: bool | None = Field(
        default=None,
        description="True 면 반려동물 동반 가능 장소만. **`verified=true` 인 것만 충족으로 인정** (R2)",
    )
    barrierFree: bool | None = Field(
        default=None,
        description="True 면 무장애 장소만. `verified=true` 인 것만 충족으로 인정 (R2)",
    )
    lang: str = Field(default="ko", description="콘텐츠 언어. 해당 언어 콘텐츠가 없으면 제외")

    # --- 선호(soft) — 배제하지 않고 리랭킹 가산점 ---
    themes: list[ThemeName] = Field(default_factory=list, description="선호 테마")
    categories: list[PlaceCategory] = Field(default_factory=list, description="선호 관광 유형")
    query: str | None = Field(
        default=None,
        max_length=500,
        description="자연어 조건 원문. 하이브리드 검색(F-R4)의 키워드·벡터 입력",
    )

    # --- 크기 제어 ---
    limit: int = Field(default=30, ge=1, le=100, description="반환할 최대 장소 수")
    tokenBudget: int = Field(
        default=8000,
        description="`EVIDENCE_TOKEN_BUDGET`. 초과 시 `rerankScore` 하위부터 제거 (F-R6)",
    )
    excludePlaceIds: list[str] = Field(
        default_factory=list,
        description="이미 코스에 있어 제외할 장소. 교체 후보 조회(F-E1)에서 쓴다",
    )


class EvidencePlace(BaseModel):
    """근거가 붙은 장소 1건.

    F-R6 스펙의 필드에 더해, **팀원2의 F-P2·F-P5·F-E1 이 실제로 요구하는 값**을 포함한다.
    각 필드 옆에 그 값을 쓰는 규칙 번호를 적어뒀다 — 쓰이지 않는 필드는 넣지 않는다.
    """

    # --- F-R6 스펙 원본 ---
    contentId: str = Field(description="한국관광공사 콘텐츠 ID. **장소 동일성의 1순위 기준** (F-D3)")
    name: str
    category: PlaceCategory
    visitRole: Literal["meal", "cafe"] | None = None
    summary: str = Field(max_length=200, description="청크 요약. 같은 장소의 여러 청크는 병합된다 (F-R6)")
    themes: list[ThemeName] = Field(default_factory=list)
    lat: float
    lng: float
    sourceApi: str
    fetchedAt: datetime
    constraints: list[str] = Field(
        default_factory=list,
        description="미확인 사항. 예: ['운영시간 미확인']. 문서 말미 '확인 필요'로 편입된다 (TTJ048)",
    )

    # --- 팀원2가 쓰는 값 (F-R6 스펙에 없어 추가) ---
    rerankScore: float = Field(
        description="F-R5 리랭킹 점수 0~1. **F-P2 대표 관광지형 정렬**과 **F-E1 교체 후보 상위 5개**에 쓰인다",
    )
    dataCompleteness: float = Field(
        ge=0.0, le=1.0,
        description="데이터 충족도 0~1. **F-P5 후보 비교 지표** 계산에 쓰인다",
    )
    isCentralPlace: bool = Field(
        default=False,
        description="A4 기초지자체 중심 관광지 여부. **F-P2 대표 관광지형**이 우선 선택한다",
    )
    isDispersionCandidate: bool = Field(
        default=False,
        description="F-O3 방문 분산 후보 여부. **F-P2 방문 분산형**이 우선 선택한다",
    )
    concentrationRisk: float | None = Field(
        default=None,
        description="F-D4 집중 위험도(배수). **F-P2 방문 분산형이 상위 장소를 1곳 이하로 제한**할 때 쓴다. "
        "집중률 데이터가 없으면 None — 0 이 아니다 (R4)",
    )

    # --- 근거 ---
    evidences: list[Evidence] = Field(
        min_length=1,
        description="**최소 1건 필수.** 근거 없는 장소는 애초에 패키지에 담기지 않는다 (R1, TTJ032)",
    )


class EvidencePackage(BaseModel):
    """`evidence.py` 가 팀원2에게 돌려주는 최종 형태.

    LLM 프롬프트에 그대로 실린다. `places` 밖의 장소가 생성 결과에 나타나면
    F-Q1(근거 없는 문장 탐지)에서 걸러지고 F-R7(장소 존재 검증)에서 제거된다.
    """

    places: list[EvidencePlace]
    evidenceIds: list[str] = Field(
        description="`LLM_RUN_LOG.evidence_ids` 에 그대로 기록 → 프롬프트 로그에서 사용 근거 추적 (TTJ031 완료 조건)",
    )

    # --- 진단용 (프롬프트에는 안 실림) ---
    totalCandidates: int = Field(description="필터 통과 후보 총 수. `places` 는 여기서 잘린 결과다")
    truncated: bool = Field(
        default=False,
        description="토큰 예산 초과로 하위 후보를 잘랐는지. True 면 '더 많은 후보가 있었다'는 뜻",
    )
    estimatedTokens: int = Field(default=0, description="이 패키지의 추정 토큰 수")
    relaxedConditions: list[str] = Field(
        default_factory=list,
        description="후보 확보를 위해 완화한 선호 검색 조건. 지역 필터는 포함될 수 없다.",
    )
    fallbackMessage: str | None = Field(
        default=None,
        description="조건 완화가 발생했을 때 사용자에게 그대로 표시할 안내 문구",
    )


class EvidenceUnavailable(BaseModel):
    """조건을 만족하는 장소가 없을 때.

    **빈 패키지를 주고 LLM에게 맡기면 안 된다** — 그러면 LLM이 장소를 지어낸다.
    호출자는 이걸 받으면 생성을 중단하고 사용자에게 조건 완화를 안내한다.
    """

    reason: Literal["no_match", "region_not_collected", "fetch_failed"]
    message: str
    unmetConditions: list[str] = Field(
        default_factory=list,
        description="어떤 필수 조건 때문에 후보가 0이 됐는지. 예: ['barrierFree']",
    )


# ---------------------------------------------------------------------------
# F-R7 · 생성 장소 존재 검증 (TTJ032) — `verification.py` 가 쓰는 타입
# ---------------------------------------------------------------------------

PlaceMatchMethod = Literal["content_id", "merged_content_id", "name_normalized"]
"""`PLACE` 를 되찾은 경로. F-R7 1·2단계에 `merged_content_id` 를 더한 셋이다."""

PlaceVerdictStatus = Literal["ok", "corrected", "replaced", "removed"]
"""F-R7 1·2·4·3단계에 각각 대응한다.

- `ok`        — `contentId` 그대로 `PLACE` 에 있다 (1단계)
- `corrected` — `contentId` 가 틀렸거나 없어 되찾았고 **보정했다** (2단계)
- `replaced`  — 존재하지 않아 제거하고 **같은 유형 차순위 후보로 대체했다** (4단계)
- `removed`   — 제거했고 대체하지 못했다 → **슬롯 삭제** (3·4단계)
"""

PlaceRemovalReason = Literal["not_found", "ambiguous_name", "out_of_evidence"]
"""왜 제거됐는가.

- `not_found`       — `contentId`·병합이력·명칭 어느 경로로도 `PLACE` 에 없다
- `ambiguous_name`  — 명칭이 서로 다른 장소 여럿에 걸린다. **임의로 하나를 고르지
  않는다** — 오탐이 곧 "존재하지 않는 장소를 추천"이다(`places/naming.py` 모듈 주석)
- `out_of_evidence` — `PLACE` 에는 있지만 **근거 패키지 밖**이다 (R1)
"""

PlaceReplacementFailure = Literal[
    "no_request", "category_unknown", "no_candidate", "disabled"
]
"""왜 대체하지 못했는가 (`status="removed"` 일 때만 값이 있다).

- `no_request`       — `EvidenceRequest` 없이 불러 후보를 조회할 수 없었다
- `category_unknown` — 유형을 모른다 → **«같은 유형»을 정의할 수 없다**(지어내지 않는다)
- `no_candidate`     — 같은 유형의 남은 후보가 없다
- `disabled`         — 호출자가 `replace=False` 로 껐다
"""


class GeneratedPlaceRef(BaseModel):
    """LLM 이 생성한 일정 항목 1건 중 **장소를 가리키는 부분만** 담은 얕은 타입.

    팀원2의 생성 결과 스키마(`proposals/schema.py::CourseItem`)를 그대로 받지 않는다
    — `CourseItem` 은 `evidence`·`evidenceIds` 가 **필수**인 확정 계약이라, 아직
    검증되지 않은 LLM 원문을 담을 수 없기 때문이다(검증 전에는 근거를 붙일 수 없다).
    반대로 이 타입은 필드가 넷뿐이라 파싱 직후의 원문에도, `CourseItem` 에도 둘 다
    쓸 수 있다:

        GeneratedPlaceRef(
            contentId=item.contentId, name=item.placeName,
            slotKey=item.id, category=item.category,
        )
    """

    contentId: str | None = Field(
        default=None,
        description="LLM 이 말한 콘텐츠 ID. **없어도 된다** — 없으면 명칭으로 되찾는다 (F-R7 2단계)",
    )
    name: str = Field(default="", description="LLM 이 말한 장소명. `contentId` 가 없을 때의 유일한 단서")
    slotKey: str | None = Field(
        default=None,
        description=(
            "이 장소가 놓인 슬롯의 식별자(예: `CourseItem.id`, `'1-오전'`). "
            "**제거 시 «어느 슬롯이 비었는지»를 호출자에게 돌려주기 위한 것**이라 "
            "형식을 강제하지 않는다 — 우리는 이 문자열을 해석하지 않는다"
        ),
    )
    category: PlaceCategory | None = Field(
        default=None,
        description="LLM 이 말한 관광 유형. **F-R7 4단계 «같은 유형 차순위 후보»의 유일한 근거**",
    )


class PlaceVerdict(BaseModel):
    """장소 1건의 검증 결과. `LLM_RUN_LOG` 에 그대로 담기는 단위다."""

    index: int = Field(description="입력에서 몇 번째 항목이었는지 (0부터)")
    slotKey: str | None = Field(default=None, description="입력이 준 슬롯 식별자 그대로")
    status: PlaceVerdictStatus

    inputContentId: str | None = Field(default=None, description="LLM 이 말한 `contentId` 원문")
    inputName: str = Field(default="", description="LLM 이 말한 장소명 원문")

    contentId: str | None = Field(
        default=None,
        description=(
            "**확정된 `contentId`.** `ok`/`corrected` 면 되찾은 `PLACE` 의 것, "
            "`replaced` 면 대체 후보의 것, `removed` 면 `None`. "
            "호출자는 `status != 'removed'` 인 항목의 이 값만 저장하면 된다"
        ),
    )
    name: str | None = Field(default=None, description="확정된 장소명 (`PLACE.name`)")
    category: PlaceCategory | None = Field(default=None, description="확정된 관광 유형")

    matchedBy: PlaceMatchMethod | None = Field(
        default=None, description="어느 경로로 되찾았는지 (`removed` 면 `None`)"
    )
    removalReason: PlaceRemovalReason | None = Field(default=None)
    replacement: EvidencePlace | None = Field(
        default=None,
        description="`replaced` 일 때 그 슬롯에 들어간 대체 장소 (근거가 붙어 있다 — F-E1과 같은 타입)",
    )
    replacementFailure: PlaceReplacementFailure | None = Field(
        default=None, description="`removed` 일 때 왜 대체하지 못했는지"
    )
    note: str | None = Field(default=None, description="사람이 읽는 부연")


class PlaceVerificationResult(BaseModel):
    """F-R7 검증 1회의 결과 전체.

    **이 객체는 아무것도 저장하지 않는다.** `LLM_RUN_LOG` 테이블은 TTJ064 가 만들고,
    영속화는 호출부의 책임이다 — `log_payload()` 가 그 테이블의 jsonb 컬럼에 그대로
    넣을 수 있는 모양을 돌려준다(TTJ030 이 `RERANK_LOG` 커밋 책임을 넘긴 방식과 같다).
    """

    verdicts: list[PlaceVerdict] = Field(
        default_factory=list, description="입력 순서 그대로. 제거된 항목도 **빠지지 않고** 남는다"
    )

    @property
    def kept(self) -> list[PlaceVerdict]:
        """일정에 남는 항목 (`ok`/`corrected`/`replaced`). 순서는 입력 그대로."""
        return [v for v in self.verdicts if v.status != "removed"]

    @property
    def removed(self) -> list[PlaceVerdict]:
        """슬롯이 삭제된 항목 (`removed`)."""
        return [v for v in self.verdicts if v.status == "removed"]

    @property
    def vacatedSlots(self) -> list[str]:
        """대체하지 못해 **비게 된 슬롯**의 식별자 (F-R7 4단계 «슬롯 삭제»)."""
        return [v.slotKey for v in self.removed if v.slotKey is not None]

    @property
    def contentIds(self) -> list[str]:
        """일정에 남는 항목의 확정 `contentId` — 그대로 `COURSE_ITEM` 에 넣으면 된다."""
        return [v.contentId for v in self.kept if v.contentId is not None]

    def counts(self) -> dict[str, int]:
        out = {"ok": 0, "corrected": 0, "replaced": 0, "removed": 0}
        for verdict in self.verdicts:
            out[verdict.status] += 1
        return out

    def log_payload(self) -> dict:
        """`LLM_RUN_LOG` 의 jsonb 컬럼에 그대로 넣을 수 있는 형태 (TTJ064).

        `EvidencePlace` 통째로(대체 후보)는 로그로는 과하다 — 대체가 일어났다는
        사실과 그 `contentId`·`rerankScore` 만 남긴다.
        """
        return {
            "counts": self.counts(),
            "vacatedSlots": self.vacatedSlots,
            "verdicts": [
                {
                    "index": v.index,
                    "slotKey": v.slotKey,
                    "status": v.status,
                    "inputContentId": v.inputContentId,
                    "inputName": v.inputName,
                    "contentId": v.contentId,
                    "name": v.name,
                    "category": v.category,
                    "matchedBy": v.matchedBy,
                    "removalReason": v.removalReason,
                    "replacementFailure": v.replacementFailure,
                    "replacementScore": (
                        round(v.replacement.rerankScore, 6) if v.replacement else None
                    ),
                    "note": v.note,
                }
                for v in self.verdicts
            ],
        }


# ---------------------------------------------------------------------------
# 장소별 출처 표시 (TTJ033) — `attribution.py` 가 쓰는 타입
#
# 화면 대응은 `screen-design.md` M1(근거 상세 모달)이다:
#   추천 이유 / 사용 API / 조회일 / 테마 조건 ☑☐ / 확인 필요 / 원본 요약
# 그 여섯 줄이 아래 필드와 1:1 로 대응한다 — 화면에 없는 필드는 만들지 않았다.
# ---------------------------------------------------------------------------

AttributionSelection = Literal["ai_selected", "ai_corrected", "system_replaced"]
"""이 장소가 **어떻게 일정에 들어왔는가**. `PlaceVerdict.status` 셋과 1:1 이다.

- `ai_selected`    — LLM 이 고른 그대로 (`ok`)
- `ai_corrected`   — LLM 이 고른 장소가 맞고 `contentId` 만 보정했다 (`corrected`)
- `system_replaced`— **LLM 이 고른 장소가 아니다.** 그것이 실재하지 않아 우리가 같은
  유형 차순위 후보로 갈아 끼웠다 (`replaced`). 이 값을 «AI 추천»으로 표시하면
  거짓말이 된다 — 그래서 상태를 따로 남긴다
"""


class AttributionSource(BaseModel):
    """출처 1건 — M1 «사용 API»·«조회일» 한 줄.

    `Evidence`(`shared/evidence_schema.py`)를 화면 어휘로 옮긴 것이라 필드가 같다.
    새 값을 만들지 않는다 — `EvidencePlace.evidences` 를 그대로 옮겨 담는다.
    """

    sourceApi: str = Field(description="사람이 읽는 출처명. 예: '국문 관광정보'")
    fetchedAt: datetime = Field(description="그 출처를 조회한 시각")
    evidenceId: str = Field(description="`PLACE_CHUNK` 행까지 되짚을 수 있는 근거 id (F-R6)")
    note: str | None = Field(default=None, description="그 출처에 붙은 단서. 예: '예측값 — 실제와 다를 수 있음'")


class ThemeCheck(BaseModel):
    """M1 «테마 조건 ☑웰니스 ☐반려동물(미확인)» 한 칸.

    **`confirmed=False` 는 «아니다»가 아니라 «확인하지 못했다»다** (R2) —
    `evidence.py::_build_constraints` 가 세운 것과 같은 원칙이다.
    """

    theme: ThemeName
    confirmed: bool = Field(description="`PLACE_THEME.verified=true` 로 확인된 테마인가")
    note: str | None = Field(default=None, description="`confirmed=False` 일 때의 사유")


class PlaceAttribution(BaseModel):
    """추천 장소 1건의 출처 표시 (TTJ033). **`sources` 가 비면 만들어지지 않는다.**

    완료 기준 «모든 추천 장소에 출처 1개 이상»을 스키마로 못 박은 것이 `sources` 의
    `min_length=1` 이다. 근거를 못 찾은 장소는 이 타입이 되지 못하고
    `PlaceAttributionResult.unattributed` 로 빠진다 — 즉 «출처 없는 장소»는 화면에
    올라갈 목록에 **구조적으로 들어오지 못한다** (R1).
    """

    # --- 무엇인가 ---
    contentId: str
    name: str
    category: PlaceCategory
    slotKey: str | None = Field(default=None, description="입력이 준 슬롯 식별자 그대로")
    index: int = Field(description="검증 입력에서 몇 번째였는지 (`PlaceVerdict.index`)")

    # --- 어떻게 들어왔는가 ---
    selection: AttributionSelection
    selectionNote: str | None = Field(
        default=None,
        description=(
            "`system_replaced` 면 **LLM 이 원래 지목했던 이름**과 교체 사실. "
            "`ai_corrected` 면 어느 경로로 보정했는지. 화면이 «AI 추천»으로 뭉뚱그리지 "
            "않게 하려고 있다"
        ),
    )

    # --- M1 여섯 줄 ---
    reasons: list[str] = Field(
        min_length=1,
        description=(
            "«추천 이유». **전부 규칙 기반 조립**이고 LLM 문장을 인용하지 않는다 "
            "(`opportunities/cards.py::build_theme_card` 와 같은 원칙). 이미 계산된 "
            "값(테마 태그·중심 관광지·분산 후보·리랭킹 순위·데이터 충족도)만 문장으로 만든다"
        ),
    )
    sources: list[AttributionSource] = Field(
        min_length=1, description="«사용 API». **완료 기준: 최소 1건**"
    )
    fetchedAt: datetime = Field(description="«조회일» — `sources` 중 가장 최근")
    themeChecks: list[ThemeCheck] = Field(
        default_factory=list, description="«테마 조건» ☑/☐"
    )
    checkNeeded: list[str] = Field(
        default_factory=list,
        description="«확인 필요» — `EvidencePlace.constraints` 그대로 (TTJ048 이 문서 말미로 옮긴다)",
    )
    summary: str = Field(description="«원본 요약» — `EvidencePlace.summary` 그대로")

    evidenceIds: list[str] = Field(
        default_factory=list,
        description="`sources` 의 `evidenceId` 목록. `LLM_RUN_LOG.evidence_ids` 대조용",
    )


class UnattributedPlace(BaseModel):
    """출처를 붙이지 못해 **표시 목록에서 빠진** 장소.

    비어 있는 게 정상이다. 값이 있으면 «검증에 쓴 근거 패키지와 출처 조립에 넘긴
    근거 패키지가 다르다»는 뜻이다 — 조용히 넘어가면 근거 없는 장소가 화면에 오르므로
    사실을 남긴다.
    """

    index: int
    slotKey: str | None = None
    contentId: str | None = None
    name: str | None = None
    reason: Literal["not_in_package", "no_evidence"] = Field(
        description=(
            "- `not_in_package` — 확정된 `contentId` 가 넘겨받은 근거 패키지에 없다\n"
            "- `no_evidence` — 확정된 `contentId` 자체가 없다(`removed` 가 아닌데도)"
        )
    )


class PlaceAttributionResult(BaseModel):
    """출처 표시 1회의 결과 전체 (TTJ033). **아무것도 저장하지 않는다.**

    `PlaceVerificationResult` 와 같은 성격이다 — 영속화는 호출부 책임(TTJ064).
    """

    places: list[PlaceAttribution] = Field(
        default_factory=list, description="검증 결과의 `kept` 순서 그대로"
    )
    unattributed: list[UnattributedPlace] = Field(default_factory=list)

    sourceApis: list[str] = Field(
        default_factory=list,
        description=(
            "이 일정 전체가 쓴 출처(중복 없음, 가나다순). **라벨 집합이라 같은 장소가 "
            "`PLACE` 에 두 행으로 남아 있어도 부풀지 않는다** (TTJ013 병합 회귀 대비)"
        ),
    )
    duplicateNames: list[str] = Field(
        default_factory=list,
        description=(
            "**같은 이름인데 `contentId` 가 다른 장소가 결과에 둘 이상 있다.** "
            "TTJ013 병합을 재수집이 되돌린 흔적일 수 있다(`data-model.md` PLACE 절). "
            "임의로 합치지 않고 사실만 드러낸다 — 동일성 판정 규칙을 여기서 새로 만들면 "
            "`verification.py`(TTJ013 기록을 읽는 쪽)와 두 벌이 된다"
        ),
    )

    def counts(self) -> dict[str, int]:
        out = {"ai_selected": 0, "ai_corrected": 0, "system_replaced": 0}
        for place in self.places:
            out[place.selection] += 1
        return out

    def log_payload(self) -> dict:
        """`LLM_RUN_LOG` 의 jsonb 컬럼에 그대로 넣을 수 있는 형태 (TTJ064).

        `summary`·`reasons` 원문은 화면용이라 로그로는 과하다 — «몇 개였는지»와
        추적 키(`evidenceIds`)만 남긴다.
        """
        return {
            "counts": self.counts(),
            "sourceApis": self.sourceApis,
            "duplicateNames": self.duplicateNames,
            "unattributed": [u.model_dump() for u in self.unattributed],
            "places": [
                {
                    "index": p.index,
                    "slotKey": p.slotKey,
                    "contentId": p.contentId,
                    "name": p.name,
                    "selection": p.selection,
                    "sourceCount": len(p.sources),
                    "reasonCount": len(p.reasons),
                    "evidenceIds": p.evidenceIds,
                    "fetchedAt": p.fetchedAt.isoformat(),
                }
                for p in self.places
            ],
        }


# ---------------------------------------------------------------------------
# 근거 완전성 % (P9) — `coverage.py`만 이 블록을 쓴다. 기존 정의는 안 바꿨다.
# ---------------------------------------------------------------------------


class CourseItemEvidenceStatus(BaseModel):
    """팀원2 `CourseItem` 1건 → 이 두 필드만 뽑아 넘기면 된다.

    `CourseItem`(팀원2 계약, `proposals/schema.py`) 자체를 이 파일이 import하지
    않는다 — 계산 함수가 그쪽 스키마 변경에 얽히지 않도록 최소 입력만 받는다.
    """

    hasEvidence: bool = Field(
        description="프론트 evidenceCoverage.ts와 동일 판정: `evidence?.sourceApi`가 있는가"
    )
    hasUnverified: bool = Field(description="`unverified` 배열이 비어있지 않은가")


class EvidenceCoverage(BaseModel):
    """문서 생성 시점에 계산해 고정 저장할 값. 필드는 프론트 `EvidenceCoverage`(TS)와 1:1."""

    total: int
    withEvidence: int
    percent: int = Field(description="0~100 정수, total=0이면 0")
    unverifiedPlaces: int
