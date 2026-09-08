"""실제 RAG 근거와 Gemini를 이용한 상품 후보 3안 생성"""

import json
from html import escape

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import settings
from app.proposals.candidate_rules import (
    CANDIDATE_TYPES,
    select_places_for_candidate,
)
from app.proposals.schema import (
    CandidateType,
    Conditions,
    GeneratedCandidateDraft,
    GeneratedCandidateResult,
    GeneratedCandidateSet,
)
from app.proposals.service import get_evidence_package
from app.rag.schema import EvidencePackage, EvidencePlace
from app.shared.exceptions import (
    LlmGenerationFailed,
    ValidationFailed,
)
from app.shared.llm.base import LLMClient
from app.shared.llm.factory import get_llm_client
from app.shared.llm.preamble import SP_CORE

MAX_OUTPUT_TOKENS = 2500

TYPE_INSTRUCTIONS: dict[CandidateType, str] = {
    "대표 관광지형": (
        "지역의 중심 관광지를 우선으로 구성하라. "
        "처음 방문하는 여행자가 지역의 대표성을 쉽게 느낄 수 있어야 한다."
    ),
    "체류시간 연장형": (
        "관광지만 나열하지 말고 숙박, 음식, 문화시설, 체험 또는 레포츠를 "
        "적절히 포함해 지역 체류시간이 늘어나도록 구성하라."
    ),
    "방문 분산형": (
        "중심 관광지에 일정이 집중되지 않도록 분산 후보 장소를 우선 활용하라. "
        "집중 위험도가 높은 장소는 최대 1곳만 사용하라."
    ),
}


def _place_count_range(conditions: Conditions, available: int) -> tuple[int, int]:
    """하루 2~3곳 규칙을 실제 근거 수 범위 안에서 계산한다."""

    minimum = conditions.days * 2
    maximum = conditions.days * 3
    if available < minimum:
        raise ValidationFailed(
            f"{conditions.days}일 일정을 만들려면 최소 {minimum}곳의 근거 장소가 필요합니다.",
            field="conditions",
        )
    return minimum, min(maximum, available)

def _serialize_place(place: EvidencePlace) -> dict:
    """Gemini에 제공할 장소 데이터를 필요한 정보만 남겨 직렬화"""

    return {
        "contentId": place.contentId,
        "name": place.name,
        "category": place.category,
        "summary": place.summary,
        "themes": place.themes,
        "rerankScore": place.rerankScore,
        "dataCompleteness": place.dataCompleteness,
        "isCentralPlace": place.isCentralPlace,
        "isDispersionCandidate": place.isDispersionCandidate,
        "concentrationRisk": place.concentrationRisk,
        "constraints": place.constraints,
        "evidenceIds": [
            evidence.evidenceId
            for evidence in place.evidences
        ],
    }

def _build_user_prompt(
        conditions: Conditions,
        candidate_type: CandidateType,
        places: list[EvidencePlace],
) ->  str:
    """확정 조건과 근거 장소를 Gemini 프롬프트로 조립"""

    safe_conditions = escape(
        json.dumps(
            conditions.model_dump(by_alias=True),
            ensure_ascii=False,
        ),
        quote=False,
    )

    safe_places = escape(
        json.dumps(
            [
                _serialize_place(place)
                for place in places
            ],
            ensure_ascii=False,
        ),
        quote=False,
    )

    minimum_places, maximum_places = _place_count_range(conditions, len(places))

    return f"""
다음 확정 조건과 관광 근거만 사용하여
'{candidate_type}' 상품 후보 하나를 생성하라.

후보 유형 규칙:
{TYPE_INSTRUCTIONS[candidate_type]}

반드시 지켜야 할 규칙:
1. places에 존재하는 contentId만 사용한다.
2. 장소명, 운영시간, 요금, 예약 여부를 추측하지 않는다.
3. 확인되지 않은 운영정보는 checkPoints에 작성한다.
4. 같은 contentId를 중복해서 사용하지 않는다.
5. title과 concept는 해당 후보 유형의 목적이 드러나야 한다.
6. 일정의 날짜와 시간대는 아직 만들지 않는다.
7. JSON 스키마에 없는 필드를 추가하지 않는다.
8. 장소는 {minimum_places}곳 이상 {maximum_places}곳 이하로 선택한다.
9. mustPlaces의 장소는 반드시 포함한다.
10. 숙박포함이 true이면 숙박 장소를 반드시 포함한다.

<data>
<conditions>
{safe_conditions}
</conditions>

<places>
{safe_places}
</places>
</data>
""".strip()

def _validate_grounding(
    draft: GeneratedCandidateDraft,
    allowed_places: list[EvidencePlace],
    conditions: Conditions,
) -> None:
    """Gemini가 근거에 없는 장소를 생성했는지 검사"""
    allowed_content_ids = {
        place.contentId
        for place in allowed_places
    }

    generated_content_ids = {
        place.contentId
        for place in draft.places
    }

    unknown_content_ids = (
            generated_content_ids
            - allowed_content_ids
    )

    if unknown_content_ids:
        raise LlmGenerationFailed(
            "Gemini가 근거 패키지에 없는 장소를 생성했습니다: "
            + ", ".join(sorted(unknown_content_ids))
        )

    generated_places = [
        place
        for place in allowed_places
        if place.contentId in generated_content_ids
    ]
    generated_names_and_ids = {
        value
        for place in generated_places
        for value in (place.name, place.contentId)
    }
    missing_must_places = sorted(set(conditions.mustPlaces) - generated_names_and_ids)
    if missing_must_places:
        raise LlmGenerationFailed(
            "필수 장소가 후보에서 누락됐습니다: " + ", ".join(missing_must_places)
        )

    minimum_places, maximum_places = _place_count_range(
        conditions, len(allowed_places)
    )
    if not minimum_places <= len(draft.places) <= maximum_places:
        raise LlmGenerationFailed(
            f"장소는 {minimum_places}~{maximum_places}곳이어야 합니다."
        )

    if conditions.flags.lodging and not any(
        place.category == "숙박" for place in generated_places
    ):
        raise LlmGenerationFailed("숙박 포함 조건인데 숙박 장소가 없습니다.")

    if conditions.flags.food and not any(
        place.category == "음식점" for place in generated_places
    ):
        raise LlmGenerationFailed("음식 포함 조건인데 음식점이 없습니다.")

def _validate_dispersion_rule(
    draft: GeneratedCandidateDraft,
    allowed_places: list[EvidencePlace],
) -> None:
    """방문 분산형의 집중 위험 장소가 1개 이하인지 검사합니다."""

    place_by_content_id = {
        place.contentId: place
        for place in allowed_places
    }

    high_risk_count = sum(
        1
        for generated_place in draft.places
        if (
            place_by_content_id[
                generated_place.contentId
            ].concentrationRisk is not None
            and place_by_content_id[
                generated_place.contentId
            ].concentrationRisk
            >= settings.CONCENTRATION_RISK_THRESHOLD
        )
    )

    if high_risk_count > 1:
        raise LlmGenerationFailed(
            "방문 분산형 후보에 집중 위험 장소가 2곳 이상 포함됐습니다."
        )

def _generate_one_candidate(
    conditions: Conditions,
    package: EvidencePackage,
    candidate_type: CandidateType,
    llm_client: LLMClient,
) -> GeneratedCandidateResult:
    """후보 유형 하나를 Gemini로 생성하고 검증합니다."""

    allowed_places = select_places_for_candidate(
        package,
        conditions,
        candidate_type,
    )

    user_prompt = _build_user_prompt(
        conditions,
        candidate_type,
        allowed_places,
    )

    schema = GeneratedCandidateDraft.model_json_schema()

    last_error = "알 수 없는 생성 오류"

    for _attempt in range(settings.LLM_RETRY_MAX + 1):
        result = llm_client.generate(
            system=(
                SP_CORE
                + "\n너는 지방 관광상품을 설계하는 전문 기획자다."
                + "\n제공된 근거 밖의 장소나 사실을 절대 만들지 않는다."
            ),
            user=user_prompt,
            schema=schema,
            profile="strict",
            max_output_tokens=MAX_OUTPUT_TOKENS,
        )

        if result.stop_reason != "complete":
            last_error = (
                "Gemini 응답이 정상 완료되지 않았습니다: "
                f"{result.stop_reason}"
            )
            continue

        if result.parsed is None:
            last_error = "Gemini 응답을 JSON으로 변환하지 못했습니다."
            continue

        try:
            draft = GeneratedCandidateDraft.model_validate(
                result.parsed
            )

            _validate_grounding(
                draft,
                allowed_places,
                conditions,
            )

            if candidate_type == "방문 분산형":
                _validate_dispersion_rule(
                    draft,
                    allowed_places,
                )

            return GeneratedCandidateResult(
                type=candidate_type,
                title=draft.title,
                concept=draft.concept,
                places=draft.places,
                checkPoints=draft.checkPoints,
            )

        except (
            ValidationError,
            LlmGenerationFailed,
        ) as error:
            last_error = str(error)

    raise LlmGenerationFailed(
        f"{candidate_type} 생성 실패: {last_error}"
    )


def generate_candidate_set(
    db: Session,
    conditions: Conditions,
    *,
    llm_client: LLMClient | None = None,
) -> GeneratedCandidateSet:
    """실제 RAG와 Gemini를 이용해 서로 다른 후보 3안을 만듭니다."""

    # provider를 넘기지 않으므로 fixture가 아니라
    # 실제 build_evidence_package()가 호출됩니다.
    package = get_evidence_package(
        db,
        conditions,
    )

    minimum_places = conditions.days * 2
    if len(package.places) < minimum_places:
        raise ValidationFailed(
            f"{conditions.days}일 상품을 만들려면 근거 장소가 최소 {minimum_places}곳 필요합니다.",
            field="conditions",
        )

    client = llm_client or get_llm_client()

    candidates = [
        _generate_one_candidate(
            conditions,
            package,
            candidate_type,
            client,
        )
        for candidate_type in CANDIDATE_TYPES
    ]

    return GeneratedCandidateSet(
        candidates=candidates,
    )
