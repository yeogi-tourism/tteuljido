from app.rag.chunking import build_theme_detail_text


def _text(source_api, theme, detail):
    return build_theme_detail_text(source_api=source_api, theme=theme, sub_theme_name=None, detail=detail)


def test_pet_detail_fields_follow_the_theme_sentence():
    text = _text("A16", "반려동물", {"acmpyPsblCpam": "전 견종 동반 가능", "acmpyNeedMtr": "목줄 착용", "etcAcmpyInfo": "입수도 가능"})
    assert text.startswith("이 장소는 '반려동물' 테마로 소개된 장소다.")
    assert "동반 가능 범위: 전 견종 동반 가능." in text and "필요 준비물: 목줄 착용." in text


def test_barrier_free_detail_lists_facilities():
    text = _text("A6", "무장애", {"parking": "장애인 전용 주차구역 있음", "elevator": "엘리베이터 있음", "stroller": "대여 가능"})
    assert "주차: 장애인 전용 주차구역 있음." in text and "유모차: 대여 가능." in text


def test_without_detail_it_stays_a_single_tag_sentence():
    assert _text("A6", "무장애", {}) == "이 장소는 '무장애' 테마로 소개된 장소다."
    assert _text("A16", "반려동물", None) == "이 장소는 '반려동물' 테마로 소개된 장소다."


def test_camping_text_is_unchanged_and_has_no_tag_prefix():
    text = _text("A7", "캠핑", {"lineIntro": "풀벌레 가득한 캠핑장", "induty": "일반야영장"})
    assert not text.startswith("이 장소는") and "캠핑장 형태: 일반야영장." in text


def test_html_tags_and_extra_spaces_are_removed_from_detail_values():
    text = _text("A6", "무장애", {"parking": "주차 가능 대수 : 1대 <br />\n주변 여유공간 있음<br/>&nbsp;"})
    assert "<" not in text and "\n" not in text and "  " not in text
    assert "주차: 주차 가능 대수 : 1대 주변 여유공간 있음" in text
