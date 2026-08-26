"""TTJ014 — 옛 지역코드 A2 데이터 재반영 (`REGION_LEGACY_CODE` 백필).

    docker compose exec api python -m app.metrics.backfill_legacy_visitor

**공공API를 다시 부르지 않는다.** 2025-07 데이터는 이미 `API_FETCH_LOG.raw_response`에
원본 그대로 보존돼 있다 — `collect_visitor.py`가 그때 옛 코드를 `REGION`에서 못 찾아
`MetricSnapshot`에 쓰지 못했을 뿐, 원본 자체는 안 사라졌다. 이 스크립트는 그 로그를
다시 읽어 `REGION_LEGACY_CODE`로 매칭시킨다.

**전제.** `REGION_LEGACY_CODE`가 먼저 시드돼 있어야 한다
(`docker compose exec api python -m app.regions.seed_legacy_codes`).

**멱등적이다.** `write_visitor_rows()`가 기존 행이 있으면 값을 덮어쓰는 upsert라
몇 번을 돌려도 결과가 같다 — 그래서 "이미 처리했는지" 별도 마킹이 필요 없다.

돌리고 나면 `visitor_change_rate`가 예전 `no_data` 였던 지역 중 27곳(전남+광주 통합)이
`ok`로 바뀔 수 있다 — 실제 반영은 `python -m app.metrics.derive_metrics`를 다시 돌려야
한다(이 스크립트는 원본만 채운다, TTJ006과 TTJ015가 별개 배치인 것과 같은 이유).
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.metrics.collect_visitor import load_legacy_map, load_region_map, write_visitor_rows
from app.shared.db import SessionLocal
from app.shared.fetch_log import ApiFetchLog

_A2_SOURCE = "A2:locgoRegnVisitrDDList"


def _extract_items(raw_response: dict) -> list[dict]:
    """`record_fetch()`가 저장한 A2 원본 JSON에서 item 배열을 꺼낸다.

    단건이면 dict 하나로 오는 공공API 관례(`TourApiClient` 파싱 규칙과 동일하게 방어)
    까지 처리한다.
    """
    try:
        items = raw_response["response"]["body"]["items"]["item"]
    except (KeyError, TypeError):
        return []
    if isinstance(items, dict):
        return [items]
    if isinstance(items, list):
        return items
    return []


def run() -> None:
    db: Session = SessionLocal()
    try:
        region_map = load_region_map(db)
        legacy_map = load_legacy_map(db)
        if not legacy_map:
            raise SystemExit(
                "REGION_LEGACY_CODE 가 비어있다 — 먼저"
                " `python -m app.regions.seed_legacy_codes` 를 돌려라."
            )

        logs = db.scalars(
            select(ApiFetchLog).where(
                ApiFetchLog.source_api == _A2_SOURCE,
                ApiFetchLog.status == "success",
            )
        ).all()
        if not logs:
            raise SystemExit(f"{_A2_SOURCE} 성공 로그가 없다 — collect_visitor.py 를 먼저 돌렸는지 확인.")

        total_matched = 0
        total_unmatched: set[str] = set()
        for log in logs:
            items = _extract_items(log.raw_response)
            matched, unmatched = write_visitor_rows(db, log.id, items, region_map, legacy_map)
            total_matched += matched
            total_unmatched |= unmatched
            print(f"[backfill] log {log.id} ({log.fetched_at:%Y-%m-%d}) — {matched}행 처리")

        db.commit()

        # 매칭 실패가 legacy_map 대상(전남+광주 27곳)인지 구조적 불가(화성·인천 8곳)인지
        # 구분해서 알려준다 — 후자는 정상 동작이다.
        legacy_targets = set(legacy_map.keys())
        still_missing_legacy = total_unmatched & legacy_targets
        print(f"\n[backfill] 총 {total_matched}행 반영, 미매칭 코드 {len(total_unmatched)}종"
              f" (REGION_LEGACY_CODE 대상인데도 실패: {sorted(still_missing_legacy) or '없음'})")
        print("[backfill] 다음: `python -m app.metrics.derive_metrics` 를 다시 돌려"
              " visitor_change_rate 를 재계산할 것.")
    finally:
        db.close()


if __name__ == "__main__":
    run()
