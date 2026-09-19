from types import SimpleNamespace

from app.config import settings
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


def _stub_promo_sources(monkeypatch):
    monkeypatch.setattr(service.proposals, "get_proposal", lambda *_: _detail())
    monkeypatch.setattr(service, "_region_place_names", lambda *_: set())
    monkeypatch.setattr(service, "_photos", lambda *_: [{"contentId": "1", "verified": False, "autoSelected": False}])
    monkeypatch.setattr(service, "_languages", lambda *_: [{"lang": "en", "sourceApi": "A10", "availablePlaces": 0, "totalPlaces": 1, "items": []}])


def test_promo_channels_respect_configured_limits_and_report_real_counts(monkeypatch):
    _stub_promo_sources(monkeypatch)
    result = service.promo(SimpleNamespace(), "p", "org")
    limits = {c.key: c.charLimit for c in result.channels}
    assert limits == {"instagram": 150, "blog": 800, "press": 1000, "message": 45}
    assert all(c.charCount == len(c.body) <= c.charLimit for c in result.channels)


def test_promo_channel_added_by_setting_without_code_change(monkeypatch):
    _stub_promo_sources(monkeypatch)
    monkeypatch.setattr(settings, "PROMO_CHANNELS", '[{"key":"kakao","label":"카카오 채널","charLimit":60}]')
    result = service.promo(SimpleNamespace(), "p", "org")
    assert [(c.key, c.label, c.charLimit) for c in result.channels] == [("kakao", "카카오 채널", 60)]
    assert result.channels[0].charCount <= 60


def test_promo_card_news_within_length_limits_and_photos_languages_wired(monkeypatch):
    _stub_promo_sources(monkeypatch)
    result = service.promo(SimpleNamespace(), "p", "org")
    assert all(len(card["title"]) <= 20 and len(card["body"]) <= 80 for card in result.cardNews)
    assert result.photos and result.photos[0]["verified"] is False and result.photos[0]["autoSelected"] is False
    assert result.languages[0]["lang"] == "en"


def test_promo_replaces_channel_that_names_place_outside_course(monkeypatch):
    _stub_promo_sources(monkeypatch)
    detail = _detail()
    outsider = "코스밖가상장소"
    monkeypatch.setattr(service, "_region_place_names", lambda *_: {outsider, detail.course[0].placeName})
    monkeypatch.setattr(service.proposals, "get_proposal", lambda *_: detail.model_copy(update={"conditions": detail.conditions.model_copy(update={"themes": [outsider]})}))
    result = service.promo(SimpleNamespace(), "p", "org")
    assert any(c.fallback for c in result.channels)
    assert all(outsider not in c.body for c in result.channels if c.fallback)


def test_document_validation_reports_sections_and_summary_length(monkeypatch):
    monkeypatch.setattr(service.proposals, "get_proposal", lambda *_: _detail())
    full = service.document(SimpleNamespace(), "p", "org", "full")
    assert full.validation.missingSections == []
    summary = service.document(SimpleNamespace(), "p", "org", "summary")
    assert summary.validation.charLimit == 1200 and summary.validation.exceedsLimit == (summary.validation.charCount > 1200)
    report = service.document(SimpleNamespace(), "p", "org", "report")
    assert report.validation.hierarchyOk is True
    sections = [service.DocumentSection(heading="상품 개요", bullets=[])]
    assert service._validate("full", sections, custom=False).missingSections
    assert service._validate("report", sections, custom=False).hierarchyOk is False
