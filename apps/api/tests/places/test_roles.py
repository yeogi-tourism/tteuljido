from types import SimpleNamespace

from app.places.roles import visit_role


def _place(content_type_id, lcls3=None):
    return SimpleNamespace(content_type_id=content_type_id, lcls_systm3=lcls3)


def test_restaurant_is_meal_unless_classified_as_cafe():
    assert visit_role(_place("39", "FD010100")) == "meal"
    assert visit_role(_place("39", None)) == "meal"


def test_cafe_classification_prefix():
    assert visit_role(_place("39", "FD050100")) == "cafe"


def test_non_restaurant_has_no_visit_role():
    assert visit_role(_place("12")) is None and visit_role(_place("32", "FD050100")) is None
