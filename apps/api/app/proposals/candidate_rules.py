"""상품 후보 유형별 RAG 장소 선별 규칙."""
from app.proposals.schema import CandidateType, Conditions
from app.rag.schema import EvidencePackage, EvidencePlace
from app.shared.exceptions import ValidationFailed
from math import asin, cos, radians, sin, sqrt

CANDIDATE_TYPES: tuple[CandidateType, ...] = (
    "대표 관광지형",
    "체류시간 연장형",
    "방문 분산형",
)


def _is_must_place(place: EvidencePlace, conditions: Conditions) -> bool:
    return place.name in conditions.mustPlaces or place.contentId in conditions.mustPlaces


def _distance_km(left: EvidencePlace, right: EvidencePlace) -> float:
    lat1, lon1, lat2, lon2 = map(
        radians, (left.lat, left.lng, right.lat, right.lng)
    )
    dlat, dlon = lat2 - lat1, lon2 - lon1
    value = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 6371.0088 * 2 * asin(sqrt(value))

def _matches_required_conditions(
        place: EvidencePlace,
        conditions: Conditions,
        package: EvidencePackage,
)-> bool:
    """사용자가 지정한 필수 조건을 장소가 만족하는지 검사"""

    # Hard conditions are never relaxed, including during schedule supplementation.
    # Older evidence has no region field: its producer must filter by region.
    region = getattr(place, "regionCode", None) or getattr(place, "ldongCode", None)
    if region is not None and region != conditions.ldongCode:
        return False
    if (
        place.name in conditions.excludePlaces
        or place.contentId in conditions.excludePlaces
    ):
        return False

    return True


def visit_role(place: EvidencePlace) -> str:
    """A cafe requires an explicit factual role; names are not classifiers."""
    if place.category == "숙박":
        return "lodging"
    if place.category == "음식점":
        return "cafe" if getattr(place, "visitRole", None) == "cafe" else "meal"
    return "sight"

def _representative_sort_key(
        place: EvidencePlace,
) -> tuple[int, float, float]:
    """대표 관광지형은 중심 관광지와 검색 점수를 우선한다"""

    return (
        int(place.isCentralPlace),
        place.rerankScore,
        place.dataCompleteness,
    )

def _stay_extension_sort_key(
        place: EvidencePlace,
) -> tuple[int, float, float]:
    """체류시간 연장형은 숙박/음식/체험 장소를 우선한다"""

    stay_categories = {
        "숙박",
        "음식점",
        "문화시설",
        "레포츠",
    }

    return (
        int(place.category in stay_categories),
        place.dataCompleteness,
        place.rerankScore,
    )

def _dispersion_sort_key(
        place: EvidencePlace,
) -> tuple[int, float, float] :
    """방문 분산형은 분산 후보와 낮은 집중 위험도를 우선한다"""

    concentration_risk = (
        place.concentrationRisk
        if place.concentrationRisk is not None
        else float("inf") #이 장소의 위험도 정보가 없을 때 우선순위를 낮추기 위해서
    )

    return (
        -int(place.isDispersionCandidate),
        concentration_risk,
        -place.rerankScore,
    )

def select_places_for_candidate(
        package: EvidencePackage,
        conditions: Conditions,
        candidate_type: CandidateType,
        preferred_ids: set[str] | None = None,
) -> list[EvidencePlace]:
    """Select a balanced, deterministic pool; preserve musts before role caps.

    Without preferences, supply the daily upper bounds to generation. With
    preferences, retain draft counts within the bounds and fill daily minima.
    Only lodging may be reused, once per overnight day, by the planner.
    """

    if conditions.nights >= conditions.days:
        raise ValidationFailed("숙박일은 마지막 여행일보다 앞서야 합니다.", field="conditions")

    eligible_places = [
        place
        for place in package.places
        if place.evidences and _matches_required_conditions(place, conditions, package)
    ]
    eligible_places = list({place.contentId: place for place in eligible_places}.values())

    if not eligible_places:
        raise ValidationFailed(
            "확정 조건을 만족하는 관광 장소가 없습니다.",
            field="conditions",
        )

    # Stable ties do not depend on database or draft order.
    eligible_places.sort(key=lambda place: place.contentId)
    if candidate_type == "대표 관광지형":
        ordered = sorted(
            eligible_places,
            key=_representative_sort_key,
            reverse=True,
        )

    elif candidate_type == "체류시간 연장형":
        ordered = sorted(
            eligible_places,
            key=_stay_extension_sort_key,
            reverse=True,
        )

    else:
        ordered = sorted(
            eligible_places,
            key=_dispersion_sort_key,
        )

    # 필수 동반 조건을 만족하는 장소를 먼저 배치하되, 나머지 장소도
    # 식사·숙박·관광 일정에 사용할 수 있도록 후보 풀에는 남겨 둔다.
    ordered.sort(
        key=lambda place: -int(
            (not conditions.flags.pet or "반려동물" in place.themes)
            and (not conditions.flags.barrierFree or "무장애" in place.themes)
        )
    )

    must_places = [place for place in ordered if _is_must_place(place, conditions)]
    missing_must_places = [
        value
        for value in conditions.mustPlaces
        if not any(value in {place.name, place.contentId} for place in eligible_places)
    ]
    if missing_must_places:
        raise ValidationFailed(
            "필수 장소가 근거 패키지에 없습니다: " + ", ".join(missing_must_places),
            field="mustPlaces",
        )

    limits = {
        "sight": (2 * conditions.days, 3 * conditions.days),
        "meal": (conditions.days, 2 * conditions.days),
        "cafe": (0, conditions.days),
        "lodging": (int(conditions.nights > 0), conditions.nights),
    }
    labels = {"sight": "관광 장소", "meal": "식사 장소", "cafe": "카페", "lodging": "숙박 장소"}
    anchor = next((place for place in must_places if visit_role(place) == "sight"),
                  next((place for place in ordered if visit_role(place) == "sight"), ordered[0]))
    rank = {place.contentId: index for index, place in enumerate(ordered)}
    chosen: list[EvidencePlace] = []
    for role, (minimum, maximum) in limits.items():
        available = [place for place in ordered if visit_role(place) == role]
        required = [place for place in available if _is_must_place(place, conditions)]
        if len(required) > maximum:
            raise ValidationFailed(
                f"필수 {labels[role]} {len(required)}곳은 {conditions.days}일 일정의 최대 {maximum}곳을 초과합니다.",
                field="mustPlaces",
            )
        if len(available) < minimum:
            raise ValidationFailed(
                f"{conditions.days}일 일정에는 조건을 만족하는 {labels[role]}가 최소 {minimum}곳 필요합니다.",
                field="conditions",
            )
        wanted = maximum if preferred_ids is None else sum(
            place.contentId in preferred_ids or _is_must_place(place, conditions)
            for place in available
        )
        if role == "cafe" and available:
            wanted = max(wanted, min(conditions.days, len(available)))
        if role == "lodging" and conditions.nights:
            wanted = max(wanted, min(conditions.nights, len(available)))
        target = min(len(available), maximum, max(minimum, len(required), wanted))
        group = required.copy()
        remaining = [place for place in available if place not in group]
        while len(group) < target:
            def key(place: EvidencePlace) -> tuple:
                distance = min(_distance_km(reference, place) for reference in (group or [anchor]))
                return (
                    int(distance > 15),
                    sum(item.category == place.category for item in group) if role == "sight" else 0,
                    int(preferred_ids is not None and place.contentId not in preferred_ids),
                    rank[place.contentId],
                    distance,
                    place.contentId,
                )
            place = min(remaining, key=key)
            group.append(place)
            remaining.remove(place)
        chosen.extend(group)

    return [place for place in chosen if _is_must_place(place, conditions)] + [
        place for place in chosen if not _is_must_place(place, conditions)
    ]
