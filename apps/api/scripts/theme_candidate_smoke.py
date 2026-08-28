"""TTJ020 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 `PLACE_THEME`·
`METRIC_SNAPSHOT`(`theme_fit:*`)으로 F-O2 테마 후보를 계산해 사람이 눈으로 확인한다.
`opportunity_score_smoke.py`(TTJ019)와 같은 패턴(자동 반영 없음, 사람이 읽고 판단).

    docker compose run --rm api python scripts/theme_candidate_smoke.py
    docker compose run --rm api python scripts/theme_candidate_smoke.py --region 51110
    docker compose run --rm api python scripts/theme_candidate_smoke.py --no-llm

확인하는 것 넷:
1. **완료 기준("모든 테마에 근거 장소가 1곳 이상")** — 후보로 뽑힌 모든 테마의
   `evidence_places` 길이가 `THEME_MIN_PLACES` 이상인지.
2. **지역 게이팅** — `PLACE` 미수집 지역(`is_place_collected()`가 False)이 명시적
   사유와 함께 빈 후보로 나오는지, 대상 지역(춘천·곡성)은 정상 계산되는지.
3. **결정적 부분의 재현성** — `call_llm=False`로 두 번 계산해 후보 테마·순위·근거
   장소 목록이 완전히 같은지(`themes.py` "결정 5" — LLM 텍스트는 이 재현성 보장 밖).
4. **LLM 근거 검증(간이)** — `usedPlaceNames` 중 evidence 밖의 값이 실제로 걸러지는지
   (`dropped_place_names`). `LLM_PROVIDER=mock`이면 항상 걸러져야 정상이다(mock은
   evidence 내용을 모르고 "[mock]" 같은 더미값을 채우므로).
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings  # noqa: E402
from app.opportunities.service import infer_theme_candidates  # noqa: E402
from app.regions.models import Region  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402
from sqlalchemy import select  # noqa: E402

OK = "✅"
NO = "❌"
HM = "⚠️ "


def _fingerprint(result) -> tuple:
    return tuple(
        (c.theme, c.rank, c.verified_count, c.theme_fit_value, tuple(p.name for p in c.evidence_places))
        for c in result.candidates
    )


def check_completion_criterion(db, ldong_codes: list[str]) -> bool:
    print("\n=== 1) 완료 기준 — 후보 테마는 전부 근거 장소 ≥ 1곳(실제로는 ≥ THEME_MIN_PLACES) ===")
    ok = True
    for code in ldong_codes:
        result = infer_theme_candidates(db, code, call_llm=False)
        if result.gated:
            print(f"  {HM} {code} — 게이팅됨: {result.gated_reason}")
            continue
        for c in result.candidates:
            n = len(c.evidence_places)
            mark = OK if n >= 1 else NO
            if n < 1:
                ok = False
            print(f"  {mark} {code} [{c.theme}] rank={c.rank} evidence={n}곳 (verified_count={c.verified_count})")
        if not result.candidates:
            print(f"  {HM} {code} — 후보 테마 0개 (excluded={len(result.excluded)}건)")
    return ok


def check_gating(db) -> None:
    print("\n=== 2) 지역 게이팅 (PLACE 미수집 지역) ===")
    # 종로구(11110) — trends 스모크(TTJ017)에서도 A3 미수집 대조군으로 쓰인 지역.
    # PLACE(A1·A4·A5)도 COLLECT_TARGET_REGIONS 밖이라 여기서도 게이팅 대상이어야 한다.
    probe = "11110"
    result = infer_theme_candidates(db, probe, call_llm=False)
    mark = OK if result.gated else NO
    print(f"  {mark} {probe} gated={result.gated} reason={result.gated_reason}")


def check_reproducibility(db, ldong_codes: list[str]) -> bool:
    print("\n=== 3) 결정적 부분(근거 집합) 재현성 — call_llm=False로 두 번 계산해 diff ===")
    ok = True
    for code in ldong_codes:
        first = _fingerprint(infer_theme_candidates(db, code, call_llm=False))
        second = _fingerprint(infer_theme_candidates(db, code, call_llm=False))
        mark = OK if first == second else NO
        if first != second:
            ok = False
        print(f"  {mark} {code} — 두 번의 계산 결과 동일: {first == second}")
    return ok


def check_llm_grounding(db, ldong_codes: list[str], call_llm: bool) -> None:
    print(f"\n=== 4) LLM 근거 검증 (LLM_PROVIDER={settings.LLM_PROVIDER}, call_llm={call_llm}) ===")
    if not call_llm:
        print(f"  {HM} --no-llm 지정 — 이 구간 스킵")
        return
    for code in ldong_codes:
        result = infer_theme_candidates(db, code, call_llm=True)
        if result.gated:
            continue
        for c in result.candidates:
            p = c.pitch
            print(f"  · {code} [{c.theme}] status={p.status} model={p.model} stop_reason={p.stop_reason}")
            if p.status == "ok":
                print(f"      pitch: {p.pitch}")
                print(f"      usedPlaceNames(검증통과): {p.used_place_names}")
                if p.dropped_place_names:
                    print(f"      dropped(근거밖, 제거됨): {p.dropped_place_names}")
            print(f"      note: {p.note}")


def main() -> None:
    ldong_codes = settings.collect_target_region_list  # 춘천·곡성 — PLACE 수집 대상
    call_llm = "--no-llm" not in sys.argv

    print(f"THEME_MIN_PLACES={settings.THEME_MIN_PLACES} "
          f"THEME_CANDIDATE_LIMIT={settings.THEME_CANDIDATE_LIMIT} "
          f"THEME_EVIDENCE_LIMIT={settings.THEME_EVIDENCE_LIMIT}")
    print(f"대상 지역(COLLECT_TARGET_REGIONS): {ldong_codes}")

    db = SessionLocal()
    try:
        completion_ok = check_completion_criterion(db, ldong_codes)
        check_gating(db)
        repro_ok = check_reproducibility(db, ldong_codes)
        check_llm_grounding(db, ldong_codes, call_llm)

        if "--region" in sys.argv:
            idx = sys.argv.index("--region")
            code = sys.argv[idx + 1]
            result = infer_theme_candidates(db, code, call_llm=call_llm)
            print(f"\n=== 단일 지역 상세 {code} ===")
            region = db.scalar(select(Region).where(Region.ldong_code == code))
            print(f"  region={region.sigungu_name if region else '없음'} gated={result.gated}")
            for c in result.candidates:
                print(f"  [{c.theme}] rank={c.rank} theme_fit={c.theme_fit_value}")
                print(f"    formula: {c.theme_fit_formula}")
                print(f"    evidence({len(c.evidence_places)}): "
                      + ", ".join(p.name for p in c.evidence_places))
                print(f"    pitch: {json.dumps(vars(c.pitch), ensure_ascii=False, default=str)}")
            for e in result.excluded:
                print(f"  제외 [{e.theme}] verified={e.verified_count} — {e.reason}")
    finally:
        db.close()

    print()
    if completion_ok and repro_ok:
        print(f"{OK} 전체 통과 — 완료 기준·재현성 정상")
        sys.exit(0)
    else:
        print(f"{NO} 실패 항목 있음 — 위 로그 확인")
        sys.exit(1)


if __name__ == "__main__":
    main()
