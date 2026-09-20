from datetime import datetime, timezone
from types import SimpleNamespace

from app.proposals import service
from app.proposals.schema import Conditions
from app.rag.schema import EvidencePackage, EvidencePlace, EvidenceUnavailable
from app.shared.evidence_schema import Evidence

FETCHED_AT = datetime(2026, 9, 21, 0, 0, tzinfo=timezone.utc)


def _place(content_id: str, category: str) -> EvidencePlace:
    return EvidencePlace(
        contentId=content_id, name=f"장소{content_id}", category=category, summary="요약",
        themes=[], lat=35.15, lng=129.11, sourceApi="국문 관광정보", fetchedAt=FETCHED_AT,
        constraints=[], rerankScore=0.5, dataCompleteness=0.5, isCentralPlace=False,
        isDispersionCandidate=False, concentrationRisk=None,
        evidences=[Evidence(evidenceId=f"ev-{content_id}", sourceApi="국문 관광정보", fetchedAt=FETCHED_AT, note="n")],
    )


def _package(*places: EvidencePlace) -> EvidencePackage:
    return EvidencePackage(
        places=list(places), evidenceIds=[f"ev-{p.contentId}" for p in places], totalCandidates=len(places),
    )


def _conditions(days=2, nights=1) -> Conditions:
    return Conditions(
        ldongCode="26500", regionLabel="부산광역시 수영구", days=days, nights=nights,
        themes=[], audience="", mustPlaces=[], flags={"숙박포함": nights > 0},
    )


def _no_meal_package() -> EvidencePackage:
    sights = [_place(f"s{i}", "관광지") for i in range(5)]
    return _package(*sights, _place("l1", "숙박"))


def _request():
    return SimpleNamespace(model_copy=lambda update: SimpleNamespace(**update))


def test_meals_are_supplemented_by_category_search(monkeypatch):
    calls = []

    def fake_build(db, request):
        calls.append(request.categories)
        return _package(_place("m1", "음식점"), _place("m2", "음식점"), _place("m3", "음식점"))

    monkeypatch.setattr(service, "build_evidence_package", fake_build)
    result = service._supplement_missing_roles(None, _request(), _no_meal_package(), _conditions())
    assert calls == [["음식점"]]
    assert {p.contentId for p in result.places} >= {"m1", "m2", "m3"}
    assert "ev-m1" in result.evidenceIds and result.totalCandidates == 9


def test_no_extra_search_when_every_role_is_covered(monkeypatch):
    monkeypatch.setattr(service, "build_evidence_package", lambda *_: (_ for _ in ()).throw(AssertionError("호출되면 안 된다")))
    full = _package(*[_place(f"s{i}", "관광지") for i in range(4)], _place("l1", "숙박"), _place("m1", "음식점"), _place("m2", "음식점"))
    assert service._supplement_missing_roles(None, _request(), full, _conditions()) is full


def test_supplement_failure_keeps_original_package(monkeypatch):
    class Db:
        def rollback(self):
            pass

    def boom(db, request):
        raise RuntimeError("embedding down")

    monkeypatch.setattr(service, "build_evidence_package", boom)
    base = _no_meal_package()
    assert service._supplement_missing_roles(Db(), _request(), base, _conditions()) is base


def test_unavailable_or_duplicate_results_add_nothing(monkeypatch):
    base = _no_meal_package()
    monkeypatch.setattr(service, "build_evidence_package", lambda *_: EvidenceUnavailable(reason="no_match", message="없음"))
    assert service._supplement_missing_roles(None, _request(), base, _conditions()).places == base.places
    monkeypatch.setattr(service, "build_evidence_package", lambda *_: _package(_place("s1", "관광지")))
    assert len(service._supplement_missing_roles(None, _request(), base, _conditions()).places) == len(base.places)


def test_no_lodging_search_for_day_trip(monkeypatch):
    seen = []
    monkeypatch.setattr(service, "build_evidence_package", lambda db, r: seen.append(r.categories) or EvidenceUnavailable(reason="no_match", message="x"))
    day = _package(*[_place(f"s{i}", "관광지") for i in range(2)], _place("m1", "음식점"))
    service._supplement_missing_roles(None, _request(), day, _conditions(days=1, nights=0))
    assert seen == []  # 당일치기: 관광 2·식사 1 충족, 숙박 최소 0
