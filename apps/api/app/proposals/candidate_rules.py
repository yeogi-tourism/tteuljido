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

    relaxed = set(getattr(package, "relaxedConditions", []))

    if conditions.flags.pet and "petAllowed" not in relaxed and "반려동물" not in place.themes:
        return False

    if conditions.flags.barrierFree and "barrierFree" not in relaxed and "무장애" not in place.themes:
        return False

    if (
        place.name in conditions.excludePlaces
        or place.contentId in conditions.excludePlaces
    ):
        return False

    return True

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
        candidate_type: CandidateType, #RAG가 가져온 관광 장소들, 사용자가 요청한 필수 조건, 지금 만들 후보 유형
) -> list[EvidencePlace]:
    """후보 유형 하나에 전달할 근거 장소를 결정"""

    eligible_places = [
        place
        for place in package.places
        if _matches_required_conditions(place, conditions, package)
    ]

    if not eligible_places:
        raise ValidationFailed(
            "확정 조건을 만족하는 관광 장소가 없습니다.",
            field="conditions",
        )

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
        anchor = ordered[0]
        ordered = [place for place in ordered if _distance_km(anchor, place) <= 15]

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

    # 상위 15개를 자르기 전에 필수 장소를 앞으로 이동시켜 LLM 입력에서 빠지지 않게 한다.
    ordered = must_places + [place for place in ordered if place not in must_places]

    limits = {
        "대표 관광지형": (7, 9),
        "체류시간 연장형": (4, 6),
        "방문 분산형": (4, 9),
    }
    minimum, maximum = limits[candidate_type]
    if len(ordered) < minimum:
        raise ValidationFailed(
            f"{candidate_type} 후보를 만들려면 근거 장소가 최소 {minimum}곳 필요합니다.",
            field="conditions",
        )

    return ordered[:maximum]
