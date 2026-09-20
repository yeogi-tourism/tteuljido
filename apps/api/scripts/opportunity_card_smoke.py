"""TTJ022 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 데이터로 `generate_cards()`를
돌려 `OPPORTUNITY_CARD`/`OPPORTUNITY_PLACE`가 기대대로 만들어지는지 사람이 눈으로 확인한다.
`opportunity_score_smoke.py`(TTJ019)·`theme_candidate_smoke.py`(TTJ020)·
`dispersion_opportunity_smoke.py`(TTJ021)와 같은 패턴(자동 반영 없음, 사람이 읽고 판단).

    docker compose run --rm api python scripts/opportunity_card_smoke.py
    docker compose run --rm api python scripts/opportunity_card_smoke.py --llm

확인하는 것 다섯:
1. **F-O1 게이트** — 춘천(score≥60)은 카드가 생기고 곡성(score<60)은 F-O2 후보가 있어도
   카드가 0장인지(`cards.py` "결정 1").
2. **완료 기준("카드 설명이 근거 데이터 범위를 벗어나지 않을 것")** — `reason` 문장에
   등장하는 모든 숫자가 그 카드의 `score_inputs`(재귀적으로 펼친 값)에 실제로 존재하는지
   자동 대조(간이 검증 — 완전한 F-Q1 룰 엔진은 TTJ058 몫).
3. **재현성/idempotency** — 데이터 변경 없이 두 번 연속 실행하면 두 번째는
   `cards_created=0`이고 `cards_updated`만 있으며(같은 `dedup_key`를 다시 찾음),
   카드 내용(`score`·`reason`·근거 장소 이름 목록)이 완전히 같은지.
3-1. **재알림 판정(F-O4 ±10)** — `cards.score_delta_triggers_renotify()` 순수 함수
    자체를 경계값(9.99/10.0/10.01)으로 검증.
4. **역할(`role`) 분배** — 테마 카드도 `중심 관광지`/`연관 관광지` 두 값만 쓰는지,
   분산 카드는 상한(`OPPORTUNITY_DISPERSION_HUBS_PER_CARD`) 안으로 중심 수가 줄어드는지.
5. **`OPPORTUNITY_PLACE.place_id`가 nullable로 실제로 동작하는지** — A7·A8류 미매칭
   장소가 `place_id=None`이어도 카드에서 사라지지 않고 `place_name`으로 남는지.
"""

from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select  # noqa: E402

from app.config import settings  # noqa: E402
from app.opportunities import cards  # noqa: E402
from app.opportunities.models import OpportunityCard, OpportunityPlace  # noqa: E402
from app.opportunities.service import generate_cards  # noqa: E402
from app.regions.models import Region  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

OK = "✅"
NO = "❌"
HM = "⚠️ "


def _fingerprint(db) -> dict:
    out = {}
    for card in db.scalars(select(OpportunityCard)).all():
        places = sorted(
            (p.role, p.place_name, p.rank) for p in db.scalars(
                select(OpportunityPlace).where(OpportunityPlace.card_id == card.id)
            ).all()
        )
        out[card.dedup_key] = (
            str(card.region_id),
            card.theme,
            card.product_format,
            float(card.score),
            card.reason,
            tuple(places),
        )
    return out


def _flatten_numbers(obj) -> set[str]:
    """jsonb 안의 모든 숫자를 문자열 표현 몇 가지로 펼친다(정수/소수/반올림 오차 흡수).

    **문자열 리프 안에 박힌 숫자도 인용으로 인정한다** — 예: `dispersion.hubBasis`는
    `distribution.py`가 만든 설명 문자열("...PLACE_HUB 100곳 중...")을 그대로 저장한
    것이고, `reason`도 그 문자열을 그대로 인용한다(요약·재계산이 아니라 복사). 숫자
    리프만 보면 이런 "문자열째로 인용"이 근거 이탈로 오탐된다 — 최초 실측(2026-08-28)
    으로 확인.
    """
    found: set[str] = set()

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, (int, float)):
            found.add(f"{o}")
            found.add(f"{o:.2f}")
            found.add(f"{o:.4f}")
            found.add(f"{o:.0f}")
        elif isinstance(o, str):
            found.update(re.findall(r"-?\d+\.?\d*", o))

    walk(obj)
    return found


def check_gate_and_completion(db) -> bool:
    print("\n=== 1)+2) F-O1 게이트 · 완료 기준(reason이 score_inputs 범위 안) ===")
    ok = True

    chuncheon = db.scalar(select(Region).where(Region.ldong_code == "51110"))
    gokseong = db.scalar(select(Region).where(Region.ldong_code == "12720"))

    for label, region in (("춘천", chuncheon), ("곡성", gokseong)):
        n = len(db.scalars(select(OpportunityCard).where(OpportunityCard.region_id == region.id)).all())
        print(f"  {label}({region.ldong_code}) — 카드 {n}장")

    if gokseong is not None:
        n_gokseong = len(db.scalars(select(OpportunityCard).where(OpportunityCard.region_id == gokseong.id)).all())
        if n_gokseong == 0:
            print(f"  {OK} 곡성 — F-O1 게이트(score<60) 탈락으로 카드 0장 (기대대로)")
        else:
            print(f"  {NO} 곡성 — 카드가 {n_gokseong}장 생성됨(기대: 0장, F-O1 게이트 재확인 필요)")
            ok = False

    all_cards = db.scalars(select(OpportunityCard)).all()
    if not all_cards:
        print(f"  {HM} 생성된 카드가 전혀 없다 — 아래 검증을 건너뛴다")
        return ok

    for card in all_cards:
        numbers_in_inputs = _flatten_numbers(card.score_inputs)
        # reason 문장에서 숫자 토큰만 추출(부호·소수점 포함)
        tokens = re.findall(r"-?\d+\.?\d*", card.reason)
        bad = [t for t in tokens if t not in numbers_in_inputs]
        mark = OK if not bad else NO
        if bad:
            ok = False
        print(
            f"  {mark} [{card.dedup_key[:8]}] {card.product_format}"
            f"{'/' + card.theme if card.theme else ''} — reason 숫자 {len(tokens)}개 중"
            f" score_inputs 밖 {len(bad)}개{': ' + str(bad) if bad else ''}"
        )
        print(f"      reason: {card.reason}")

    return ok


def check_reproducibility(db, call_llm: bool) -> bool:
    print("\n=== 3) 재현성/idempotency — 두 번 연속 실행 ===")
    before = _fingerprint(db)
    summary1 = generate_cards(db, call_llm=call_llm)
    mid = _fingerprint(db)
    summary2 = generate_cards(db, call_llm=call_llm)
    after = _fingerprint(db)

    print(f"  1차: created={summary1.cards_created} updated={summary1.cards_updated} "
          f"deleted_stale={summary1.cards_deleted_stale} total={summary1.cards_total}")
    print(f"  2차: created={summary2.cards_created} updated={summary2.cards_updated} "
          f"deleted_stale={summary2.cards_deleted_stale} total={summary2.cards_total}")

    ok = True
    if summary2.cards_created != 0:
        print(f"  {NO} 2차 실행에서 created={summary2.cards_created} — dedup_key 매칭이 안 되고 있다")
        ok = False
    else:
        print(f"  {OK} 2차 실행은 전부 updated (같은 dedup_key 재사용 확인)")

    if mid != after:
        diff_keys = [k for k in mid if mid.get(k) != after.get(k)]
        print(f"  {NO} 데이터 변경 없이 두 번 계산했는데 카드 내용이 달라짐: {diff_keys}")
        ok = False
    else:
        print(f"  {OK} 카드 내용(score·reason·근거 장소) 완전 일치 — 재현성 확인")

    renotify_keys = [r.dedup_key[:8] for r in summary2.results if r.renotify]
    print(f"  2차 실행 renotify 대상: {renotify_keys or '없음'} (변경 없으므로 없어야 정상)")
    if renotify_keys:
        print(f"  {NO} 값이 안 바뀌었는데 renotify=True인 카드가 있다")
        ok = False

    return ok


def check_renotify_boundary() -> bool:
    print("\n=== 3-1) 재알림 판정 경계값 (OPPORTUNITY_RENOTIFY_DELTA={}) ===".format(
        settings.OPPORTUNITY_RENOTIFY_DELTA
    ))
    ok = True
    base = 50.0
    delta = settings.OPPORTUNITY_RENOTIFY_DELTA
    cases = [
        (base, base + delta - 0.01, False),
        (base, base + delta, True),
        (base, base + delta + 0.01, True),
        (None, base, True),  # 신규 카드
    ]
    for old, new, expected in cases:
        got = cards.score_delta_triggers_renotify(old, new, delta)
        mark = OK if got == expected else NO
        if got != expected:
            ok = False
        print(f"  {mark} old={old} new={new} -> renotify={got} (기대 {expected})")
    return ok


def check_roles_and_caps(db) -> bool:
    print("\n=== 4)+5) role 분배 · 분산 카드 상한 · place_id nullable ===")
    ok = True
    allowed_roles = {cards.ROLE_CENTER, cards.ROLE_RELATED}

    for card in db.scalars(select(OpportunityCard)).all():
        places = db.scalars(select(OpportunityPlace).where(OpportunityPlace.card_id == card.id)).all()
        roles = {p.role for p in places}
        bad_roles = roles - allowed_roles
        mark = OK if not bad_roles else NO
        if bad_roles:
            ok = False
        null_place_id_count = sum(1 for p in places if p.place_id is None)
        print(
            f"  {mark} [{card.dedup_key[:8]}] {card.product_format} — 장소 {len(places)}곳"
            f" (role={sorted(roles)}, place_id=NULL {null_place_id_count}곳)"
        )

        if card.product_format == cards.PRODUCT_FORMAT_DISPERSION:
            hub_count = sum(1 for p in places if p.role == cards.ROLE_CENTER)
            cap = settings.OPPORTUNITY_DISPERSION_HUBS_PER_CARD
            mark2 = OK if hub_count <= cap else NO
            if hub_count > cap:
                ok = False
            print(f"      {mark2} 중심(hub) 수 {hub_count} <= 상한 {cap}")

    return ok


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", action="store_true", help="실키(LLM_PROVIDER=gemini)로 pitch까지 생성")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        print("=== 0) 최초 실행 (기존 카드가 있으면 upsert) ===")
        initial = generate_cards(db, call_llm=args.llm)
        print(
            f"  created={initial.cards_created} updated={initial.cards_updated} "
            f"deleted_stale={initial.cards_deleted_stale} total={initial.cards_total} "
            f"(대상 지역 {initial.regions_gated_in}/{initial.regions_evaluated})"
        )

        results = []
        results.append(("F-O1 게이트 · 완료기준(reason 근거범위)", check_gate_and_completion(db)))
        results.append(("재현성/idempotency", check_reproducibility(db, call_llm=args.llm)))
        results.append(("재알림 판정 경계값", check_renotify_boundary()))
        results.append(("role 분배 · 상한 · place_id nullable", check_roles_and_caps(db)))

        print("\n=== 요약 ===")
        all_ok = True
        for name, ok in results:
            mark = OK if ok else NO
            all_ok = all_ok and ok
            print(f"  {mark} {name}")
        print(f"\n{'✅ 전체 통과' if all_ok else '❌ 실패 항목 있음'}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
