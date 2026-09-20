"""TTJ056 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 `PLACE_MEDIA`
다국어(A10) 행으로 F-G3 다국어 콘텐츠 조회를 직접 호출해 확인한다.
`photo_matching_smoke.py`(TTJ055)와 같은 패턴 — 자동 반영 없음, 사람이 읽고 판단.

    apps/api/.venv/bin/python scripts/lang_content_smoke.py

확인하는 것:
1. **실제 언어 범위** — `PLACE_MEDIA.lang` 이 정말 "en"(A10)뿐인지.
2. **정상 케이스** — 매칭·검증된 콘텐츠가 있는 장소가 실제로 내용을 반환하는지.
3. **미제공 케이스 셋** — 콘텐츠 자체가 없는 장소 / 후보는 있으나 미검증인 장소 /
   지원하지 않는 언어. 셋 다 `available=false` 이되 `reason` 으로 구분되는지.
4. **재현성** — 같은 입력 2회 호출 결과가 완전히 같은지.
5. **TTJ055 재사용 검증** — `judge_relevance()` 를 새로 만들지 않았음을, A10 결과가
   `verify_media.py --dry-run` 의 A10 확인 건수(32)와 일치하는 것으로 교차 확인.
"""

from __future__ import annotations

import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import func, select  # noqa: E402

from app.places.lang_content import (  # noqa: E402
    SUPPORTED_LANGS,
    lang_content,
    lang_content_for_places,
)
from app.places.matching import PlaceMatchIndex  # noqa: E402
from app.places.models import Place, PlaceMedia  # noqa: E402
from app.regions.models import Region  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

DEMO_REGIONS = ("51110", "12720")


def _line(title: str) -> None:
    print(f"\n{'=' * 78}\n{title}\n{'=' * 78}")


def main() -> None:
    db = SessionLocal()
    try:
        index = PlaceMatchIndex.build(db)

        # ------------------------------------------------------------------
        _line("0. 실제 언어 범위 — DISTINCT lang")
        langs = db.execute(
            select(PlaceMedia.source_api, PlaceMedia.lang, func.count())
            .group_by(PlaceMedia.source_api, PlaceMedia.lang)
            .order_by(PlaceMedia.source_api)
        ).all()
        for api, lang, count in langs:
            print(f"  {api:4s} lang={lang!r:8s} {count}건")
        distinct_langs = {lang for _, lang, _ in langs if lang is not None}
        print(f"  실제 non-null lang 집합: {distinct_langs} "
              f"{'✅ en 하나뿐' if distinct_langs == {'en'} else '🚨 예상과 다름'}")
        print(f"  SUPPORTED_LANGS = {SUPPORTED_LANGS}")

        # ------------------------------------------------------------------
        _line("1. 대상 지역 전 장소 — en 콘텐츠 판정 분포")
        regions = list(db.scalars(select(Region).where(Region.ldong_code.in_(DEMO_REGIONS))))
        places = list(db.scalars(select(Place).where(Place.region_id.in_([r.id for r in regions]))))
        content_ids = [p.content_id for p in places]
        results = lang_content_for_places(db, content_ids, "en", index=index)

        by_reason: dict[str, int] = defaultdict(int)
        available = 0
        for r in results:
            available += r.available
            key = r.reason if r.available else r.reason.split(" — ")[0].split("(")[0][:24]
            by_reason[key] += 1
        print(f"  장소 {len(results)}곳 중 available=true {available}곳")
        print("  reason 분포(앞부분 기준):")
        for reason, count in sorted(by_reason.items(), key=lambda kv: -kv[1]):
            print(f"    {count:4d}  {reason}")

        # ------------------------------------------------------------------
        _line("2. 정상 케이스 — available=true 장소 상세 1건")
        ok = next((r for r in results if r.available), None)
        if ok is not None:
            print(f"  {ok.placeName} (contentId={ok.contentId})")
            print(f"    title={ok.title!r} titleEn={ok.titleEn!r}")
            print(f"    url={ok.url} sourceApi={ok.sourceApi} "
                  f"matchMethod={ok.matchMethod} copyright={ok.copyrightDivCode}")
            print(f"    overview={ok.overview!r} (없으면 --eng-overview 미실행 상태)")
            print(f"    reason={ok.reason}")
        else:
            print("  🚨 available=true 인 장소가 하나도 없음 — 데이터 상태 확인 필요")

        # ------------------------------------------------------------------
        _line("3. 콘텐츠 자체가 없는 장소 — reason=no_candidate")
        no_candidate = [r for r in results if not r.available and "후보가 없음" in r.reason]
        print(f"  {len(no_candidate)}곳. 예: {no_candidate[0].placeName if no_candidate else '(없음)'}")
        for r in no_candidate[:3]:
            print(f"    · {r.placeName}: {r.reason}")

        # ------------------------------------------------------------------
        _line("4. 후보는 있으나 미검증인 장소 — reason=judge_relevance 미확인 사유")
        unverified = [
            r for r in results
            if not r.available and r.matchMethod is not None
        ]
        print(f"  {len(unverified)}곳")
        for r in unverified[:5]:
            print(f"    · {r.placeName} [{r.matchMethod}]: {r.reason}")
        if not unverified:
            print("  (이 데이터셋엔 없음 — A10 매칭은 전량 exact_name 이라 판정이 갈리지 않음, "
                  "F-G3 구현 정정 실측과 일치)")

        # ------------------------------------------------------------------
        _line("5. 지원하지 않는 언어 — zh 요청 시 항상 미제공")
        zh_results = lang_content_for_places(db, content_ids[:20], "zh", index=index)
        all_unavailable = all(not r.available for r in zh_results)
        print(f"  zh 요청 {len(zh_results)}건 — 전부 available=false: "
              f"{'✅' if all_unavailable else '🚨'}")
        if zh_results:
            print(f"    reason 예시: {zh_results[0].reason}")

        # ------------------------------------------------------------------
        _line("6. 재현성 — 같은 입력 2회 호출")
        sample = content_ids[:40]
        first = lang_content_for_places(db, sample, "en", index=index)
        second = lang_content_for_places(db, sample, "en")
        same = [f.model_dump() for f in first] == [s.model_dump() for s in second]
        print(f"  장소 {len(sample)}곳, 2회 호출 결과 완전 일치: {same} {'✅' if same else '🚨'}")

        # ------------------------------------------------------------------
        _line("7. 장소 없음 — PLACE 에 없는 content_id")
        missing = lang_content(db, "no-such-content-id", "en")
        print(f"  lang_content(존재하지 않는 id) = {missing!r} "
              f"{'✅ None' if missing is None else '🚨'}")

        # ------------------------------------------------------------------
        _line("8. TTJ055 재사용 교차검증 — verify_media.py --dry-run 의 A10 확인 32건과 대조")
        verified_count = sum(1 for r in results if r.available)
        # 전국이 아니라 대상 2개 지역만 본 결과이므로 verify_media.py(전체 place_media)의
        # A10 확인 32건과 정확히 같아야 한다 — A10 은 처음부터 대상 지역만 수집했으므로
        # (`collect_media.py` 설계 결정 2) 전량이 이 두 지역 안에 있다.
        print(f"  이 스크립트(대상 지역 장소 전량, lang=en) available=true: {verified_count}건")
        print("  → `python -m app.places.verify_media --dry-run` 출력의 'A10 확인 32' 와 "
              f"{'일치해야 함(둘 다 같은 judge_relevance 를 부른다)' if verified_count else ''}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
