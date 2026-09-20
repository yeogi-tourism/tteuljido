"""TTJ030 (F-R5 리랭킹) 실측 검증 — 로컬 DB 실데이터.

    cd apps/api
    DATABASE_URL="postgresql+psycopg://tteuljido:localdev@localhost:5432/tteuljido" \
      .venv/bin/python scripts/rerank_smoke.py

`hard_filter_smoke.py`(TTJ028)·`hybrid_search_smoke.py`(TTJ029)와 같은 자리다 —
mock 이 아니라 실제 수집 데이터(춘천 51110 · 곡성 12720)로 확인한다.

확인 항목:
 1. 리랭킹이 검색 순위를 **실제로 바꾸는가** (안 바뀌면 F-R5 가 하는 일이 없다는 뜻)
 2. `SearchMatch.final_score`(RRF)를 재사용하지 않는다 — 두 순위가 독립인지
 3. 조건적합도: `themes`/`categories` 가 실제로 점수를 가르는가 + 어휘 대응표
    (`음식점` → `PLACE.category='음식'`)가 동작하는가
 4. 선호 조건 없음 → 조건적합도 전원 1.0 (판단 3)
 5. 연결성: 좌표 오류 행(의암수력발전소)이 배제되는가, 성분 재정규화가 걸리는가
 6. `data_completeness` 가 채워졌는가 / NULL 이면 성분이 빠지는가
 7. 재현성 — 같은 입력 2회 호출이 완전히 같은 순서·점수
 8. `RERANK_LOG` 에 순서와 4항목 점수가 남는가 (F-R5 완료 조건)
 9. 가중치 변경이 순서를 실제로 바꾸는가 (설정값으로 뺀 의미가 있는지)
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select  # noqa: E402

from app.config import settings  # noqa: E402
from app.places.models import Place  # noqa: E402
from app.rag.models import RerankLog  # noqa: E402
from app.rag.rerank import (  # noqa: E402
    REQUEST_CATEGORY_TO_PLACE,
    RerankWeights,
    score_candidates,
)
from app.rag.schema import EvidenceRequest  # noqa: E402
from app.rag.search import hybrid_search, rerank  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

CHUNCHEON = "51110"
GOKSEONG = "12720"

_ok = 0
_fail = 0


def check(label: str, condition: bool, detail: str = "") -> None:
    global _ok, _fail
    mark = "✅" if condition else "❌"
    if condition:
        _ok += 1
    else:
        _fail += 1
    print(f"  {mark} {label}" + (f" — {detail}" if detail else ""))


def head(title: str) -> None:
    print(f"\n{'=' * 78}\n{title}\n{'=' * 78}")


def brief(ranked, n: int = 5) -> None:
    for r in ranked[:n]:
        c = r.components
        print(
            f"    {r.rank:>2}. {r.place.name[:22]:<22} "
            f"score={r.rerank_score:.4f} "
            f"cond={c.condition_fit if c.condition_fit is None else f'{c.condition_fit:.2f}'} "
            f"theme={c.theme_fit:.2f} "
            f"conn={'—' if c.connectivity is None else f'{c.connectivity:.3f}'} "
            f"dc={'—' if c.data_completeness is None else f'{c.data_completeness:.3f}'} "
            f"| 검색 {r.match.final_score:.4f}"
        )


def main() -> None:
    db = SessionLocal()
    try:
        # ---------------------------------------------------------------
        head("0. 전제 — data_completeness 가 채워져 있는가")
        total, filled = db.execute(
            select(func.count(Place.id), func.count(Place.data_completeness))
        ).one()
        check(
            "PLACE.data_completeness 적재됨",
            filled == total and total > 0,
            f"{filled}/{total}행 (compute_completeness 배치 결과)",
        )

        # ---------------------------------------------------------------
        head("1·2. 리랭킹이 검색 순위를 바꾸는가 / RRF 를 재사용하지 않는가")
        req = EvidenceRequest(regionCode=CHUNCHEON, query="산책")
        matches = hybrid_search(db, req)
        ranked = rerank(db, req, matches, persist_log=False)
        print(f"  검색 결과 {len(matches)}건 → 리랭킹 {len(ranked)}건")
        search_order = [str(m.chunk.id) for m in matches]
        rerank_order = [str(r.match.chunk.id) for r in ranked]
        check("순서가 바뀐다", search_order != rerank_order,
              f"1위 교체: 검색 '{matches[0].chunk.place.name}' → 리랭킹 '{ranked[0].place.name}'"
              if search_order != rerank_order else "동일")
        top_search_rank = search_order.index(rerank_order[0]) + 1
        check("리랭킹 1위가 검색 1위와 다르다 (RRF 재사용 아님)",
              top_search_rank != 1, f"리랭킹 1위는 검색에서 {top_search_rank}위였다")
        brief(ranked)

        # ---------------------------------------------------------------
        head("3. 조건적합도 — themes / categories 어휘 대응표")
        print(f"  대응표: {REQUEST_CATEGORY_TO_PLACE}")
        req_food = EvidenceRequest(
            regionCode=CHUNCHEON, query="맛집", categories=["음식점"]
        )
        r_food = rerank(db, req_food, hybrid_search(db, req_food), persist_log=False)
        met = [r for r in r_food if r.components.condition_fit == 1.0]
        check(
            "categories=['음식점'] 이 실제로 매칭된다 (PLACE.category='음식')",
            len(met) > 0 and all(r.place.category == "음식" for r in met),
            f"충족 {len(met)}/{len(r_food)}건, 전부 category='음식'",
        )
        naive = [r for r in r_food if r.place.category == "음식점"]
        check(
            "문자열 그대로 비교했다면 0건이었다 (조용한 실패 회피 확인)",
            len(naive) == 0,
            f"PLACE.category == '음식점' 인 행: {len(naive)}건",
        )

        req_theme = EvidenceRequest(
            regionCode=CHUNCHEON, query="산책", themes=["무장애"]
        )
        r_theme = rerank(db, req_theme, hybrid_search(db, req_theme), persist_log=False)
        fits = {r.components.condition_fit for r in r_theme}
        check("themes 조건이 후보를 가른다", len(fits) > 1, f"조건적합도 값 종류: {sorted(fits)}")

        # 축제공연행사 = 수집 대상 아님 → 충족 불가가 명시되는가
        req_none = EvidenceRequest(
            regionCode=CHUNCHEON, query="축제", categories=["축제공연행사"]
        )
        r_none = rerank(db, req_none, hybrid_search(db, req_none), persist_log=False)
        check(
            "미적재 유형('축제공연행사') 요청은 미충족이 아니라 조건 제외 + 사유 명시",
            all(r.components.condition_fit is None for r in r_none)
            and all("condition_fit" in r.components.excluded for r in r_none)
            and any("평가할 수 없음" in s for s in r_none[0].components.reasons),
            f"조건적합도 전원 None(제외) ({len(r_none)}건)",
        )

        # ---------------------------------------------------------------
        head("4. 선호 조건 없음 → 조건적합도 1.0 (판단 3)")
        check(
            "query 만 있고 soft 조건 없음 → 전원 1.0",
            all(r.components.condition_fit == 1.0 for r in ranked),
            f"{len(ranked)}건 전원 1.0",
        )

        # ---------------------------------------------------------------
        head("5. 연결성 — 좌표 오류 행 배제 + 성분 재정규화")
        bad = db.scalar(select(Place).where(Place.content_id == "2465230"))
        print(f"  좌표 오류 행: {bad.name} lat={bad.lat} lng={bad.lng} (A1 원본)")
        # top_k 를 키워 춘천 청크 전량을 후보로 만든다 — 기본 top_k(30)로는 이 행이
        # 후보에 안 들어와 검증이 공허해진다(첫 시도에서 실제로 그랬다).
        req_all = EvidenceRequest(regionCode=CHUNCHEON)  # query 없음 → 하드필터 통과분
        r_all = rerank(db, req_all, hybrid_search(db, req_all, top_k=400), persist_log=False)
        print(f"  후보 {len(r_all)}건 (춘천 전량)")
        bad_rows = [r for r in r_all if r.place.id == bad.id]
        others = [r for r in r_all if r.place.id != bad.id]
        check(
            "좌표 오류 장소는 연결성 성분이 빠진다",
            all(r.components.connectivity is None for r in bad_rows)
            and all("connectivity" in r.components.excluded for r in bad_rows),
            f"해당 청크 {len(bad_rows)}건, 사유 기록됨" if bad_rows else "이 후보 집합엔 없음",
        )
        check(
            "정상 좌표 장소는 연결성이 계산된다",
            len(others) > 0 and all(r.components.connectivity is not None for r in others),
            f"{len(others)}건",
        )
        if bad_rows:
            ew = bad_rows[0].components.effective_weights
            check(
                "빠진 성분만큼 가중치가 1.0 으로 재정규화된다",
                abs(sum(ew.values()) - 1.0) < 1e-9 and "connectivity" not in ew,
                f"{ {k: round(v, 4) for k, v in ew.items()} }",
            )
        conns = sorted(
            (r.components.connectivity for r in others if r.components.connectivity is not None)
        )
        check(
            "연결성이 상수가 아니다 (백분위가 실제로 펼쳐짐)",
            len(set(conns)) > 5,
            f"{len(set(conns))}종, min={conns[0]:.3f} max={conns[-1]:.3f}",
        )

        # 배제하지 않았다면 얼마나 망가지는지 수치로 — `usable_coords` 가 없을 때의 세계
        from statistics import fmean  # noqa: PLC0415

        from app.places.matching import haversine_m as _hav  # noqa: PLC0415

        coords_ok = {}
        for r in others:
            if r.place.id not in coords_ok and r.place.lat is not None:
                coords_ok[r.place.id] = (float(r.place.lat), float(r.place.lng))
        sample = list(coords_ok.items())[:40]
        clean = fmean(
            fmean(
                [_hav(a[0], a[1], b[0], b[1]) for k2, b in sample if k2 != k1]
            )
            for k1, a in sample
        )
        with_bad = fmean(
            fmean(
                [_hav(a[0], a[1], b[0], b[1]) for k2, b in sample if k2 != k1]
                + [_hav(a[0], a[1], float(bad.lat), float(bad.lng))]
            )
            for k1, a in sample
        )
        check(
            "배제하지 않으면 평균거리가 실제로 망가진다 (배제의 근거)",
            with_bad > clean * 3,
            f"표본 40곳 평균거리 {clean / 1000:.1f} km → 오류 좌표 1건 포함 시 "
            f"{with_bad / 1000:.1f} km ({with_bad / clean:.1f}배)",
        )

        # ---------------------------------------------------------------
        head("6. data_completeness 성분 — NULL 이면 빠지는가")
        target = ranked[0].place
        saved = target.data_completeness
        target.data_completeness = None
        db.flush()
        r_null = rerank(db, req, hybrid_search(db, req), persist_log=False)
        hit = [r for r in r_null if r.place.id == target.id]
        check(
            "NULL 이면 0 이 아니라 성분 제외 + 사유 기록",
            all(r.components.data_completeness is None for r in hit)
            and all("data_completeness" in r.components.excluded for r in hit),
            f"{target.name} — {len(hit)}건",
        )
        db.rollback()
        target = db.scalar(select(Place).where(Place.id == target.id))
        check("원복됨", target.data_completeness == saved, f"{target.data_completeness}")

        # ---------------------------------------------------------------
        head("7. 재현성 — 같은 입력 2회")
        a = rerank(db, req, hybrid_search(db, req), persist_log=False)
        b = rerank(db, req, hybrid_search(db, req), persist_log=False)
        same_order = [str(x.match.chunk.id) for x in a] == [str(x.match.chunk.id) for x in b]
        same_score = all(
            abs(x.rerank_score - y.rerank_score) < 1e-12 for x, y in zip(a, b)
        )
        check("순서 동일", same_order)
        check("점수 동일", same_score)

        # ---------------------------------------------------------------
        head("8. RERANK_LOG — 순서와 항목별 점수 저장 (F-R5 완료 조건)")
        before = db.scalar(select(func.count(RerankLog.id)))
        logged = rerank(db, req_theme, hybrid_search(db, req_theme))  # persist_log 기본값
        db.commit()
        after = db.scalar(select(func.count(RerankLog.id)))
        check("행이 1개 추가됨", after == before + 1, f"{before} → {after}")
        row = db.scalars(
            select(RerankLog).order_by(RerankLog.created_at.desc()).limit(1)
        ).one()
        check("로그 id 가 결과에 실림", all(r.log_id == row.id for r in logged))
        check(
            "요청 조건 스냅샷 보존",
            row.request["regionCode"] == CHUNCHEON and row.request["themes"] == ["무장애"],
            f"regionCode={row.request['regionCode']} themes={row.request['themes']}",
        )
        check(
            "가중치 스냅샷 보존 (TTJ061 보정 전후 비교의 전제)",
            row.weights == {
                "condition": settings.RERANK_WEIGHT_CONDITION,
                "theme": settings.RERANK_WEIGHT_THEME,
                "connectivity": settings.RERANK_WEIGHT_CONNECTIVITY,
                "completeness": settings.RERANK_WEIGHT_COMPLETENESS,
            },
            f"{row.weights}",
        )
        ranks = [item["rank"] for item in row.results]
        check("순서가 1..N 로 남는다", ranks == list(range(1, len(ranks) + 1)),
              f"{len(ranks)}건 (candidate_count={row.candidate_count})")
        first = row.results[0]
        check(
            "항목별 4점수가 전부 기록된다",
            all(k in first for k in
                ("conditionFit", "themeFit", "connectivity", "dataCompleteness", "rerankScore")),
            ", ".join(f"{k}={first[k]}" for k in
                      ("conditionFit", "themeFit", "connectivity", "dataCompleteness")),
        )
        check(
            "검색 랭커 점수도 참고값으로 나란히 남는다",
            "searchFinalScore" in first and first["searchFinalScore"] != first["rerankScore"],
            f"search={first['searchFinalScore']:.4f} vs rerank={first['rerankScore']:.4f}",
        )
        check("근거 문구가 비어 있지 않다", bool(first["reasons"]),
              " / ".join(first["reasons"][:3]))

        # ---------------------------------------------------------------
        head("9. 가중치가 순서를 실제로 바꾸는가 (설정값으로 뺀 의미)")
        from app.places.matching import usable_coords  # noqa: PLC0415
        from app.rag.rerank import RerankCandidate  # noqa: PLC0415
        from app.rag.search import _load_place_context  # noqa: PLC0415

        m_theme = hybrid_search(db, req_theme)
        pl, th = _load_place_context(db, {m.chunk.place_id for m in m_theme})
        cands = []
        for m in m_theme:
            p = pl[m.chunk.place_id]
            coords = usable_coords(p.lat, p.lng)
            cands.append(
                RerankCandidate(
                    key=str(m.chunk.id),
                    place_key=str(p.id),
                    category=p.category,
                    verified_themes=th.get(p.id, frozenset()),
                    lat=coords[0] if coords else None,
                    lng=coords[1] if coords else None,
                    data_completeness=(
                        float(p.data_completeness)
                        if p.data_completeness is not None else None
                    ),
                )
            )
        w_default = RerankWeights(0.40, 0.25, 0.20, 0.15)
        w_conn = RerankWeights(0.05, 0.05, 0.85, 0.05)
        s1 = score_candidates(cands, themes=["무장애"], categories=[], weights=w_default)
        s2 = score_candidates(cands, themes=["무장애"], categories=[], weights=w_conn)
        o1 = sorted(s1, key=lambda k: (-s1[k].score, k))
        o2 = sorted(s2, key=lambda k: (-s2[k].score, k))
        check("가중치를 바꾸면 순서가 바뀐다", o1 != o2,
              f"1위 교체 여부: {o1[0] != o2[0]}")

        # ---------------------------------------------------------------
        head("9-1. 코드리뷰 지적 회귀 — 축퇴 케이스가 중간값으로 위장되지 않는가")

        def _cand(key, place_key, lat, lng, cat="관광지", themes=frozenset(), dc=1.0):
            return RerankCandidate(
                key=key, place_key=place_key, category=cat,
                verified_themes=themes, lat=lat, lng=lng, data_completeness=dc,
            )

        # (a) 좌표 있는 장소가 정확히 2곳 → 두 평균거리가 같은 쌍 하나로 계산돼
        #     항상 동률 → 백분위 0.5 상수. "계산 불가"를 중간값으로 위장하면 안 된다.
        two = [_cand("k1", "p1", 37.88, 127.73), _cand("k2", "p2", 37.90, 127.75)]
        s_two = score_candidates(two, themes=[], categories=[],
                                 weights=RerankWeights(0.40, 0.25, 0.20, 0.15))
        check(
            "좌표 장소 2곳 → 연결성 0.5 가 아니라 계산 불가(None)",
            all(v.connectivity is None and "connectivity" in v.excluded
                for v in s_two.values()),
            "두 장소의 평균거리가 같은 쌍 하나뿐이라 순위가 정보를 못 담는다",
        )
        # 거리를 아무리 벌려도 결과가 같아야 한다(0.5였다면 여기서도 0.5로 같았다)
        two_far = [_cand("k1", "p1", 37.88, 127.73), _cand("k2", "p2", 38.50, 128.50)]
        s_far = score_candidates(two_far, themes=[], categories=[],
                                 weights=RerankWeights(0.40, 0.25, 0.20, 0.15))
        check(
            "2곳이 100 m든 80 km든 결과가 같다 (연결성이 정보를 못 담는다는 증거)",
            all(v.connectivity is None for v in s_far.values()),
        )
        # (b) 3곳이면 정상 계산된다 — 위 가드가 과하게 잡지 않는지
        three = two + [_cand("k3", "p3", 37.95, 127.80)]
        s_three = score_candidates(three, themes=[], categories=[],
                                   weights=RerankWeights(0.40, 0.25, 0.20, 0.15))
        conn3 = {v.connectivity for v in s_three.values()}
        check("3곳이면 연결성이 정상 계산된다 (가드가 과하지 않다)",
              None not in conn3 and len(conn3) > 1, f"값 {sorted(conn3)}")

        # (c) 미적재 유형만 요청 → 0.0(미충족)이 아니라 조건 자체가 평가 불가
        only_bad = [_cand("k1", "p1", 37.88, 127.73, themes=frozenset({"무장애"})),
                    _cand("k2", "p2", 37.90, 127.75), _cand("k3", "p3", 37.95, 127.80)]
        s_bad = score_candidates(only_bad, themes=[], categories=["쇼핑"],
                                 weights=RerankWeights(0.40, 0.25, 0.20, 0.15))
        check(
            "요청 유형이 전부 미적재면 조건적합도 0.0 이 아니라 제외",
            all(v.condition_fit is None and "condition_fit" in v.excluded
                for v in s_bad.values()),
            "어떤 후보도 만족시킬 수 없는 조건을 «미충족»으로 세지 않는다",
        )
        # 일부만 미적재면 조건은 살아 있어야 한다
        s_mixed = score_candidates(only_bad, themes=[], categories=["관광지", "쇼핑"],
                                   weights=RerankWeights(0.40, 0.25, 0.20, 0.15))
        check(
            "일부만 미적재면 조건은 살아 있다 (`관광지`로 평가)",
            all(v.condition_fit == 1.0 for v in s_mixed.values())
            and any("수집 대상 아닌 유형" in r for r in
                    next(iter(s_mixed.values())).reasons),
        )
        # 테마 조건이 함께 있으면 미적재 유형이 그 점수를 깎지 않아야 한다
        s_theme_only = score_candidates(only_bad, themes=["무장애"], categories=["쇼핑"],
                                        weights=RerankWeights(0.40, 0.25, 0.20, 0.15))
        check(
            "미적재 유형이 다른 조건 점수를 깎지 않는다",
            s_theme_only["k1"].condition_fit == 1.0,
            f"무장애 충족 장소의 조건적합도 = {s_theme_only['k1'].condition_fit} (0.5 였다면 버그)",
        )

        # ---------------------------------------------------------------
        head("10. 곡성 — 소규모 지역에서도 동작")
        req_g = EvidenceRequest(regionCode=GOKSEONG, query="숲")
        rg = rerank(db, req_g, hybrid_search(db, req_g), persist_log=False)
        check("결과가 있다", len(rg) > 0, f"{len(rg)}건")
        if rg:
            check(
                "네 성분 전부 계산됨",
                all(
                    r.components.connectivity is not None
                    and r.components.data_completeness is not None
                    for r in rg
                ),
                f"제외 성분 없음 ({len(rg)}건)",
            )
            brief(rg, 3)

        db.rollback()

        # 8번에서 커밋한 검증용 로그 행을 지운다 — 이 스크립트를 반복 실행해도
        # `RERANK_LOG` 가 검증 노이즈로 채워지지 않게(TTJ061 이 읽을 표본은 실제
        # 사용 기록이어야 한다).
        db.delete(db.get(RerankLog, row.id))
        db.commit()
        print(f"\n  🧹 검증용 RERANK_LOG 행 1건 정리 (남은 행 {db.scalar(select(func.count(RerankLog.id)))}건)")
    finally:
        db.close()

    print(f"\n{'=' * 78}\n결과: 통과 {_ok} · 실패 {_fail}\n{'=' * 78}")
    if _fail:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
