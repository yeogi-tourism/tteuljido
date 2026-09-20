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
    assert {x.heading for x in result.sections} >= {"추진 배경", "상품 개요", "운영 개요", "코스 구성", "데이터 근거", "리스크 및 확인 사항"}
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
    assert limits == {"instagram": 1200, "blog": 3000, "message": 45}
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
    assert all(len(card.title) <= 20 and len(card.body) <= 80 for card in result.cardNews)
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


def test_document_validation_reports_sections(monkeypatch):
    monkeypatch.setattr(service.proposals, "get_proposal", lambda *_: _detail())
    full = service.document(SimpleNamespace(), "p", "org", "full")
    assert full.validation.missingSections == []
    sections = [service.DocumentSection(heading="상품 개요", bullets=[])]
    assert service._validate("full", sections, custom=False).missingSections


def test_place_summary_uses_actual_api_facts():
    item = SimpleNamespace(placeName="한정식집", category="음식점")
    overview = "<p>지역 채소로 한정식을 만드는 음식점이다.</p><br>대표 메뉴는 버섯정식이다. 직접 담근 장을 판매한다."
    summary = service._card_description(item, overview)
    assert "버섯정식" in summary
    assert "홍어" not in summary and "전복" not in summary
    assert "<" not in summary
    assert 2 <= len(summary.splitlines()) <= 3
    assert len(summary) <= 150


def test_place_summary_does_not_infer_type_from_name():
    item = SimpleNamespace(placeName="구성재", category="관광지")
    summary = service._card_description(item, "지역 학자를 기리는 교육 시설이다. 옛 문헌을 전시한다.")
    assert "교육 시설" in summary.replace("\n", " ")
    assert "드라이브" not in summary
    assert service._card_description(item, None).startswith("⚠️")


def test_place_summary_shared_across_outputs(monkeypatch):
    _stub_promo_sources(monkeypatch)
    detail = _detail()
    overview = "지역 철도 역사를 소개하는 박물관이다. 증기기관차를 전시하고 철도 체험을 운영한다."
    monkeypatch.setattr(service, "_place_overviews", lambda *_: {x.contentId: overview for x in detail.course})
    expected = service._card_description(detail.course[0], overview)
    document = service.document(SimpleNamespace(), "p", "org", "full")
    schedule = next(s for s in document.sections if s.heading == "코스 구성")
    assert schedule.bullets[0].sub[0] == f"장소 설명: {expected}"
    itinerary = service.itinerary(SimpleNamespace(), "p", "org")
    assert itinerary.days[0].items[0].note == f"장소 설명: {expected}"
    promo = service.promo(SimpleNamespace(), "p", "org")
    assert promo.cardNews[1].body == expected


def test_food_summary_prioritizes_menu_over_brand_story():
    item = SimpleNamespace(placeName="러브얼스", category="음식점")
    overview = "비건 카페 이름에는 지구를 사랑하자는 의미가 담겨 있다. 비건 버거에는 토마토 페스토와 쌀식빵을 사용한다. 생분해 용기를 제공한다."
    summary = service._card_description(item, overview).replace("\n", " ")
    assert "비건 버거" in summary and "쌀식빵" in summary


def test_only_detail_api_overviews_are_used(monkeypatch):
    import app.main  # Register related ORM models before compiling queries.
    from unittest.mock import MagicMock
    db = MagicMock()
    db.execute.return_value.all.return_value = [("1", "도자기를 만드는 체험 공방이다.")]
    assert service._place_overviews(db, ["1"]) == {"1": "도자기를 만드는 체험 공방이다."}
    query = db.execute.call_args.args[0]
    assert "A1:detailCommon2" in query.compile().params.values()


def test_list_chunk_does_not_prevent_detail_collection(monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock, MagicMock
    from app.rag import collect_chunks
    db = MagicMock()
    db.scalar.return_value = None
    client = SimpleNamespace(call=AsyncMock(return_value=SimpleNamespace(status="no_data", items=[])))
    monkeypatch.setattr(collect_chunks, "record_fetch", lambda *_: None)
    asyncio.run(collect_chunks.collect_overview_chunk_of_place(client, db, SimpleNamespace(id="p", content_id="1", name="공방")))
    client.call.assert_awaited_once()
    query = db.scalar.call_args.args[0]
    assert "A1:detailCommon2" in query.compile().params.values()


def test_document_keeps_each_place_description_once(monkeypatch):
    monkeypatch.setattr(service.proposals, "get_proposal", lambda *_: _detail())
    monkeypatch.setattr(service, "_place_overviews", lambda *_: {})
    monkeypatch.setattr(service, "_card_description", lambda item, _: f"고유한 소개문 {item.id}")
    result = service.document(SimpleNamespace(), "p", "org", "full")
    text = " ".join(b.text + " ".join(b.sub) for section in result.sections for b in section.bullets)
    for item in _detail().course:
        assert text.count(f"고유한 소개문 {item.id}") == 1


def test_place_explanation_separates_description_and_reason(monkeypatch):
    detail = _detail()
    item = detail.course[0]
    monkeypatch.setattr(service.proposals, "get_proposal", lambda *_: detail)
    monkeypatch.setattr(service, "_place_overviews", lambda *_: {item.contentId: "비누 만들기를 체험하는 공방이다."})
    result = service.place_description(SimpleNamespace(), "p", "org", str(item.id))
    assert "비누 만들기" in result["description"].replace("\n", " ")
    assert "비누 만들기" not in result["reason"]
    assert f"{item.day}일차" in result["reason"]
    assert result["description"] == service._card_description(item, result["original"])
    assert "공공 관광데이터" in result["source"]
    assert "관광공사" not in result["source"]
    assert result["original"] == "비누 만들기를 체험하는 공방이다."


def test_promo_uses_sourced_photo_without_auto_selection(monkeypatch):
    detail = _detail()
    monkeypatch.setattr(service.proposals, "get_proposal", lambda *_: detail)
    photo = {"contentId": detail.course[0].contentId, "placeName": detail.course[0].placeName, "title": "공식 사진", "mediaId": "m1", "url": "https://example.com/photo.jpg", "sourceApi": "A9", "verified": False, "autoSelected": False}
    monkeypatch.setattr(service, "_photos", lambda *_: [photo])
    monkeypatch.setattr(service, "_place_overviews", lambda *_: {})
    result = service.promo(SimpleNamespace(), "p", "org")
    assert result.cardNews[1].imageUrl == "/api/proposals/p/promo-image/m1"
    assert result.cardNews[1].imageMediaId == "m1"


def test_place_fact_uses_only_address_and_kind():
    assert service._place_fact("숙박", "서울특별시 강남구 테헤란로 1") == "서울특별시 강남구 테헤란로 1에 위치한 숙박 시설입니다."
    assert service._place_fact("관광지", None) == "관광지입니다."


def test_place_without_intro_gets_fact_sentence_not_warning():
    item = _detail().course[0]
    fact = service._PlaceFact("서울특별시 강남구 청담동에 위치한 관광지입니다.")
    assert service._card_description(item, fact) == "서울특별시 강남구 청담동에 위치한 관광지입니다."
    assert "⚠️" not in service._card_description(item, fact)


def test_place_facts_returns_empty_when_lookup_fails():
    class BrokenDb:
        def execute(self, *_):
            raise RuntimeError("db down")

    assert service._place_facts(BrokenDb(), ["1"]) == {}
    assert service._place_facts(BrokenDb(), []) == {}


def test_place_explanation_does_not_call_fact_an_intro(monkeypatch):
    detail = _detail()
    item = detail.course[0]
    fact = service._PlaceFact("서울특별시 강남구 청담동에 위치한 관광지입니다.")
    monkeypatch.setattr(service.proposals, "get_proposal", lambda *_: detail)
    monkeypatch.setattr(service, "_place_overviews", lambda *_: {item.contentId: fact})
    result = service.place_description(SimpleNamespace(), "p", "org", str(item.id))
    assert result["description"] == str(fact)
    assert "기본 정보" in result["source"]
    assert "소개문에 적힌" not in result["basis"]
    assert result["original"] == ""
