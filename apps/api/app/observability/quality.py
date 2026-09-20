"""저장된 기획과 PLACE FK를 대조하는 결정론적 생성 품질 평가."""

import re
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from app.places.models import Place
from app.proposals.schema import ProposalDetail

_NUMBER = re.compile(r"(?<![A-Za-z0-9])\d+(?:\.\d+)?(?:%|원|km|분|시간|명|점)?")
_SENTENCE_BREAK = re.compile(r"(?<=[.!?。])\s+|\n+")
NUMBER_UNVERIFIED = "(수치 확인 필요)"


def conditions_text(conditions) -> str:
    """조건에서 온 기간·숫자는 근거로 인정한다(예: '2박 3일')."""
    return f"{conditions.nights}박 {conditions.days}일 {conditions.nights} {conditions.days}"


def mask_unsupported_numbers(text: str, grounded_text: str, *, whole_sentence: bool = True) -> str:
    """근거 텍스트에 없는 숫자가 든 문장을 «(수치 확인 필요)»로 바꾼다 (F-Q1 1차 규칙 기반).

    `whole_sentence=False`면 문장 전체 대신 해당 숫자 토큰만 바꾼다(짧은 제목용).
    """
    if not any(token not in grounded_text for token in _NUMBER.findall(text)):
        return text
    if not whole_sentence:
        return _NUMBER.sub(
            lambda m: m.group(0) if m.group(0) in grounded_text else NUMBER_UNVERIFIED, text
        )
    sentences = [part for part in _SENTENCE_BREAK.split(text) if part]
    masked = [
        NUMBER_UNVERIFIED if any(t not in grounded_text for t in _NUMBER.findall(sentence)) else sentence
        for sentence in sentences
    ]
    return " ".join(masked)


def evaluate_proposal(db: Session, detail: ProposalDetail, *, proactive: bool) -> dict:
    course = detail.course
    total = len(course)
    requested_ids = {item.contentId for item in course}
    places = db.scalars(select(Place).where(or_(
        Place.content_id.in_(requested_ids),
        *(Place.merged_from_ids.op("@>")([content_id]) for content_id in requested_ids),
    ))).all() if requested_ids else []
    known_ids = {p.content_id for p in places}
    for place in places:
        known_ids.update(str(v) for v in (place.merged_from_ids or []))
    missing = sorted(requested_ids - known_ids)
    attributed = sum(
        bool(item.evidence.evidenceId and item.evidence.sourceApi)
        for item in course
    )
    invalid_evidence = sorted({
        item.evidence.evidenceId
        for item in course
        if item.evidence.evidenceId not in item.evidenceIds
    })
    slots = [(item.day, item.slot, item.contentId) for item in course]
    collision_count = len(slots) - len(set(slots))
    required = {
        "title": bool(detail.title.strip()),
        "region": bool(detail.conditions.ldongCode),
        "period": detail.conditions.days == detail.conditions.nights + 1,
        "candidate": detail.selectedCandidateId is not None,
        "course": total > 0,
    }
    ratio = lambda count: round(count / total, 4) if total else 0.0
    evidence_ratio = ratio(attributed)
    evidence_class = (
        "sufficient" if evidence_ratio == 1
        else "partial" if evidence_ratio > 0
        else "none"
    )
    grounded_text = " ".join(
        [item.placeName for item in course]
        + [item.evidence.reason or "" for item in course]
        + [conditions_text(detail.conditions)]
    )
    core = [detail.title] + [candidate.concept for candidate in detail.candidates]
    unsupported = sorted({statement for statement in core if any(token not in grounded_text for token in _NUMBER.findall(statement))})
    return {
        "scenario": "proactive" if proactive else "requested",
        "placeExistenceRate": ratio(total - len(missing)),
        "sourceAttributionRate": evidence_ratio,
        "requiredFieldRate": round(sum(required.values()) / len(required), 4),
        "scheduleConflictRate": ratio(collision_count),
        "evidenceClass": evidence_class,
        "unsupportedCoreStatements": unsupported,
        "requiredFields": required,
        "missingContentIds": missing,
        "invalidEvidenceIds": invalid_evidence,
    }
