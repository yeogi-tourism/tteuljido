import pytest

from app.proposals.candidate_generation import (
    _generate_one_candidate,
    _validate_grounding,
    generate_candidate_set,
)
from app.proposals.candidate_rules import select_places_for_candidate
from app.proposals.candidate_planning import TRAVEL_NOTE, plan_candidate
from app.proposals.schema import GeneratedCandidateDraft, GeneratedCandidateResult
from app.rag.schema import EvidencePackage
from app.shared.exceptions import LlmGenerationFailed, ValidationFailed
from app.shared.llm.base import LLMResult
from tests.fixtures.proposals import conditions_fixture, evidence_package_fixture


def _llm_path_conditions():
    """`conditions_fixture()`는 무장애(`flags.barrierFree=True`)가 기본값이라(`test_schema.py`
    가 그 기본값 자체를 검증한다), LLM 호출 경로를 확인하는 테스트에서 그대로 쓰면
    `generate_candidate_set()`의 무장애 결정적 폴백(candidate_generation.py)이 먼저
    걸려 LLM을 호출하지 않는다. 무장애와 무관한 테스트만 이 조건으로 바꿔 쓴다."""
    fixture = conditions_fixture()
    return fixture.model_copy(
        update={"flags": fixture.flags.model_copy(update={"barrierFree": False})}
    )


def _package_with_six_places() -> EvidencePackage:
    package = evidence_package_fixture()
    source = package.places[0]
    extras = [
        source.model_copy(
            update={
                "contentId": str(3000 + index),
                "name": name,
                "category": category,
                "isCentralPlace": False,
                "rerankScore": 0.8 - index * 0.01,
            }
        )
        for index, (name, category) in enumerate(
            [
                ("곡성 숙소", "숙박"),
                ("곡성 식당", "음식점"),
                ("곡성 문화관", "문화시설"),
                ("곡성 레포츠", "레포츠"),
                ("곡성 정원", "관광지"),
                ("곡성 박물관", "문화시설"),
                ("곡성 산책길", "관광지"),
            ]
        )
    ]
    places = [*package.places, *extras]
    return package.model_copy(
        update={
            "places": places,
            "evidenceIds": [
                evidence.evidenceId
                for place in places
                for evidence in place.evidences
            ],
            "totalCandidates": len(places),
        }
    )


class FixedClient:
    def __init__(self, parsed: dict):
        self.parsed = parsed
        self.call_count = 0

    def generate(self, **_kwargs) -> LLMResult:
        self.call_count += 1
        return LLMResult(
            text="",
            parsed=self.parsed,
            input_tokens=1,
            output_tokens=1,
            stop_reason="complete",
            model="fixed-test-provider",
            latency_ms=1,
        )


def test_must_place_is_promoted_before_llm_limit():
    conditions = conditions_fixture()
    package = _package_with_six_places()

    selected = select_places_for_candidate(package, conditions, "대표 관광지형")

    assert selected[0].name == "섬진강 기차마을"


def test_missing_must_place_stops_generation():
    conditions = conditions_fixture().model_copy(update={"mustPlaces": ["없는 장소"]})

    with pytest.raises(ValidationFailed, match="근거 패키지에 없습니다"):
        select_places_for_candidate(
            _package_with_six_places(), conditions, "대표 관광지형"
        )


def test_grounding_rejects_place_outside_evidence():
    draft = GeneratedCandidateDraft(
        title="잘못된 후보",
        concept="근거 밖 장소 포함",
        places=[{"contentId": "unknown", "reason": "임의 생성"}],
    )

    with pytest.raises(LlmGenerationFailed, match="근거 패키지에 없는"):
        _validate_grounding(
            draft, _package_with_six_places().places, conditions_fixture(), "체류시간 연장형"
        )


def test_required_food_must_be_in_generated_places():
    package = _package_with_six_places()
    conditions = conditions_fixture()
    draft = GeneratedCandidateDraft(
        title="음식 없는 후보",
        concept="필수 음식 조건 누락",
        places=[
            {"contentId": value, "reason": "근거 장소"}
            # nights=0(당일치기)에서 숙박(3000)을 넣으면 그 규칙이 먼저 걸린다 —
            # 3003(레포츠)으로 바꿔 이 테스트가 검증하려는 음식 누락만 남긴다.
            for value in ["2733967", "2612345", "3003", "3002"]
        ],
    )

    with pytest.raises(LlmGenerationFailed, match="음식점이 없습니다"):
        _validate_grounding(draft, package.places, conditions, "체류시간 연장형")


def test_candidate_generation_accepts_grounded_required_places():
    package = _package_with_six_places()
    conditions = _llm_path_conditions()
    # nights=0(당일치기)인 conditions_fixture()에서는 숙박(3000) 최대 허용이
    # 0곳이라 select_places_for_candidate()가 애초에 골라주지 않는다 — 그 장소를
    # LLM이 넣으면 "근거 밖" 판정을 받는다. 숙박 아닌 3003(레포츠)으로 교체.
    parsed = {
        "title": "곡성 대표 여행",
        "concept": "대표 장소와 음식을 연결한 여행",
        "places": [
            {"contentId": value, "reason": "근거 장소"}
            for value in ["2733967", "3001", "3002", "3003"]
        ],
        "checkPoints": ["운영시간 확인"],
    }

    result = _generate_one_candidate(
        conditions, package, "체류시간 연장형", FixedClient(parsed)
    )

    assert result.type == "체류시간 연장형"
    assert len(result.places) == 4


def test_candidate_set_is_generated_with_one_llm_call(monkeypatch):
    package = _package_with_six_places()
    conditions = _llm_path_conditions()
    parsed = {
        "candidates": [
            {
                "type": candidate_type,
                "title": f"{candidate_type} 곡성 여행",
                "concept": f"{candidate_type} 목적의 근거 기반 여행",
                "places": [
                    {"contentId": value, "reason": "근거 장소"}
                    for value in content_ids
                ],
                "checkPoints": ["운영시간 확인"],
            }
            for candidate_type, content_ids in [
                (
                    "대표 관광지형",
                    ["2733967", "3000", "3001", "3002"],
                ),
                ("체류시간 연장형", ["2733967", "3000", "3001", "3002"]),
                ("방문 분산형", ["2733967", "3000", "3001", "3002"]),
            ]
        ]
    }
    client = FixedClient(parsed)

    monkeypatch.setattr(
        "app.proposals.candidate_generation.prompt_service.get_active_prompt",
        lambda *_args, **_kwargs: type("Prompt", (), {"content": "근거만 사용한다."})(),
    )

    result = generate_candidate_set(
        object(), conditions, llm_client=client, package=package
    )

    assert client.call_count == 1
    assert [candidate.type for candidate in result.candidates] == [
        "대표 관광지형",
        "체류시간 연장형",
        "방문 분산형",
    ]


def test_rate_limited_candidate_set_is_not_retried(monkeypatch):
    package = _package_with_six_places()
    client = FixedClient({})

    def rate_limited(**_kwargs):
        client.call_count += 1
        return LLMResult(
            text="",
            parsed=None,
            input_tokens=0,
            output_tokens=0,
            stop_reason="rate_limited",
            model="fixed-test-provider",
            latency_ms=1,
        )

    client.generate = rate_limited
    monkeypatch.setattr(
        "app.proposals.candidate_generation.prompt_service.get_active_prompt",
        lambda *_args, **_kwargs: type("Prompt", (), {"content": "근거만 사용한다."})(),
    )

    with pytest.raises(LlmGenerationFailed) as caught:
        generate_candidate_set(
            object(), _llm_path_conditions(), llm_client=client, package=package
        )

    assert client.call_count == 1
    assert caught.value.code == "LLM_RATE_LIMITED"
    assert caught.value.status_code == 429
    assert caught.value.field == "conditions"


def test_invalid_candidate_set_uses_grounded_fallback_without_second_llm_call(monkeypatch):
    package = _package_with_six_places()
    client = FixedClient({"candidates": []})
    monkeypatch.setattr(
        "app.proposals.candidate_generation.prompt_service.get_active_prompt",
        lambda *_args, **_kwargs: type("Prompt", (), {"content": "근거만 사용한다."})(),
    )

    conditions = _llm_path_conditions().model_copy(update={"audience": "연인"})
    result = generate_candidate_set(
        object(), conditions, llm_client=client, package=package
    )

    assert client.call_count == 1
    assert len(result.candidates) == 3
    # AI 실패로 대체했음을 알리고(OPS-02), 제목·콘셉트가 대상(연인)을 따른다
    assert getattr(result, "fallbackReason", None)
    assert all("연인" in c.title and "가족" not in c.title + c.concept for c in result.candidates)
    allowed_ids = {place.contentId for place in package.places}
    assert all(
        {place.contentId for place in candidate.places} <= allowed_ids
        for candidate in result.candidates
    )


def test_incomplete_candidate_set_uses_grounded_fallback_without_retry(monkeypatch):
    package = _package_with_six_places()
    client = FixedClient({})

    def timed_out(**_kwargs):
        client.call_count += 1
        return LLMResult(
            text="",
            parsed=None,
            input_tokens=0,
            output_tokens=0,
            stop_reason="timeout",
            model="fixed-test-provider",
            latency_ms=1,
        )

    client.generate = timed_out
    monkeypatch.setattr(
        "app.proposals.candidate_generation.prompt_service.get_active_prompt",
        lambda *_args, **_kwargs: type("Prompt", (), {"content": "근거만 사용한다."})(),
    )

    result = generate_candidate_set(
        object(), _llm_path_conditions(), llm_client=client, package=package
    )

    assert client.call_count == 1
    assert len(result.candidates) == 3


def test_barrier_free_candidate_set_uses_verified_rag_without_llm(monkeypatch):
    package = _package_with_six_places()
    package = package.model_copy(update={
        "places": [
            place.model_copy(update={"themes": list(set(place.themes + ["무장애"]))})
            for place in package.places
        ]
    })
    conditions = conditions_fixture().model_copy(update={
        "themes": ["무장애"],
        "flags": conditions_fixture().flags.model_copy(update={"barrierFree": True}),
    })
    client = FixedClient({})

    result = generate_candidate_set(
        object(), conditions, llm_client=client, package=package
    )

    assert client.call_count == 0
    assert len(result.candidates) == 3
    assert all(candidate.places for candidate in result.candidates)


def test_planning_builds_slots_evidence_and_metrics():
    package = _package_with_six_places()
    conditions = conditions_fixture()
    draft = GeneratedCandidateResult(
        type="체류시간 연장형",
        title="곡성 체류 여행",
        concept="관광과 음식을 연결한다.",
        places=[
            {"contentId": value, "reason": "검증된 근거"}
            for value in ["2733967", "3001", "3002", "3003"]
        ],
        checkPoints=["운영시간 확인"],
    )

    candidate = plan_candidate(draft, package, conditions)

    # 관광지 3곳(2733967·3002·3003)+식사 1곳(3001), 하루 일정. 거리 기반 일자
    # 배치(candidate_planning.py)가 역할별 인원을 요일 수로 나눠 그대로 배치하므로
    # (days=1이라 전부 하루에) 4곳 다 유지된다 — course_editing.py의 "하루 관광
    # 2~3곳" 규칙과도 일치.
    assert candidate.placeCount == 4
    assert all(sum(item.slot == slot for item in candidate.preview) <= 2 for slot in ("오전", "오후"))
    assert all(item.slot != "오전" for item in candidate.preview if item.category == "음식점")
    assert all(TRAVEL_NOTE in item.unverified for item in candidate.preview)
    assert all(item.evidence.evidenceId in item.evidenceIds for item in candidate.preview)
    assert 0 <= candidate.dataCoverage <= 100


def test_planning_places_constrained_food_before_unrestricted_places():
    package = _package_with_six_places()
    first_food = next(place for place in package.places if place.category == "음식점")
    second_food = first_food.model_copy(
        update={"contentId": "3999", "name": "곡성 두 번째 식당"}
    )
    package = package.model_copy(update={"places": [*package.places, second_food]})
    conditions = conditions_fixture()
    draft = GeneratedCandidateResult(
        type="체류시간 연장형",
        title="곡성 당일 미식 여행",
        concept="관광과 지역 음식을 연결한다.",
        places=[
            {"contentId": value, "reason": "검증된 근거"}
            for value in ["2733967", "2612345", first_food.contentId, second_food.contentId]
        ],
        checkPoints=[],
    )

    candidate = plan_candidate(draft, package, conditions)

    food_items = [item for item in candidate.preview if item.category == "음식점"]
    assert len(food_items) == 2
    assert all(item.slot == "오후" for item in food_items)


def test_planning_excludes_food_over_daily_limit_without_another_llm_call():
    # select_places_for_candidate()의 preferred_ids/역할별 상한(limits) 메커니즘이
    # 하루 음식점 상한을 이미 선택 단계에서 강제한다 — 배치 단계에서 다른
    # 카테고리로 "대체"하는 별도 보정은 없다(과거 _make_schedulable()이 이
    # 역할을 하려 했으나 plan_candidate()가 호출한 적이 없는 죽은 코드였다.
    # 판단 근거는 docs/change-log.md 2026-09-18 참고).
    package = _package_with_six_places()
    first_food = next(place for place in package.places if place.category == "음식점")
    extra_food = [
        first_food.model_copy(update={"contentId": str(4100 + index), "name": f"곡성 식당 {index}"})
        for index in range(2)
    ]
    package = package.model_copy(update={"places": [*package.places, *extra_food]})
    draft = GeneratedCandidateResult(
        type="체류시간 연장형",
        title="곡성 당일 미식 여행",
        concept="관광과 지역 음식을 연결한다.",
        places=[
            {"contentId": value, "reason": "검증된 근거"}
            for value in ["2733967", first_food.contentId, *[place.contentId for place in extra_food]]
        ],
        checkPoints=[],
    )

    candidate = plan_candidate(draft, package, conditions_fixture())

    assert candidate.placeCount == 4
    food_items = [item for item in candidate.preview if item.category == "음식점"]
    assert len(food_items) == 2
    # 상한 초과분(두 번째 extra_food)은 선택 단계에서 아예 제외된다.
    # 추천 이유는 LLM 문장이 아니라 규칙 기반 문장이다(F-R8).
    assert all("데이터 충족도" in item.evidence.reason for item in food_items)
    assert all("검증된 근거" not in item.evidence.reason for item in food_items)
    assert "4101" not in {item.contentId for item in candidate.preview}


def test_plan_valid_candidates_drops_only_failed_candidate(monkeypatch):
    from types import SimpleNamespace

    from app.proposals import candidate_planning, course_editing, service

    package = _package_with_six_places()
    conditions = conditions_fixture()
    drafts = [
        GeneratedCandidateResult(
            type=candidate_type, title="곡성 여행", concept="곡성 코스", checkPoints=[],
            places=[{"contentId": "2733967", "reason": "x"}],
        )
        for candidate_type in ("대표 관광지형", "체류시간 연장형", "방문 분산형")
    ]
    real_plan = candidate_planning.plan_candidate

    def flaky_plan(draft, *args, **kwargs):
        if draft.type == "방문 분산형":
            raise ValidationFailed("하루 2곳 이상의 관광 장소를 구성할 근거가 부족합니다.", field="conditions")
        return real_plan(draft, *args, **kwargs)

    monkeypatch.setattr(candidate_planning, "plan_candidate", flaky_plan)
    monkeypatch.setattr(
        course_editing, "revalidate_course",
        lambda db, conditions, course: (course, SimpleNamespace(conflicts=[], themeOk=True)),
    )
    candidates, dropped = service._plan_valid_candidates(None, drafts, package, conditions, None)

    assert [c.type for c in candidates] == ["대표 관광지형", "체류시간 연장형"]
    assert sum(c.recommended for c in candidates) == 1
    assert dropped and dropped[0].startswith("방문 분산형 제외")
