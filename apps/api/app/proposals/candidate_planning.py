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
    slots = [(day, slot) for day in range(1, conditions.days + 1) for slot in _slot_names(conditions)]
    capacity = len(slots) * 2
    if len(places) > capacity:
        raise ValidationFailed(
            f"{conditions.days}일 일정에는 최대 {capacity}곳만 배치할 수 있습니다.",
            field="conditions",
        )

    assignments: dict[tuple[int, str], list[EvidencePlace]] = {slot: [] for slot in slots}
    lodging = [place for place in places if place.category == "숙박"]
    others = [place for place in places if place.category != "숙박"]

    # 숙박 여부는 체크박스만 믿지 않고 박수로도 강제한다. 프론트 자동 체크가
    # 누락되거나 오래된 요청이 들어와도 1박당 숙소 1곳 규칙을 깨지 않는다.
    if conditions.flags.lodging or conditions.nights > 0:
        evening_slots = [slot for slot in slots if slot[1] == "저녁"]
        if not evening_slots or len(lodging) < min(conditions.nights, len(evening_slots)):
            raise ValidationFailed("숙박 일정에 필요한 숙박 장소가 부족합니다.", field="conditions")
        # 숙박은 1박당 1곳만 배치한다. 남는 숙박 근거를 일반 장소처럼
        # pending에 다시 넣으면 하루에 숙박이 2곳 이상 들어가는 문제가 생긴다.
        unique_lodging = list(dict.fromkeys(place.contentId for place in lodging))
        lodging_by_id = {place.contentId: place for place in lodging}
        for slot, content_id in zip(
            evening_slots[: conditions.nights], unique_lodging
        ):
            place = lodging_by_id[content_id]
            assignments[slot].append(place)
        lodging = []

    # 음식점은 오전에 놓을 수 없고 하루 최대 2곳이라는 제약이 있으므로 먼저
    # 배치한다. 일반 장소를 먼저 균등 배치하면 오후 슬롯이 선점되어, 실제로는
    # 가능한 일정도 "배치 규칙을 만족할 슬롯 없음"으로 오판할 수 있다.
    food = [place for place in others if place.category == "음식점"]
    unrestricted = [place for place in others if place.category != "음식점"]
    pending = [*food, *unrestricted, *lodging]
    for place in pending:
        allowed = [
            slot for slot in slots
            if len(assignments[slot]) < 2
            and not (place.category == "음식점" and slot[1] == "오전")
            and not (
                place.category == "음식점"
                and sum(
                    item.category == "음식점"
                    for candidate_slot, items in assignments.items()
                    if candidate_slot[0] == slot[0]
                    for item in items
                ) >= 2
            )
        ]
        if not allowed:
            raise ValidationFailed("음식·숙박 배치 규칙을 만족할 슬롯이 없습니다.", field="conditions")
        target = min(allowed, key=lambda slot: (len(assignments[slot]), slots.index(slot)))
        assignments[target].append(place)

    return [
        (day, slot, place)
        for day, slot in slots
        for place in greedy_order(assignments[(day, slot)])
    ]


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
    by_id = {place.contentId: place for place in package.places}
    # LLM이 같은 장소를 후보 안에 중복 반환해도 일정에는 한 번만 넣는다.
    selected = list(
        dict.fromkeys(by_id[generated.contentId].contentId for generated in draft.places)
    )
    selected = [by_id[content_id] for content_id in selected]
    # LLM이 숙박시설만 과다 선택하는 경우에도 여행다운 코스가 되도록
    # 같은 지역의 상위 근거 관광지·음식점을 보완한다. 숙박은 밤 슬롯에서만
    # 쓰이므로 낮 일정이 비는 것을 허용하지 않는다.
    lodging_count = sum(place.category == "숙박" for place in selected)
    daytime_target = conditions.days * 2 + (conditions.days if conditions.nights > 0 else 0)
    selected_ids = {place.contentId for place in selected}
    supplements = [
        place
        for place in sorted(package.places, key=lambda item: item.rerankScore, reverse=True)
        if place.contentId not in selected_ids and place.category != "숙박"
    ]
    non_lodging_count = len(selected) - lodging_count
    if non_lodging_count < daytime_target:
        selected.extend(supplements[: daytime_target - non_lodging_count])
    reasons = {generated.contentId: generated.reason for generated in draft.places}
    selected, reasons = _make_schedulable(selected, package, conditions, reasons)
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
                reasons[place.contentId],
                conditions,
                previous_by_slot.get(key),
                draft.checkPoints,
            )
        )
        previous_by_slot[key] = place

    dispersion, dispersion_score = _dispersion(selected)
    evidence_ratio = sum(bool(place.evidences) for place in selected) / len(selected)
    data_coverage = round(
        100 * (sum(place.dataCompleteness for place in selected) / len(selected)) * evidence_ratio
    )
    return Candidate(
        id=f"candidate-{uuid4()}",
        type=draft.type,
        label=draft.title,
        concept=draft.concept,
        placeCount=len(course),
        staysIncluded=any(place.category == "숙박" for place in selected),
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
