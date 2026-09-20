from app.places.collect_theme_details import CHECKED_KEY, merge_detail


def test_merge_drops_empty_values_and_marks_checked():
    merged = merge_detail({"addr1": "부산"}, {"contentid": "1", "parking": " 있음 ", "wheelchair": "", "elevator": None})
    assert merged["addr1"] == "부산" and merged["parking"] == "있음"
    assert "wheelchair" not in merged and "elevator" not in merged and "contentid" not in merged
    assert CHECKED_KEY in merged


def test_empty_response_is_still_marked_so_it_is_not_called_again():
    assert CHECKED_KEY in merge_detail(None, {})
