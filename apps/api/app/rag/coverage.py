"""F-R10 근거 완전성 % — 문서 생성 시점에 고정 저장할 값. DB를 모르는 순수 함수라
`CourseItem`(팀원2 계약)을 직접 받지 않고 최소 입력(`CourseItemEvidenceStatus`)만
받는다. 판단 근거·완료 기준: docs/spec/functional-spec.md F-R10.
"""

from __future__ import annotations

from app.rag.schema import CourseItemEvidenceStatus, EvidenceCoverage

__all__ = ["compute_evidence_coverage"]


def compute_evidence_coverage(
    items: list[CourseItemEvidenceStatus],
) -> EvidenceCoverage:
    total = len(items)
    with_evidence = sum(1 for i in items if i.hasEvidence)
    unverified_places = sum(1 for i in items if i.hasUnverified)
    percent = round(with_evidence / total * 100) if total else 0
    return EvidenceCoverage(
        total=total,
        withEvidence=with_evidence,
        percent=percent,
        unverifiedPlaces=unverified_places,
    )
