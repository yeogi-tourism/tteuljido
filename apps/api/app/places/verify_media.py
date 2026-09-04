"""`PLACE_MEDIA.relevance_verified` 채우기 배치 (TTJ055, F-G3).

    python -m app.places.verify_media
    python -m app.places.verify_media --dry-run

`media_relevance.py`(순수 판정)를 DB 에 잇는 얇은 층이다 —
`completeness.py`↔`compute_completeness.py` 와 같은 분리.

**공공API 를 부르지 않는다.** 저장된 출처 필드만 다시 읽어 판정하므로 재실행이 항상
안전하다. 다만 **`collect_media` 뒤에 돌려야 한다** — 그 수집기는 갱신 시
`relevance_verified` 를 `False` 로 되돌린다(`docs/spec/functional-spec.md` F-G3).

저장된 `place_id` 를 믿지 않고 출처 필드(제목·촬영지)로 **다시 찾아** 같은 장소가
나올 때만 확인 처리한다 — 그게 "검증"이다.
"""

from __future__ import annotations

import argparse
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.places.matching import PlaceMatchIndex
from app.places.media_matching import resolve_media_matches
from app.places.media_relevance import judge_relevance
from app.places.models import Place, PlaceMedia

# `PlaceMedia.fetch_log_id` FK 의 대상 테이블. import 하지 않으면 flush 시점에
# `NoReferencedTableError` 가 난다 (`compute_completeness.py` 와 같은 함정).
from app.shared.fetch_log import ApiFetchLog  # noqa: F401
from app.shared.db import SessionLocal

__all__ = ["run", "verify_media_row"]

# `matched_by` 우선순위 — 제목·촬영지가 키워드보다 강한 근거다.
_ORDER = {"title": 0, "shot_location": 1, "keyword": 2}


def verify_media_row(
    media: PlaceMedia, index: PlaceMatchIndex, place_region_id: object | None
) -> tuple[bool, str]:
    """미디어 1행의 관련성을 재판정해 `(verified, reason)` 을 돌려준다."""
    matches = resolve_media_matches(media, index, {media.place_id})
    if not matches:
        return False, "저장된 place_id 를 출처 필드로 재현하지 못함"
    _, matched_by, _, method, _ = min(matches, key=lambda m: _ORDER.get(m[1], 9))
    verdict = judge_relevance(
        matched_by=matched_by,
        match_method=method,
        media_region_id=media.region_id,
        place_region_id=place_region_id,
    )
    return verdict.verified, verdict.reason


def run(*, dry_run: bool = False) -> None:
    db: Session = SessionLocal()
    try:
        index = PlaceMatchIndex.build(db)
        place_region = dict(db.execute(select(Place.id, Place.region_id)).all())

        rows = list(db.scalars(select(PlaceMedia)))
        if not rows:
            print("[판정] `PLACE_MEDIA` 0행 — 종료")
            return

        verified = 0
        changed = 0
        reasons: dict[str, int] = defaultdict(int)
        by_source: dict[tuple[str, bool], int] = defaultdict(int)

        for media in rows:
            if media.place_id is None:
                ok, reason = False, "place_id 없음 — 검증할 링크 자체가 없다"
            else:
                ok, reason = verify_media_row(
                    media, index, place_region.get(media.place_id)
                )
            reasons[reason] += 1
            by_source[(media.source_api, ok)] += 1
            if ok:
                verified += 1
            if media.relevance_verified != ok:
                changed += 1
                if not dry_run:
                    media.relevance_verified = ok

        orphan = _unlinked_but_strong(db, index)

        if dry_run:
            db.rollback()
        else:
            db.commit()

        suffix = " · DRY-RUN, 저장 안 함" if dry_run else ""
        print(f"[판정] `PLACE_MEDIA` {len(rows)}행 — 확인됨 {verified} · "
              f"변경 {changed}{suffix}")
        print("  출처별: " + ", ".join(
            f"{api} {'확인' if ok else '미확인'} {n}"
            for (api, ok), n in sorted(by_source.items())
        ))
        print("  사유:")
        for reason, count in sorted(reasons.items(), key=lambda kv: -kv[1]):
            print(f"    {count:6d}  {reason}")
        if orphan:
            print(f"  ⚠️  place_id 가 비어 있으나 출처 필드로는 강하게 붙는 행 {orphan}건 "
                  "— `python -m app.places.dedupe` 로 FK 를 먼저 복구해야 확인 대상이 된다")
    finally:
        db.close()


def _unlinked_but_strong(db: Session, index: PlaceMatchIndex) -> int:
    """`place_id` 가 NULL 인데 재산출하면 «확인» 조건을 채우는 행 수.

    재수집이 TTJ013 재매칭을 되돌린 흔적이라 세어 두기만 한다 — FK 를 쓰는 건
    `dedupe.py` 의 계약이다(`PLACE_MATCH_LOG` 기록이 따라와야 한다).
    """
    all_places = {pid for pid, in db.execute(select(Place.id)).all()}
    place_region = dict(db.execute(select(Place.id, Place.region_id)).all())
    count = 0
    for media in db.scalars(
        select(PlaceMedia).where(PlaceMedia.place_id.is_(None))
    ):
        for place_id, matched_by, _, method, _ in resolve_media_matches(
            media, index, all_places
        ):
            if judge_relevance(
                matched_by=matched_by,
                match_method=method,
                media_region_id=media.region_id,
                place_region_id=place_region.get(place_id),
            ).verified:
                count += 1
                break
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="PLACE_MEDIA.relevance_verified 판정 (TTJ055)"
    )
    parser.add_argument("--dry-run", action="store_true", help="판정만 하고 저장하지 않는다")
    run(dry_run=parser.parse_args().dry_run)
