"""두 프롬프트 버전의 실제 실행 로그를 호출·오류·지연·토큰·비용으로 비교한다."""

import argparse
import json
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select

from app.proposals.models import LlmRunLog, PromptTemplate
from app.shared.db import SessionLocal


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("versions", nargs=2, type=int)
    args = parser.parse_args()
    with SessionLocal() as db:
        templates = db.scalars(select(PromptTemplate).where(
            PromptTemplate.name == args.name, PromptTemplate.version.in_(args.versions)
        )).all()
        by_id = {row.id: row.version for row in templates}
        rows = db.scalars(select(LlmRunLog).where(LlmRunLog.template_id.in_(by_id))).all()
    grouped = defaultdict(list)
    for row in rows:
        grouped[by_id[row.template_id]].append(row)
    output = {}
    for version in args.versions:
        values = grouped[version]
        latencies = sorted(row.latency_ms for row in values)
        output[str(version)] = {
            "calls": len(values),
            "errors": sum(row.stop_reason != "complete" for row in values),
            "inputTokens": sum(row.input_tokens for row in values),
            "outputTokens": sum(row.output_tokens for row in values),
            "estimatedCostUsd": str(sum((Decimal(row.estimated_cost) for row in values), Decimal())),
            "p95LatencyMs": latencies[max(0, (95 * len(latencies) + 99) // 100 - 1)] if latencies else None,
        }
    print(json.dumps({"prompt": args.name, "variants": output}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
