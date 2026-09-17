"""생성 후보를 일정·근거·비교지표가 있는 API 후보로 변환한다."""

from math import asin, cos, radians, sin, sqrt
from uuid import uuid4

from app.proposals.schema import (
    Candidate,
    Conditions,
    CourseEvidence,
    CourseItem,
    GeneratedCandidateResult,
    ThemeFit,
)
from app.rag.schema import EvidencePackage, EvidencePlace
from app.shared.exceptions import ValidationFailed
from app.proposals.candidate_rules import select_places_for_candidate, visit_role

EARTH_RADIUS_KM = 6371.0088
LONG_DISTANCE_KM = 30.0
TRAVEL_NOTE = "직선거리 기준 — 실제 이동시간 확인 필요"


def distance_km(left: EvidencePlace, right: EvidencePlace) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (left.lat, left.lng, right.lat, right.lng))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    value = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return EARTH_RADIUS_KM * 2 * asin(sqrt(value))


def greedy_order(places: list[EvidencePlace]) -> list[EvidencePlace]:
    if len(places) < 2:
        return places.copy()
    remaining = places[1:]
    ordered = [places[0]]
    while remaining:
        current = ordered[-1]
        nearest = min(remaining, key=lambda place: distance_km(current, place))
        ordered.append(nearest)
        remaining.remove(nearest)
    return ordered


def _slot_names(conditions: Conditions) -> list[str]:
    return ["오전", "오후"] if conditions.nights == 0 else ["오전", "오후", "저녁"]


def _assign_slots(
    places: list[EvidencePlace], conditions: Conditions
) -> list[tuple[int, str, EvidencePlace]]:
    roles = {
        role: greedy_order([place for place in places if visit_role(place) == role])
        for role in ("sight", "meal", "cafe", "lodging")
    }
    if len(roles["sight"]) < conditions.days * 2:
        raise ValidationFailed("하루 2곳 이상의 관광 장소를 구성할 근거가 부족합니다.", field="conditions")
    if len(roles["meal"]) < conditions.days:
        raise ValidationFailed("하루 1곳 이상의 식사 장소를 구성할 근거가 부족합니다.", field="conditions")
    if conditions.nights and not roles["lodging"]:
        raise ValidationFailed("숙박 일정에 필요한 숙박 장소가 부족합니다.", field="conditions")

    assignments: list[tuple[int, str, EvidencePlace]] = []
    last_lodging = roles["lodging"][0] if roles["lodging"] else None
    for day in range(1, conditions.days + 1):
        days_left = conditions.days - day + 1
        max_sights = 3 if conditions.nights else 2
        sight_count = min(max_sights, len(roles["sight"]) - 2 * (days_left - 1))
        day_sights = [roles["sight"].pop(0) for _ in range(sight_count)]
        assignments.extend((day, "오전", place) for place in day_sights[:2])
        if len(day_sights) > 2:
            assignments.append((day, "오후", day_sights[2]))

        meal_count = min(2, len(roles["meal"]) - (days_left - 1))
        day_meals = [roles["meal"].pop(0) for _ in range(meal_count)]
        assignments.append((day, "오후", day_meals[0]))
        if len(day_meals) > 1:
            assignments.append((day, "저녁" if conditions.nights else "오후", day_meals[1]))

        if roles["cafe"]:
            cafe_slot = "저녁" if conditions.nights and len(day_meals) < 2 else "오후"
            # Keep every slot within the existing two-place UI contract.
            if sum(d == day and slot == cafe_slot for d, slot, _ in assignments) < 2:
                assignments.append((day, cafe_slot, roles["cafe"].pop(0)))

        if day <= conditions.nights:
            lodging = roles["lodging"].pop(0) if roles["lodging"] else last_lodging
            if lodging is None:
                raise ValidationFailed("숙박 일정에 필요한 숙박 장소가 부족합니다.", field="conditions")
            last_lodging = lodging
            # Lodging is appended after every other visit on that day.
            assignments.append((day, "저녁", lodging))
    return assignments


def _make_schedulable(
    selected: list[EvidencePlace],
    package: EvidencePackage,
    conditions: Conditions,
    reasons: dict[str, str],
) -> tuple[list[EvidencePlace], dict[str, str]]:
    """LLM 선택을 추가 호출 없이 일정 제약 안으로 보정한다."""
    max_food = conditions.days * 2
    food = [place for place in selected if place.category == "음식점"]
    overflow = max(0, len(food) - max_food)
    if overflow == 0:
        return selected, reasons

    removed_ids = {place.contentId for place in food[-overflow:]}
    selected_ids = {place.contentId for place in selected}
    replacements = sorted(
        (
            place
            for place in package.places
            if place.contentId not in selected_ids and place.category != "음식점"
        ),
        key=lambda place: place.rerankScore,
        reverse=True,
    )[:overflow]
    if len(replacements) < overflow:
        raise ValidationFailed(
            "하루 음식점 2곳 이하 규칙을 만족할 대체 장소가 부족합니다.",
            field="conditions",
        )

    replacement_iter = iter(replacements)
    normalized: list[EvidencePlace] = []
    normalized_reasons = dict(reasons)
    for place in selected:
        if place.contentId not in removed_ids:
            normalized.append(place)
            continue
        replacement = next(replacement_iter)
        normalized.append(replacement)
        normalized_reasons[replacement.contentId] = (
            "일정 배치 규칙을 충족하도록 근거 순위가 높은 장소로 보완했습니다."
        )
    return normalized, normalized_reasons


def _course_item(
    day: int,
    slot: str,
    place: EvidencePlace,
    reason: str,
    conditions: Conditions,
    previous: EvidencePlace | None,
    check_points: list[str],
) -> CourseItem:
    primary = place.evidences[0]
    unverified = list(dict.fromkeys([*place.constraints, *check_points, TRAVEL_NOTE]))
    if previous is not None and distance_km(previous, place) > LONG_DISTANCE_KM:
        unverified.append("이동 거리 김")
    return CourseItem(
        id=f"item-{uuid4()}",
        day=day,
        slot=slot,
        contentId=place.contentId,
        placeName=place.name,
        category=place.category,
        evidence=CourseEvidence(
            evidenceId=primary.evidenceId,
            sourceApi=primary.sourceApi,
            reason=reason,
            role="중심 관광지" if place.isCentralPlace else "연관 관광지",
            themeFit=[
                ThemeFit(theme=theme, ok=True if theme in place.themes else None)
                for theme in conditions.themes
            ],
            fetchedAt=primary.fetchedAt,
            note=primary.note,
        ),
        evidenceIds=[evidence.evidenceId for evidence in place.evidences],
        unverified=unverified,
        isPinned=place.name in conditions.mustPlaces or place.contentId in conditions.mustPlaces,
    )


def _dispersion(places: list[EvidencePlace]) -> tuple[str, int]:
    center_lat = sum(place.lat for place in places) / len(places)
    center_lng = sum(place.lng for place in places) / len(places)
    center = places[0].model_copy(update={"lat": center_lat, "lng": center_lng})
    spread = sqrt(sum(distance_km(center, place) ** 2 for place in places) / len(places))
    level = "낮음" if spread < 5 else "중간" if spread <= 15 else "높음"
    return level, min(100, round(spread / 15 * 100))


def plan_candidate(
    draft: GeneratedCandidateResult,
    package: EvidencePackage,
    conditions: Conditions,
) -> Candidate:
    selected = select_places_for_candidate(
        package, conditions, draft.type,
        preferred_ids={place.contentId for place in draft.places},
    )
    reasons = {generated.contentId: generated.reason for generated in draft.places}
    assignments = _assign_slots(selected, conditions)
    course: list[CourseItem] = []
    previous_by_slot: dict[tuple[int, str], EvidencePlace] = {}
    for day, slot, place in assignments:
        key = (day, slot)
        course.append(
            _course_item(
                day,
                slot,
                place,
                reasons.get(place.contentId, place.summary),
                conditions,
                previous_by_slot.get(key),
                draft.checkPoints,
            )
        )
        previous_by_slot[key] = place

    scheduled = [place for _, _, place in assignments]
    dispersion, dispersion_score = _dispersion(scheduled)
    evidence_ratio = sum(bool(place.evidences) for place in scheduled) / len(scheduled)
    data_coverage = round(
        100 * (sum(place.dataCompleteness for place in scheduled) / len(scheduled)) * evidence_ratio
    )
    return Candidate(
        id=f"candidate-{uuid4()}",
        type=draft.type,
        label=draft.title,
        concept=draft.concept,
        placeCount=len(course),
        staysIncluded=any(place.category == "숙박" for place in scheduled),
        dispersion=dispersion,
        dispersionScore=dispersion_score,
        dataCoverage=data_coverage,
        preview=course,
    )


def plan_candidate_set(
    drafts: list[GeneratedCandidateResult],
    package: EvidencePackage,
    conditions: Conditions,
) -> list[Candidate]:
    candidates = [plan_candidate(draft, package, conditions) for draft in drafts]
    recommended = max(candidates, key=lambda candidate: candidate.dataCoverage + candidate.dispersionScore)
    return [candidate.model_copy(update={"recommended": candidate.id == recommended.id}) for candidate in candidates]
