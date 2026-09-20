"""TTJ061 RAG 검색 품질 평가 실행 — 평가셋 전체를 실제 파이프라인으로 돌리고
Precision@K · 근거 적합도 · 조건 위반률을 계산해 스냅샷 JSON 으로 남긴다.

    apps/api/.venv/bin/python scripts/rag_eval.py                # 측정 + 베이스라인 대조
    apps/api/.venv/bin/python scripts/rag_eval.py --save-baseline
    apps/api/.venv/bin/python scripts/rag_eval.py --sleep 3      # 임베딩 분당 한도 회피

베이스라인은 `apps/api/evals/rag_eval_baseline.json`(커밋 대상)이다 — 다음 세션이
가중치를 바꾼 뒤 이 스크립트를 다시 돌리면 요약 지표의 증감이 바로 출력된다.
판정하지 않는다: 통과/실패가 아니라 **점수 기록**이다(`docs/spec/test-plan.md` 8장).

지표 정의와 평가셋 구성 근거는 docs/spec/functional-spec.md F-R9 절.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import func, select  # noqa: E402

from app.config import settings  # noqa: E402
from app.places.models import Place  # noqa: E402
from app.rag.evaluation import (  # noqa: E402
    EVAL_QUESTIONS,
    EvalReport,
    default_k_values,
    evaluate,
)
from app.rag.models import PlaceChunk  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

API_ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = API_ROOT / "evals" / "rag_eval_baseline.json"

SCHEMA_VERSION = 1


def _git_commit() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=API_ROOT, capture_output=True, text=True, timeout=5,
        )
        return out.stdout.strip() or None
    except Exception:  # noqa: BLE001 — 기록용이라 실패해도 평가를 막지 않는다
        return None


def _dataset_snapshot(db) -> dict:
    """이 측정이 어떤 데이터 위에서 나온 값인지. 지표가 움직였을 때 «알고리즘이
    바뀐 것»과 «데이터가 늘어난 것»을 구분하려면 이 수치가 함께 있어야 한다."""
    return {
        "liveChunks": db.scalar(
            select(func.count()).select_from(PlaceChunk).where(
                PlaceChunk.deleted_at.is_(None)
            )
        ),
        "embeddedChunks": db.scalar(
            select(func.count()).select_from(PlaceChunk).where(
                PlaceChunk.deleted_at.is_(None), PlaceChunk.embedding.is_not(None)
            )
        ),
        "places": db.scalar(select(func.count()).select_from(Place)),
    }


def _config_snapshot() -> dict:
    return {
        "HYBRID_SEARCH_TOP_K": settings.HYBRID_SEARCH_TOP_K,
        "RRF_K": settings.RRF_K,
        "HYBRID_SEARCH_CENTRAL_BONUS": settings.HYBRID_SEARCH_CENTRAL_BONUS,
        "HYBRID_SEARCH_RELATED_BONUS": settings.HYBRID_SEARCH_RELATED_BONUS,
        "RERANK_WEIGHT_CONDITION": settings.RERANK_WEIGHT_CONDITION,
        "RERANK_WEIGHT_THEME": settings.RERANK_WEIGHT_THEME,
        "RERANK_WEIGHT_CONNECTIVITY": settings.RERANK_WEIGHT_CONNECTIVITY,
        "RERANK_WEIGHT_COMPLETENESS": settings.RERANK_WEIGHT_COMPLETENESS,
        "LLM_PROVIDER": settings.LLM_PROVIDER,
        "EMBEDDING_MODEL": settings.EMBEDDING_MODEL,
        "EMBEDDING_DIMENSIONS": settings.EMBEDDING_DIMENSIONS,
    }


def build_snapshot(db, report: EvalReport) -> dict:
    return {
        "schemaVersion": SCHEMA_VERSION,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "gitCommit": _git_commit(),
        "kValues": list(report.k_values),
        "config": _config_snapshot(),
        "dataset": _dataset_snapshot(db),
        "summary": report.summary(),
        "questions": [r.as_dict() for r in report.results],
    }


# ---------------------------------------------------------------------------
# 출력
# ---------------------------------------------------------------------------


def _fmt(value) -> str:
    return "  n/a" if value is None else f"{value:.3f}"


def print_report(snapshot: dict) -> None:
    ks = snapshot["kValues"]
    summary = snapshot["summary"]

    print("=== 데이터 ===")
    ds = snapshot["dataset"]
    print(
        f"청크 {ds['liveChunks']}건(임베딩 {ds['embeddedChunks']}) · 장소 {ds['places']}곳 · "
        f"질문 {summary['questionCount']}개"
    )
    if summary["vectorChannelUnavailable"]:
        print(
            "⚠️  임베딩 호출이 실패한 질문: "
            + ", ".join(summary["vectorChannelUnavailable"])
            + "\n    (무료 티어 분당 한도일 가능성이 높다. 이 회차 지표는 그 질문에서"
            " 키워드 채널만의 값이라 회차 간 비교 대상이 아니다 — 1분 뒤 재실행할 것)"
        )

    print("\n=== 질문별 (rerank 단계) ===")
    head = " ".join(f"P@{k:<3}" for k in ks)
    print(f"{'id':<26} {'정답':>5} {'반환':>5} {head}  근거적합도@{ks[0]}  위반")
    for q in snapshot["questions"]:
        st = q["stages"]["rerank"]
        prec = " ".join(_fmt(st["precisionAtK"][str(k)]) for k in ks)
        print(
            f"{q['id']:<26} {q['answerSize']:>5} {st['returnedPlaces']:>5} {prec}"
            f"        {_fmt(st['evidenceThemeHitAtK'][str(ks[0])])}  {st['violations']:>4}"
        )
        for detail in st["violationDetails"]:
            print(f"    ❌ {detail}")

    print("\n=== 요약 (평균) ===")
    for stage in ("search", "rerank"):
        s = summary[stage]
        print(f"[{stage}]")
        for name in (
            "precisionAtK",
            "recallAtK",
            "evidenceThemeHitAtK",
            "meanDataCompletenessAtK",
        ):
            values = " ".join(f"@{k}={_fmt(s[name][str(k)])}" for k in ks)
            print(f"  {name:<26} {values}")
        print(
            f"  {'conditionViolationRate':<26} {_fmt(s['conditionViolationRate'])} "
            f"({s['violations']}/{s['returnedPlaces']})"
        )

    print("\n=== 계열별 정밀도 (rerank) ===")
    for fam, row in summary["byFamily"].items():
        values = " ".join(
            f"@{k}={_fmt(row['meanPrecisionAtK'][str(k)])}" for k in ks
        )
        print(
            f"  {fam}  질문 {row['questions']}개 (정답 0건 {row['zeroAnswerQuestions']}개)  {values}"
        )


def _walk(prefix: str, node, out: dict) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            _walk(f"{prefix}.{key}" if prefix else key, value, out)
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        out[prefix] = float(node)


def print_diff(baseline: dict, current: dict) -> None:
    """베이스라인 요약과의 증감. 완료 기준 «처음 측정값 대비 개선 기록»이 이 출력이다."""
    print("\n=== 베이스라인 대조 ===")
    print(f"베이스라인: {baseline.get('generatedAt')} (commit {baseline.get('gitCommit')})")

    if baseline.get("config") != current.get("config"):
        changed = [
            f"{k}: {baseline['config'].get(k)} → {current['config'].get(k)}"
            for k in current["config"]
            if baseline["config"].get(k) != current["config"].get(k)
        ]
        print("  ⚠️  설정이 다르다 — " + "; ".join(changed))
    if baseline.get("dataset") != current.get("dataset"):
        print(f"  ⚠️  데이터가 다르다 — {baseline.get('dataset')} → {current.get('dataset')}")

    old: dict = {}
    new: dict = {}
    _walk("", baseline.get("summary", {}), old)
    _walk("", current.get("summary", {}), new)

    moved = [
        (key, old[key], new[key])
        for key in sorted(new)
        if key in old and abs(new[key] - old[key]) > 1e-9
    ]
    if not moved:
        print("  변화 없음 (요약 지표 전부 동일)")
        return
    for key, before, after in moved:
        arrow = "▲" if after > before else "▼"
        print(f"  {arrow} {key}: {before:.6f} → {after:.6f} ({after - before:+.6f})")


# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="TTJ061 RAG 검색 품질 평가")
    parser.add_argument(
        "--save-baseline", action="store_true",
        help=f"결과를 베이스라인({BASELINE_PATH.relative_to(API_ROOT)})으로 저장한다",
    )
    parser.add_argument("--out", type=Path, help="스냅샷을 이 경로에도 저장한다")
    parser.add_argument(
        "--question", action="append",
        help="이 id 의 질문만 실행 (반복 지정 가능)",
    )
    parser.add_argument(
        "--no-diff", action="store_true", help="베이스라인 대조를 생략한다"
    )
    parser.add_argument(
        "--force", action="store_true",
        help="임베딩 실패 질문이 있어도 베이스라인으로 저장한다",
    )
    parser.add_argument(
        "--sleep", type=float, default=0.0,
        help="질문 사이 대기(초). 임베딩 무료 티어 분당 한도에 걸릴 때 쓴다",
    )
    args = parser.parse_args()

    questions = EVAL_QUESTIONS
    if args.question:
        wanted = set(args.question)
        questions = tuple(q for q in EVAL_QUESTIONS if q.id in wanted)
        missing = wanted - {q.id for q in questions}
        if missing:
            parser.error(f"없는 질문 id: {', '.join(sorted(missing))}")

    db = SessionLocal()
    try:
        report = evaluate(db, questions, default_k_values(), sleep_seconds=args.sleep)
        snapshot = build_snapshot(db, report)
    finally:
        db.close()

    print_report(snapshot)

    payload = json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload, encoding="utf-8")
        print(f"\n스냅샷 저장: {args.out}")

    if args.save_baseline:
        broken = snapshot["summary"]["vectorChannelUnavailable"]
        if broken and not args.force:
            print(
                f"\n❌ 임베딩이 실패한 질문({', '.join(broken)})이 있어 베이스라인으로 "
                "저장하지 않는다 — 반쪽 회차를 기준값으로 삼으면 다음 세션의 대조가 "
                "전부 어긋난다. 재실행하거나 --force 를 쓸 것."
            )
            raise SystemExit(1)
        BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
        BASELINE_PATH.write_text(payload, encoding="utf-8")
        print(f"베이스라인 저장: {BASELINE_PATH}")
    elif not args.no_diff and BASELINE_PATH.exists():
        if args.question:
            print("\n(부분 실행이라 베이스라인 대조는 생략한다)")
        else:
            print_diff(json.loads(BASELINE_PATH.read_text(encoding="utf-8")), snapshot)


if __name__ == "__main__":
    main()
