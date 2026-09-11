"""F-R10 실측 검증 — `app/rag/coverage.py::compute_evidence_coverage()`.
DB를 모르는 순수 함수라 다른 smoke 스크립트와 달리 로컬 DB가 필요 없다.

    apps/api/.venv/bin/python scripts/evidence_coverage_smoke.py

확인하는 것:
1. 빈 일정 → 0/0/0%(0으로 나누지 않는다)
2. 전원 근거 있음 → 100%
3. 전원 근거 없음 → 0%, `unverifiedPlaces`는 별도 축(근거 있음과 무관하게 셈)
4. 반올림 — 1/3 → 33%(내림 아님, `round()`)
5. `hasEvidence`/`hasUnverified`가 서로 독립임(근거는 있는데 미확인 항목도 남을 수 있음)
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.rag.coverage import compute_evidence_coverage  # noqa: E402
from app.rag.schema import CourseItemEvidenceStatus  # noqa: E402

OK = "✅"
NO = "❌"


def _flag(cond: bool) -> str:
    return OK if cond else NO


def _item(has_evidence: bool, has_unverified: bool) -> CourseItemEvidenceStatus:
    return CourseItemEvidenceStatus(hasEvidence=has_evidence, hasUnverified=has_unverified)


def main() -> None:
    print("=== 1. 빈 일정 ===")
    r1 = compute_evidence_coverage([])
    print(f"  {r1}")
    print(f"{_flag(r1.total == 0 and r1.percent == 0 and r1.withEvidence == 0)} 0으로 안 나눈다")

    print("\n=== 2. 전원 근거 있음 ===")
    r2 = compute_evidence_coverage([_item(True, False) for _ in range(4)])
    print(f"  {r2}")
    print(f"{_flag(r2.percent == 100)} 100%")

    print("\n=== 3. 전원 근거 없음 + 미확인 2건 ===")
    r3 = compute_evidence_coverage(
        [_item(False, True), _item(False, True), _item(False, False)]
    )
    print(f"  {r3}")
    print(f"{_flag(r3.percent == 0)} 근거 0%")
    print(f"{_flag(r3.unverifiedPlaces == 2)} 미확인은 근거 유무와 별개 축으로 센다")

    print("\n=== 4. 반올림 (1/3) ===")
    r4 = compute_evidence_coverage([_item(True, False), _item(False, False), _item(False, False)])
    print(f"  {r4}")
    print(f"{_flag(r4.percent == 33)} round() — 내림(33.33→33)이 아니라 반올림")

    print("\n=== 5. 근거 있음 + 미확인 동시 존재 ===")
    r5 = compute_evidence_coverage([_item(True, True), _item(True, False)])
    print(f"  {r5}")
    print(
        f"{_flag(r5.percent == 100 and r5.unverifiedPlaces == 1)}"
        f" 근거는 있어도(sourceApi) 세부 항목이 미확인(unverified)일 수 있다 — 서로 독립"
    )


if __name__ == "__main__":
    main()
