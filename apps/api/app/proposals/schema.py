"""요청형 상품 기획의 공통 요청·응답 스키마.

프론트엔드의 다음 파일과 필드명을 맞춘다.

- apps/web/types/proposalDetail.ts
- apps/web/lib/api/proposals.ts
- apps/web/lib/mocks/proposalDetail.ts

이슈 #14에서는 실제 상품 생성 로직을 구현하지 않고,
후속 이슈가 공통으로 사용할 JSON 계약을 정의한다.
"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.rag.schema import PlaceCategory

ThemeName = Literal[
    "웰니스",
    "반려동물",
    "무장애",
    "걷기",
    "캠핑",
]

ParsedThemeName = Literal[
    "웰니스", "반려동물", "무장애", "걷기", "캠핑", "음식", "체험", "역사"
]

CandidateType = Literal[
    "대표 관광지형",
    "체류시간 연장형",
    "방문 분산형",
]

TimeSlot = Literal[
    "오전",
    "오후",
    "저녁",
]

DispersionLevel = Literal[
    "낮음",
    "중간",
    "높음",
]

class StrictModel(BaseModel):
    """JSON 계약에 정의하지 않은 필드를 허용하지 않는 기본 모델."""

    model_config = ConfigDict(extra="forbid")


# 1. 자연어 입력 검증
class ParseRequest(StrictModel):
    """POST /api/proposals/parse 요청 본문"""

    text: str = Field(
        min_length=1,
        max_length=500,
        description="사용자가 입력한 자연어 여행 요청",
    )

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        """문자열 앞뒤 공백을 제거하고 공백만 있는 요청을 거부한다."""

        cleaned = value.strip()

        if not cleaned:
            raise ValueError("여행 조건을 입력해 주세요.")

        return cleaned


# 2. 상세 조건 체크박스
class ConditionFlags(StrictModel):
    """프론트 조건 수정 폼의 추가 조건 체크박스."""

    pet: bool = Field(
        default=False,
        alias="반려동물",
    )
    barrierFree: bool = Field(
        default=False,
        alias="무장애",
    )
    lodging: bool = Field(
        default=False,
        alias="숙박포함",
    )
    food: bool = Field(
        default=False,
        alias="음식",
    )
    experience: bool = Field(
        default=False,
        alias="체험",
    )
    indoorAlternative: bool = Field(
        default=False,
        alias="실내대체",
    )

    model_config = ConfigDict(
        extra="forbid",
        # 한글 alias와 Python 필드명을 둘 다 입력으로 받는다.
        populate_by_name=True,
    )


# 3. 확정 조건
class Conditions(StrictModel):
    """프론트 조건 확인/수정 폼에서 사용하는 확정 조건"""

    ldongCode: str = Field(
        min_length=5,
        max_length=5,
        pattern=r"^\d{5}$",
        description="법정동 시군구 5자리 코드",
    )
    regionLabel: str = Field(
        min_length=1,
        max_length=100,
        description="화면에 표시할 지역명",
    )
    nights: int = Field(
        ge=0,
        le=14,
        description="숙박 일수",
    )
    days: int = Field(
        ge=1,
        le=15,
        description="전체 여행 일수",
    )
    themes: list[ThemeName] = Field(
        default_factory=list,
        description="요청한 여행 테마",
    )
    audience: str = Field(
        default="",
        max_length=100,
        description="여행 대상",
    )
    mustPlaces: list[Annotated[str, Field(max_length=100)]] = Field(
        default_factory=list,
        max_length=20,
        description="반드시 포함할 장소명",
    )
    excludePlaces: list[Annotated[str, Field(max_length=100)]] = Field(
        default_factory=list,
        max_length=20,
        description="제외할 장소명",
    )
    flags: ConditionFlags = Field(
        default_factory=ConditionFlags,
        description="사용자가 수정할 수 있는 상세 조건",
    )
    extraNote: str | None = Field(
        default=None,
        max_length=500,
        description="구조화 필드로 못 담는 추가 요청사항. 강제 반영 아님 — 상품 생성 시 참고 정도로만 쓰인다.",
    )

    @model_validator(mode="after")
    def validate_period(self) -> "Conditions":
        if self.days != self.nights + 1:
            raise ValueError(
                "여행 일수는 숙박 일수보다 1일 많아야 합니다."
            )
        # flags.lodging은 사용자가 직접 체크한 값 그대로 둔다. nights>0이라고
        # 여기서 강제로 True로 덮으면 RAG 검색(build_evidence_request)까지
        # "숙박" 카테고리로 편향돼, mustPlaces가 음식점 등 다른 카테고리일 때
        # 검색이 0건이 되는 문제가 있었다(거제 캠핑 카드, 2026-09-18).
        # 숙박 장소가 실제로 필요한지는 course_editing._check_conflicts와
        # candidate_generation의 검증에서 `nights > 0`을 직접 본다.
        return self

    @field_validator("themes")
    @classmethod
    def remove_duplicate_themes(
        cls,
        value: list[ThemeName],
    ) -> list[ThemeName]:
        if len(value) != len(set(value)):
            raise ValueError("같은 테마를 중복해서 선택할 수 없습니다.")

        return value


# 4. 자연어 파싱 응답
class ParseConditionsResponse(StrictModel):
    """확정 전 화면에 표시하므로 찾지 못한 값은 null을 허용하는 조건이다."""

    ldongCode: str | None = Field(default=None, pattern=r"^\d{5}$")
    regionLabel: str | None = Field(default=None, max_length=100)
    nights: int | None = Field(default=None, ge=0, le=14)
    days: int | None = Field(default=None, ge=1, le=15)
    themes: list[ThemeName] = Field(default_factory=list)
    audience: str | None = Field(default=None, max_length=100)
    mustPlaces: list[str] = Field(default_factory=list)
    excludePlaces: list[str] = Field(default_factory=list)
    flags: ConditionFlags = Field(default_factory=ConditionFlags)


class ParseResponse(StrictModel):
    """POST /api/proposals/parse 응답. 미확인 필드는 null과 목록으로 함께 알린다."""

    conditions: ParseConditionsResponse
    unresolvedFields: list[str] = Field(
        default_factory=list,
        description="자연어에서 확인하지 못한 조건 필드",
    )


class ParsedPeriod(StrictModel):
    """LLM이 원문에서 명시적으로 찾은 숙박·여행 일수다."""

    nights: int = Field(ge=0, le=14)
    days: int = Field(ge=1, le=15)

    @model_validator(mode="after")
    def validate_period(self) -> "ParsedPeriod":
        if self.days != self.nights + 1:
            raise ValueError("여행 일수는 숙박 일수보다 1일 많아야 합니다.")
        return self


class ParsedConditions(StrictModel):
    """PRM-01의 구조화 출력을 신뢰하기 전에 검증하는 내부 스키마다."""

    regionText: str | None
    period: ParsedPeriod | None
    theme: list[ParsedThemeName]
    target: str | None = Field(max_length=50)
    mustInclude: list[str]
    mustExclude: list[str]
    extraConditions: list[str]
    unresolvedFields: list[str]

# 상품 후보 생성 과정에서 llm이 반환하는 장소
class GeneratedPlace(StrictModel):
    contentId: str = Field(
        min_length=1,
        description="RAG 근거 패키지에 포함된 한국관광공사 콘텐츠 ID",
    )
    reason: str = Field(
        min_length=1,
        max_length=300,
        description="이 후보에 장소를 포함한 이유 (한국어로 작성)",
    )

# LLM이 후보 유형 하나를 생성했을 때 반환하는 구조
class GeneratedCandidateDraft(StrictModel):
    title: str = Field(
        min_length=1,
        max_length=40,
        description="상품 후보 제목 (한국어로 작성)",
    )
    concept: str = Field(
        min_length=1,
        max_length=300,
        description="상품 후보의 핵심 콘셉트 (한국어로 작성)",
    )
    places: list[GeneratedPlace] = Field(
        min_length=1,
        max_length=104,
        description="후보에 포함할 장소",
    )
    checkPoints: list[str] = Field(
        default_factory=list, #값이 안 들어오면 자동으로 빈 List []를 만들어라
        description="운영시간, 예약, 요금 등 확인이 필요한 항목",
    )

    @field_validator("places")
    @classmethod
    def validate_duplicate_places(
        cls,
        value: list[GeneratedPlace],
    ) -> list[GeneratedPlace]:
        content_ids = [
            place.contentId
            for place in value
        ]

        if len(content_ids) != len(set(content_ids)):
            raise ValueError(
                "하나의 후보 안에서 같은 장소를 중복할 수 없습니다."
            )

        return value

# 유형 정보까지 붙인 서버 내부 후보 구조
class GeneratedCandidateResult(StrictModel):
    type: CandidateType
    title: str = Field(description="상품 후보 제목 (한국어로 작성)")
    concept: str = Field(description="상품 후보의 핵심 콘셉트 (한국어로 작성)")
    places: list[GeneratedPlace]
    checkPoints: list[str] = Field(default_factory=list)

# 세 유형이 모두 생성됐는지 검증하는 구조
class GeneratedCandidateSet(StrictModel):
    candidates: list[GeneratedCandidateResult] = Field(
        min_length=3,
        max_length=3,
    )

    @field_validator("candidates")
    @classmethod
    def validate_candidate_types(
        cls,
        value: list[GeneratedCandidateResult],
    ) -> list[GeneratedCandidateResult]:
        expected_types = {
            "대표 관광지형",
            "체류시간 연장형",
            "방문 분산형",
        }

        actual_types = {
            candidate.type
            for candidate in value
        }

        if actual_types != expected_types:
            raise ValueError(
                "대표 관광지형, 체류시간 연장형, 방문 분산형이 "
                "각각 하나씩 필요합니다."
            )

        return value

# 5. 상품 생성 요청
class ProposalCreateRequest(StrictModel):
    """POST /api/proposals 요청 본문"""

    conditions: Conditions
    requestId: str | None = Field(default=None, pattern=r"^[0-9a-fA-F-]{36}$")
    sourceCardId: str | None = Field(
        default=None,
        description="기회 카드에서 시작한 경우 원본 카드 ID",
    )
    visibility: Literal["private", "public"] = "private"


class ProposalCreateResponse(StrictModel):
    id: str


# 6. 장소 근거
class ThemeFit(StrictModel):
    """장소가 테마 조건을 충족하는지 표시한다. None은 미확인이다."""

    theme: ThemeName
    ok: bool | None


class CourseEvidence(StrictModel):
    """프론트에 표시할 장소 대표 근거"""

    evidenceId: str = Field(
        min_length=1,
        description="근거 추적 ID",
    )
    sourceApi: str = Field(
        min_length=1,
        description="공공데이터 출처",
    )
    reason: str | None = Field(
        default=None,
        max_length=500,  # 서버가 조립하는 규칙 기반 이유가 300자를 넘을 수 있다
        description="이 장소를 추천한 이유",
    )
    role: str | None = Field(
        default=None,
        description="중심 관광지·연관 관광지 등 장소 역할",
    )
    themeFit: list[ThemeFit] = Field(
        default_factory=list,
        description="테마별 충족 여부. ok=None은 미확인",
    )
    fetchedAt: datetime = Field(
        description="데이터 조회 시각",
    )
    note: str | None = Field(
        default=None,
        description="확인하지 못한 정보",
    )


# 7. 일정 장소
class CourseItem(StrictModel):
    """후보 미리보기와 최종 코스에서 공통으로 사용하는 장소"""

    id: str = Field(
        min_length=1,
        description="일정 항목 ID",
    )
    day: int = Field(
        ge=1,
        le=15,
        description="여행 일차",
    )
    slot: TimeSlot
    contentId: str = Field(
        min_length=1,
        description="한국관광공사 콘텐츠 ID",
    )
    placeName: str = Field(
        min_length=1,
        max_length=200,
        description="화면에 표시할 장소명",
    )
    category: PlaceCategory
    evidence: CourseEvidence
    evidenceIds: list[str] = Field(
        min_length=1,
        description="이 장소가 참조한 전체 근거 ID",
    )
    unverified: list[str] = Field(
        default_factory=list,
        description="운영시간·요금·예약·이동시간 등 미확인 항목",
    )
    isPinned: bool = Field(
        default=False,
        description="필수 장소이거나 사용자가 직접 편집해 부분 재생성에서 유지할 항목",
    )
    distanceFromPreviousKm: float | None = Field(
        default=None,
        ge=0,
        description="같은 날짜 안에서 직전 장소까지의 직선거리",
    )
    @field_validator("evidenceIds")
    @classmethod
    def validate_evidence_ids(
        cls,
        value: list[str],
    ) -> list[str]:
        cleaned = [
            evidence_id.strip()
            for evidence_id in value
        ]

        if any(not evidence_id for evidence_id in cleaned):
            raise ValueError(
                "evidenceIds에는 빈 문자열을 넣을 수 없습니다."
            )

        if len(cleaned) != len(set(cleaned)):
            raise ValueError(
                "evidenceIds는 중복될 수 없습니다."
            )

        return cleaned

    @model_validator(mode="after")
    def validate_primary_evidence(self) -> "CourseItem":
        if self.evidence.evidenceId not in self.evidenceIds:
            raise ValueError(
                "대표 근거의 evidenceId가 evidenceIds에 포함되어야 합니다."
            )

        return self


# 8. 상품 후보
class Candidate(StrictModel):
    """상품 후보 비교 화면에서 사용하는 후보 한 개"""

    id: str = Field(
        min_length=1,
        description="후보 ID",
    )
    type: CandidateType
    label: str = Field(
        min_length=1,
        max_length=100,
        description="후보 화면 표시명",
    )
    concept: str = Field(
        min_length=1,
        max_length=1000,
        description="상품 콘셉트",
    )
    placeCount: int = Field(
        ge=1,
        description="후보에 포함된 장소 수",
    )
    staysIncluded: bool = Field(
        description="숙박 장소 포함 여부",
    )
    dispersion: DispersionLevel
    dispersionScore: int = Field(
        ge=0,
        le=100,
        description="방문 분산 점수",
    )
    dataCoverage: int = Field(
        ge=0,
        le=100,
        description="근거 데이터 충족도",
    )
    recommended: bool = Field(
        default=False,
        description="시스템 추천 후보인지",
    )
    preview: list[CourseItem] = Field(
        min_length=1,
        description="후보 일정 미리보기",
    )

    @field_validator("preview")
    @classmethod
    def validate_preview_duplicates(
        cls,
        value: list[CourseItem],
    ) -> list[CourseItem]:
        keys = [
            (item.day, item.slot, item.contentId)
            for item in value
        ]

        if len(keys) != len(set(keys)):
            raise ValueError(
                "같은 시간대에 동일한 장소를 중복 배치할 수 없습니다."
            )

        return value


# 9. 후보 3안 검증
class CandidateSet(StrictModel):
    """서로 다른 상품 후보 3안."""

    candidates: list[Candidate] = Field(
        min_length=3,
        max_length=3,
    )

    @field_validator("candidates")
    @classmethod
    def validate_three_candidate_types(
        cls,
        value: list[Candidate],
    ) -> list[Candidate]:
        candidate_ids = [
            candidate.id
            for candidate in value
        ]

        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError(
                "후보 ID는 중복될 수 없습니다."
            )

        expected_types = {
            "대표 관광지형",
            "체류시간 연장형",
            "방문 분산형",
        }
        actual_types = {
            candidate.type
            for candidate in value
        }

        if actual_types != expected_types:
            raise ValueError(
                "대표 관광지형, 체류시간 연장형, 방문 분산형이 "
                "각각 하나씩 필요합니다."
            )

        recommended_count = sum(
            candidate.recommended
            for candidate in value
        )

        if recommended_count > 1:
            raise ValueError(
                "추천 후보는 최대 하나만 지정할 수 있습니다."
            )

        return value


ProposalStatus = Literal["draft", "selected", "editing", "confirmed"]
ProposalSaveMode = Literal["autosave", "edit", "manual"]


class ProposalDetail(StrictModel):
    id: str
    docNo: str
    title: str
    status: ProposalStatus
    visibility: Literal["private", "public"] = "private"
    conditions: Conditions
    candidates: list[Candidate] = Field(default_factory=list)
    selectedCandidateId: str | None = None
    course: list[CourseItem] = Field(default_factory=list)
    validation: "ProposalValidation" = Field(default_factory=lambda: ProposalValidation())
    relaxedConditions: list[str] = Field(default_factory=list)
    fallbackMessage: str | None = None
    conditionSummary: dict | None = None


class ValidationWarning(StrictModel):
    id: str
    message: str
    placeName: str | None = None
    alternatives: int = Field(default=0, ge=0)


class ProposalValidation(StrictModel):
    themeOk: bool = True
    conflicts: list[str] = Field(default_factory=list, max_length=100)
    warnings: list[ValidationWarning] = Field(default_factory=list, max_length=100)


class ProposalListItem(StrictModel):
    id: str
    docNo: str
    regionName: str
    theme: list[str]
    status: ProposalStatus
    owner: str
    createdAt: datetime
    updatedAt: datetime
    visibility: Literal["private", "public"] = "private"


class ProposalListResponse(StrictModel):
    items: list[ProposalListItem]
    total: int


class ProposalUpdateRequest(StrictModel):
    selectedCandidateId: str | None = None
    status: ProposalStatus | None = None
    visibility: Literal["private", "public"] | None = None
    conditions: Conditions | None = None
    course: list[CourseItem] | None = Field(default=None, max_length=120)
    validation: ProposalValidation | None = None
    acknowledgedWarningIds: list[Annotated[str, Field(max_length=200)]] = Field(
        default_factory=list, max_length=100
    )
    saveMode: ProposalSaveMode = "edit"
    summary: str | None = Field(default=None, max_length=500)
    additionalRequest: str | None = Field(default=None, min_length=1, max_length=500)


class ProposalUpdateResponse(StrictModel):
    proposal: ProposalDetail
    diff: dict


class ProposalHistoryItem(StrictModel):
    id: str
    versionNo: int
    changedAt: datetime
    changedBy: str
    summary: str
    restoredFrom: int | None


class ProposalHistoryResponse(StrictModel):
    items: list[ProposalHistoryItem]


class ProposalRestoreResponse(StrictModel):
    proposal: ProposalDetail


CourseOperation = Literal["reorder", "replace", "add", "remove"]


class CourseEditRequest(StrictModel):
    operation: CourseOperation
    itemId: str | None = None
    targetItemId: str | None = None
    contentId: str | None = None
    day: int | None = Field(default=None, ge=1, le=15)
    slot: TimeSlot | None = None
    acknowledgePinnedRemoval: bool = False


class CourseEditResponse(StrictModel):
    course: list[CourseItem]
    validation: ProposalValidation
    diff: dict


class PlaceOption(StrictModel):
    contentId: str
    name: str
    category: PlaceCategory
    rerankScore: float = Field(default=0, ge=0)
    evidence: CourseEvidence
    unverified: list[str] = Field(default_factory=list)


class PlaceSearchResponse(StrictModel):
    places: list[PlaceOption]


class ThemeAvailability(StrictModel):
    theme: str
    """실제 근거로 쓸 수 있는 장소 수(PLACE_THEME.verified=true, place_id 연결된 것만).
    상품 생성 최소 근거 기준(7곳)과 맞춰 프론트가 이 값으로 선택 가능 여부를 가른다."""
    count: int = Field(ge=0)


class ThemeAvailabilityResponse(StrictModel):
    themes: list[ThemeAvailability]


class CourseAlternativesResponse(StrictModel):
    alternatives: list[PlaceOption]
