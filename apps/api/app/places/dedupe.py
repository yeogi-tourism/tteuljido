"""TTJ013 — 관광지 중복 제거 + 미매칭 FK 재매칭.

    docker compose run --rm api python -m app.places.dedupe --dry-run
    docker compose run --rm api python -m app.places.dedupe

**한 요구사항 안에 성격이 다른 두 작업이 들어 있다.** 실측하고 나서야 갈렸다.

| 단계 | 하는 일 | 실측 규모 (2026-08-19) |
|---|---|---|
| A. 병합 | `PLACE` 안의 같은 장소 두 행을 하나로 | **435행 중 2쌍뿐** |
| B. 재매칭 | 비어 있던 `place_id` 계열 FK 를 이름으로 채움 | **미매칭 9,867건** 이 대상 |

즉 이름은 "중복 제거"지만 **무게는 B 에 있다.** 체크리스트 0장이 "P3 가 남긴 미매칭
FK 가 TTJ013 결과물로 채워진다"고 적어둔 그대로다.

---

## A. `PLACE` 중복 병합 — 실측하니 2쌍이었다

`content_id` 는 이미 `UNIQUE` 라 1순위 기준(F-D3 1번)으로 걸리는 중복은 **구조적으로
0**이다. 그래서 실제로 잡히는 건 F-D3 2번(정규화명 동일 + 100 m 이내)뿐이고, 결과는:

| 살아남음 | 흡수됨 | 무엇이 달랐나 |
|---|---|---|
| `신장절공묘역` `128782` | `2787559` | 대표 이미지, `cpyrht_div_cd` (Type1 / Type3) |
| `춘천꿈자람어린이공원` `2774564` | `3353336` | **신분류체계가 다르다** (`VE020100` / `VE030300`) |

**F-D3 의 "필드 충돌은 `last_fetched_at` 이 최신인 쪽" 규칙은 실효가 없다** [실측].
같은 배치로 받으면 네 행의 `last_fetched_at` 이 **마이크로초 차이**다
(`08:41:57.045375` / `.045567`). 이건 "최신"이 아니라 적재 순서이고, 그대로 쓰면
승자가 사실상 무작위로 정해진다 — TTJ019 가 요구하는 재현성이 깨진다.

그래서 승자 규칙을 **`modified_time`(원본이 스스로 밝힌 갱신 시각) 내림차순 →
`content_id` 오름차순**으로 바꿨다. 원본 기준이라 몇 번을 다시 돌려도 같은 쪽이 남는다.
위 표에서 `2774564`(2026-08-06 갱신)가 `3353336`(2024-11-05)을 이긴 게 그 결과다.

**흡수된 행을 지우기 전에 FK 를 먼저 옮긴다.** `place_hub`·`place_relation`·
`place_theme`·`place_media` 의 `place_id` 는 전부 `ondelete=SET NULL` 이라, 순서를
반대로 하면 **에러 없이 링크만 조용히 사라진다.**

지운 `content_id` 는 `PLACE.merged_from_ids` 에 남고 GIN 인덱스가 걸려 있다 —
TTJ032 는 이 컬럼까지 봐야 한다(`models.py` Place 주석).

## B. FK 재매칭

판정기는 `matching.py` 에 있고, **좌표는 매칭을 만들지 않는다**는 게 그 모듈의 결론이다
(실측 근거는 거기 docstring). 여기서는 대상 테이블·컬럼을 정하고 로그를 쓴다.

- **이미 채워진 FK 는 건드리지 않는다.** 수집기가 `content_id` 직결로 붙인 것(A6·A11·A16)
  이 이름 매칭보다 확실하다. NULL 인 자리만 채운다
- `region_id` 가 NULL 인 행(A7 캠핑 41 · A9 사진 1,044)은 **시도하지 않는다** — 지역을
  모르는 채로 이름만 보면 `우리식당` 이 전국 어디에나 붙는다
- `place_relation` 은 FK 가 둘이라 중심·연관을 따로 센다. 연관 쪽은 `related_region_id`
  기준이다 — 타 시군구 연관이 219건 있고, 그 지역 `PLACE` 가 없으면 붙을 수 없다
- 모든 성공/판정은 `PLACE_MATCH_LOG` 에 남는다. 한 번의 실행이 `run_id` 하나다

## 재실행

여러 번 돌려도 안전하다. A 는 이미 병합된 쌍이 없으므로 0건이 되고, B 는 NULL 인 FK 만
보므로 이미 채운 자리를 다시 쓰지 않는다. `--dry-run` 은 아무것도 쓰지 않고 표만 낸다.
"""

from __future__ import annotations

import argparse
import uuid as uuid_module
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Callable, Iterable

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.places.matching import _SIMILARITY_MIN, PlaceMatchIndex, haversine_m
from app.places.models import (
    Place,
    PlaceHub,
    PlaceMatchLog,
    PlaceMedia,
    PlaceRelation,
    PlaceTheme,
)
from app.shared.db import SessionLocal

# 병합은 `PLACE` 를 **삭제**하므로 SQLAlchemy 가 의존 테이블 전부를 알아야 flush 순서를
# 정할 수 있다. `place.fetch_log_id` 가 가리키는 이 모델을 import 하지 않으면
# NoReferencedTableError 로 죽는다 — dry-run 은 삭제를 하지 않아 여기까지 오지 않는다
from app.shared.fetch_log import ApiFetchLog  # noqa: F401

# F-D3 2·3번의 거리 조건. 병합은 링크와 달리 **행을 지우는** 일이라 훨씬 좁게 잡는다.
_MERGE_MAX_DISTANCE_M = 100.0
# F-D3 3번(명칭 유사도). `matching.py`의 링크 임계값을 그대로 가져다 쓴다 — 따로
# 0.90을 하드코딩하면 한쪽만 바뀌고 한쪽은 안 바뀌는 식으로 갈라질 수 있다.
_MERGE_SIMILARITY_MIN = _SIMILARITY_MIN

# 흡수된 행에서 살아남은 행의 빈 칸을 채울 수 있는 필드 (F-D3: 충돌 시 승자 값 유지)
_FILLABLE_FIELDS = (
    "addr1", "addr2", "tel", "lat", "lng", "first_image", "cpyrht_div_cd",
    "lcls_systm1", "lcls_systm2", "lcls_systm3", "modified_time",
)

# 병합으로 사라지는 place 를 가리키는 FK 전부. **하나라도 빠뜨리면 링크가 조용히 사라진다**
_PLACE_FK_COLUMNS: tuple[tuple[Any, Any], ...] = (
    (PlaceHub, PlaceHub.place_id),
    (PlaceRelation, PlaceRelation.center_place_id),
    (PlaceRelation, PlaceRelation.related_place_id),
    (PlaceTheme, PlaceTheme.place_id),
    (PlaceMedia, PlaceMedia.place_id),
)


# ---------------------------------------------------------------- A. 병합


@dataclass
class _MergeGroup:
    survivor: Place
    absorbed: list[Place]
    method: str
    score: float
    distance_m: float | None


def _similarity(a: str, b: str) -> float:
    import difflib

    return difflib.SequenceMatcher(None, a, b).ratio()


def _merge_sort_key(place: Place) -> str:
    """`modified_time` — 승자 정렬의 1순위 키. 내림차순으로 쓴다.

    `last_fetched_at` 을 쓰지 않는 이유는 모듈 docstring 참고 (같은 배치면 마이크로초
    차이라 사실상 무작위다). 문자열 그대로 비교해도 `YYYYMMDDHHMMSS` 는 사전순 =
    시간순이다.

    `content_id` 타이브레이크(오름차순)는 별도 키다 — 두 필드를 한 튜플로 묶어
    `reverse=True`를 걸면 튜플 전체가 뒤집혀서 `content_id`까지 내림차순이 된다
    [코드 리뷰 발견, 2026-08-19]. 안정 정렬을 두 번 걸어 우선순위를 분리한다
    (`_find_merge_groups` 호출부).
    """
    return "" if place.modified_time is None else place.modified_time


def _find_merge_groups(db: Session) -> list[_MergeGroup]:
    places = db.scalars(select(Place)).all()
    by_region: dict[Any, list[Place]] = defaultdict(list)
    for place in places:
        by_region[place.region_id].append(place)

    parent: dict[Any, Any] = {p.id: p.id for p in places}

    def find(x: Any) -> Any:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: Any, b: Any) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    evidence: dict[tuple[Any, Any], tuple[str, float, float | None]] = {}
    for region_places in by_region.values():
        for i, left in enumerate(region_places):
            for right in region_places[i + 1 :]:
                distance = haversine_m(left.lat, left.lng, right.lat, right.lng)
                # 좌표가 없으면 **병합하지 않는다.** 이름만으로 행을 지울 수는 없다
                if distance is None or distance > _MERGE_MAX_DISTANCE_M:
                    continue
                if left.name_normalized == right.name_normalized:
                    method, score = "name_coord", 1.0
                else:
                    ratio = _similarity(left.name_normalized, right.name_normalized)
                    if ratio < _MERGE_SIMILARITY_MIN:
                        continue
                    method, score = "similarity_coord", round(ratio, 3)
                union(left.id, right.id)
                evidence[(left.id, right.id)] = (method, score, round(distance, 1))

    if not evidence:
        return []

    clusters: dict[Any, list[Place]] = defaultdict(list)
    for place in places:
        clusters[find(place.id)].append(place)

    out: list[_MergeGroup] = []
    for members in clusters.values():
        if len(members) < 2:
            continue
        # 안정 정렬 두 번 — 먼저 타이브레이크(content_id 오름차순)로 정렬해 두면,
        # 그 다음 modified_time 내림차순 정렬에서 동점자끼리는 앞선 순서(오름차순)가
        # 그대로 유지된다. 튜플 하나에 reverse=True 를 걸면 둘 다 뒤집힌다 — 그게 버그였다.
        members.sort(key=lambda p: p.content_id)
        members.sort(key=_merge_sort_key, reverse=True)
        member_ids = {m.id for m in members}
        method, score, distance = next(
            (
                ev for pair, ev in evidence.items()
                if pair[0] in member_ids and pair[1] in member_ids
            ),
            ("name_coord", 1.0, None),
        )
        out.append(_MergeGroup(members[0], members[1:], method, score, distance))
    out.sort(key=lambda g: g.survivor.content_id)
    return out


def _apply_merge(db: Session, run_id: uuid_module.UUID, group: _MergeGroup) -> None:
    survivor = group.survivor
    merged_ids = list(survivor.merged_from_ids or [])

    for absorbed in group.absorbed:
        # 1) 빈 칸 채우기 — 승자에 값이 없을 때만. 충돌은 승자 값을 유지한다 (F-D3)
        filled: dict[str, Any] = {}
        conflicts: list[str] = []
        for column in _FILLABLE_FIELDS:
            mine, theirs = getattr(survivor, column), getattr(absorbed, column)
            if theirs in (None, ""):
                continue
            if mine in (None, ""):
                setattr(survivor, column, theirs)
                filled[column] = str(theirs)
            elif str(mine) != str(theirs):
                conflicts.append(column)

        # 2) **FK 를 먼저 옮긴다.** 삭제가 먼저면 ondelete=SET NULL 이 링크를 지운다
        repointed: dict[str, int] = {}
        for model, column in _PLACE_FK_COLUMNS:
            result = db.execute(
                update(model).where(column == absorbed.id).values({column.key: survivor.id})
            )
            if result.rowcount:
                repointed[f"{model.__tablename__}.{column.key}"] = result.rowcount

        # 3) 원본 ID 보존 후 삭제
        merged_ids.append(absorbed.content_id)
        merged_ids.extend(x for x in (absorbed.merged_from_ids or []) if x not in merged_ids)

        db.add(
            PlaceMatchLog(
                run_id=run_id,
                action="merge",
                target_table="place",
                target_id=absorbed.id,
                target_source_id=absorbed.content_id,
                target_name=absorbed.name,
                place_id=survivor.id,
                place_content_id=survivor.content_id,
                place_name=survivor.name,
                method=group.method,
                score=Decimal(str(group.score)),
                distance_m=None if group.distance_m is None else Decimal(str(group.distance_m)),
                detail={
                    "filled_from_absorbed": filled,
                    "kept_survivor_on_conflict": conflicts,
                    "repointed_fk": repointed,
                    "survivor_modified_time": survivor.modified_time,
                    "absorbed_modified_time": absorbed.modified_time,
                },
            )
        )
        db.delete(absorbed)

    survivor.merged_from_ids = merged_ids


# ------------------------------------------------------------- B. 재매칭


@dataclass
class _Target:
    """재매칭 대상 하나 — 테이블·FK 컬럼·이름·좌표를 어디서 꺼내는지."""

    label: str
    table: str
    model: Any
    fk_column: Any
    method_column: Any
    region_column: Any
    source_id: Callable[[Any], str | None]
    name: Callable[[Any], str | None]
    coords: Callable[[Any], tuple[Any, Any]] = lambda row: (None, None)


def _media_name(row: PlaceMedia) -> str | None:
    """재매칭용 이름. A10 은 수집 시점(`collect_media.collect_multilingual`)에 이미
    `korean_in_parens`로 국문명을 뽑아 `title`에 넣어 두므로 그대로 쓴다.

    여기서 다시 `korean_in_parens(row.title)`를 부르면 안 된다 — 괄호가 중첩된 원문은
    `title`에 괄호가 그대로 남아 있어(`"청평사 (춘천)"`), 재실행하면 깊이 1의 마지막
    한글 그룹만 남기고 **바깥 이름을 지운다**(`"청평사 (춘천)"` → `"춘천"`). 괄호가 없는
    보통 케이스도 `korean_in_parens`가 `None`을 돌려줘 `title_normalized`로 빠지는데,
    그건 이미 공백·구두점이 지워진 상태라 `matching.tokenize`가 통짜 토큰 하나로 묶어버려
    (TTJ013 실측) 어절 단위 매칭이 무력화된다.
    """
    return row.title


def _targets() -> list[_Target]:
    return [
        _Target(
            label="PLACE_HUB", table="place_hub", model=PlaceHub,
            fk_column=PlaceHub.place_id, method_column=PlaceHub.match_method,
            region_column=PlaceHub.region_id,
            source_id=lambda r: r.hub_tats_cd, name=lambda r: r.hub_name,
            coords=lambda r: (r.lat, r.lng),
        ),
        _Target(
            label="PLACE_RELATION(중심)", table="place_relation", model=PlaceRelation,
            fk_column=PlaceRelation.center_place_id,
            method_column=PlaceRelation.center_match_method,
            region_column=PlaceRelation.region_id,
            source_id=lambda r: r.center_tats_cd, name=lambda r: r.center_name,
        ),
        _Target(
            label="PLACE_RELATION(연관)", table="place_relation", model=PlaceRelation,
            fk_column=PlaceRelation.related_place_id,
            method_column=PlaceRelation.related_match_method,
            region_column=PlaceRelation.related_region_id,
            source_id=lambda r: r.related_tats_cd, name=lambda r: r.related_name,
        ),
        _Target(
            label="PLACE_THEME", table="place_theme", model=PlaceTheme,
            fk_column=PlaceTheme.place_id, method_column=PlaceTheme.match_method,
            region_column=PlaceTheme.region_id,
            source_id=lambda r: r.source_content_id, name=lambda r: r.source_name,
            coords=lambda r: (r.lat, r.lng),
        ),
        _Target(
            label="PLACE_MEDIA", table="place_media", model=PlaceMedia,
            fk_column=PlaceMedia.place_id, method_column=PlaceMedia.match_method,
            region_column=PlaceMedia.region_id,
            source_id=lambda r: r.source_content_id, name=_media_name,
        ),
    ]


def _relink(
    db: Session, run_id: uuid_module.UUID, index: PlaceMatchIndex,
    target: _Target, apply_changes: bool,
) -> dict[str, int]:
    rows = db.scalars(select(target.model).where(target.fk_column.is_(None))).all()
    counts: dict[str, int] = defaultdict(int)
    counts["대상"] = len(rows)
    samples: list[str] = []

    for row in rows:
        lat, lng = target.coords(row)
        result = index.match(getattr(row, target.region_column.key), target.name(row), lat, lng)
        if result is None:
            counts["미매칭"] += 1
            continue
        counts[result.method] += 1
        if len(samples) < 8:
            distance = "" if result.distance_m is None else f", {result.distance_m:.0f}m"
            samples.append(
                f"      {target.name(row)} → {result.place_name} "
                f"({result.method} {result.score}{distance})"
            )
        if not apply_changes:
            continue
        setattr(row, target.fk_column.key, result.place_id)
        setattr(row, target.method_column.key, result.method)
        db.add(
            PlaceMatchLog(
                run_id=run_id,
                action="link",
                target_table=target.table,
                target_id=row.id,
                target_field=target.fk_column.key,
                target_source_id=target.source_id(row),
                target_name=target.name(row),
                place_id=result.place_id,
                place_content_id=result.place_content_id,
                place_name=result.place_name,
                method=result.method,
                score=Decimal(str(result.score)),
                distance_m=None if result.distance_m is None
                else Decimal(str(result.distance_m)),
            )
        )

    linked = counts["대상"] - counts["미매칭"]
    print(f"  · {target.label}: 미매칭 {counts['대상']:,}건 중 **{linked:,}건** 신규 연결")
    for method in ("exact_name", "alias_name", "token_subset", "similarity"):
        if counts.get(method):
            print(f"      - {method}: {counts[method]:,}")
    for line in samples:
        print(line)
    return dict(counts)


# ------------------------------------------------------------------ 실행


def _print_coverage(db: Session, title: str) -> None:
    print(f"\n[{title}]")
    checks: Iterable[tuple[str, Any, Any]] = (
        ("PLACE_HUB.place_id", PlaceHub, PlaceHub.place_id),
        ("PLACE_RELATION.center_place_id", PlaceRelation, PlaceRelation.center_place_id),
        ("PLACE_RELATION.related_place_id", PlaceRelation, PlaceRelation.related_place_id),
        ("PLACE_THEME.place_id", PlaceTheme, PlaceTheme.place_id),
        ("PLACE_MEDIA.place_id", PlaceMedia, PlaceMedia.place_id),
    )
    for label, model, column in checks:
        total = db.scalar(select(func.count()).select_from(model)) or 0
        matched = (
            db.scalar(select(func.count()).select_from(model).where(column.isnot(None))) or 0
        )
        rate = matched / total * 100 if total else 0.0
        print(f"  {label:32s} {matched:>6,} / {total:>6,}  ({rate:5.1f}%)")


def main() -> None:
    parser = argparse.ArgumentParser(description="TTJ013 관광지 중복 제거 · FK 재매칭")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="아무것도 쓰지 않고 무엇이 바뀔지만 출력한다",
    )
    parser.add_argument(
        "--skip-merge", action="store_true", help="A 단계(PLACE 병합)를 건너뛴다",
    )
    parser.add_argument(
        "--skip-relink", action="store_true", help="B 단계(FK 재매칭)를 건너뛴다",
    )
    args = parser.parse_args()

    run_id = uuid_module.uuid4()
    apply_changes = not args.dry_run
    print(f"TTJ013 {'실행' if apply_changes else 'DRY-RUN'} · run_id={run_id}")

    db = SessionLocal()
    try:
        _print_coverage(db, "실행 전 FK 채움률")

        if not args.skip_merge:
            print("\n[A] PLACE 중복 병합")
            groups = _find_merge_groups(db)
            if not groups:
                print("  · 병합 대상 없음")
            for group in groups:
                absorbed = ", ".join(f"{p.name}({p.content_id})" for p in group.absorbed)
                distance = "" if group.distance_m is None else f", {group.distance_m:.0f}m"
                print(
                    f"  · {group.survivor.name}({group.survivor.content_id}) ← {absorbed}"
                    f"  [{group.method} {group.score}{distance}]"
                )
                if apply_changes:
                    _apply_merge(db, run_id, group)
            if apply_changes and groups:
                db.flush()

        if not args.skip_relink:
            print("\n[B] 미매칭 FK 재매칭")
            index = PlaceMatchIndex.build(db)
            for target in _targets():
                _relink(db, run_id, index, target, apply_changes)
            skipped = {k: v for k, v in index.stats.items() if k.startswith("skip_")}
            print(
                f"\n  판정기 통계: 모호 {index.stats.get('ambiguous', 0):,} · "
                f"좌표거부 {index.stats.get('coord_veto', 0):,} · "
                f"이름불일치 {index.stats.get('no_match', 0):,} · 건너뜀 {skipped}"
            )

        if apply_changes:
            db.commit()
            _print_coverage(db, "실행 후 FK 채움률")
            written = db.scalar(
                select(func.count())
                .select_from(PlaceMatchLog)
                .where(PlaceMatchLog.run_id == run_id)
            )
            print(f"\nPLACE_MATCH_LOG {written:,}행 기록 (run_id={run_id})")
        else:
            db.rollback()
            print("\nDRY-RUN — 아무것도 쓰지 않았다")
    finally:
        db.close()


if __name__ == "__main__":
    main()
