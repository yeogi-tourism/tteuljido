"""요청형 기획 서비스의 RAG 근거 공급 경계
상품 생성 코드가 RAG 내부 구현을 직접 알지 않도록,
근거 패키지 호출과 검증을 이 파일에 격리

실제 RAG가 준비되기 전에는 같은 호출 규격의 fixture provider를
주입해 서비스 계층을 실행할 수 있다.
"""

from collections.abc import Callable
from html import escape
import json
from pathlib import Path
import re
from typing import NoReturn

from pydantic import ValidationError
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.proposals import prompt_service
from app.proposals.schema import (
    ConditionFlags,
    Conditions,
    ParseResponse,
    ParseConditionsResponse,
    ParsedConditions,
)
from app.regions.models import Region, RegionAlias
from app.regions.service import resolve_by_name, sigungu_stem
from app.rag.evidence import build_evidence_package
from app.rag.schema import (
    EvidencePackage,
    EvidenceRequest,
    EvidenceUnavailable,
)
from app.shared.exceptions import (
    UpstreamApiError,
    ValidationFailed,
)
from app.shared.exceptions import LlmGenerationFailed
from app.shared.llm.base import LLMClient
from app.shared.llm.factory import get_llm_client
from app.shared.llm.preamble import SP_CORE

EvidenceProvider = Callable[
    [Session, EvidenceRequest],
    EvidencePackage | EvidenceUnavailable,
]

PARSE_PROMPT_NAME = "parse_conditions"
PARSE_MAX_OUTPUT_TOKENS = 800
_SENSITIVE_OUTPUT = re.compile(
    r"(?:<\/?data>|serviceKey=|\bsk-[A-Za-z0-9_-]+|\bAKIA[A-Z0-9]+|\b[0-9a-fA-F]{32,}\b)"
)
_THEME_TAXONOMY_PATH = Path(__file__).resolve().parents[1] / "prompts" / "theme_taxonomy.json"
_THEME_TAXONOMY: dict[str, list[str]] = json.loads(
    _THEME_TAXONOMY_PATH.read_text(encoding="utf-8")
)
_SUPPORTED_THEMES = set(_THEME_TAXONOMY)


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
    return bool(_SENSITIVE_OUTPUT.search(text))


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


def parse_request_conditions(
    db: Session, text: str, *, client: LLMClient | None = None
) -> ParseResponse:
    """활성 PRM-01과 LLM 팩토리로 자연어를 파싱하고 DB 지역 코드로 변환한다."""
    template = prompt_service.get_active_prompt(db, PARSE_PROMPT_NAME)
    llm = client or get_llm_client()
    schema = ParsedConditions.model_json_schema()

    # 잘린 출력·스키마 오류는 설정된 횟수까지만 재시도하고 중간 결과는 노출하지 않는다.
    for _attempt in range(settings.LLM_RETRY_MAX + 1):
        result = llm.generate(
            system=f"{SP_CORE}\n\n{template.content}",
            user=_build_parse_user_prompt(text),
            schema=schema,
            profile="strict",
            max_output_tokens=PARSE_MAX_OUTPUT_TOKENS,
        )
        if result.stop_reason == "rate_limited":
            # 같은 요청을 즉시 반복하면 무료 티어 한도만 더 압박한다.
            raise LlmGenerationFailed(
                "AI 요청이 잠시 많습니다. 1분 후 다시 시도해 주세요.",
                field="text",
                status_code=429,
                code="LLM_RATE_LIMITED",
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

    parts: list[str] = [
        conditions.regionLabel,
        *conditions.themes,  # 리스트 해체
    ]

    if conditions.audience.strip():
        parts.append(conditions.audience.strip())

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

    return " ".join(parts)

# 2. Conditions -> EvidenceRequest 변환 함수: Proposal 쪽 데이터인 Conditions를 RAG가 이해하는 EvidenceRequest로 변환
def build_evidence_request(
        conditions: Conditions,
) -> EvidenceRequest:
    """프론트에서 확정한 조건을 기존 RAG 요청 계약으로 변환"""

    return EvidenceRequest(
        regionCode = conditions.ldongCode,
        petAllowed= (
            True
            if conditions.flags.pet
            else None
        ),
        barrierFree=(
            True
            if conditions.flags.barrierFree
            else None
        ),
        themes=list(conditions.themes),
        query=_build_evidence_query(conditions),
        limit=30,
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

# 5. 서비스의 단일 진입점
def get_evidence_package(
        db: Session,
        conditions: Conditions,
        *,
        provider: EvidenceProvider | None = None,
) -> EvidencePackage:
    """상품 생성에 사용할 검증된 근거 패키지를 반환한다.

    provider를 생략하면 실제 RAG 진입점인
    build_evidence_package()를 사용한다

    테스트에서는 네트워크나 실제 검색을 호출 하지 않도록
    fixture provider를 주입한다.
    """
    evidence_request = build_evidence_request(conditions)
    selected_provider = provider or build_evidence_package

    result = selected_provider(
        db,
        evidence_request,
    )

    if isinstance(result, EvidenceUnavailable):
        _raise_evidence_unavailable(result)

    return _validate_evidence_package(result)
