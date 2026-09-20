from types import SimpleNamespace

from app.places.match_camping import best_place, similarity


def _theme(name, lat=35.0, lng=127.0):
    return SimpleNamespace(source_name_normalized=name, lat=lat, lng=lng)


def _place(name, category="체험", lat=35.0, lng=127.0):
    return SimpleNamespace(name=name, name_normalized=name.replace(" ", ""), category=category, lat=lat, lng=lng)


def test_similarity_ignores_generic_camping_words():
    assert similarity("여수자매로캠핑장", "여수자매로카라반캠핑장") == 1.0
    assert similarity("구조라항캠핑장", "거제구조라수변공원") < 0.7


def test_same_name_within_distance_matches():
    place = _place("춘천별빛캠핑장")
    found = best_place(_theme("춘천별빛캠핑장"), [place])
    assert found is not None and found[0] is place


def test_far_place_or_different_name_does_not_match():
    assert best_place(_theme("춘천별빛캠핑장"), [_place("춘천별빛캠핑장", lat=35.01)]) is None  # 약 1.1km
    assert best_place(_theme("옥돌캠핑장"), [_place("카페 채홍", category="음식")]) is None


def test_neighbouring_facility_of_another_kind_is_rejected():
    # 이름이 같은 단지 안의 다른 시설: 스키장·폭포·해변은 캠핑장이 아니다
    assert best_place(_theme("엘리시안강촌캠핑파크"), [_place("엘리시안 강촌 스키장")]) is None
    assert best_place(_theme("돈내코야영장"), [_place("돈내코 원앙폭포", category="관광지")]) is None


def test_same_spot_tolerates_spelling_difference():
    found = best_place(_theme("버즈글램핑", lat=35.00001), [_place("강촌버즈글램핑")])
    assert found is not None


def test_non_camping_category_needs_a_camping_word_in_name():
    assert best_place(_theme("시공간"), [_place("시공간", category="관광지")]) is None
    assert best_place(_theme("시공간"), [_place("시공간", category="체험")]) is not None
