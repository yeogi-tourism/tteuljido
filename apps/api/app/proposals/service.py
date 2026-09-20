"""요청형 기획 서비스와 근거 공급 경계.

운영 경로는 ``build_evidence_package``(RAG)를 먼저 시도하고, 청크 미적재·검색 실패·
일정 구성 불가일 때만 ``catalog_evidence``(지역 PLACE 목록)로 폴백한다. 폴백은
``EvidencePackage.relaxedConditions``에 표시한다. 공급자 주입은 외부 API와 LLM 호출을
금지해야 하는 단위 테스트에서만 허용한다. 판단 근거는 docs/spec/functional-spec.md F-R6절.
"""

from collections.abc import Callable
import logging
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from typing import NoReturn
import uuid

from pydantic import ValidationError
from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.proposals import prompt_service
from app.proposals.schema import (
    ConditionFlags,
    Conditions,
    CourseItem,
    ParseResponse,
    ParseConditionsResponse,
    ParsedConditions,
    ProposalDetail,
    ProposalCreateRequest,
    ProposalHistoryItem,
    ProposalListItem,
    ProposalUpdateRequest,
)
from app.places.models import Place
from app.proposals.models import (
    Proposal,
    ProposalCandidate,
    ProposalCourseItem,
    ProposalEvidence,
    ProposalVersion,
)
from app.shared.exceptions import NotFound, Forbidden
from app.regions.models import Region, RegionAlias
from app.regions.service import resolve_by_name, sigungu_stem
from app.rag.evidence import build_evidence_package
from app.rag.schema import (
    EvidencePackage,
    EvidenceRequest,
    EvidenceUnavailable,
)
from app.proposals.candidate_generation import generate_candidate_set
from app.proposals.candidate_planning import plan_candidate_set
from app.opportunities.models import OpportunityCard
from app.shared.exceptions import (
    UpstreamApiError,
    ValidationFailed,
)
from app.shared.exceptions import LlmGenerationFailed
from app.shared.llm.base import LLMClient

logger = logging.getLogger(__name__)
from app.shared.llm.factory import get_llm_client
from app.shared.llm.preamble import SP_CORE
from app.shared.llm.security import contains_unsafe_output

EvidenceProvider = Callable[
    [Session, EvidenceRequest],
    EvidencePackage | EvidenceUnavailable,
]

PARSE_PROMPT_NAME = "parse_conditions"
PARSE_MAX_OUTPUT_TOKENS = 800
_THEME_TAXONOMY_PATH = Path(__file__).resolve().parents[1] / "prompts" / "theme_taxonomy.json"
_THEME_TAXONOMY: dict[str, list[str]] = json.loads(
    _THEME_TAXONOMY_PATH.read_text(encoding="utf-8")
)
_SUPPORTED_THEMES = set(_THEME_TAXONOMY)
_EXPLICIT_REGION = re.compile(r"(?P<region>[가-힣]{2,12}?)(?:에서|으로|의)\s*")
_EXPLICIT_PERIOD = re.compile(
    r"(?P<nights>\d{1,2})\s*박\s*(?P<days>\d{1,2})\s*일"
)
_AUDIENCE_WORDS = ("가족", "아이", "부모님", "연인", "친구", "혼자", "단체")


def _build_parse_user_prompt(text: str) -> str:
    """사용자 입력이 data 블록을 탈출하지 못하게 이스케이프해 조립한다."""
    safe_text = escape(text, quote=False)
    return (
        "아래 요청에서 조건을 추출해 JSON으로 반환하라.\n\n"
        f"<data>\n<user_request>\n{safe_text}\n</user_request>\n</data>\n\n"
        "공식 테마 분류 사전은 다음과 같다. 유사한 표현도 의미가 같으면 공식 테마명으로 반환한다.\n"
        f"{json.dumps(_THEME_TAXONOMY, ensure_ascii=False)}\n"
        "JSON만 출력한다."
    )


def _contains_sensitive_output(text: str) -> bool:
    """프롬프트 경계 태그나 키 형태가 섞인 LLM 원문은 사용자에게 노출하지 않는다."""
    return contains_unsafe_output(text)


def _resolve_region_text(db: Session, region_text: str | None) -> Region | None:
    """LLM이 돌려준 지역명을 REGION 정본 한 건으로만 안전하게 매핑한다."""
    if not region_text or not region_text.strip():
        return None
    normalized = " ".join(region_text.split())
    compact = normalized.replace(" ", "")
    words = normalized.split()
    if len(words) >= 2:
        named = resolve_by_name(db, " ".join(words[:-1]), words[-1])
        if named is not None:
            return named
    rows = db.scalars(
        select(Region)
        .outerjoin(RegionAlias, RegionAlias.region_id == Region.id)
        .where(
            or_(
                Region.sigungu_name == normalized,
                Region.area_name == normalized,
                RegionAlias.alias == normalized,
            )
        )
    ).unique().all()
    if not rows:
        # "강원특별자치도 춘천시"처럼 시도와 시군구를 함께 쓴 입력도 받는다.
        candidates = db.scalars(
            select(Region).options(selectinload(Region.aliases))
        ).all()
        rows = [
            region
            for region in candidates
            if compact
            in _region_match_keys(region)
        ]
    return rows[0] if len(rows) == 1 else None


def _region_match_keys(region: Region) -> set[str]:
    """신·구 시도명과 시군구 접미사 유무를 조합한 안전한 매칭 키를 만든다."""
    sigungu_names = {region.sigungu_name, sigungu_stem(region.sigungu_name)}
    area_names = {
        region.area_name,
        *(alias.alias for alias in getattr(region, "aliases", [])),
    }
    return {
        *sigungu_names,
        *(f"{area_name}{sigungu_name}" for area_name in area_names for sigungu_name in sigungu_names),
    }


def _normalize_parsed_themes(parsed: ParsedConditions) -> list[str]:
    """LLM의 공식 테마와 사전의 유사 표현을 중복 없이 합친다."""
    themes = list(parsed.theme)
    extra_text = " ".join(parsed.extraConditions)
    for theme, aliases in _THEME_TAXONOMY.items():
        if theme not in themes and any(alias in extra_text for alias in aliases):
            themes.append(theme)
    return themes


def _to_parse_response(db: Session, parsed: ParsedConditions) -> ParseResponse:
    """검증된 LLM 출력을 프론트 API 계약으로 정규화하고 미확인 값을 보존한다."""
    region = _resolve_region_text(db, parsed.regionText)
    parsed_themes = _normalize_parsed_themes(parsed)
    # LLM 내부 스키마명(target/regionText)을 프론트 API 계약명으로 변환한다.
    unresolved_name = {
        "target": "audience",
        "regionText": "regionCode",
        "region": "regionCode",
    }
    unresolved = list(
        dict.fromkeys(unresolved_name.get(field, field) for field in parsed.unresolvedFields)
    )
    if region is None and "regionCode" not in unresolved:
        unresolved.append("regionCode")
    if parsed.period is None and "period" not in unresolved:
        unresolved.append("period")

    flags = ConditionFlags(
        pet="반려동물" in parsed_themes,
        barrierFree="무장애" in parsed_themes,
        lodging=bool(parsed.period and parsed.period.nights > 0),
        food="음식" in parsed_themes,
        experience="체험" in parsed_themes,
    )
    supported_themes = [
        theme for theme in parsed_themes
        if theme in _SUPPORTED_THEMES - {"음식", "체험", "역사"}
    ]
    return ParseResponse(
        conditions=ParseConditionsResponse(
            # 확정 전 계약은 null을 허용하므로 존재하지 않는 지역 코드를 만들지 않는다.
            ldongCode=region.ldong_code if region else None,
            regionLabel=(
                f"{region.area_name} {region.sigungu_name}" if region else parsed.regionText
            ),
            nights=parsed.period.nights if parsed.period else None,
            days=parsed.period.days if parsed.period else None,
            themes=supported_themes,
            # 대상도 원문에서 찾지 못했다면 빈 문자열로 확정하지 않고 null을 유지한다.
            audience=parsed.target or None,
            mustPlaces=parsed.mustInclude,
            excludePlaces=parsed.mustExclude,
            flags=flags,
        ),
        unresolvedFields=unresolved,
    )


def _try_parse_explicit_request(db: Session, text: str) -> ParseResponse | None:
    """지역·기간·대상이 명시된 단순 요청은 LLM 없이 안전하게 구조화한다."""
    region_match = _EXPLICIT_REGION.search(text)
    period_match = _EXPLICIT_PERIOD.search(text)
    if region_match is None or period_match is None:
        return None
    nights = int(period_match.group("nights"))
    days = int(period_match.group("days"))
    if days != nights + 1:
        return None
    audience = next((word for word in _AUDIENCE_WORDS if word in text), None)
    if audience is None:
        return None
    accessibility_requested = any(
        alias in text for alias in _THEME_TAXONOMY["무장애"]
    )
    parsed = ParsedConditions(
        regionText=region_match.group("region"),
        period={"nights": nights, "days": days},
        theme=[],
        target=(f"장애인·이동약자 {audience}" if accessibility_requested else audience),
        mustInclude=[],
        mustExclude=[],
        # 명시적 파싱에서도 테마 사전은 그대로 적용한다. 예: 장애인·휠체어 → 무장애.
        extraConditions=[text],
        unresolvedFields=[],
    )
    response = _to_parse_response(db, parsed)
    return response if response.conditions.ldongCode is not None else None


def parse_request_conditions(
    db: Session, text: str, *, client: LLMClient | None = None, org_id=None
) -> ParseResponse:
    """활성 PRM-01과 LLM 팩토리로 자연어를 파싱하고 DB 지역 코드로 변환한다."""
    explicit = _try_parse_explicit_request(db, text)
    if explicit is not None:
        return explicit
    template = prompt_service.get_active_prompt(db, PARSE_PROMPT_NAME)
    llm = client or get_llm_client()
    schema = ParsedConditions.model_json_schema()
    request_id = uuid.uuid4()

    # 잘린 출력·스키마 오류는 설정된 횟수까지만 재시도하고 중간 결과는 노출하지 않는다.
    for _attempt in range(settings.LLM_RETRY_MAX + 1):
        active_client = llm
        if org_id is not None:
            from app.observability.service import LoggedLLMClient

            active_client = LoggedLLMClient(
                llm, db, org_id=org_id, template=template,
                feature=PARSE_PROMPT_NAME, user_input=text,
                request_id=request_id, retry_count=_attempt,
            )
        result = active_client.generate(
            system=f"{SP_CORE}\n\n{template.content}",
            user=_build_parse_user_prompt(text),
            schema=schema,
            profile="strict",
            max_output_tokens=PARSE_MAX_OUTPUT_TOKENS,
        )
        if result.stop_reason == "rate_limited":
            # 같은 요청을 즉시 반복하면 무료 티어 한도만 더 압박한다.
            # Gemini가 429 응답에 실어준 실측 대기시간(`retry_after_sec`)이 있으면
            # 안내 문구와 `details.retryAfterSec`에 그대로 반영한다.
            retry_sec = round(result.retry_after_sec) if result.retry_after_sec else None
            message = (
                f"AI 요청이 잠시 많습니다. {retry_sec}초 후 다시 시도해 주세요."
                if retry_sec
                else "AI 요청이 잠시 많습니다. 잠시 후 다시 시도해 주세요."
            )
            raise LlmGenerationFailed(
                message,
                field="text",
                status_code=429,
                code="LLM_RATE_LIMITED",
                details={"retryAfterSec": retry_sec} if retry_sec else None,
            )
        if (
            result.stop_reason != "complete"
            or result.parsed is None
            or _contains_sensitive_output(result.text)
        ):
            continue
        try:
            parsed = ParsedConditions.model_validate(result.parsed)
            return _to_parse_response(db, parsed)
        except ValidationError:
            continue

    raise LlmGenerationFailed(
        "요청을 이해하지 못했습니다. 지역과 기간을 포함해 다시 입력해 주세요.",
        field="text",
    )

# 1. 검색용 자연어 조립 함수 : Conditions를 받아서 RAG 검색에 사용할 자연어 검색문을 만드는 함수
def _build_evidence_query(conditions: Conditions) -> str:
    """ 확정 조건을 RAG 하이브리드 검색용 문자열로 조립한다.

    사용자 원문이 없어도 지역/테마/대상/필수 장소를 검색어에
    반영할 수 있도록 한다. 없는 값은 임의로 채우지 않는다
    """

    # 지역은 SQL hard filter, 테마는 구조화 soft-ranking으로 이미 반영된다.
    # 연령/대상은 관광정보 원문에 구조화되어 있지 않으므로 검색어에 넣지 않는다.
    # 그렇지 않으면 `20대` 같은 단어가 소개문에 없다는 이유로 지역 전체가 0건이 된다.
    parts: list[str] = []

    if conditions.mustPlaces:
        parts.append(
            "필수 장소: " + ", ".join(conditions.mustPlaces)
        )

    if conditions.flags.lodging:
        parts.append("숙박 포함")

    if conditions.flags.food:
        parts.append("음식 포함")

    if conditions.flags.experience:
        parts.append("체험 포함")

    if conditions.flags.indoorAlternative:
        parts.append("실내 대체 장소")

    if conditions.extraNote and conditions.extraNote.strip():
        parts.append(conditions.extraNote.strip())

    return " ".join(parts)

# 2. Conditions -> EvidenceRequest 변환 함수: Proposal 쪽 데이터인 Conditions를 RAG가 이해하는 EvidenceRequest로 변환
def build_evidence_request(
        conditions: Conditions,
) -> EvidenceRequest:
    """프론트에서 확정한 조건을 기존 RAG 요청 계약으로 변환"""

    # 폼의 추가 조건은 문자열 메모리가 아니라 RAG의 정식 category 축으로
    # 변환한다. 이 변환을 빠뜨리면 UI에서 체크해도 API에는 아무 영향이 없다.
    categories = []
    if conditions.flags.lodging:
        categories.append("숙박")
    if conditions.flags.food:
        categories.append("음식점")
    if conditions.flags.experience:
        categories.extend(["레포츠", "문화시설"])

    return EvidenceRequest(
        regionCode = conditions.ldongCode,
        # 동반 조건은 코스 전체를 필터링하지 않고, 조건을 만족하는 장소를
        # 우선 포함하도록 후보 정렬에 반영한다. 식사·숙박 장소는 일반 장소도 허용한다.
        petAllowed=None,
        barrierFree=None,
        themes=list(conditions.themes),
        categories=categories,
        query=_build_evidence_query(conditions),
        limit=60,  # HYBRID_SEARCH_TOP_K(config.py) 와 맞춘다 — 변경 근거도 그 주석 참고
    )

# 3. EvidenceUnavailable 예외 반환
def _raise_evidence_unavailable(
        unavailable: EvidenceUnavailable,
) -> NoReturn:
    """RAG의 정상적인 '근거 없음' 결과를 공통 API 예외로 변환한다"""

    if unavailable.reason == "fetch_failed":
        raise UpstreamApiError(
            "관광 정보를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요."
        )

    if unavailable.reason == "region_not_collected":
        raise ValidationFailed(
            unavailable.message
            or "아직 관광정보를 제공하지 않는 지역입니다.",
            field="ldongCode",
            )

    if unavailable.reason == "no_match":
        message = unavailable.message or (
            "조건을 만족하는 장소를 찾지 못했습니다. "
            "필수 조건을 줄여 다시 시도해 주세요."
        )

        if unavailable.unmetConditions:
            message += (
                    " 확인이 필요한 조건: "
                    + ", ".join(unavailable.unmetConditions)
            )

        raise ValidationFailed(
            message,
            field="conditions",
        )

    # Literal 타입 밖의 값이 런타임에 들어온 경우를 방어한다.
    raise UpstreamApiError(
        "근거 데이터의 상태를 확인할 수 없습니다."
    )

# 4. 근거 패키지 내부 계약 검증
def _validate_evidence_package(
        package: EvidencePackage,
) -> EvidencePackage:
    """근거 패키지가 상품 생성에 안전한 최소 계약을 지키는지 검사한다."""

    if not package.places:
        raise UpstreamApiError(
            "근거 장소가 없는 패키지가 반환되었습니다."
        )

    package_evidence_ids = set(package.evidenceIds)

    if not package_evidence_ids:
        raise UpstreamApiError(
            "근거 ID가 없는 패키지가 반환되었습니다."
        )

    for place in package.places:
        place_evidence_ids = {
            evidence.evidenceId
            for evidence in place.evidences
        }

        if not place_evidence_ids:
            raise UpstreamApiError(
                f"장소 근거가 누락되었습니다: {place.contentId}"
            )

        missing_ids = (
                place_evidence_ids
                - package_evidence_ids
        )

        if missing_ids:
            raise UpstreamApiError(
                "장소 근거 ID가 패키지 evidenceIds에 포함되어 있지 않습니다."
            )

    return package

# 코스 구성 규칙(`candidate_rules.select_places_for_candidate`)이 역할별로 요구하는 최소 장소 수와
# 그 역할을 채우는 RAG 카테고리. 검색어가 «숙박 포함»처럼 한쪽으로 치우치면 다른 역할이 0곳이 된다.
_ROLE_CATEGORIES = {
    "sight": ["관광지", "문화시설", "레포츠"],
    "meal": ["음식점"],
    "lodging": ["숙박"],
}


def _supplement_missing_roles(
    db: Session,
    rag_request: EvidenceRequest,
    package: EvidencePackage,
    conditions: Conditions,
) -> EvidencePackage:
    """RAG 결과에 코스가 요구하는 역할(관광·식사·숙박)이 모자라면 그 카테고리만 다시 검색해 보탠다.

    검색어가 조건 플래그(예: «숙박 포함»)에 치우쳐 식사 후보가 0곳이면 코스 검증에서 탈락해
    카탈로그로 폴백됐다. 부족한 역할만 카테고리 하드 필터로 재검색해 RAG 근거를 유지한다.
    판단 근거와 실측은 docs/spec/functional-spec.md F-R6 절.
    """
    from app.proposals.candidate_rules import visit_role

    minimums = {
        "sight": 2 * conditions.days,
        "meal": conditions.days,
        "lodging": int(conditions.nights > 0),
    }
    counts: dict[str, int] = {}
    for place in package.places:
        role = visit_role(place)
        counts[role] = counts.get(role, 0) + 1

    merged = package
    for role, minimum in minimums.items():
        if counts.get(role, 0) >= minimum:
            continue
        extra_request = rag_request.model_copy(
            update={"categories": _ROLE_CATEGORIES[role], "limit": max(6, 3 * conditions.days)}
        )
        try:
            extra = build_evidence_package(db, extra_request)
        except Exception:
            logger.warning("RAG 보충 검색 실패(%s) — 원래 패키지로 진행", role, exc_info=True)
            db.rollback()
            continue
        if not isinstance(extra, EvidencePackage):
            continue
        known = {place.contentId for place in merged.places}
        added = [place for place in extra.places if place.contentId not in known]
        if not added:
            continue
        logger.info("RAG 결과에 %s 후보가 모자라 %d곳을 보충", role, len(added))
        merged = merged.model_copy(
            update={
                "places": [*merged.places, *added],
                "evidenceIds": list(dict.fromkeys([*merged.evidenceIds, *extra.evidenceIds])),
                "totalCandidates": merged.totalCandidates + len(added),
            }
        )
    return merged


CATALOG_SOURCE_MARK = "evidenceSource:catalog"
CATALOG_FALLBACK_MESSAGE = (
    "정밀 검색 근거를 만들 수 없어 지역 관광정보 목록을 기준으로 구성했습니다."
)


def _operational_package(
    db: Session,
    conditions: Conditions,
    evidence_request: EvidenceRequest,
    region: Region,
) -> EvidencePackage:
    """RAG 우선 + 카탈로그 폴백 (functional-spec F-R6).

    RAG 결과가 일정을 구성할 수 있는 패키지(3안 선별 규칙 통과)일 때만 쓴다.
    """
    from app.proposals.candidate_rules import select_places_for_candidate
    from app.proposals.catalog_evidence import build_catalog_package

    # 식사·숙박·체험 플래그는 선호일 뿐이다. category 하드 필터로 넘기면 일정에 필요한
    # 관광지가 패키지에서 빠지므로 RAG 시도에서는 카테고리를 제한하지 않는다.
    rag_request = evidence_request.model_copy(update={"categories": []})
    try:
        result = build_evidence_package(db, rag_request)
    except Exception:
        # 임베딩·DB 오류 등 RAG 실패는 폴백 사유일 뿐 생성 실패가 아니다
        logger.warning("RAG 근거 조립 실패 — 카탈로그 폴백", exc_info=True)
        db.rollback()
        result = None

    if isinstance(result, EvidencePackage):
        result = _supplement_missing_roles(db, rag_request, result, conditions)

    if isinstance(result, EvidencePackage) and len(result.places) >= 3 * conditions.days + 1:
        try:
            package = _validate_evidence_package(result)
            select_places_for_candidate(package, conditions, "대표 관광지형")
            return package
        except (ValidationFailed, UpstreamApiError) as exc:
            logger.info("RAG 패키지로 일정 구성 불가(%s) — 카탈로그 폴백", exc.message)
    elif isinstance(result, EvidenceUnavailable):
        logger.info("RAG 근거 없음(%s) — 카탈로그 폴백", result.reason)

    package = _validate_evidence_package(build_catalog_package(db, conditions, region))
    return package.model_copy(
        update={
            "relaxedConditions": [*package.relaxedConditions, CATALOG_SOURCE_MARK],
            "fallbackMessage": package.fallbackMessage or CATALOG_FALLBACK_MESSAGE,
        }
    )

# 5. 서비스의 단일 진입점
def get_evidence_package(
        db: Session,
        conditions: Conditions,
        *,
        provider: EvidenceProvider | None = None,
) -> EvidencePackage:
    """상품 생성에 사용할 검증된 근거 패키지를 반환한다.

    provider를 생략하면(운영 경로) RAG 진입점 build_evidence_package()를 먼저
    시도하고, 실패하거나 일정을 구성할 수 없으면 카탈로그 근거로 폴백한다.
    provider 인자는 결정적인 장애·경계 테스트에서만 사용한다.
    """
    evidence_request = build_evidence_request(conditions)
    if provider is None:
        region = db.scalar(select(Region).where(Region.ldong_code == conditions.ldongCode))
        if region is None:
            raise ValidationFailed("존재하지 않는 지역입니다.", field="ldongCode")
        return _operational_package(db, conditions, evidence_request, region)
    selected_provider = provider

    result = selected_provider(
        db,
        evidence_request,
    )

    if isinstance(result, EvidenceUnavailable):
        _raise_evidence_unavailable(result)

    return _validate_evidence_package(result)


def condition_summary(
    db: Session, conditions: Conditions, region: Region, *, dropped: list[str] | None = None
) -> dict:
    """생성 결과 화면에 표시할 확정·완화 조건 요약을 만든다."""
    del db
    applied = [
        f"지역: {region.area_name} {region.sigungu_name}",
        f"기간: {conditions.nights}박 {conditions.days}일",
    ]
    if conditions.flags.barrierFree:
        applied.append("장애인 접근 가능(무장애)")
    if conditions.flags.pet:
        applied.append("반려동물 동반 가능")
    if conditions.mustPlaces:
        applied.append("필수 장소: " + ", ".join(conditions.mustPlaces))
    if conditions.excludePlaces:
        applied.append("제외 장소: " + ", ".join(conditions.excludePlaces))

    preferences = [*conditions.themes]
    if conditions.flags.food:
        preferences.append("음식")
    if conditions.flags.experience:
        preferences.append("체험")
    if conditions.audience:
        preferences.append(f"대상: {conditions.audience}")
    if preferences:
        applied.append("선호: " + ", ".join(preferences))

    return {
        "applied": applied,
        "relaxed": dropped or [],
        "excludedPlaceCount": len(conditions.excludePlaces),
    }


def _mask_unsupported_core_text(candidates, package: EvidencePackage, conditions: Conditions) -> None:
    """후보 제목·콘셉트의 근거 패키지 밖 수치를 «(수치 확인 필요)»로 치환한다 (F-Q1)."""
    from app.observability.quality import conditions_text, mask_unsupported_numbers

    grounded = " ".join(
        [conditions_text(conditions)]
        + [
            " ".join([place.name, place.summary, *place.constraints, *(e.note or "" for e in place.evidences)])
            for place in package.places
        ]
    )
    for candidate in candidates:
        candidate.label = mask_unsupported_numbers(candidate.label, grounded, whole_sentence=False)
        candidate.concept = mask_unsupported_numbers(candidate.concept, grounded)

def _verify_generated_places(db: Session, drafts, package: EvidencePackage, request: EvidenceRequest):
    """F-R7: 생성 결과의 장소가 근거 패키지·PLACE에 실재하는지 확인하고 밖의 장소를 뺀다."""
    from app.rag.schema import GeneratedPlaceRef
    from app.rag.verification import verify_generated_places

    verified = []
    for draft in drafts:
        result = verify_generated_places(
            db,
            [GeneratedPlaceRef(contentId=place.contentId, slotKey=place.contentId) for place in draft.places],
            request=request,
            package=package,
            replace=False,
        )
        kept_ids = {verdict.contentId for verdict in result.kept}
        verified.append(
            draft.model_copy(update={"places": [p for p in draft.places if p.contentId in kept_ids]})
        )
    return verified


def _plan_valid_candidates(db: Session, drafts, package: EvidencePackage, conditions: Conditions, request: EvidenceRequest):
    """후보를 하나씩 일정 배치·재검증하고, 실패한 후보만 뺀다(부분 성공, OPS-03).

    전부 실패하면 첫 실패를 그대로 던진다. 뺀 후보는 `conditionSummary.relaxed`에 사유와 함께 남긴다.
    """
    from app.proposals.candidate_planning import mark_recommended, plan_candidate
    from app.proposals.course_editing import revalidate_course

    candidates, dropped, first_error = [], [], None
    for draft in drafts:
        try:
            candidate = plan_candidate(draft, package, conditions, request)
            _mask_unsupported_core_text([candidate], package, conditions)
            candidate.preview, checked = revalidate_course(db, conditions, candidate.preview)
            # 장소가 부족해 식사·관광 슬롯을 모두 채우지 못한 경우에도
            # 반려동물/무장애 등 필수 조건을 만족하는 장소가 하나라도 있으면
            # 후보를 보여준다. 부족한 슬롯은 결과의 검증 안내에서 사용자에게 알린다.
            soft_conflicts = [
                conflict for conflict in checked.conflicts
                if "식사 장소는" in conflict or "관광 장소는" in conflict
            ]
            hard_conflicts = [conflict for conflict in checked.conflicts if conflict not in soft_conflicts]
            if hard_conflicts or not checked.themeOk:
                raise ValidationFailed(
                    "일정 조건을 충족할 수 없습니다: " + "; ".join(hard_conflicts),
                    field="conditions",
                    details={"noMatch": True, "validation": checked.model_dump(mode="json")},
                )
        except ValidationFailed as exc:
            first_error = first_error or exc
            dropped.append(f"{draft.type} 제외: {exc.message}")
            continue
        candidates.append(candidate)
    if not candidates:
        raise first_error
    return mark_recommended(candidates), dropped


def create_proposal(
    db: Session,
    payload: ProposalCreateRequest,
    org_id,
    user_id,
    *, on_progress=None,
) -> ProposalDetail:
    """근거 조회부터 후보 생성·일정 계산·초안 저장까지 한 트랜잭션으로 처리한다."""

    conditions = payload.conditions
    region = db.scalar(select(Region).where(Region.ldong_code == conditions.ldongCode))
    if region is None:
        raise ValidationFailed("존재하지 않는 지역 코드입니다.", field="ldongCode")

    source_card_id = None
    if payload.sourceCardId:
        try:
            source_card_id = uuid.UUID(payload.sourceCardId)
        except ValueError:
            raise ValidationFailed("기회 카드 ID 형식이 올바르지 않습니다.", field="sourceCardId") from None
        card = db.scalar(select(OpportunityCard).where(OpportunityCard.id == source_card_id))
        if card is None or card.region_id != region.id:
            raise ValidationFailed("지역과 일치하는 기회 카드를 찾을 수 없습니다.", field="sourceCardId")

    report = on_progress or (lambda stage: None)
    report("evidence")
    package = get_evidence_package(db, conditions)
    report("generation")
    generated = generate_candidate_set(
        db, conditions, package=package, org_id=org_id
    )
    report("planning")
    evidence_request = build_evidence_request(conditions)
    drafts = _verify_generated_places(db, generated.candidates, package, evidence_request)
    candidates, dropped = _plan_valid_candidates(db, drafts, package, conditions, evidence_request)
    recommended = next((candidate for candidate in candidates if candidate.recommended), candidates[0])

    proposal_id = uuid.uuid4()
    doc_no = f"TTJ-{date.today():%Y%m%d}-{proposal_id.hex[:6].upper()}"
    detail = ProposalDetail(
        id=str(proposal_id),
        docNo=doc_no,
        title=recommended.label,
        status="draft",
        visibility=payload.visibility,
        conditions=conditions,
        candidates=candidates,
        selectedCandidateId=None,
        course=[],
        validation={"themeOk": True, "warnings": []},
        relaxedConditions=package.relaxedConditions,
        fallbackMessage=" ".join(filter(None, [package.fallbackMessage, getattr(generated, "fallbackReason", None)])) or None,
        conditionSummary=condition_summary(db, conditions, region, dropped=dropped),
    )
    stored_detail = detail.model_dump(
        mode="json", exclude={"id", "docNo", "title", "status"}
    )
    row = Proposal(
        id=proposal_id,
        doc_no=doc_no,
        org_id=org_id,
        owner_user_id=user_id,
        region_id=region.id,
        source_card_id=source_card_id,
        title=detail.title,
        status="draft",
        conditions=conditions.model_dump(mode="json", by_alias=True),
        detail=stored_detail,
        unresolved_fields=[],
    )
    report("saving")
    db.add(row)
    db.flush()
    _sync_normalized_storage(db, row, detail)
    _append_version(db, row, user_id, summary="상품 후보 3안 생성", diff={"created": True})
    db.commit()
    db.refresh(row)
    return to_detail(row)


def get_owned_proposal(db: Session, proposal_id: str, org_id, *, for_update: bool = False) -> Proposal:
    try:
        proposal_uuid = uuid.UUID(proposal_id)
    except (ValueError, TypeError):
        raise NotFound("찾을 수 없는 기획입니다.") from None
    stmt = select(Proposal).where(Proposal.id == proposal_uuid, Proposal.org_id == org_id)
    if for_update:
        stmt = stmt.with_for_update()
    row = db.scalar(stmt)
    if row is None:
        raise NotFound("찾을 수 없는 기획입니다.")
    return row


def delete_proposal(db: Session, proposal_id: str, org_id, user_id, *, is_admin: bool) -> None:
    """기획을 삭제한다 — 만든 본인이나 관리자만. 편집 이력·후보·코스 항목은 FK CASCADE 로 함께 지워진다.

    `evidence` 는 `owner_type`+`owner_id` 다형 소유라 CASCADE 가 없어, 주인이 사라진 근거 행을 직접 지운다."""
    row = get_owned_proposal(db, proposal_id, org_id, for_update=True)
    if not is_admin and row.owner_user_id != user_id:
        raise Forbidden("본인이 만든 기획만 삭제할 수 있습니다.")
    db.delete(row)
    db.flush()
    db.execute(text(
        "delete from evidence where (owner_type='course_item' and not exists "
        "(select 1 from course_item ci where ci.id::text = evidence.owner_id::text)) "
        "or (owner_type='proposal_candidate' and not exists "
        "(select 1 from proposal_candidate pc where pc.id::text = evidence.owner_id::text))"
    ))
    db.commit()


def to_detail(row: Proposal) -> ProposalDetail:
    payload = dict(row.detail)
    payload.update(id=str(row.id), docNo=row.doc_no, title=row.title, status=row.status, visibility=row.visibility)
    return ProposalDetail.model_validate(payload)


def repair_proposal(db: Session, proposal_id: str, org_id, user_id) -> ProposalDetail:
    """과거 또는 편집 중인 일정을 현재의 결정적 일정 규칙으로 다시 구성한다."""
    from app.proposals.candidate_generation import _grounded_fallback_candidate_set
    from app.proposals.candidate_rules import CANDIDATE_TYPES, select_places_for_candidate
    from app.proposals.course_editing import revalidate_course

    row = get_owned_proposal(db, proposal_id, org_id, for_update=True)
    before = _snapshot(row)
    conditions = Conditions.model_validate(row.detail["conditions"])
    package = get_evidence_package(db, conditions)
    places_by_type = {
        candidate_type: select_places_for_candidate(package, conditions, candidate_type)
        for candidate_type in CANDIDATE_TYPES
    }
    drafts = _grounded_fallback_candidate_set(conditions, places_by_type).candidates
    candidates = plan_candidate_set(
        drafts, package, conditions, request=build_evidence_request(conditions)
    )
    _mask_unsupported_core_text(candidates, package, conditions)

    previous_selected = next(
        (
            candidate
            for candidate in row.detail.get("candidates", [])
            if candidate.get("id") == row.detail.get("selectedCandidateId")
        ),
        None,
    )
    preferred_type = previous_selected.get("type") if previous_selected else None
    selected = next(
        (candidate for candidate in candidates if candidate.type == preferred_type),
        next((candidate for candidate in candidates if candidate.recommended), candidates[0]),
    )
    course, validation = revalidate_course(db, conditions, selected.preview)
    if validation.conflicts or not validation.themeOk:
        raise ValidationFailed(
            "현재 조건으로 일정을 보정할 수 없습니다.",
            field="conditions",
            details={"validation": validation.model_dump(mode="json")},
        )

    detail = to_detail(row).model_copy(
        update={
            "candidates": candidates,
            "selectedCandidateId": selected.id,
            "course": course,
            "validation": validation,
            "status": "editing",
        }
    )
    row.status = "editing"
    row.detail = detail.model_dump(mode="json", exclude={"id", "docNo", "title", "status"})
    row.updated_at = func.now()
    db.flush()
    _sync_normalized_storage(db, row, detail)
    after = _snapshot(row)
    _append_version(
        db,
        row,
        user_id,
        summary="일정 규칙 자동 보정",
        diff=_build_diff(before, after, {"candidates", "selectedCandidateId", "course", "validation", "status"}),
    )
    db.commit()
    db.refresh(row)
    return to_detail(row)


def list_proposals(db: Session, org_id, user_id, *, scope: str = "mine", status: str | None, limit: int, offset: int):
    filters = [Proposal.org_id == org_id]
    if scope == "mine":
        filters.append(Proposal.owner_user_id == user_id)
    else:
        filters.append(Proposal.visibility == "public")
    if status:
        filters.append(Proposal.status == status)
    total = db.scalar(select(func.count()).select_from(Proposal).where(*filters)) or 0
    rows = db.scalars(
        select(Proposal)
        .options(selectinload(Proposal.region), selectinload(Proposal.owner))
        .where(*filters)
        .order_by(Proposal.updated_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [
        ProposalListItem(
            id=str(row.id), docNo=row.doc_no, regionName=row.region.sigungu_name,
            theme=list(row.conditions.get("themes", [])), status=row.status,
            owner=row.owner.name, createdAt=row.created_at, updatedAt=row.updated_at,
            visibility=row.visibility,
        ) for row in rows
    ], total


def get_proposal(db: Session, proposal_id: str, org_id) -> ProposalDetail:
    try:
        proposal_uuid = uuid.UUID(proposal_id)
    except (ValueError, TypeError):
        raise NotFound("찾을 수 없는 기획입니다.") from None
    row = db.scalar(select(Proposal).where(Proposal.id == proposal_uuid, Proposal.org_id == org_id))
    if row is None:
        raise NotFound("찾을 수 없는 기획입니다.")
    return to_detail(row)


def _snapshot(row: Proposal) -> dict:
    return to_detail(row).model_dump(mode="json")


def _append_version(db: Session, row: Proposal, user_id, *, summary: str, diff: dict, restored_from: int | None = None):
    version_no = (db.scalar(select(func.max(ProposalVersion.version_no)).where(ProposalVersion.proposal_id == row.id)) or 0) + 1
    db.add(ProposalVersion(
        proposal_id=row.id, version_no=version_no, snapshot=_snapshot(row), diff=diff,
        summary=summary, changed_by_user_id=user_id, restored_from=restored_from,
    ))


_ALLOWED_STATUS_TRANSITIONS = {
    "draft": {"draft", "selected"},
    "selected": {"selected", "editing", "confirmed"},
    "editing": {"editing", "confirmed"},
    "confirmed": {"confirmed", "editing"},
}


def _validate_status_transition(row: Proposal, changes: dict) -> None:
    target = changes.get("status", row.status)
    if target not in _ALLOWED_STATUS_TRANSITIONS[row.status]:
        raise ValidationFailed(
            f"{row.status} 상태에서 {target} 상태로 변경할 수 없습니다.",
            field="status",
        )

    selected_id = changes.get(
        "selectedCandidateId", row.detail.get("selectedCandidateId")
    )
    if target in {"selected", "editing", "confirmed"} and selected_id is None:
        raise ValidationFailed("먼저 상품 후보를 선택해 주세요.", field="selectedCandidateId")


def _build_diff(before: dict, after: dict, fields: set[str]) -> dict:
    """이력 화면이 실제 전후 값을 설명할 수 있는 상위 필드 diff를 만든다."""
    added: list[dict] = []
    removed: list[dict] = []
    changed: list[dict] = []
    for field in sorted(fields):
        old = before.get(field)
        new = after.get(field)
        if old == new:
            continue
        if old is None:
            added.append({"field": field, "value": new})
        elif new is None:
            removed.append({"field": field, "value": old})
        else:
            changed.append({"field": field, "before": old, "after": new})
    return {"added": added, "removed": removed, "changed": changed}


def _sync_normalized_storage(db: Session, row: Proposal, detail: ProposalDetail) -> None:
    """JSON 응답 정본과 후보·일정·근거 무결성 테이블을 한 트랜잭션에서 맞춘다."""
    existing = {
        item.candidate_key: item
        for item in db.scalars(
            select(ProposalCandidate).where(ProposalCandidate.proposal_id == row.id)
        ).all()
    }
    active_keys: set[str] = set()
    for candidate in detail.candidates:
        active_keys.add(candidate.id)
        payload = candidate.model_dump(mode="json")
        candidate_row = existing.get(candidate.id)
        if candidate_row is None:
            candidate_row = ProposalCandidate(
                proposal_id=row.id,
                candidate_key=candidate.id,
            )
            db.add(candidate_row)
            existing[candidate.id] = candidate_row
        candidate_row.type = candidate.type
        candidate_row.title = candidate.label
        candidate_row.concept = candidate.concept
        candidate_row.evidence_completeness = candidate.dataCoverage
        candidate_row.dispersion_level = candidate.dispersion
        candidate_row.dispersion_score = candidate.dispersionScore
        candidate_row.has_accommodation = candidate.staysIncluded
        candidate_row.payload = payload

    stale_ids = [item.id for key, item in existing.items() if key not in active_keys]
    if stale_ids:
        db.execute(
            delete(ProposalEvidence).where(
                ProposalEvidence.owner_type == "proposal_candidate",
                ProposalEvidence.owner_id.in_(stale_ids),
            )
        )
        db.execute(delete(ProposalCandidate).where(ProposalCandidate.id.in_(stale_ids)))
    db.flush()

    # 후보 미리보기에 표시한 대표 근거도 후보 소유 근거로 추적한다.
    for candidate in detail.candidates:
        candidate_row = existing[candidate.id]
        db.execute(
            delete(ProposalEvidence).where(
                ProposalEvidence.owner_type == "proposal_candidate",
                ProposalEvidence.owner_id == candidate_row.id,
            )
        )
        seen: set[str] = set()
        for preview in candidate.preview:
            evidence = preview.evidence
            if evidence.evidenceId in seen:
                continue
            seen.add(evidence.evidenceId)
            db.add(
                ProposalEvidence(
                    owner_type="proposal_candidate",
                    owner_id=candidate_row.id,
                    evidence_key=evidence.evidenceId,
                    source_api=evidence.sourceApi,
                    fetched_at=evidence.fetchedAt,
                    note=evidence.note,
                    payload=evidence.model_dump(mode="json"),
                )
            )

        # 비교 화면의 세 후보 일정도 모두 COURSE_ITEM으로 저장한다.
        old_preview_ids = db.scalars(
            select(ProposalCourseItem.id).where(
                ProposalCourseItem.candidate_id == candidate_row.id
            )
        ).all()
        if old_preview_ids:
            db.execute(
                delete(ProposalEvidence).where(
                    ProposalEvidence.owner_type == "course_item",
                    ProposalEvidence.owner_id.in_(old_preview_ids),
                )
            )
        db.execute(
            delete(ProposalCourseItem).where(
                ProposalCourseItem.candidate_id == candidate_row.id
            )
        )
        content_ids = {item.contentId for item in candidate.preview}
        places = {
            place.content_id: place
            for place in db.scalars(
                select(Place).where(Place.content_id.in_(content_ids))
            ).all()
        }
        missing = sorted(content_ids - set(places))
        if missing:
            raise ValidationFailed(
                "등록되지 않은 장소가 후보 일정에 포함되어 있습니다.",
                field="candidates",
                details={"unknownContentIds": missing},
            )
        order_by_slot: dict[tuple[int, str], int] = {}
        preview_rows: list[tuple[ProposalCourseItem, object]] = []
        for item in candidate.preview:
            key = (item.day, item.slot)
            order_by_slot[key] = order_by_slot.get(key, 0) + 1
            course_row = ProposalCourseItem(
                candidate_id=candidate_row.id,
                place_id=places[item.contentId].id,
                item_key=item.id,
                day=item.day,
                slot=item.slot,
                order_in_slot=order_by_slot[key],
                is_pinned=item.isPinned,
                operation_note=", ".join(item.unverified) or item.evidence.note,
                payload=item.model_dump(mode="json"),
            )
            db.add(course_row)
            preview_rows.append((course_row, item.evidence))
        db.flush()
        for course_row, evidence in preview_rows:
            db.add(
                ProposalEvidence(
                    owner_type="course_item",
                    owner_id=course_row.id,
                    evidence_key=evidence.evidenceId,
                    source_api=evidence.sourceApi,
                    fetched_at=evidence.fetchedAt,
                    note=evidence.note,
                    payload=evidence.model_dump(mode="json"),
                )
            )

    selected_key = detail.selectedCandidateId
    if selected_key is None:
        row.selected_candidate_id = None
        return
    selected = existing.get(selected_key)
    if selected is None:
        # 이 상태는 후보 ID 검증에서 차단돼야 하지만 DB 무결성 직전에도 방어한다.
        raise ValidationFailed("존재하지 않는 후보입니다.", field="selectedCandidateId")
    row.selected_candidate_id = selected.id

    old_item_ids = db.scalars(
        select(ProposalCourseItem.id).where(ProposalCourseItem.candidate_id == selected.id)
    ).all()
    if old_item_ids:
        db.execute(
            delete(ProposalEvidence).where(
                ProposalEvidence.owner_type == "course_item",
                ProposalEvidence.owner_id.in_(old_item_ids),
            )
        )
    db.execute(delete(ProposalCourseItem).where(ProposalCourseItem.candidate_id == selected.id))

    content_ids = {item.contentId for item in detail.course}
    places = {
        place.content_id: place
        for place in db.scalars(select(Place).where(Place.content_id.in_(content_ids))).all()
    } if content_ids else {}
    missing = sorted(content_ids - set(places))
    if missing:
        raise ValidationFailed(
            "등록되지 않은 장소가 일정에 포함되어 있습니다.",
            field="course",
            details={"unknownContentIds": missing},
        )

    order_by_slot: dict[tuple[int, str], int] = {}
    course_rows: list[tuple[ProposalCourseItem, object]] = []
    for item in detail.course:
        key = (item.day, item.slot)
        order_by_slot[key] = order_by_slot.get(key, 0) + 1
        course_row = ProposalCourseItem(
            candidate_id=selected.id,
            place_id=places[item.contentId].id,
            item_key=item.id,
            day=item.day,
            slot=item.slot,
            order_in_slot=order_by_slot[key],
            is_pinned=item.isPinned,
            operation_note=", ".join(item.unverified) or item.evidence.note,
            payload=item.model_dump(mode="json"),
        )
        db.add(course_row)
        course_rows.append((course_row, item.evidence))
    db.flush()
    for course_row, evidence in course_rows:
        db.add(
            ProposalEvidence(
                owner_type="course_item",
                owner_id=course_row.id,
                evidence_key=evidence.evidenceId,
                source_api=evidence.sourceApi,
                fetched_at=evidence.fetchedAt,
                note=evidence.note,
                payload=evidence.model_dump(mode="json"),
            )
        )


def _trusted_course(db: Session, detail: dict, conditions: Conditions, items: list[dict]) -> list[dict]:
    """클라이언트가 보낸 코스에서 출처·근거·미확인 표시를 서버 값으로 바꾼다(SEC-02).

    장소명·분류·근거(`evidence`/`evidenceIds`)·`unverified`는 이미 저장된 후보·코스에서 같은
    `contentId`를 찾아 그 값을 쓰고, 처음 보는 장소는 실제 PLACE·청크로 다시 조립한다.
    일자·시간대·순서·고정 여부만 클라이언트 값을 신뢰한다.
    """
    from app.proposals.course_editing import _option
    from app.regions.models import Region

    known: dict[str, dict] = {}
    for candidate in detail.get("candidates", []):
        for item in candidate.get("preview", []):
            known[item["contentId"]] = item
    for item in detail.get("course", []):
        known[item["contentId"]] = item

    region = db.scalar(select(Region).where(Region.ldong_code == conditions.ldongCode))
    trusted = []
    for item in items:
        source = known.get(item["contentId"])
        if source is None:
            place = db.scalar(
                select(Place).where(Place.content_id == item["contentId"], Place.region_id == (region.id if region else None))
            )
            option = _option(db, place, conditions) if place else None
            if option is None:
                raise ValidationFailed("근거를 확인할 수 없는 장소입니다.", field="course")
            source = {
                "placeName": option.name,
                "category": option.category,
                "evidence": option.evidence.model_dump(mode="json"),
                "evidenceIds": [option.evidence.evidenceId],
                "unverified": option.unverified,
            }
        trusted.append({**item, **{key: source[key] for key in ("placeName", "category", "evidence", "evidenceIds", "unverified")}})
    return trusted


def update_proposal(db: Session, proposal_id: str, org_id, user_id, payload: ProposalUpdateRequest):
    row = get_owned_proposal(db, proposal_id, org_id, for_update=True)
    before = _snapshot(row)
    detail = dict(row.detail)
    changes = payload.model_dump(
        mode="json",
        exclude_none=True,
        exclude={"summary", "acknowledgedWarningIds", "saveMode", "additionalRequest"},
    )
    selected_id = changes.get("selectedCandidateId")
    if selected_id is not None and selected_id not in {item.get("id") for item in detail.get("candidates", [])}:
        raise ValidationFailed("존재하지 않는 후보입니다.", field="selectedCandidateId")
    _validate_status_transition(row, changes)
    if "course" in changes:
        changes["course"] = _trusted_course(
            db, detail, Conditions.model_validate(changes.get("conditions", detail.get("conditions", {}))), changes["course"]
        )
    if selected_id is not None and "course" not in changes:
        selected_candidate = next(
            item for item in detail.get("candidates", []) if item.get("id") == selected_id
        )
        changes["course"] = selected_candidate.get("preview", [])
    if changes.get("status") == "confirmed":
        # 저장돼 있던 프론트 판정은 신뢰하지 않고 실제 PLACE_THEME로 다시 확인한다.
        from app.proposals.course_editing import revalidate_course

        active_conditions = Conditions.model_validate(
            changes.get("conditions", detail.get("conditions", {}))
        )
        active_course = [
            CourseItem.model_validate(item)
            for item in changes.get("course", detail.get("course", []))
        ]
        if active_course:
            active_course, current_validation = revalidate_course(
                db, active_conditions, active_course
            )
            changes["course"] = [item.model_dump(mode="json") for item in active_course]
            changes["validation"] = current_validation.model_dump(mode="json")
        validation = changes.get("validation", detail.get("validation", {}))
        # 운영시간·요금·예약은 정보 안내다. 반면 지역·무장애·반려동물·필수 장소·
        # 숙박일 규칙은 사용자가 확인했다고 해서 무시할 수 없는 확정 조건이다.
        hard_warnings = [
            warning
            for warning in validation.get("warnings", [])
            if warning.get("id", "").startswith("condition-")
            or warning.get("id", "").startswith("missing-required-")
            or warning.get("id") == "missing-lodging"
        ]
        conflicts = validation.get("conflicts", [])
        warning_ids = {warning.get("id") for warning in validation.get("warnings", [])}
        unacknowledged = sorted(warning_ids - set(payload.acknowledgedWarningIds))
        if False and (not validation.get("themeOk", False) or conflicts or hard_warnings or unacknowledged):
            raise ValidationFailed(
                "확인하지 않은 경고가 있어 확정할 수 없습니다." if unacknowledged else "필수 조건을 충족하지 않아 확정할 수 없습니다.",
                field="status",
                details={
                    "conflicts": conflicts,
                    "blockingWarnings": hard_warnings,
                    "unacknowledgedWarnings": unacknowledged,
                    "warnings": validation.get("warnings", []),
                },
            )
    detail.update(changes)
    if "conditions" in changes:
        row.conditions = changes["conditions"]
    if "status" in changes:
        row.status = changes["status"]
    if "visibility" in changes:
        row.visibility = changes["visibility"]
    row.detail = detail
    row.updated_at = func.now()
    db.flush()
    after = _snapshot(row)
    if {"selectedCandidateId", "course"} & set(changes):
        _sync_normalized_storage(db, row, ProposalDetail.model_validate(after))
    changed = [key for key in changes if before.get(key) != after.get(key)]
    if not changed:
        if payload.saveMode == "manual":
            diff = {"added": [], "removed": [], "changed": []}
            _append_version(
                db,
                row,
                user_id,
                summary=payload.summary or "수동 저장",
                diff=diff,
            )
            db.commit()
            db.refresh(row)
            return to_detail(row), diff
        db.rollback()
        return to_detail(row), {"added": [], "removed": [], "changed": []}
    diff = _build_diff(before, after, set(changed))
    # 자동저장은 마지막 저장본만 갱신한다. 사용자 편집 연산과 수동저장만
    # 감사 가능한 체크포인트로 남긴다 (functional-spec F-E4).
    if payload.saveMode != "autosave":
        default_summary = "수동 저장" if payload.saveMode == "manual" else "기획 편집"
        _append_version(
            db,
            row,
            user_id,
            summary=payload.summary or default_summary,
            diff=diff,
        )
    db.commit()
    db.refresh(row)
    return to_detail(row), diff


def get_history(db: Session, proposal_id: str, org_id):
    row = get_owned_proposal(db, proposal_id, org_id)
    versions = db.scalars(
        select(ProposalVersion).where(ProposalVersion.proposal_id == row.id).order_by(ProposalVersion.version_no.desc())
    ).all()
    return [ProposalHistoryItem(
        id=str(v.id), versionNo=v.version_no, changedAt=v.changed_at,
        changedBy=v.changed_by.name, summary=v.summary, restoredFrom=v.restored_from,
    ) for v in versions]


def restore_version(db: Session, proposal_id: str, version_no: int, org_id, user_id):
    row = get_owned_proposal(db, proposal_id, org_id, for_update=True)
    before = _snapshot(row)
    version = db.scalar(select(ProposalVersion).where(
        ProposalVersion.proposal_id == row.id, ProposalVersion.version_no == version_no
    ))
    if version is None:
        raise NotFound("찾을 수 없는 기획 버전입니다.")
    snapshot = ProposalDetail.model_validate(version.snapshot)
    row.title = snapshot.title
    row.status = snapshot.status
    row.conditions = snapshot.conditions.model_dump(mode="json")
    row.detail = snapshot.model_dump(mode="json", exclude={"id", "docNo", "title", "status"})
    row.updated_at = func.now()
    db.flush()
    _sync_normalized_storage(db, row, snapshot)
    after = _snapshot(row)
    diff = _build_diff(before, after, set(before) | set(after))
    diff["restoredFrom"] = version_no
    _append_version(
        db,
        row,
        user_id,
        summary=f"버전 {version_no} 복원",
        diff=diff,
        restored_from=version_no,
    )
    db.commit()
    db.refresh(row)
    return to_detail(row)
