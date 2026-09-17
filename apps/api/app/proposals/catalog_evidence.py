"""Build itinerary evidence directly from collected official PLACE records.

No chunk creation, vector lookup or embedding API call is performed. Source
fetch IDs are retained; a list record does not prove opening hours or access.
"""
from collections import defaultdict

from sqlalchemy import select

from app.places.models import Place, PlaceTheme
from app.rag.evidence import api_category
from app.rag.schema import EvidencePackage, EvidencePlace
from app.shared.evidence_schema import Evidence
from app.shared.exceptions import ValidationFailed


def verified_themes(db, place_ids):
    result = defaultdict(set)
    if place_ids:
        for place_id, theme in db.execute(select(PlaceTheme.place_id, PlaceTheme.theme).where(
            PlaceTheme.place_id.in_(place_ids), PlaceTheme.verified.is_(True),
        )):
            result[place_id].add(theme)
    return result


def visit_role(place):
    if place.content_type_id != "39":
        return None
    return "cafe" if (place.lcls_systm3 or "").startswith("FD05") else "meal"


def eligible(place, conditions, themes):
    if place.content_id in conditions.excludePlaces or place.name in conditions.excludePlaces:
        return False
    if conditions.flags.pet and "반려동물" not in themes:
        return False
    if conditions.flags.barrierFree and "무장애" not in themes:
        return False
    return True


def build_catalog_package(db, conditions, region) -> EvidencePackage:
    rows = db.scalars(select(Place).where(Place.region_id == region.id).order_by(Place.content_id)).all()
    themes = verified_themes(db, [p.id for p in rows])
    places = []
    for p in rows:
        category = api_category(p)
        if not category or p.lat is None or p.lng is None or not p.fetch_log_id:
            continue
        if not eligible(p, conditions, themes[p.id]):
            continue
        tags = sorted(themes[p.id] & {"웰니스", "걷기", "캠핑", "무장애", "반려동물"})
        completeness = sum(bool(v) for v in (p.name, p.addr1, p.lat, p.lng, p.tel, p.first_image)) / 6
        preference = len(set(conditions.themes) & set(tags))
        # Preferences boost matching places but never exclude meals or lodging.
        preference += int(conditions.flags.experience and category in {"문화시설", "레포츠"})
        preference += int(conditions.flags.food and category == "음식점")
        summary = f"{p.name} · {category}. {p.addr1 or region.sigungu_name}"
        if tags:
            summary += ". 공식 확인 테마: " + ", ".join(tags)
        source_id = f"place:{p.content_id}:fetch:{p.fetch_log_id}"
        places.append(EvidencePlace(
            contentId=p.content_id, name=p.name, category=category,
            visitRole=visit_role(p), summary=summary[:200], themes=tags,
            lat=float(p.lat), lng=float(p.lng), sourceApi="국문 관광정보",
            fetchedAt=p.last_fetched_at, constraints=["운영시간·요금·예약 가능 여부는 방문 전 확인 필요"],
            rerankScore=min(1.0, 0.3 + 0.3 * completeness + 0.2 * preference),
            dataCompleteness=completeness,
            evidences=[Evidence(evidenceId=source_id, sourceApi="국문 관광정보", fetchedAt=p.last_fetched_at,
                note="한국관광공사 장소 목록 원본 근거. 상세 운영정보와 테마 적합성은 별도 확인 필요")],
        ))
    if not places:
        raise ValidationFailed(
            "이 지역에 선택한 필수 조건을 만족하는 관광 근거가 없습니다. 조건을 완화하시겠습니까?",
            field="conditions", details={"noMatch": True, "regionCode": conditions.ldongCode},
        )
    required = [p for p in places if p.contentId in conditions.mustPlaces or p.name in conditions.mustPlaces]
    missing = [v for v in conditions.mustPlaces if not any(v in {p.name, p.contentId} for p in required)]
    if missing:
        raise ValidationFailed("필수 장소가 현재 지역·이용 조건을 충족하지 않습니다: " + ", ".join(missing),
            field="mustPlaces", details={"noMatch": True})
    # Reserve category diversity before truncating, so hotel-heavy regions cannot
    # starve attractions, meals or cafes out of the evidence pool.
    groups = defaultdict(list)
    for p in sorted(places, key=lambda p: (-p.rerankScore, p.contentId)):
        groups[p.visitRole or p.category].append(p)
    selected = {p.contentId: p for p in required}
    for index in range(60):
        for group in groups.values():
            if index < len(group) and len(selected) < 160:
                selected.setdefault(group[index].contentId, group[index])
    return EvidencePackage(places=list(selected.values()),
        evidenceIds=[e.evidenceId for p in selected.values() for e in p.evidences],
        totalCandidates=len(places), truncated=len(selected) < len(places))
