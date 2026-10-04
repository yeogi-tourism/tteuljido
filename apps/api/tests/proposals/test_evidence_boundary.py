"""RAG provider 주입·근거 패키지 검증·예외 변환 테스트."""

import unittest
from types import SimpleNamespace
from typing import cast
from unittest.mock import patch

from sqlalchemy.orm import Session

from app.proposals.service import (
    build_evidence_request,
    get_evidence_package,
)
from app.rag.schema import EvidencePackage, EvidenceRequest, EvidenceUnavailable
from app.shared.exceptions import UpstreamApiError, ValidationFailed
from tests.fixtures.proposals import (
    conditions_fixture,
    evidence_package_fixture,
)


class EvidenceBoundaryTests(unittest.TestCase):
    def setUp(self) -> None:
        # 이 이슈의 테스트는 DB 쿼리를 실행하지 않는다.
        self.db = cast(Session, object())

    def test_conditions_are_converted_to_rag_request(self) -> None:
        request = build_evidence_request(conditions_fixture())

        self.assertEqual(request.regionCode, "12720")
        # 동반 조건은 검색 필터가 아니라 후보 정렬에 반영한다(service.py build_evidence_request).
        self.assertIsNone(request.barrierFree)
        self.assertIsNone(request.petAllowed)
        self.assertEqual(request.themes, ["무장애", "걷기"])
        self.assertIn("섬진강 기차마을", request.query or "")
        self.assertNotIn("곡성", request.query or "")
        self.assertNotIn("가족", request.query or "")

    def test_age_audience_is_not_used_as_unstructured_search_filter(self) -> None:
        conditions = conditions_fixture().model_copy(
            update={"audience": "20대", "mustPlaces": [], "extraNote": None}
        )

        request = build_evidence_request(conditions)

        # conditions_fixture()의 flags는 음식=True(숙박 아님) — 실제 값에 맞춘다.
        self.assertEqual(request.query, "음식 포함")
        self.assertEqual(request.regionCode, conditions.ldongCode)

    def test_extra_note_is_appended_to_evidence_query(self) -> None:
        conditions = conditions_fixture().model_copy(
            update={"extraNote": "노을 명소를 하루 일정에 넣고 싶어요"}
        )

        request = build_evidence_request(conditions)

        self.assertIn("노을 명소를 하루 일정에 넣고 싶어요", request.query or "")

    def test_blank_extra_note_is_not_appended(self) -> None:
        without_note = build_evidence_request(conditions_fixture()).query
        blank_note_conditions = conditions_fixture().model_copy(
            update={"extraNote": "   "}
        )

        with_blank_note = build_evidence_request(blank_note_conditions).query

        # 공백만 있는 extraNote는 검색어를 그대로 둔다(빈 토큰을 더하지 않는다).
        self.assertEqual(without_note, with_blank_note)

    def test_injected_fixture_provider_avoids_real_rag(self) -> None:
        received_requests: list[EvidenceRequest] = []

        def fixture_provider(
            db: Session,
            request: EvidenceRequest,
        ) -> EvidencePackage:
            self.assertIs(db, self.db)
            received_requests.append(request)
            return evidence_package_fixture()

        with patch(
            "app.proposals.service.build_evidence_package",
            side_effect=AssertionError("실제 RAG를 호출하면 안 됩니다."),
        ):
            package = get_evidence_package(
                self.db,
                conditions_fixture(),
                provider=fixture_provider,
            )

        self.assertEqual(len(received_requests), 1)
        self.assertEqual(package.evidenceIds, ["ev-gokseong-001", "ev-gokseong-002"])

    def _default_call(self, rag_result=None, rag_error=None):
        expected = evidence_package_fixture()
        fake_region = SimpleNamespace(ldong_code="12720")
        fake_db = SimpleNamespace(scalar=lambda *_: fake_region, rollback=lambda: None)
        rag = patch(
            "app.proposals.service.build_evidence_package",
            side_effect=rag_error,
            return_value=rag_result,
        )
        catalog = patch(
            "app.proposals.catalog_evidence.build_catalog_package",
            return_value=expected,
        )
        with rag as rag_mock, catalog as catalog_mock:
            package = get_evidence_package(cast(Session, fake_db), conditions_fixture())
        return package, expected, rag_mock, catalog_mock

    def test_default_provider_uses_rag_first(self) -> None:
        from tests.proposals.test_candidate_generation import _package_with_six_places

        rag_package = _package_with_six_places()
        package, _, rag_mock, catalog_mock = self._default_call(rag_result=rag_package)

        rag_mock.assert_called_once()
        catalog_mock.assert_not_called()
        self.assertEqual(package, rag_package)
        self.assertNotIn("evidenceSource:catalog", package.relaxedConditions)

    def test_default_provider_falls_back_to_catalog_when_rag_unavailable(self) -> None:
        unavailable = EvidenceUnavailable(
            reason="region_not_collected", message="청크 없음", unmetConditions=["regionCode"]
        )
        package, expected, _, catalog_mock = self._default_call(rag_result=unavailable)

        catalog_mock.assert_called_once()
        self.assertEqual([p.contentId for p in package.places], [p.contentId for p in expected.places])
        self.assertIn("evidenceSource:catalog", package.relaxedConditions)
        self.assertTrue(package.fallbackMessage)

    def test_default_provider_falls_back_to_catalog_when_rag_raises(self) -> None:
        package, _, _, catalog_mock = self._default_call(rag_error=RuntimeError("embedding quota"))

        catalog_mock.assert_called_once()
        self.assertIn("evidenceSource:catalog", package.relaxedConditions)

    def test_no_match_stops_generation_with_validation_error(self) -> None:
        def no_match_provider(
            _db: Session,
            _request: EvidenceRequest,
        ) -> EvidenceUnavailable:
            return EvidenceUnavailable(
                reason="no_match",
                message="조건을 만족하는 장소가 없습니다.",
                unmetConditions=["barrierFree"],
            )

        with self.assertRaises(ValidationFailed) as caught:
            get_evidence_package(
                self.db,
                conditions_fixture(),
                provider=no_match_provider,
            )

        self.assertEqual(caught.exception.field, "conditions")
        self.assertIn("barrierFree", caught.exception.message)

    def test_region_not_collected_points_to_region_field(self) -> None:
        def unavailable_provider(
            _db: Session,
            _request: EvidenceRequest,
        ) -> EvidenceUnavailable:
            return EvidenceUnavailable(
                reason="region_not_collected",
                message="아직 수집하지 않은 지역입니다.",
            )

        with self.assertRaises(ValidationFailed) as caught:
            get_evidence_package(
                self.db,
                conditions_fixture(),
                provider=unavailable_provider,
            )

        self.assertEqual(caught.exception.field, "ldongCode")

    def test_fetch_failure_becomes_upstream_api_error(self) -> None:
        def failed_provider(
            _db: Session,
            _request: EvidenceRequest,
        ) -> EvidenceUnavailable:
            return EvidenceUnavailable(
                reason="fetch_failed",
                message="내부 오류는 사용자에게 노출하지 않음",
            )

        with self.assertRaises(UpstreamApiError) as caught:
            get_evidence_package(
                self.db,
                conditions_fixture(),
                provider=failed_provider,
            )

        self.assertEqual(caught.exception.status_code, 502)
        self.assertEqual(caught.exception.code, "UPSTREAM_API_ERROR")
        self.assertNotIn("내부 오류", caught.exception.message)

    def test_package_with_untracked_evidence_is_blocked(self) -> None:
        def malformed_provider(
            _db: Session,
            _request: EvidenceRequest,
        ) -> EvidencePackage:
            package = evidence_package_fixture()
            package.evidenceIds = ["ev-gokseong-001"]
            return package

        with self.assertRaises(UpstreamApiError):
            get_evidence_package(
                self.db,
                conditions_fixture(),
                provider=malformed_provider,
            )


if __name__ == "__main__":
    unittest.main()
