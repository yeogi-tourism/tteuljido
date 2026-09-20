"""Bounded A1-only regional audit and optional raw collection. Never runs RAG jobs.

Run from apps/api; see docs/regional-readiness.md. Reports contain no credentials.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import settings
from app.places.collect_places import collect_places_of_region
from app.regions.models import Region
from app.shared.fetch_log import record_fetch
from app.shared.tour_api import ApiCode, TourApiClient, TourApiResult

# Names are selection criteria, never replacement codes. Codes come from ldongCode2.
TARGETS = [
    ("서울 종로구", ("서울특별시",), "종로구"),
    ("부산 수영구", ("부산광역시",), "수영구"),
    ("대구 중구", ("대구광역시",), "중구"),
    ("인천 제물포구", ("인천광역시",), "제물포구"),
    ("광주 동구", ("광주광역시", "전남광주통합특별시"), "동구"),
    ("대전 유성구", ("대전광역시",), "유성구"),
    ("울산 동구", ("울산광역시",), "동구"),
    ("세종 세종동 일대", ("세종특별자치시",), "세종특별자치시"),
    ("경기 수원시", ("경기도",), "수원시"),
    ("강원 춘천시", ("강원특별자치도", "강원도"), "춘천시"),
    ("충북 청주시", ("충청북도",), "청주시"),
    ("충남 천안시", ("충청남도",), "천안시"),
    ("전북 전주시", ("전북특별자치도", "전라북도"), "전주시"),
    ("전남 여수시", ("전라남도", "전남광주통합특별시"), "여수시"),
    ("경북 경주시", ("경상북도",), "경주시"),
    ("경남 거제시", ("경상남도",), "거제시"),
    ("제주 서귀포시", ("제주특별자치도",), "서귀포시"),
]
KINDS = ("관광지", "음식점", "카페", "숙박", "체험")
ALLOWED = {"ldongCode2", "areaBasedList2", "detailCommon2"}


class LimitReached(RuntimeError):
    pass


def matching_units(rows, areas, name):
    return [r for r in rows if r["area_name"] in areas and
            (r["sigungu_name"] == name or r["sigungu_name"].startswith(name + " "))]


def collection_units(rows):
    """City parents are audit aggregates; collect the actual district leaves."""
    return [r for r in rows if not any(
        s["sigungu_name"].startswith(r["sigungu_name"] + " ") for s in rows)]


def food_kind(category, classification):
    if category == "음식":
        return "카페" if (classification or "").startswith("FD05") else "음식점"
    return category


def scoped_place(row, target):
    # Exact address evidence only. Do not claim all Sejong is Sejong-dong.
    return target != "세종 세종동 일대" or "세종동" in (
        (row.get("addr1") or "") + " " + (row.get("addr2") or ""))


def daily_attempts(db):
    # Count retries and include both UTC and Korea daily windows conservatively.
    return int(db.scalar(text("""
        SELECT coalesce(sum(1 + retry_count), 0) FROM api_fetch_log
        WHERE source_api LIKE 'A1:%' AND fetched_at >= least(
            date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC',
            date_trunc('day', now() AT TIME ZONE 'Asia/Seoul') AT TIME ZONE 'Asia/Seoul')
    """)) or 0)


class BoundedQuota:
    def __init__(self, db, max_calls):
        self.db, self.max_calls = db, max_calls
        self.attempts = self.pending = 0
        self.ceiling = int(settings.DAILY_API_CALL_BUDGET * settings.API_BUDGET_STOP_RATIO)

    def used_today(self, api):
        return daily_attempts(self.db) + self.pending

    def record(self, api):
        if api != ApiCode.A1_KOR:
            raise LimitReached("only_A1_allowed")
        if self.attempts >= self.max_calls:
            raise LimitReached("run_call_budget_exhausted")
        if self.used_today(api) >= self.ceiling:
            raise LimitReached("daily_call_budget_exhausted")
        self.attempts += 1
        self.pending += 1


class BoundedClient(TourApiClient):
    def __init__(self, db, max_calls, max_pages, page_size):
        self.guard = BoundedQuota(db, max_calls)
        super().__init__(quota=self.guard)
        self.db, self.max_pages, self.page_size = db, max_pages, page_size
        self.events = []

    async def call(self, api, operation, params=None, *, num_of_rows=100, page_no=1):
        if api != ApiCode.A1_KOR or operation not in ALLOWED:
            raise LimitReached("operation_not_allowed")
        if operation == "areaBasedList2" and page_no > self.max_pages:
            raise LimitReached("bounded_page_limit_partial_collection")
        if operation == "areaBasedList2":
            num_of_rows = min(num_of_rows, self.page_size)
        self.guard.pending = 0  # Caller committed the preceding result.
        try:
            result = await super().call(api, operation, params,
                                        num_of_rows=num_of_rows, page_no=page_no)
        except Exception as exc:
            # Persist attempts even when auth/quota/transport raises; no URLs/errors.
            if self.guard.pending:
                failed = TourApiResult(status="fetch_failed", api=api, operation=operation,
                                       error_message=type(exc).__name__,
                                       retry_count=self.guard.pending - 1)
                record_fetch(self.db, failed)
                self.db.commit()
                self.guard.pending = 0
            raise
        if result.error_message:
            result.error_message = "redacted_upstream_failure"
        # The existing raw place collector records its own result. Code/detail callers
        # below do the same, so each request is counted once in the shared quota log.
        self.events.append({"operation": operation, "params": params or {},
                            "page": page_no, "received": len(result.items),
                            "total": result.total_count, "status": result.status,
                            "result_code": result.result_code})
        return result


async def logged_call(client, operation, params=None):
    result = await client.call(ApiCode.A1_KOR, operation, params)
    record_fetch(client.db, result)
    client.db.commit()
    return result


async def live_regions(client):
    provinces = await logged_call(client, "ldongCode2")
    if not provinces.ok or len(provinces.items) < provinces.total_count:
        raise LimitReached("province_response_incomplete")
    names = {n for _, aliases, _ in TARGETS for n in aliases}
    rows = []
    for province in provinces.items:
        if province["name"] not in names:
            continue
        code, area = str(province["code"]), province["name"]
        if len(code) == 5:
            rows.append(dict(ldong_code=code, area_name=area, sigungu_name=area))
            continue
        result = await logged_call(client, "ldongCode2", {"lDongRegnCd": code})
        if not result.ok or len(result.items) < result.total_count:
            raise LimitReached("district_response_incomplete")
        rows.extend(dict(ldong_code=code.zfill(2) + str(r["code"]).zfill(3),
                         area_name=area, sigungu_name=r["name"]) for r in result.items)
    return rows


def descriptions(db):
    return {r.content_id: r.chars for r in db.execute(text("""
        SELECT item->>'contentid' content_id,
               max(length(trim(item->>'overview'))) chars
        FROM api_fetch_log,
        LATERAL jsonb_path_query(raw_response, '$.response.body.items.item[*]') item
        WHERE source_api='A1:detailCommon2' AND status='success'
              AND length(trim(item->>'overview')) > 0
        GROUP BY item->>'contentid'
    """))}


def audit(db, live):
    local = [dict(r) for r in db.execute(text(
        "SELECT id,ldong_code,area_name,sigungu_name FROM region")).mappings()]
    detail = descriptions(db)
    output = []
    for label, areas, name in TARGETS:
        units = matching_units(live if live is not None else local, areas, name)
        codes = [r["ldong_code"] for r in units]
        places = [dict(r) for r in db.execute(text("""
            SELECT p.id,p.content_id,p.name,p.category,p.lcls_systm3,p.addr1,p.addr2,
                   p.lat,p.lng,p.last_fetched_at,r.ldong_code
            FROM place p JOIN region r ON r.id=p.region_id
            WHERE r.ldong_code=ANY(:codes)
        """), {"codes": codes}).mappings()] if codes else []
        scoped = [p for p in places if scoped_place(p, label)]
        counts = {k: sum(food_kind(p["category"], p["lcls_systm3"]) == k
                         for p in scoped) for k in KINDS}
        ids = [p["id"] for p in scoped]
        evidence = {}
        for table in ("place_theme", "place_media", "place_chunk"):
            # Only metadata counts are read from existing chunks. No RAG imports/jobs.
            suffix = " AND deleted_at IS NULL" if table == "place_chunk" else ""
            evidence[table] = int(db.scalar(text(
                f"SELECT count(*) FROM {table} WHERE place_id=ANY(:ids){suffix}"),
                {"ids": ids}) or 0) if ids else 0
        metrics = [dict(r) for r in db.execute(text("""
            SELECT m.metric_type,count(*) rows FROM metric_snapshot m
            JOIN region r ON r.id=m.region_id WHERE r.ldong_code=ANY(:codes)
            GROUP BY m.metric_type ORDER BY m.metric_type
        """), {"codes": codes}).mappings()] if codes else []
        with_detail = sum(p["content_id"] in detail for p in scoped)
        blockers = []
        if not codes:
            blockers.append("target_not_found_in_live_region_codes")
        if any(c not in {r["ldong_code"] for r in local} for c in codes):
            blockers.append("live_region_missing_locally_no_master_write_performed")
        if label == "세종 세종동 일대":
            blockers.append("dong_scope_uses_explicit_address_only_nearby_boundary_unverified")
        output.append({"target": label, "code_source": "live_A1_ldongCode2" if live is not None else "local_DB_unverified",
                       "units": units, "collection_units": collection_units(units),
                       "places": len(scoped), "region_wide_places": len(places),
                       "counts": counts, "missing_categories": [k for k, n in counts.items() if not n],
                       "unknown_food_classification": sum(p["category"] == "음식" and not p["lcls_systm3"] for p in scoped),
                       "missing_coordinates": sum(not p["lat"] or not p["lng"] for p in scoped),
                       "raw_overviews": with_detail, "missing_raw_overviews": len(scoped) - with_detail,
                       "existing_evidence_counts": evidence, "region_metrics": metrics,
                       "latest_place_fetch": max((p["last_fetched_at"].isoformat() for p in scoped), default=None),
                       "blockers": blockers})
    return output


async def collect_missing(db, client, report, details_per_region):
    outcomes = []
    for target in report:
        for unit in target["collection_units"]:
            region = db.scalar(select(Region).where(Region.ldong_code == unit["ldong_code"]))
            if region is None:
                continue
            count = db.scalar(text("SELECT count(*) FROM place WHERE region_id=:id"), {"id": region.id})
            if count:
                continue
            if target["target"] == "세종 세종동 일대":
                # Existing collector accepts a region, not a dong. Fetch one bounded
                # page through its client, but only expose address-matching rows for
                # insertion. The complete official response remains in api_fetch_log.
                original = client.call

                async def dong_call(*args, **kwargs):
                    result = await original(*args, **kwargs)
                    result.items = [p for p in result.items if scoped_place(p, target["target"])]
                    return result

                client.call = dong_call
            try:
                summary = await collect_places_of_region(client, db, region)
                outcomes.append({"code": region.ldong_code, "status": summary})
            except LimitReached as exc:
                outcomes.append({"code": region.ldong_code, "status": str(exc)})
                if str(exc) != "bounded_page_limit_partial_collection":
                    raise
            finally:
                if target["target"] == "세종 세종동 일대":
                    client.call = original
    known = descriptions(db)
    for target in report:
        codes = [u["ldong_code"] for u in target["units"]]
        rows = db.execute(text("""
            SELECT p.content_id,p.addr1,p.addr2 FROM place p JOIN region r ON r.id=p.region_id
            WHERE r.ldong_code=ANY(:codes) ORDER BY p.category,p.content_id
        """), {"codes": codes}).mappings() if codes else []
        candidates = [p for p in rows if p["content_id"] not in known and scoped_place(p, target["target"])]
        for place in candidates[:details_per_region]:
            result = await logged_call(client, "detailCommon2", {"contentId": place["content_id"]})
            outcomes.append({"content_id": place["content_id"], "operation": "detailCommon2",
                             "status": result.status,
                             "has_overview": any(p.get("overview") for p in result.items)})
    return outcomes


async def run(args):
    output = Path(args.output).resolve()
    # Require an ignored dedicated export directory before writing any artifact.
    import subprocess
    check = subprocess.run(["git", "check-ignore", "--quiet", str(output)], capture_output=True)
    if check.returncode != 0:
        raise LimitReached("report_path_must_be_git_ignored")
    url = make_url(settings.DATABASE_URL)
    if args.local_db:
        if url.host != "db":
            raise LimitReached("local_db_override_requires_compose_db_host")
        url = url.set(host="127.0.0.1")
    engine = create_engine(url, connect_args={"connect_timeout": 5})
    result = {"generated_at": datetime.now(timezone.utc).isoformat(),
              "constraints": {"A1_only": True, "chunking_calls": 0, "embedding_calls": 0,
                              "max_calls": args.max_calls, "max_pages_per_empty_unit": args.max_pages,
                              "page_size": args.page_size}, "blockers": []}
    with engine.connect() as connection:
        # Serialize this script; shared jobs still need operator budget coordination.
        if not connection.scalar(text("SELECT pg_try_advisory_lock(76170917)")):
            raise LimitReached("regional_audit_already_running")
        connection.commit()
        try:
            with Session(bind=connection, expire_on_commit=False) as db:
                client = BoundedClient(db, args.max_calls, args.max_pages, args.page_size)
                result["budget_before"] = {"recorded_A1_attempts": daily_attempts(db),
                                           "configured_daily": settings.DAILY_API_CALL_BUDGET,
                                           "stop_at": client.guard.ceiling}
                live = None
                try:
                    if args.live or args.collect:
                        live = await live_regions(client)
                    result["before"] = audit(db, live)
                    if args.collect:
                        result["collection"] = await collect_missing(db, client, result["before"], args.details_per_region)
                except Exception as exc:
                    db.rollback()
                    result["blockers"].append(str(exc) if isinstance(exc, LimitReached) else type(exc).__name__)
                result["regions"] = audit(db, live)
                result["api_events"] = client.events
                result["budget_after"] = {"recorded_A1_attempts": daily_attempts(db),
                                          "run_actual_attempts": client.guard.attempts}
        finally:
            connection.execute(text("SELECT pg_advisory_unlock(76170917)"))
            connection.commit()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"report": str(output), "attempts": result["budget_after"]["run_actual_attempts"],
                      "blockers": result["blockers"],
                      "regions": [{"target": r["target"], "codes": [u["ldong_code"] for u in r["units"]],
                                   "counts": r["counts"], "overviews": r["raw_overviews"]}
                                  for r in result["regions"]]}, ensure_ascii=False))
    return 2 if result["blockers"] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--local-db", action="store_true", help="Use the published localhost compose DB port")
    parser.add_argument("--max-calls", type=int, default=80)
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--page-size", type=int, default=100)
    parser.add_argument("--details-per-region", type=int, default=2)
    parser.add_argument("--output", default="../../exports/regional-readiness/report.json")
    args = parser.parse_args()
    if not (1 <= args.max_calls <= 120 and 1 <= args.max_pages <= 3 and
            1 <= args.page_size <= 100 and 0 <= args.details_per_region <= 5):
        parser.error("Require calls 1..120, pages 1..3, rows 1..100, details 0..5")
    logging.getLogger("httpx").setLevel(logging.CRITICAL)
    logging.getLogger("httpcore").setLevel(logging.CRITICAL)
    try:
        return asyncio.run(run(args))
    except Exception as exc:
        print(json.dumps({"error": str(exc) if isinstance(exc, LimitReached) else type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
