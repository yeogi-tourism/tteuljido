from types import SimpleNamespace

from app.proposals.candidate_planning import _reason_text


def _place(name="서프마린", category="레포츠", lat=35.1530, lng=129.1180, **extra):
    values = dict(
        contentId=name, name=name, category=category, visitRole=None, themes=[],
        isCentralPlace=False, isDispersionCandidate=False, rerankScore=0.7, dataCompleteness=0.7,
        lat=lat, lng=lng,
    )
    values.update(extra)
    return SimpleNamespace(**values)


def _reason(place, previous=None, candidate_type="체류시간 연장형", **kw):
    return _reason_text(place, None, None, 10, day=2, slot="오전", previous=previous, candidate_type=candidate_type, **kw)


def test_reason_names_slot_role_and_candidate_type():
    text = _reason(_place())
    assert text.startswith("2일차 오전 체험 일정입니다.")
    assert "체류시간 연장형 코스에 포함했습니다." in text
    assert "공공 관광데이터에서 확인된 장소입니다." not in text  # 바닥 문장은 다른 이유가 있으면 쓰지 않는다


def test_reason_includes_straight_distance_from_previous_place():
    previous = _place("광안리해수욕장", "관광지", lat=35.1532, lng=129.1186)
    close = _place("밀락더마켓", "음식점", lat=35.1532, lng=129.1186)
    far = _place("서프마린", lat=35.1532, lng=129.1400)
    assert "바로 인접해 있습니다." in _reason(close, previous)
    text = _reason(far, previous)
    assert "앞 일정(광안리해수욕장)에서 직선 약 " in text and text.endswith("km입니다.")


def test_first_place_has_no_previous_sentence():
    assert "앞 일정" not in _reason(_place())


def test_reason_keeps_theme_keywords_and_cafe_role_for_frontend_filters():
    text = _reason(_place("카페", "음식점", visitRole="cafe", themes=["반려동물"]), candidate_type="방문 분산형")
    assert "카페 일정입니다." in text
    assert "방문 분산형" in text
    assert "'반려동물' 테마로도 확인된 장소입니다." in text


def test_role_label_follows_place_category():
    assert "식사 일정입니다." in _reason(_place("횟집", "음식점"))
    assert "숙박 일정입니다." in _reason(_place("호텔", "숙박"))
    assert "관광 일정입니다." in _reason(_place("해수욕장", "관광지"))
    assert "체험 일정입니다." in _reason(_place("서프마린", "레포츠"))
