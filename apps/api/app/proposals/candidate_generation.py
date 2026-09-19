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
from app.proposals import prompt_service
from app.proposals.schema import (
    CandidateType,
    Conditions,
    GeneratedCandidateDraft,
    GeneratedCandidateResult,
    GeneratedCandidateSet,
)
from app.rag.schema import EvidencePackage, EvidencePlace
from app.shared.exceptions import (
    LlmGenerationFailed,
    ValidationFailed,
)
from app.shared.llm.base import LLMClient
from app.shared.llm.factory import get_llm_client
from app.shared.llm.security import contains_unsafe_output
from app.shared.llm.preamble import SP_CORE

MAX_OUTPUT_TOKENS = 6000
PROMPT_NAME = "generate_candidate"

def _place_count_range(
    candidate_type: CandidateType,
    conditions: Conditions,
    available: int,
) -> tuple[int, int]:
    # These are unique evidence IDs, not scheduled visits: one hotel can serve
    # several nights. The planner supplies the actual day-by-day composition.
    minimum = 3 * conditions.days + int(conditions.nights > 0)
    maximum = min(available, 6 * conditions.days + conditions.nights)
    return minimum, maximum

def _serialize_place(place: EvidencePlace) -> dict:
    """Gemini에 제공할 장소 데이터를 필요한 정보만 남겨 직렬화"""

    return {
        "contentId": place.contentId,
        "name": place.name,
        "category": place.category,
        "visitRole": place.visitRole,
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

    minimum_places, maximum_places = _place_count_range(
        candidate_type, conditions, len(places)
    )

    return f"""
다음 확정 조건과 관광 근거만 사용하여
'{candidate_type}' 상품 후보 하나를 생성하라.

후보 유형 규칙:
{settings.candidate_type_hints[candidate_type]}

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
10. nights가 1 이상이면 숙박 근거를 포함하고, 0이면 숙박을 제외한다. 같은 숙소의 날짜별 재방문은 서버가 배치한다.
11. 매일 관광 2~3곳과 식사 1~2곳을 구성할 수 있게 선택한다. visitRole이 cafe인 음식점은 식사가 아니며 하루 최대 1곳이다.
12. themes와 체험·음식 선호는 장소 선택의 선호이며, 명시된 반려동물·무장애 필수 조건은 완화하지 않는다.

<data>
<conditions>
{safe_conditions}
</conditions>

<places>
{safe_places}
</places>
</data>
""".strip()


def _build_candidate_set_prompt(
    conditions: Conditions,
    places_by_type: dict[CandidateType, list[EvidencePlace]],
) -> str:
    """세 후보의 유형별 근거와 규칙을 Gemini 한 요청으로 조립합니다."""

    safe_conditions = escape(
        json.dumps(conditions.model_dump(by_alias=True), ensure_ascii=False),
        quote=False,
    )
    candidate_inputs = []
    for candidate_type in CANDIDATE_TYPES:
        places = places_by_type[candidate_type]
        minimum_places, maximum_places = _place_count_range(
            candidate_type, conditions, len(places)
        )
        candidate_inputs.append(
            {
                "type": candidate_type,
                "purpose": settings.candidate_type_hints[candidate_type],
                "minimumPlaces": minimum_places,
                "maximumPlaces": maximum_places,
                "places": [_serialize_place(place) for place in places],
            }
        )

    safe_candidate_inputs = escape(
        json.dumps(candidate_inputs, ensure_ascii=False),
        quote=False,
    )

    return f"""
다음 확정 조건과 유형별 관광 근거만 사용하여 서로 다른 상품 후보 3안을 한 번에 생성하라.

반드시 지켜야 할 규칙:
1. 대표 관광지형, 체류시간 연장형, 방문 분산형을 각각 정확히 하나씩 생성한다.
2. 각 후보는 자기 candidateInput.places에 존재하는 contentId만 사용한다.
3. 각 후보의 장소 수는 해당 minimumPlaces 이상 maximumPlaces 이하로 선택한다.
4. 장소명, 운영시간, 요금, 예약 여부를 추측하지 않는다.
5. 확인되지 않은 운영정보는 checkPoints에 작성한다.
6. 같은 후보 안에서 같은 contentId를 중복 사용하지 않는다.
7. title과 concept는 해당 후보 유형의 purpose가 분명히 드러나야 한다.
8. 일정의 날짜와 시간대는 아직 만들지 않는다.
9. JSON 스키마에 없는 필드를 추가하지 않는다.
10. mustPlaces의 장소는 세 후보 모두에 반드시 포함한다.
11. nights가 1 이상이면 세 후보 모두 숙박 근거를 포함하고, 0이면 숙박을 제외한다. 같은 숙소의 날짜별 재방문은 서버가 배치한다.
12. 매일 관광 2~3곳과 식사 1~2곳을 구성할 수 있게 선택한다. visitRole이 cafe인 음식점은 식사가 아니며 하루 최대 1곳이다.
13. themes와 체험·음식 선호는 장소 선택의 선호이며, 명시된 반려동물·무장애 필수 조건은 완화하지 않는다.

<data>
<conditions>
{safe_conditions}
</conditions>

<candidateInputs>
{safe_candidate_inputs}
</candidateInputs>
</data>
""".strip()

def _validate_grounding(
    draft: GeneratedCandidateDraft,
    allowed_places: list[EvidencePlace],
    conditions: Conditions,
    candidate_type: CandidateType,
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
        candidate_type, conditions, len(allowed_places)
    )
    if not minimum_places <= len(draft.places) <= maximum_places:
        raise LlmGenerationFailed(
            f"장소는 {minimum_places}~{maximum_places}곳이어야 합니다."
        )

    if (conditions.flags.lodging or conditions.nights > 0) and not any(
        place.category == "숙박" for place in generated_places
    ):
        raise LlmGenerationFailed("숙박 포함 조건인데 숙박 장소가 없습니다.")

    if conditions.nights == 0 and any(place.category == "숙박" for place in generated_places):
        raise LlmGenerationFailed("당일 일정에는 숙박 장소를 포함할 수 없습니다.")

    if conditions.flags.food and not any(
        place.category == "음식점" for place in generated_places
    ):
        raise LlmGenerationFailed("음식 포함 조건인데 음식점이 없습니다.")

    if conditions.flags.experience and not any(
        place.category in {"문화시설", "레포츠"} for place in generated_places
    ):
        raise LlmGenerationFailed("체험 포함 조건인데 체험 가능한 장소가 없습니다.")

def _validate_dispersion_rule(
    draft: GeneratedCandidateDraft,
    allowed_places: list[EvidencePlace],
) -> None:
    """방문 분산형의 집중 위험 장소가 1개 이하인지 검사합니다."""

    place_by_content_id = {
        place.contentId: place
        for place in allowed_places
    }

    safe_places = [
        place
        for place in allowed_places
        if place.concentrationRisk is None
        or place.concentrationRisk < settings.CONCENTRATION_RISK_THRESHOLD
    ]
    # 지역 전체가 고위험으로 관측되면 4곳의 분산 후보를 구성할 수 없으므로
    # 근거 장소를 유지하고 운영 확인 포인트로 넘긴다.
    if len(safe_places) < 4:
        return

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


class FallbackCandidateSet(GeneratedCandidateSet):
    """AI 생성이 실패해 규칙 기반으로 대체했음을 호출자에게 알리는 결과(OPS-02)."""

    fallbackReason: str


FALLBACK_NOTICE = "AI 후보 생성에 실패해 실제 근거 순위를 기준으로 규칙 기반으로 구성했습니다."


def _grounded_fallback_candidate_set(
    conditions: Conditions,
    places_by_type: dict[CandidateType, list[EvidencePlace]],
    reason: str | None = None,
) -> GeneratedCandidateSet:
    """Gemini 구조 검증 실패 시 추가 호출 없이 실제 RAG 순위로 3안을 구성한다.

    `reason`을 주면(AI 실패로 인한 대체) `FallbackCandidateSet`을 돌려준다.
    """
    region_name = conditions.regionLabel.split()[-1]
    traveler = (conditions.audience or "").strip()[:12]
    trip = f"{traveler} 여행" if traveler else "여행"
    theme_hint = f"{'·'.join(conditions.themes)} 테마 " if conditions.themes else ""
    concepts = {
        "대표 관광지형": f"공식 관광 근거의 대표 장소를 우선한 {theme_hint}{trip}",
        "체류시간 연장형": f"숙박·음식·체험 장소를 우선한 체류형 {theme_hint}{trip}",
        "방문 분산형": f"혼잡 집중을 줄이고 가까운 장소를 연결한 분산 {theme_hint}{trip}",
    }
    candidates: list[GeneratedCandidateResult] = []
    for candidate_type in CANDIDATE_TYPES:
        allowed = places_by_type[candidate_type]
        if candidate_type == "방문 분산형":
            safe = [
                place
                for place in allowed
                if place.concentrationRisk is None
                or place.concentrationRisk < settings.CONCENTRATION_RISK_THRESHOLD
            ]
            if len(safe) >= 4:
                allowed = safe + [
                    place for place in allowed if place not in safe
                ][:1]

        minimum, maximum = _place_count_range(candidate_type, conditions, len(allowed))
        required: list[EvidencePlace] = [
            place for place in allowed if _is_required_place(place, conditions)
        ]
        required_categories: list[set[str]] = []
        if conditions.flags.lodging or conditions.nights > 0:
            required_categories.append({"숙박"})
        if conditions.flags.food:
            required_categories.append({"음식점"})
        if conditions.flags.experience:
            required_categories.append({"문화시설", "레포츠"})
        for categories in required_categories:
            match = next((place for place in allowed if place.category in categories), None)
            if match is None:
                raise ValidationFailed("확정 조건을 만족하는 실제 근거 장소가 부족합니다.", field="conditions")
            if match not in required:
                required.append(match)

        selected = required + [place for place in allowed if place not in required]
        if len(required) > maximum:
            raise ValidationFailed("필수 장소가 일정의 최대 장소 수를 초과합니다.", field="mustPlaces")
        selected = selected[:maximum]
        if len(selected) < minimum:
            raise ValidationFailed(
                f"{candidate_type} 후보를 만들 실제 근거 장소가 부족합니다.",
                field="conditions",
            )
        candidate = GeneratedCandidateResult(
            type=candidate_type,
            title=f"{region_name} {candidate_type} {trip}"[:40],
            concept=concepts[candidate_type],
            places=[
                {
                    "contentId": place.contentId,
                    "reason": (place.summary or "공식 관광정보 근거 순위가 높은 장소입니다.")[:300],
                }
                for place in selected
            ],
            checkPoints=["운영시간·요금·예약 여부는 방문 전 확인이 필요합니다."],
        )
        _validate_grounding(candidate, places_by_type[candidate_type], conditions, candidate_type)
        if candidate_type == "방문 분산형":
            _validate_dispersion_rule(candidate, places_by_type[candidate_type])
        candidates.append(candidate)
    if reason:
        return FallbackCandidateSet(candidates=candidates, fallbackReason=reason)
    return GeneratedCandidateSet(candidates=candidates)


def _is_required_place(place: EvidencePlace, conditions: Conditions) -> bool:
    return place.name in conditions.mustPlaces or place.contentId in conditions.mustPlaces

def _generate_one_candidate(
    conditions: Conditions,
    package: EvidencePackage,
    candidate_type: CandidateType,
    llm_client: LLMClient,
    system_prompt: str | None = None,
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
                + "\n"
                + (system_prompt or "제공된 근거 밖의 장소나 사실을 절대 만들지 않는다.")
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
                candidate_type,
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


def _latin_ratio(text: str) -> float:
    chars = [c for c in text if not c.isspace()]
    return sum(("a" <= c.lower() <= "z") for c in chars) / len(chars) if chars else 0.0


def _is_mostly_latin(candidate: GeneratedCandidateResult) -> bool:
    """제목·콘셉트가 영어 위주면 한국어 강제 규칙 위반으로 본다 (라틴 문자 40% 초과)."""
    return any(_latin_ratio(text) > 0.4 for text in (candidate.title, candidate.concept))


def generate_candidate_set(
    db: Session,
    conditions: Conditions,
    *,
    llm_client: LLMClient | None = None,
    package: EvidencePackage | None = None,
    org_id=None,
) -> GeneratedCandidateSet:
    """실제 RAG와 Gemini를 이용해 서로 다른 후보 3안을 만듭니다."""

    # provider를 넘기지 않으므로 fixture가 아니라
    # 실제 build_evidence_package()가 호출됩니다.
    if package is None:
        # 지역 서비스와 생성기를 서로 import하는 순환을 피하려고 경계 호출만 지연 import한다.
        from app.proposals.service import get_evidence_package

        package = get_evidence_package(db, conditions)

    places_by_type = {
        candidate_type: select_places_for_candidate(
            package, conditions, candidate_type
        )
        for candidate_type in CANDIDATE_TYPES
    }
    # 무장애는 누락되면 안 되는 검증 조건이다. 생성 문장보다 실제 검증 태그 보존이
    # 중요하므로 RAG 순위로 결정론적으로 구성하고 Gemini 호출을 생략한다.
    if conditions.flags.barrierFree:
        return _grounded_fallback_candidate_set(conditions, places_by_type)

    client = llm_client or get_llm_client()
    template = prompt_service.get_active_prompt(db, PROMPT_NAME)
    user_prompt = _build_candidate_set_prompt(conditions, places_by_type)
    active_client = client
    if org_id is not None:
        from app.observability.service import LoggedLLMClient

        evidence_ids = list(dict.fromkeys(
            evidence.evidenceId
            for place in package.places
            for evidence in place.evidences
        ))
        active_client = LoggedLLMClient(
            client, db, org_id=org_id, template=template,
            feature=PROMPT_NAME, evidence_ids=evidence_ids,
        )
    result = active_client.generate(
        system=(SP_CORE + "\n" + template.content),
        user=user_prompt,
        schema=GeneratedCandidateSet.model_json_schema(),
        profile="strict",
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )

    if result.stop_reason == "rate_limited":
        # 무료 티어 한도에서 즉시 재호출하면 성공 가능성 없이 호출 횟수만 늘어난다.
        # `parse_request_conditions`와 같은 형태로 `retryAfterSec`를 실어 보낸다.
        retry_sec = round(result.retry_after_sec) if result.retry_after_sec else None
        message = (
            f"AI 요청이 잠시 많습니다. {retry_sec}초 후 다시 시도해 주세요."
            if retry_sec
            else "AI 요청이 잠시 많습니다. 잠시 후 다시 시도해 주세요."
        )
        raise LlmGenerationFailed(
            message,
            field="conditions",
            status_code=429,
            code="LLM_RATE_LIMITED",
            details={"retryAfterSec": retry_sec} if retry_sec else None,
        )

    if result.stop_reason != "complete" or contains_unsafe_output(result.text):
        # 모델의 일시 timeout·과부하에는 같은 요청을 재시도하지 않는다.
        # 이미 확보한 실제 RAG 근거만으로 안전한 후보를 구성해 사용자 흐름을
        # 유지하고 Gemini 무료 티어 호출도 한 번으로 제한한다.
        return _grounded_fallback_candidate_set(conditions, places_by_type, FALLBACK_NOTICE)

    if result.parsed is None:
        raise LlmGenerationFailed(
            "상품 후보 응답 형식이 올바르지 않습니다. 다시 시도해 주세요.",
            field="conditions",
        )

    try:
        generated_set = GeneratedCandidateSet.model_validate(result.parsed)
        if any(_is_mostly_latin(candidate) for candidate in generated_set.candidates):
            return _grounded_fallback_candidate_set(conditions, places_by_type, FALLBACK_NOTICE)
        for candidate in generated_set.candidates:
            allowed_places = places_by_type[candidate.type]
            _validate_grounding(
                candidate, allowed_places, conditions, candidate.type
            )
            if candidate.type == "방문 분산형":
                _validate_dispersion_rule(candidate, allowed_places)
        return generated_set
    except (ValidationError, LlmGenerationFailed) as error:
        # 구조가 틀린 응답을 Gemini에 재요청하지 않는다. 이미 조회한 실제 RAG 후보를
        # 결정론적으로 구성해 무료 티어 호출 횟수와 일시 장애 영향을 동시에 줄인다.
        return _grounded_fallback_candidate_set(conditions, places_by_type, FALLBACK_NOTICE)
