"""요청 조건·상품 후보 Pydantic 계약 테스트."""

import unittest

from pydantic import ValidationError

from app.proposals.schema import CandidateSet, Conditions, ParseRequest
from tests.fixtures.proposals import (
    conditions_fixture,
    invalid_candidate_set_payload,
    valid_candidate_set_payload,
)


class ProposalSchemaTests(unittest.TestCase):
    def test_gokseong_conditions_use_current_ldong_code(self) -> None:
        conditions = conditions_fixture()

        self.assertEqual(conditions.ldongCode, "12720")
        self.assertIn("무장애", conditions.themes)
        self.assertTrue(conditions.flags.barrierFree)

    def test_condition_flags_serialize_with_frontend_labels(self) -> None:
        payload = conditions_fixture().model_dump(by_alias=True)

        self.assertTrue(payload["flags"]["무장애"])
        self.assertIn("반려동물", payload["flags"])

    def test_parse_request_trims_whitespace(self) -> None:
        request = ParseRequest(text="  곡성 무장애 여행  ")

        self.assertEqual(request.text, "곡성 무장애 여행")

    def test_parse_request_rejects_blank_text(self) -> None:
        with self.assertRaises(ValidationError):
            ParseRequest(text="   ")

    def test_conditions_reject_inconsistent_period(self) -> None:
        payload = conditions_fixture().model_dump(by_alias=True)
        payload["days"] = 3

        with self.assertRaises(ValidationError):
            Conditions.model_validate(payload)

    def test_valid_llm_candidate_fixture_passes_schema(self) -> None:
        candidate_set = CandidateSet.model_validate(
            valid_candidate_set_payload()
        )

        self.assertEqual(len(candidate_set.candidates), 3)
        self.assertIsNone(
            candidate_set.candidates[0]
            .preview[0]
            .evidence.themeFit[1]
            .ok
        )
        self.assertIn(
            "운영시간",
            candidate_set.candidates[0].preview[0].unverified,
        )

    def test_invalid_llm_fixture_is_blocked_before_response(self) -> None:
        with self.assertRaises(ValidationError):
            CandidateSet.model_validate(invalid_candidate_set_payload())


if __name__ == "__main__":
    unittest.main()


def test_conditions_reject_oversized_place_lists() -> None:
    import pytest
    from pydantic import ValidationError

    from app.proposals.schema import Conditions

    base = {"ldongCode": "51110", "regionLabel": "춘천", "nights": 0, "days": 1}
    Conditions.model_validate({**base, "mustPlaces": ["a"] * 20})
    with pytest.raises(ValidationError):
        Conditions.model_validate({**base, "mustPlaces": ["a"] * 21})
    with pytest.raises(ValidationError):
        Conditions.model_validate({**base, "excludePlaces": ["x" * 101]})
