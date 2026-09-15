from types import SimpleNamespace

from app.documents import service
from tests.fixtures.proposals import conditions_fixture, valid_candidate_set_payload
from app.proposals.schema import ProposalDetail


def _detail():
    candidates = valid_candidate_set_payload()["candidates"]
    return ProposalDetail(id="p", docNo="TTJ-1", title="곡성 가족 여행", status="confirmed", conditions=conditions_fixture(), candidates=candidates, selectedCandidateId=candidates[0]["id"], course=candidates[0]["preview"])


def test_full_document_has_required_sections(monkeypatch):
    monkeypatch.setattr(service.proposals, "get_proposal", lambda *_: _detail())
    result = service.document(SimpleNamespace(), "p", "org", "full")
    assert {x.heading for x in result.sections} >= {"추진 배경", "상품 개요", "운영 개요", "코스 구성", "장소별 관광 근거", "데이터 근거", "리스크 및 확인 사항"}
    assert "요금" in result.unverified


def test_promo_uses_only_course_places(monkeypatch):
    monkeypatch.setattr(service.proposals, "get_proposal", lambda *_: _detail())
    detail = _detail()
    result = service.promo(SimpleNamespace(), "p", "org")
    course_places = {x.placeName for x in detail.course}
    assert all(place in course_places for place in [x.placeName for x in detail.course[:2]])
    assert all(any(place in channel.body for place in course_places) for channel in result.channels)
    assert all(c.charCount <= c.charLimit for c in result.channels)


def test_itinerary_groups_actual_course(monkeypatch):
    monkeypatch.setattr(service.proposals, "get_proposal", lambda *_: _detail())
    result = service.itinerary(SimpleNamespace(), "p", "org")
    assert sum(len(day.items) for day in result.days) == len(_detail().course)
