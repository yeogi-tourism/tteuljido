from types import SimpleNamespace
import uuid

import pytest

from app.proposals.course_editing import (
    apply_additional_request,
    apply_course_operation,
    revalidate_course,
)
from app.proposals.schema import (
    Conditions,
    CourseEditRequest,
    CourseEvidence,
    CourseItem,
)
from app.shared.exceptions import ValidationFailed


class _Rows:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class CourseSession:
    def __init__(self, region, places):
        self.region = region
        self.places = places

    def scalar(self, statement):
        if "FROM region" in str(statement):
            return self.region
        raise AssertionError(str(statement))

    def scalars(self, statement):
        if "FROM place" in str(statement):
            return _Rows(self.places)
        raise AssertionError(str(statement))

    def execute(self, statement):
        if "FROM place_theme" in str(statement):
            return _Rows([])
        raise AssertionError(str(statement))


def _conditions(**updates) -> Conditions:
    base = Conditions(
        ldongCode="12720",
        regionLabel="전남광주통합특별시 곡성군",
        nights=0,
        days=1,
        themes=[],
        flags={},
    )
    payload = base.model_dump(mode="json")
    payload.update(updates)
    return Conditions.model_validate(payload)


def _item(content_id: str, name: str, *, slot: str = "오전", pinned: bool = False):
    evidence_id = f"ev-{content_id}"
    return CourseItem(
        id=f"item-{content_id}",
        day=1,
        slot=slot,
        contentId=content_id,
        placeName=name,
        category="관광지",
        evidence=CourseEvidence(
            evidenceId=evidence_id,
            sourceApi="국문 관광정보",
            fetchedAt="2026-09-08T09:00:00+09:00",
        ),
        evidenceIds=[evidence_id],
        isPinned=pinned,
    )


def test_revalidation_recalculates_distance_and_rejects_slot_overflow():
    region_id = uuid.uuid4()
    places = [
        SimpleNamespace(
            id=uuid.uuid4(), region_id=region_id, content_id=str(index),
            content_type_id="12", name=f"장소 {index}",
            lat=35.0 + index * 0.01, lng=127.0,
        )
        for index in range(1, 4)
    ]
    db = CourseSession(
        SimpleNamespace(id=region_id, ldong_code="12720"), places
    )
    course = [_item(str(index), f"장소 {index}") for index in range(1, 4)]

    updated, validation = revalidate_course(db, _conditions(), course)

    assert validation.themeOk is False
    # 장소 3곳 전부 관광지(음식점 없음) — 슬롯 초과에 더해 "식사 1~2곳" 역할별
    # 일수 검증(course_editing.py 신규)도 함께 걸린다.
    assert validation.conflicts == [
        "1일차 오전 슬롯은 장소를 최대 2곳까지 담을 수 있습니다.",
        "1일차 식사 장소는 1~2곳이어야 합니다.",
    ]
    assert updated[0].distanceFromPreviousKm is None
    assert updated[1].distanceFromPreviousKm is not None
    assert "직선거리 기준 — 실제 이동시간 확인 필요" in updated[1].unverified


def test_pinned_place_removal_requires_explicit_acknowledgement():
    item = _item("1", "필수 장소", pinned=True)
    conditions = _conditions(mustPlaces=["필수 장소"])
    row = SimpleNamespace(
        id=uuid.uuid4(),
        org_id=uuid.uuid4(),
        detail={
            "conditions": conditions.model_dump(mode="json"),
            "course": [item.model_dump(mode="json")],
        },
    )

    with pytest.raises(ValidationFailed) as exc_info:
        apply_course_operation(
            SimpleNamespace(),
            row,
            uuid.uuid4(),
            CourseEditRequest(operation="remove", itemId=item.id),
        )

    assert exc_info.value.details == {"requiresAcknowledgement": True}


def test_revalidation_reports_required_place_and_lodging_warnings():
    region_id = uuid.uuid4()
    place = SimpleNamespace(
        id=uuid.uuid4(), region_id=region_id, content_id="1",
        content_type_id="12", name="일반 장소", lat=35.0, lng=127.0,
    )
    db = CourseSession(SimpleNamespace(id=region_id, ldong_code="12720"), [place])
    conditions = _conditions(
        mustPlaces=["반드시 갈 곳"],
        nights=1,
        days=2,
        flags={"lodging": True},
    )

    _, validation = revalidate_course(db, conditions, [_item("1", "일반 장소")])

    assert {warning.id for warning in validation.warnings} == {
        "missing-required-반드시 갈 곳",
        "missing-lodging",
    }


def test_reorder_rejects_items_on_different_days_before_saving():
    first = _item("1", "첫 장소")
    second = _item("2", "둘째 장소").model_copy(update={"day": 2})
    row = SimpleNamespace(
        id=uuid.uuid4(),
        org_id=uuid.uuid4(),
        detail={
            "conditions": _conditions(nights=1, days=2).model_dump(mode="json"),
            "course": [first.model_dump(mode="json"), second.model_dump(mode="json")],
        },
    )

    with pytest.raises(ValidationFailed, match="같은 날짜"):
        apply_course_operation(
            SimpleNamespace(),
            row,
            uuid.uuid4(),
            CourseEditRequest(
                operation="reorder", itemId=first.id, targetItemId=second.id
            ),
        )


def test_unsupported_additional_request_does_not_call_llm_or_save():
    row = SimpleNamespace(
        detail={"conditions": _conditions().model_dump(mode="json"), "course": []}
    )

    with pytest.raises(ValidationFailed, match="요청을 지원합니다"):
        apply_additional_request(SimpleNamespace(), row, uuid.uuid4(), "전혀 다른 요청")
