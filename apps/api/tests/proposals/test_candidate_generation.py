import pytest

from app.proposals.candidate_generation import (
    _generate_one_candidate,
    _validate_grounding,
)
from app.proposals.candidate_rules import select_places_for_candidate
from app.proposals.schema import GeneratedCandidateDraft
from app.rag.schema import EvidencePackage
from app.shared.exceptions import LlmGenerationFailed, ValidationFailed
from app.shared.llm.base import LLMResult
from tests.fixtures.proposals import conditions_fixture, evidence_package_fixture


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

    def generate(self, **_kwargs) -> LLMResult:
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
            draft, _package_with_six_places().places, conditions_fixture()
        )


def test_required_food_must_be_in_generated_places():
    package = _package_with_six_places()
    conditions = conditions_fixture()
    draft = GeneratedCandidateDraft(
        title="음식 없는 후보",
        concept="필수 음식 조건 누락",
        places=[
            {"contentId": place.contentId, "reason": "근거 장소"}
            for place in package.places[:2]
        ],
    )

    with pytest.raises(LlmGenerationFailed, match="음식점이 없습니다"):
        _validate_grounding(draft, package.places, conditions)


def test_candidate_generation_accepts_grounded_required_places():
    package = _package_with_six_places()
    conditions = conditions_fixture()
    parsed = {
        "title": "곡성 대표 여행",
        "concept": "대표 장소와 음식을 연결한 여행",
        "places": [
            {"contentId": "2733967", "reason": "필수 대표 장소"},
            {"contentId": "3001", "reason": "지역 음식"},
        ],
        "checkPoints": ["운영시간 확인"],
    }

    result = _generate_one_candidate(
        conditions, package, "대표 관광지형", FixedClient(parsed)
    )

    assert result.type == "대표 관광지형"
    assert [place.contentId for place in result.places] == ["2733967", "3001"]
