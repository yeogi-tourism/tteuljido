"""TTJ055 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 `PLACE_MEDIA`
7,261행(춘천·곡성)으로 F-G3 사진 후보 조회·관련성 판정을 직접 호출해 확인한다.
`hard_filter_smoke.py`(TTJ028)와 같은 패턴 — 자동 반영 없음, 사람이 읽고 판단.

    apps/api/.venv/bin/python scripts/photo_matching_smoke.py

확인하는 것:
1. **완료 기준** — 후보 목록에 `relevanceVerified=false` 가 섞여 나오되,
   `autoSelected` 에는 절대 오지 않는지(자동 선택 경로에서 제외).
2. **판정 분포** — 출처(A9·A12)·경로(title/shot_location/keyword)·단계
   (exact/alias/token_subset/similarity)별로 몇 건이 확인/미확인인지.
3. **판정이 실제로 무언가를 배제하는지** — 후보에는 있는데 확인은 못 받은
   사례를 실물로 출력(애초에 미확인 후보가 없어서 우연히 통과한 게 아님을 구분).
4. **재현성** — 같은 입력으로 두 번 호출해 후보 순서·판정이 완전히 같은지.
5. **A12(공모전 수상작)** — 촬영지 문자열이 실제로 파싱되는지, 그런데도 대상
   지역 후보가 0건인 이유가 무엇인지.
"""

from __future__ import annotations

import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import func, select  # noqa: E402

from app.places.matching import PlaceMatchIndex  # noqa: E402
from app.places.media_matching import (  # noqa: E402
    photo_candidates,
    photo_candidates_for_places,
    select_auto_photo,
)
from app.places.models import Place, PlaceMedia  # noqa: E402
from app.regions.models import Region  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

# 데모 지역. 춘천은 사진이 많고, 곡성은 공모전 수상작이 0건인 대조군이다.
DEMO_REGIONS = ("51110", "12720")


def _line(title: str) -> None:
    print(f"\n{'=' * 78}\n{title}\n{'=' * 78}")


def main() -> None:
    db = SessionLocal()
    try:
        index = PlaceMatchIndex.build(db)

        # ------------------------------------------------------------------
        _line("0. 입력 데이터 현황")
        for api, media_type, count in db.execute(
            select(PlaceMedia.source_api, PlaceMedia.media_type, func.count())
            .group_by(PlaceMedia.source_api, PlaceMedia.media_type)
            .order_by(PlaceMedia.source_api)
        ).all():
            print(f"  {api:4s} {media_type:13s} {count}")
        linked = db.scalar(
            select(func.count()).select_from(PlaceMedia)
            .where(PlaceMedia.place_id.is_not(None))
        )
        print(f"  place_id 링크된 행: {linked} / "
              f"{db.scalar(select(func.count()).select_from(PlaceMedia))}")

        # ------------------------------------------------------------------
        _line("1. 대상 지역 전 장소의 사진 후보 — 판정 분포")
        regions = list(db.scalars(
            select(Region).where(Region.ldong_code.in_(DEMO_REGIONS))
        ))
        places = list(db.scalars(
            select(Place).where(Place.region_id.in_([r.id for r in regions]))
        ))
        content_ids = [p.content_id for p in places]
        results = photo_candidates_for_places(db, content_ids, index=index)

        by_axis: dict[tuple[str, str, str, bool], int] = defaultdict(int)
        total_candidates = total_verified = 0
        places_with_candidates = places_with_verified = 0
        for result in results:
            if result.candidates:
                places_with_candidates += 1
            if result.verifiedCount:
                places_with_verified += 1
            for candidate in result.candidates:
                total_candidates += 1
                total_verified += candidate.relevanceVerified
                by_axis[(
                    candidate.sourceApi, candidate.matchedBy,
                    candidate.matchMethod, candidate.relevanceVerified,
                )] += 1

        print(f"  장소 {len(results)}곳 · 후보 {total_candidates}건 "
              f"(확인 {total_verified} · 미확인 {total_candidates - total_verified})")
        print(f"  후보가 1건 이상인 장소 {places_with_candidates}곳 · "
              f"그중 확인된 사진이 있는 장소 {places_with_verified}곳")
        print("\n  출처 · 경로 · 단계 · 확인여부")
        for key in sorted(by_axis):
            api, matched_by, method, ok = key
            print(f"    {api:4s} {matched_by:14s} {method:13s} "
                  f"{'확인' if ok else '미확인'}  {by_axis[key]}")

        # ------------------------------------------------------------------
        _line("2. 완료 기준 — 미확인 사진이 자동 선택되는 일이 없는지")
        violations = [
            r for r in results
            if r.autoSelected is not None and not r.autoSelected.relevanceVerified
        ]
        mixed = [r for r in results if r.verifiedCount < len(r.candidates) and r.candidates]
        only_unverified = [r for r in results if r.candidates and r.verifiedCount == 0]
        print(f"  미확인 사진이 autoSelected 로 나온 장소: {len(violations)}곳 "
              f"{'✅ 없음' if not violations else '🚨 위반'}")
        print(f"  확인·미확인이 섞여 나온 장소: {len(mixed)}곳 "
              "(후보로는 제시되고 자동 선택만 안 됨 — 완료 조건 그대로)")
        print(f"  후보는 있는데 전부 미확인이라 자동 선택이 없는 장소: {len(only_unverified)}곳")
        for result in only_unverified[:5]:
            print(f"    · {result.placeName}({result.regionName}) — "
                  f"후보 {len(result.candidates)}건, {result.autoSelectNote}")

        # ------------------------------------------------------------------
        _line("3. 판정이 실제로 배제하는 것 — 미확인 후보 실물")
        shown: set[str] = set()
        for result in results:
            for candidate in result.candidates:
                if candidate.relevanceVerified or candidate.matchMethod in shown:
                    continue
                shown.add(candidate.matchMethod)
                print(f"  [{candidate.matchMethod} / {candidate.matchedBy}] "
                      f"사진 '{candidate.title}' → 장소 '{result.placeName}'")
                print(f"      맞춘 문자열: {candidate.matchedText!r}")
                print(f"      사유: {candidate.relevanceNote}")
        print("\n  키워드 경로가 왜 자동 선택 대상이 아닌지 보여주는 사례:")
        for result in results:
            for candidate in result.candidates:
                if candidate.matchedBy == "keyword" and candidate.title not in (
                    result.placeName,
                ):
                    print(f"    · 사진 제목 '{candidate.title}' 인데 키워드 "
                          f"'{candidate.matchedText}' 때문에 '{result.placeName}' 후보로 잡힘")
                    break
            else:
                continue
            break

        # ------------------------------------------------------------------
        _line("4. 장소 1곳 상세 — 남이섬")
        namiseom = next((p for p in places if p.name == "남이섬"), None)
        if namiseom is not None:
            detail = photo_candidates(db, namiseom.content_id, limit=5)
            print(f"  {detail.placeName}({detail.regionName}) — 후보 "
                  f"{len(detail.candidates)}건(상한 5), 확인 {detail.verifiedCount}건")
            print(f"  autoSelectNote: {detail.autoSelectNote}")
            for candidate in detail.candidates:
                print(f"    {'✅' if candidate.relevanceVerified else '⬜'} "
                      f"{candidate.title!r} [{candidate.sourceApi}/{candidate.matchedBy}/"
                      f"{candidate.matchMethod}] 저작권={candidate.copyrightDivCode} "
                      f"촬영자={candidate.photographer}")

        # ------------------------------------------------------------------
        _line("5. 재현성 — 같은 입력 2회 호출")
        sample = content_ids[:40]
        first = photo_candidates_for_places(db, sample, index=index)
        second = photo_candidates_for_places(db, sample)
        same = [f.model_dump() for f in first] == [s.model_dump() for s in second]
        print(f"  장소 {len(sample)}곳, 2회 호출 결과 완전 일치: {same} "
              f"{'✅' if same else '🚨'}")

        # ------------------------------------------------------------------
        _line("6. A12 공모전 수상작 — 파싱은 되는데 후보가 0건인 이유")
        rows = db.execute(
            select(PlaceMedia.shot_location, PlaceMedia.region_id)
            .where(PlaceMedia.source_api == "A12")
        ).all()
        parsed = sum(1 for r in rows if (r.shot_location or "").partition(",")[2].strip())
        with_region = sum(1 for r in rows if r.region_id is not None)
        print(f"  A12 {len(rows)}건 — 촬영지 쉼표 뒤 장소명 파싱 성공 {parsed} · "
              f"지역 해석 성공 {with_region}")
        in_demo = db.scalar(
            select(func.count()).select_from(PlaceMedia)
            .join(Region, Region.id == PlaceMedia.region_id)
            .where(PlaceMedia.source_api == "A12",
                   Region.ldong_code.in_(DEMO_REGIONS))
        )
        print(f"  그중 춘천·곡성 소재: {in_demo}건 "
              "→ `PLACE` 가 그 두 곳만 담고 있어 붙일 상대가 없다("
              "파싱 문제가 아니라 커버리지 문제)")
        print("  샘플 촬영지 5건: " + ", ".join(
            repr((r.shot_location or "").partition(",")[2].strip()) for r in rows[:5]
        ))

        # ------------------------------------------------------------------
        _line("7. select_auto_photo 단독 — 미확인만 있는 목록을 주면")
        unverified_only = [
            c for r in results for c in r.candidates if not c.relevanceVerified
        ][:20]
        print(f"  미확인 후보 {len(unverified_only)}건만 넘겼을 때 반환값: "
              f"{select_auto_photo(unverified_only)} "
              f"{'✅ None' if select_auto_photo(unverified_only) is None else '🚨'}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
