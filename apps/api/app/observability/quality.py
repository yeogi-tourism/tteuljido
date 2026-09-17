"""저장된 기획과 PLACE FK를 대조하는 결정론적 생성 품질 평가."""

import re
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from app.places.models import Place
from app.proposals.schema import ProposalDetail

_NUMBER = re.compile(r"(?<![A-Za-z0-9])\d+(?:\.\d+)?(?:%|원|km|분|시간|명|점)?")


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
    grounded_text = " ".join([item.placeName for item in course] + [item.evidence.reason or "" for item in course])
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
