"""저장된 기획을 요청형/선제형으로 나눠 품질과 생성 p95를 JSON으로 산출한다."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from sqlalchemy import select

from app.observability.quality import evaluate_proposal
from app.proposals.models import LlmRunLog, Proposal
from app.proposals.service import to_detail
from app.shared.db import SessionLocal


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("evals/generation_eval_baseline.json"))
    args = parser.parse_args()
    with SessionLocal() as db:
        proposals = db.scalars(select(Proposal)).all()
        results = [evaluate_proposal(db, to_detail(row), proactive=row.source_card_id is not None) for row in proposals]
        grouped = defaultdict(list)
        for result in results:
            grouped[result["scenario"]].append(result)
        latencies = sorted(db.scalars(select(LlmRunLog.latency_ms)).all())
        payload = {
            "proposalCount": len(results),
            "byScenario": {key: {"count": len(values), "results": values} for key, values in grouped.items()},
            "generationP95LatencyMs": latencies[max(0, (95 * len(latencies) + 99) // 100 - 1)] if latencies else None,
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
