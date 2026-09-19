"""실제 PLACE·PLACE_THEME·PLACE_CHUNK를 사용하는 코스 편집과 재검증."""

from __future__ import annotations

from collections import Counter
from math import asin, cos, radians, sin, sqrt
from uuid import uuid4

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, defer

from app.places.models import Place, PlaceTheme
from app.proposals.catalog_evidence import visit_role as catalog_visit_role
from app.proposals.schema import (
    Conditions,
    CourseEditRequest,
    CourseEditResponse,
    CourseEvidence,
    CourseItem,
    PlaceOption,
    ProposalUpdateRequest,
    ProposalValidation,
    ThemeFit,
    ValidationWarning,
)
from app.rag.evidence import _source_label, api_category, get_replacement_candidates
from app.rag.models import PlaceChunk
from app.rag.schema import EvidenceRequest
from app.regions.models import Region
from app.shared.exceptions import NotFound, ValidationFailed

_CATEGORY_TYPES = {
    "관광지": ("12",),
    "문화시설": ("14",),
    "레포츠": ("28",),
    "숙박": ("32",),
    "음식점": ("39",),
}
_TRAVEL_NOTE = "직선거리 기준 — 실제 이동시간 확인 필요"
_OPERATION_NOTE = "운영시간·휴무일·연락처 미확인 — 담당자 확인 필요"


def _slot_capacity(slot: str) -> int:
    # Lunch, one afternoon sight, a cafe and (on a day trip) dinner can coexist.
    return 4 if slot == "오후" else 2


def _themes_by_place(db: Session, place_ids: set) -> dict:
    if not place_ids:
        return {}
    rows = db.execute(
        select(PlaceTheme.place_id, PlaceTheme.theme).where(
            PlaceTheme.place_id.in_(place_ids), PlaceTheme.verified.is_(True)
        )
    ).all()
    result: dict = {}
    for place_id, theme in rows:
        result.setdefault(place_id, set()).add(theme)
    return result


def _latest_chunk(db: Session, place_id):
    return db.scalar(
        select(PlaceChunk)
        .where(PlaceChunk.place_id == place_id, PlaceChunk.deleted_at.is_(None))
        .order_by(
            case((PlaceChunk.chunk_type == "overview", 0), else_=1),
            PlaceChunk.fetched_at.desc(),
        )
        .limit(1)
    )


def _latest_chunks(db: Session, place_ids: list) -> dict:
    """장소별 최신 청크를 한 번에 조회한다(장소당 쿼리 방지, OPS-04)."""
    if not place_ids:
        return {}
    rows = db.scalars(
        select(PlaceChunk)
        .options(defer(PlaceChunk.embedding))
        .where(PlaceChunk.place_id.in_(place_ids), PlaceChunk.deleted_at.is_(None))
        .distinct(PlaceChunk.place_id)
        .order_by(
            PlaceChunk.place_id,
            case((PlaceChunk.chunk_type == "overview", 0), else_=1),
            PlaceChunk.fetched_at.desc(),
        )
    ).all()
    return {row.place_id: row for row in rows}


def _option(db: Session, place: Place, conditions: Conditions, *, chunk=None, themes=None) -> PlaceOption | None:
    """`chunk`·`themes`를 미리 조회해 넘기면 추가 쿼리 없이 조립한다."""
    chunk = chunk or _latest_chunk(db, place.id)
    category = api_category(place)
    if chunk is None or category is None:
        return None
    if themes is None:
        themes = _themes_by_place(db, {place.id}).get(place.id, set())
    evidence_id = str(chunk.id)
    return PlaceOption(
        contentId=place.content_id,
        name=place.name,
        category=category,
        rerankScore=float(place.data_completeness or 0),
        evidence=CourseEvidence(
            evidenceId=evidence_id,
            sourceApi=_source_label(chunk.source_api),
            reason="실제 관광정보와 편집 조건을 기준으로 조회한 장소입니다.",
            role="직접 추가한 장소",
            themeFit=[
                ThemeFit(theme=theme, ok=True if theme in themes else None)
                for theme in conditions.themes
            ],
            fetchedAt=chunk.fetched_at,
            note=_OPERATION_NOTE,
        ),
        unverified=[_OPERATION_NOTE, _TRAVEL_NOTE],
    )


def _region(db: Session, region_code: str) -> Region:
    region = db.scalar(select(Region).where(Region.ldong_code == region_code))
    if region is None:
        raise NotFound("찾을 수 없는 지역입니다.")
    return region


def search_place_options(
    db: Session,
    conditions: Conditions,
    *,
    query: str = "",
    category: str | None = None,
    exclude_content_ids: set[str] | None = None,
    limit: int = 20,
) -> list[PlaceOption]:
    """추가·교체 후보를 실제 장소/청크에서 조회한다. Gemini 호출은 하지 않는다."""
    region = _region(db, conditions.ldongCode)
    filters = [Place.region_id == region.id, Place.data_completeness.is_not(None)]
    cleaned = query.strip()
    if cleaned:
        # LIKE 예약문자(%, _)는 이스케이프해 검색어를 글자 그대로 찾는다
        pattern = "%" + cleaned.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        filters.append(or_(Place.name.ilike(pattern, escape="\\"), Place.addr1.ilike(pattern, escape="\\")))
    if category in _CATEGORY_TYPES:
        filters.append(Place.content_type_id.in_(_CATEGORY_TYPES[category]))
    excluded = exclude_content_ids or set()
    if excluded:
        filters.append(Place.content_id.not_in(excluded))
    # 근거 청크가 없는 PLACE는 편집 후보로 노출하지 않는다.
    filters.append(
        select(PlaceChunk.id)
        .where(PlaceChunk.place_id == Place.id, PlaceChunk.deleted_at.is_(None))
        .exists()
    )
    rows = db.scalars(
        select(Place)
        .where(*filters)
        .order_by(Place.data_completeness.desc(), Place.name.asc())
        .limit(limit)
    ).all()
    chunks = _latest_chunks(db, [row.id for row in rows])
    themes = _themes_by_place(db, {row.id for row in rows})
    return [
        option
        for row in rows
        if (option := _option(db, row, conditions, chunk=chunks.get(row.id), themes=themes.get(row.id, set()))) is not None
    ]


def _distance_km(left: Place, right: Place) -> float | None:
    if None in (left.lat, left.lng, right.lat, right.lng):
        return None
    lat1, lon1, lat2, lon2 = map(
        radians, (float(left.lat), float(left.lng), float(right.lat), float(right.lng))
    )
    dlat, dlon = lat2 - lat1, lon2 - lon1
    value = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 6371.0088 * 2 * asin(sqrt(value))


def _places_for_course(db: Session, course: list[CourseItem], region_id) -> dict[str, Place]:
    content_ids = {item.contentId for item in course}
    rows = db.scalars(
        select(Place).where(Place.content_id.in_(content_ids), Place.region_id == region_id)
    ).all() if content_ids else []
    places = {row.content_id: row for row in rows}
    missing = sorted(content_ids - set(places))
    if missing:
        raise ValidationFailed(
            "현재 지역의 실제 관광정보에 없는 장소가 포함되어 있습니다.",
            field="course",
            details={"unknownContentIds": missing},
        )
    return places


def recalculate_distances(
    db: Session, conditions: Conditions, course: list[CourseItem]
) -> list[CourseItem]:
    region = _region(db, conditions.ldongCode)
    places = _places_for_course(db, course, region.id)
    previous_by_day: dict[int, Place] = {}
    result: list[CourseItem] = []
    for item in course:
        previous = previous_by_day.get(item.day)
        distance = _distance_km(previous, places[item.contentId]) if previous else None
        unverified = [
            value for value in item.unverified
            if value != _TRAVEL_NOTE and not value.startswith("직선거리 30km 초과")
        ]
        if previous is not None:
            unverified.append(_TRAVEL_NOTE)
            if distance is not None and distance > 30:
                unverified.append(f"직선거리 30km 초과({distance:.1f}km) — 실제 이동시간 확인 필요")
        result.append(item.model_copy(update={
            "distanceFromPreviousKm": round(distance, 2) if distance is not None else None,
            "unverified": list(dict.fromkeys(unverified)),
        }))
        previous_by_day[item.day] = places[item.contentId]
    return result


def revalidate_course(
    db: Session, conditions: Conditions, course: list[CourseItem]
) -> tuple[list[CourseItem], ProposalValidation]:
    course = recalculate_distances(db, conditions, course)
    region = _region(db, conditions.ldongCode)
    places = _places_for_course(db, course, region.id)
    themes = _themes_by_place(db, {place.id for place in places.values()})
    warnings: list[ValidationWarning] = []
    conflicts: list[str] = []

    ids = [item.contentId for item in course]
    categories = {content_id: api_category(place) for content_id, place in places.items()}

    def role(item: CourseItem) -> str:
        category = categories[item.contentId]
        if category == "숙박":
            return "lodging"
        if category == "음식점":
            return catalog_visit_role(places[item.contentId]) or "meal"
        return "sight"

    repeats = Counter(ids)
    if any(count > 1 and categories[content_id] != "숙박" for content_id, count in repeats.items()):
        conflicts.append("같은 장소가 일정에 중복되어 있습니다.")
    for (day, slot), count in Counter((item.day, item.slot) for item in course).items():
        if count > _slot_capacity(slot):
            conflicts.append(f"{day}일차 {slot} 슬롯은 장소를 최대 {_slot_capacity(slot)}곳까지 담을 수 있습니다.")
    for item in course:
        if not 1 <= item.day <= conditions.days:
            conflicts.append(f"{item.day}일차는 여행 기간을 벗어납니다.")
        if item.category != categories[item.contentId]:
            conflicts.append(f"{item.placeName} 유형이 실제 관광정보와 다릅니다.")
        if categories[item.contentId] == "음식점" and item.slot == "오전":
            conflicts.append(f"{item.placeName} 음식점은 오전에 배치할 수 없습니다.")
    order = [(item.day, {"오전": 0, "오후": 1, "저녁": 2}[item.slot]) for item in course]
    if order != sorted(order):
        conflicts.append("일정은 날짜와 시간대 순서대로 배치해야 합니다.")
    for day in range(1, conditions.days + 1):
        daily = [item for item in course if item.day == day]
        counts = Counter(role(item) for item in daily)
        if not 2 <= counts["sight"] <= 3:
            conflicts.append(f"{day}일차 관광 장소는 2~3곳이어야 합니다.")
        if not 1 <= counts["meal"] <= 2:
            conflicts.append(f"{day}일차 식사 장소는 1~2곳이어야 합니다.")
        if counts["cafe"] > 1:
            conflicts.append(f"{day}일차 카페는 최대 1곳까지 배치할 수 있습니다.")
        expected_lodging = int(day <= conditions.nights)
        if counts["lodging"] != expected_lodging:
            conflicts.append(f"{day}일차 숙박은 정확히 {expected_lodging}곳이어야 합니다.")
        if counts["lodging"] and (role(daily[-1]) != "lodging" or daily[-1].slot != "저녁"):
            conflicts.append(f"{day}일차 숙박은 일정 마지막(저녁)에 배치해야 합니다.")

    course_names = {places[item.contentId].name for item in course}
    course_ids = set(ids)
    for required in conditions.mustPlaces:
        if required not in course_names and required not in course_ids:
            conflicts.append(f"필수 장소가 일정에서 제외되었습니다: {required}")
            warnings.append(ValidationWarning(
                id=f"missing-required-{required}",
                message=f"필수 장소가 일정에서 제외되었습니다: {required}",
            ))
    for item in course:
        actual_name = places[item.contentId].name
        if item.contentId in conditions.excludePlaces or actual_name in conditions.excludePlaces:
            conflicts.append(f"제외 장소가 일정에 포함되어 있습니다: {actual_name}")
    if conditions.nights > 0 and not any(
        role(item) == "lodging" for item in course
    ):
        warnings.append(ValidationWarning(
            id="missing-lodging", message="숙박 일정에 숙박 장소가 없습니다."
        ))

    hard_theme_failure = False
    for item in course:
        actual = themes.get(places[item.contentId].id, set())
        missing: list[str] = []
        if conditions.flags.pet and "반려동물" not in actual:
            missing.append("반려동물")
        if conditions.flags.barrierFree and "무장애" not in actual:
            missing.append("무장애")
        # Requested themes are preferences. Only explicit access/pet flags block.
        if missing:
            hard_theme_failure = True
            alternatives = len(search_place_options(
                db,
                conditions,
                category=item.category,
                exclude_content_ids=course_ids,
                limit=5,
            ))
            warnings.append(ValidationWarning(
                id=f"condition-{item.contentId}",
                message=f"{item.placeName}: {', '.join(missing)} 조건을 확인할 수 없습니다.",
                placeName=item.placeName,
                alternatives=alternatives,
            ))
        operation_unknown = [
            label
            for label in ("운영시간", "요금", "예약")
            if any(label in value for value in item.unverified)
        ]
        if operation_unknown:
            warnings.append(ValidationWarning(
                id=f"unverified-{item.contentId}",
                message=f"{item.placeName}: {'·'.join(operation_unknown)} 확인 필요",
                placeName=item.placeName,
            ))

    return course, ProposalValidation(
        themeOk=not hard_theme_failure and not conflicts,
        conflicts=list(dict.fromkeys(conflicts)),
        warnings=list({warning.id: warning for warning in warnings}.values()),
    )


def _item_from_option(option: PlaceOption, *, day: int, slot: str) -> CourseItem:
    return CourseItem(
        id=f"item-{uuid4()}",
        day=day,
        slot=slot,
        contentId=option.contentId,
        placeName=option.name,
        category=option.category,
        evidence=option.evidence,
        evidenceIds=[option.evidence.evidenceId],
        unverified=option.unverified,
        isPinned=True,
    )


def alternatives_for_item(db: Session, row, item_id: str) -> list[PlaceOption]:
    detail = row.detail
    conditions = Conditions.model_validate(detail["conditions"])
    course = [CourseItem.model_validate(item) for item in detail.get("course", [])]
    target = next((item for item in course if item.id == item_id), None)
    if target is None:
        raise NotFound("찾을 수 없는 일정 장소입니다.")
    request = EvidenceRequest(
        regionCode=conditions.ldongCode,
        petAllowed=True if conditions.flags.pet else None,
        barrierFree=True if conditions.flags.barrierFree else None,
        themes=conditions.themes,
        categories=[target.category],
        # 유형·조건 기반 대체 후보에는 자연어 임베딩이 필요 없다. 질의를 비워
        # 기존 RAG 필터·리랭킹을 쓰되 Gemini 호출은 발생시키지 않는다.
        query=None,
        excludePlaceIds=[item.contentId for item in course],
        limit=20,
    )
    candidates = get_replacement_candidates(
        db, target.contentId, request, limit=5
    )
    result: list[PlaceOption] = []
    for place in candidates:
        primary = place.evidences[0]
        result.append(PlaceOption(
            contentId=place.contentId,
            name=place.name,
            category=place.category,
            rerankScore=place.rerankScore,
            evidence=CourseEvidence(
                evidenceId=primary.evidenceId,
                sourceApi=primary.sourceApi,
                reason=place.summary,
                role="조건에 맞는 대체 장소",
                themeFit=[
                    ThemeFit(theme=theme, ok=True if theme in place.themes else None)
                    for theme in conditions.themes
                ],
                fetchedAt=primary.fetchedAt,
                note=primary.note,
            ),
            unverified=list(dict.fromkeys([*place.constraints, _TRAVEL_NOTE])),
        ))
    return result


def apply_course_operation(db: Session, row, user_id, payload: CourseEditRequest) -> CourseEditResponse:
    # 순환 import를 피하면서 기존 저장·이력 트랜잭션을 그대로 재사용한다.
    from app.proposals import service

    detail = row.detail
    conditions = Conditions.model_validate(detail["conditions"])
    course = [CourseItem.model_validate(item) for item in detail.get("course", [])]
    by_id = {item.id: item for item in course}
    summary: str

    if payload.operation == "reorder":
        if not payload.itemId or not payload.targetItemId:
            raise ValidationFailed("이동할 장소와 대상 장소가 필요합니다.", field="itemId")
        if payload.itemId not in by_id or payload.targetItemId not in by_id:
            raise NotFound("찾을 수 없는 일정 장소입니다.")
        left, right = by_id[payload.itemId], by_id[payload.targetItemId]
        if left.day != right.day:
            raise ValidationFailed("같은 날짜 안에서만 순서를 변경할 수 있습니다.", field="targetItemId")
        a, b = course.index(left), course.index(right)
        course[a], course[b] = (
            right.model_copy(update={"day": left.day, "slot": left.slot}),
            left.model_copy(update={"day": right.day, "slot": right.slot, "isPinned": True}),
        )
        summary = f"{left.placeName} 순서 변경"
    elif payload.operation == "remove":
        if not payload.itemId or payload.itemId not in by_id:
            raise NotFound("찾을 수 없는 일정 장소입니다.")
        target = by_id[payload.itemId]
        if target.isPinned and not payload.acknowledgePinnedRemoval:
            raise ValidationFailed(
                "필수 또는 사용자 고정 장소입니다. 제외하려면 경고를 확인해 주세요.",
                field="itemId",
                details={"requiresAcknowledgement": True},
            )
        course = [item for item in course if item.id != target.id]
        summary = f"{target.placeName} 제외"
    elif payload.operation == "replace":
        if not payload.itemId or payload.itemId not in by_id or not payload.contentId:
            raise ValidationFailed("교체 대상과 새 장소가 필요합니다.", field="contentId")
        target = by_id[payload.itemId]
        options = search_place_options(
            db,
            conditions,
            category=target.category,
            exclude_content_ids={item.contentId for item in course if item.id != target.id},
            limit=100,
        )
        replacement = next((item for item in options if item.contentId == payload.contentId), None)
        if replacement is None:
            raise ValidationFailed("같은 유형의 실제 대체 후보가 아닙니다.", field="contentId")
        new_item = _item_from_option(replacement, day=target.day, slot=target.slot)
        course[course.index(target)] = new_item
        summary = f"{target.placeName} → {new_item.placeName} 교체"
    else:
        if not payload.contentId or payload.day is None or payload.slot is None:
            raise ValidationFailed("추가할 장소와 날짜·시간대가 필요합니다.", field="contentId")
        if sum(item.day == payload.day and item.slot == payload.slot for item in course) >= _slot_capacity(payload.slot):
            raise ValidationFailed(f"한 시간대에는 장소를 최대 {_slot_capacity(payload.slot)}곳까지 추가할 수 있습니다.", field="slot")
        options = search_place_options(db, conditions, limit=100)
        selected = next((item for item in options if item.contentId == payload.contentId), None)
        if selected is None:
            raise ValidationFailed("현재 지역의 근거가 있는 장소만 추가할 수 있습니다.", field="contentId")
        if any(item.contentId == payload.contentId and (selected.category != "숙박" or item.day == payload.day)
               for item in course):
            raise ValidationFailed("이미 일정에 포함된 장소입니다.", field="contentId")
        new_item = _item_from_option(selected, day=payload.day, slot=payload.slot)
        course.append(new_item)
        summary = f"{new_item.placeName} 추가"

    course, validation = revalidate_course(db, conditions, course)
    proposal, diff = service.update_proposal(
        db,
        str(row.id),
        row.org_id,
        user_id,
        ProposalUpdateRequest(
            course=course,
            validation=validation,
            status="editing",
            saveMode="edit",
            summary=summary,
        ),
    )
    return CourseEditResponse(course=proposal.course, validation=proposal.validation, diff=diff)


def apply_additional_request(db: Session, row, user_id, request: str):
    """지원 요청을 규칙으로 부분 반영한다. 생성형 LLM은 호출하지 않는다."""
    from app.proposals import service

    text = " ".join(request.split())
    detail = row.detail
    conditions = Conditions.model_validate(detail["conditions"])
    course = [CourseItem.model_validate(item) for item in detail.get("course", [])]

    if "숙박" in text and any(word in text for word in ("제외", "빼", "없이")):
        lodging_items = [item for item in course if item.category == "숙박"]
        if not lodging_items:
            raise ValidationFailed(
                "현재 일정에 제외할 숙박 장소가 없습니다.",
                field="additionalRequest",
            )
        pinned = [item.placeName for item in lodging_items if item.isPinned]
        if pinned:
            raise ValidationFailed(
                "사용자가 고정한 숙박 장소는 자동으로 제외할 수 없습니다.",
                field="additionalRequest",
                details={"pinnedPlaces": pinned},
            )
        course = [item for item in course if item.category != "숙박"]
        if len(course) > 4 or sum(item.category == "음식점" for item in course) > 2:
            raise ValidationFailed(
                "숙박을 제외하면 당일 일정 정원에 맞지 않습니다. 먼저 장소를 줄여 주세요.",
                field="additionalRequest",
            )
        ordered = [item for item in course if item.category != "음식점"] + [
            item for item in course if item.category == "음식점"
        ]
        morning_count = min(2, len([item for item in ordered if item.category != "음식점"]))
        course = [
            item.model_copy(update={
                "day": 1,
                "slot": "오전" if index < morning_count else "오후",
            })
            for index, item in enumerate(ordered)
        ]
        conditions_payload = conditions.model_dump(mode="json")
        conditions_payload.update(
            nights=0,
            days=1,
            flags=conditions.flags.model_copy(update={"lodging": False}).model_dump(),
        )
        conditions = Conditions.model_validate(conditions_payload)
    elif any(word in text for word in ("우천", "비가", "비 오는", "실내")):
        replaceable = [
            item for item in course
            if not item.isPinned and item.category in {"관광지", "레포츠"}
        ]
        indoor = search_place_options(
            db,
            conditions,
            category="문화시설",
            exclude_content_ids={item.contentId for item in course},
            limit=len(replaceable),
        )
        if not replaceable or not indoor:
            raise ValidationFailed(
                "고정되지 않은 일정에 적용할 실제 실내 대체 장소가 없습니다.",
                field="additionalRequest",
            )
        for target, option in zip(replaceable, indoor):
            course[course.index(target)] = _item_from_option(
                option, day=target.day, slot=target.slot
            )
    else:
        raise ValidationFailed(
            "현재는 '우천 실내 대체'와 '숙박 제외' 요청을 지원합니다.",
            field="additionalRequest",
        )

    course, validation = revalidate_course(db, conditions, course)
    return service.update_proposal(
        db,
        str(row.id),
        row.org_id,
        user_id,
        ProposalUpdateRequest(
            conditions=conditions,
            course=course,
            validation=validation,
            status="editing",
            saveMode="edit",
            summary=f"추가 요청: {text}",
        ),
    )
