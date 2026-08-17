"""RAG 근거 패키지 스키마 — **팀원1↔팀원2 계약** (`functional-spec.md` F-R6, TTJ031).

팀원2는 RAG 내부(청킹·임베딩·검색·리랭킹)를 알 필요가 없다.
`evidence.py` 의 함수를 부르고 **여기 정의된 객체만** 받는다.

> 이 파일을 바꾸면 팀원2의 코드가 깨진다. 변경은 합의 후.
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
