"""생성 후보를 일정·근거·비교지표가 있는 API 후보로 변환한다."""

from itertools import permutations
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
from app.rag.attribution import build_reasons
from app.rag.schema import EvidencePackage, EvidencePlace, EvidenceRequest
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
        role: [place for place in places if visit_role(place) == role]
        for role in ("sight", "meal", "cafe", "lodging")
    }
    if len(roles["cafe"]) > conditions.days:
        required_cafes = [
            place for place in roles["cafe"]
            if place.contentId in conditions.mustPlaces or place.name in conditions.mustPlaces
        ]
        if len(required_cafes) > conditions.days:
            raise ValidationFailed(
                f"필수 카페 {len(required_cafes)}곳을 {conditions.days}일 일정에 모두 배치할 수 없습니다. "
                "카페는 하루 1곳까지만 배치할 수 있습니다.",
                field="mustPlaces",
            )
        # 카페는 선택 장소이므로 일정 일수만큼만 자동 배치하고 나머지는
        # 후보에서 제외해 생성 직후 재검증 오류가 나지 않게 한다.
        remaining_cafes = [place for place in roles["cafe"] if place not in required_cafes]
        roles["cafe"] = required_cafes + remaining_cafes[: conditions.days - len(required_cafes)]
        places = [place for place in places if visit_role(place) != "cafe" or place in roles["cafe"]]
    if len(roles["sight"]) < conditions.days * 2:
        raise ValidationFailed("하루 2곳 이상의 관광 장소를 구성할 근거가 부족합니다.", field="conditions")
    if len(roles["meal"]) < conditions.days:
        raise ValidationFailed("하루 1곳 이상의 식사 장소를 구성할 근거가 부족합니다.", field="conditions")
    if conditions.nights and not roles["lodging"]:
        raise ValidationFailed("숙박 일정에 필요한 숙박 장소가 부족합니다.", field="conditions")

    assignments: list[tuple[int, str, EvidencePlace]] = []
    previous: EvidencePlace | None = None
    hotels = roles["lodging"].copy()
    counts = {role: len(group) for role, group in roles.items()}
    for day in range(1, conditions.days + 1):
        # Spread each role across days, then choose nearby, varied daily groups.
        daily: dict[str, list[EvidencePlace]] = {}
        anchor = previous or roles["sight"][0]
        for role in ("sight", "meal", "cafe"):
            count, extra = divmod(counts[role], conditions.days)
            daily[role] = []
            for _ in range(count + int(day <= extra)):
                def key(place: EvidencePlace) -> tuple:
                    distance = distance_km(anchor, place)
                    return (
                        int(distance > 15),
                        sum(item.category == place.category for item in daily[role]) if role == "sight" else 0,
                        distance,
                        place.contentId,
                    )
                place = min(roles[role], key=key)
                daily[role].append(place)
                roles[role].remove(place)
            if role == "sight":
                anchor = daily[role][0].model_copy(update={
                    "lat": sum(place.lat for place in daily[role]) / len(daily[role]),
                    "lng": sum(place.lng for place in daily[role]) / len(daily[role]),
                })

        lodging = None
        if day <= conditions.nights:
            # Visit every selected (including required) hotel before reusing one.
            lodging = min(roles["lodging"] or hotels,
                          key=lambda place: (distance_km(anchor, place), place.contentId))
            if lodging in roles["lodging"]:
                roles["lodging"].remove(lodging)

        routes: list[list[tuple[str, EvidencePlace]]] = []
        for sights in permutations(daily["sight"]):
            for meals in permutations(daily["meal"]):
                route = [("오전", place) for place in sights[:2]]
                route.append(("오후", meals[0]))
                route.extend(("오후", place) for place in sights[2:])
                route.extend(("오후", place) for place in daily["cafe"])
                route.extend(("저녁" if conditions.nights else "오후", place) for place in meals[1:])
                if lodging is not None:
                    route.append(("저녁", lodging))
                routes.append(route)

        def route_key(route: list[tuple[str, EvidencePlace]]) -> tuple:
            stops = ([previous] if previous else []) + [place for _, place in route]
            return (sum(distance_km(left, right) for left, right in zip(stops, stops[1:])),
                    tuple(place.contentId for _, place in route))

        route = min(routes, key=route_key)
        assignments.extend((day, slot, place) for slot, place in route)
        previous = route[-1][1]
    scheduled_ids = {place.contentId for _, _, place in assignments}
    if any(place.contentId not in scheduled_ids for place in places):
        raise ValidationFailed("선택한 장소를 모두 일정에 배치할 수 없습니다.", field="conditions")
    return assignments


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


_ROLE_LABEL = {
    "관광지": "관광", "문화시설": "문화 관람", "축제공연행사": "행사 관람",
    "숙박": "숙박", "음식점": "식사", "레포츠": "체험", "쇼핑": "쇼핑",
}
_TYPE_PHRASE = {
    "대표 관광지형": "지역을 대표하는 장소를 중심으로 구성한 대표 관광지형 코스에 포함했습니다.",
    "체류시간 연장형": "체험·숙박 비중을 높인 체류시간 연장형 코스에 포함했습니다.",
    "방문 분산형": "방문이 한곳에 몰리지 않게 구성한 방문 분산형 코스에 포함했습니다.",
}


def _reason_text(
    place: EvidencePlace,
    request: EvidenceRequest | None,
    ranks: dict[str, int] | None,
    total: int,
    *,
    day: int,
    slot: str,
    previous: EvidencePlace | None,
    candidate_type: str,
) -> str:
    """추천 이유는 LLM 문장이 아니라 규칙 기반 한국어 문장(F-R8)으로 채운다.
    일정 위치·후보 유형·앞 장소와의 직선거리는 만들어진 코스에서 계산한 사실만 쓴다."""
    rank = ranks.get(place.contentId) if ranks else None
    role = "카페" if place.visitRole == "cafe" else _ROLE_LABEL.get(place.category, "방문")
    parts = [f"{day}일차 {slot} {role} 일정입니다. {_TYPE_PHRASE.get(candidate_type, '')}".strip()]
    parts += build_reasons(place, request=request, rank=rank, total=total, with_floor=False)
    if previous is not None:
        km = distance_km(previous, place)
        parts.append(
            f"앞 일정({previous.name})과 바로 인접해 있습니다." if km < 0.1
            else f"앞 일정({previous.name})에서 직선 약 {km:.1f}km입니다."
        )
    return " ".join(parts)


def plan_candidate(
    draft: GeneratedCandidateResult,
    package: EvidencePackage,
    conditions: Conditions,
    request: EvidenceRequest | None = None,
) -> Candidate:
    selected = select_places_for_candidate(
        package, conditions, draft.type,
        preferred_ids={place.contentId for place in draft.places},
    )
    # 카탈로그 폴백 패키지는 리랭킹을 거치지 않았으므로 순위 문장을 쓰지 않는다
    ranks = (
        None
        if "evidenceSource:catalog" in package.relaxedConditions
        else {place.contentId: rank for rank, place in enumerate(package.places, start=1)}
    )
    assignments = _assign_slots(selected, conditions)
    course: list[CourseItem] = []
    previous: EvidencePlace | None = None
    for day, slot, place in assignments:
        course.append(
            _course_item(
                day,
                slot,
                place,
                _reason_text(
                    place, request, ranks, len(package.places),
                    day=day, slot=slot, previous=previous, candidate_type=draft.type,
                ),
                conditions,
                previous,
                draft.checkPoints,
            )
        )
        previous = place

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
    request: EvidenceRequest | None = None,
) -> list[Candidate]:
    return mark_recommended([plan_candidate(draft, package, conditions, request) for draft in drafts])


def mark_recommended(candidates: list[Candidate]) -> list[Candidate]:
    recommended = max(candidates, key=lambda candidate: candidate.dataCoverage + candidate.dispersionScore)
    return [candidate.model_copy(update={"recommended": candidate.id == recommended.id}) for candidate in candidates]
