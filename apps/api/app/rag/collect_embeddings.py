"""TTJ027 — 벡터 임베딩 생성 배치. `app/rag/embedding.py`의 판정·배치 함수 +
`shared/llm/factory.get_embedding_client()`로 `PLACE_CHUNK.embedding`을 채운다.

    docker compose run --rm api python -m app.rag.collect_embeddings
    docker compose run --rm api python -m app.rag.collect_embeddings --regions 51110,12720
    docker compose run --rm api python -m app.rag.collect_embeddings --batch-size 50

대상은 `PLACE_CHUNK` 중 `deleted_at IS NULL`이고 `embedded_content_hash != content_hash`
(NULL 포함)인 행 — `collect_chunks.py`(TTJ026)가 이미 적재해 둔 청크 위에서만 돈다.

**UPDATE만 한다 — 새 행을 만들지 않는다.** 완료 기준 "같은 내용의 중복 벡터 없음"은
①같은 해시면 애초에 대상에서 빠지고(`needs_embedding`), ②바뀐 행은 기존 `PlaceChunk`
행을 `db.get()`으로 찾아 그 자리에서 `embedding`·`embedded_content_hash`만 갱신하는
것으로 보장한다 — INSERT 경로 자체가 이 스크립트에 없다.

**무료 티어 분당 쿼터 실측(2026-09-01, `gemini_provider.py` 모듈 docstring).** Gemini
`embed_content_free_tier_requests` 쿼터가 **배치 안 항목 수** 기준으로 분당 100건
소진된다(HTTP 호출 수가 아니다) — `EMBEDDING_BATCH_SIZE`(기본 80)로 한 번은 여유를
두지만, 594개 청크는 배치 8개가 필요해 연속으로 돌리면 두 번째 배치부터 429가 난다.

**재시도 루프를 만들지 않았다** — `GeminiEmbeddingProvider.embed()`가 `generate()`와
같은 원칙으로 단발 호출만 하고 재시도를 호출부에 미루는데(F-Q2와 같은 분리), 이
스크립트도 429를 만나면 그 배치를 실패로 기록하고 **다음 배치로 그냥 넘어간다**(대기
없이) — 다음 배치도 같은 분당 윈도우 안이면 역시 429가 날 수 있지만, 그건 로그로
남아 사용자가 "몇 건 남았는지" 알 수 있다. 재시도는 **재실행**으로 한다: 이미
임베딩된 청크는 해시가 같아 건너뛰므로, 1분 뒤 다시 돌리면 실패했던 나머지만
자연스럽게 재시도된다 — idempotent 배치 원칙(`collect_places.py` 등과 동일)을
쿼터 복구에도 그대로 적용한 것이다. `retry_after_sec`를 로그에 보여주긴 하지만
스크립트가 그만큼 `sleep`하지는 않는다 — 배치 진행 중 프로세스를 붙들고 대기하는
것보다, 실패를 명확히 보고하고 사용자(또는 cron)가 언제 다시 돌릴지 판단하게 하는
편이 `deployment-spec.md`의 "배치는 새벽에만" 원칙과도 맞는다.
"""

from __future__ import annotations

import argparse
import time
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.rag.embedding import batched, needs_embedding
from app.rag.models import PlaceChunk
from app.regions.models import Region
from app.shared.db import SessionLocal
from app.shared.llm.base import EmbeddingClient
from app.shared.llm.factory import get_embedding_client


def _pending_chunks(db: Session, region_ids: list) -> list[PlaceChunk]:
    """대상 지역의 활성(비삭제) 청크 중 재임베딩이 필요한 것만."""
    rows = db.scalars(
        select(PlaceChunk)
        .where(PlaceChunk.region_id.in_(region_ids), PlaceChunk.deleted_at.is_(None))
        .order_by(PlaceChunk.created_at)
    ).all()
    return [
        row
        for row in rows
        if needs_embedding(
            content_hash=row.content_hash, embedded_content_hash=row.embedded_content_hash
        )
    ]


def _embed_batch(db: Session, client: EmbeddingClient, chunks: list[PlaceChunk]) -> str:
    """청크 한 배치를 임베딩하고 DB에 반영한다. 사람이 읽을 결과 요약 문자열을 돌려준다."""
    texts = [c.content for c in chunks]
    result = client.embed(texts)

    if result.status != "ok" or result.vectors is None:
        detail = f"kind={result.error_kind}: {result.error_message}"
        if result.retry_after_sec is not None:
            detail += f" (retry_after={result.retry_after_sec:.0f}s)"
        return f"    ✗ 실패 {len(chunks)}건 — {detail}"

    now = datetime.now(timezone.utc)
    new_count = update_count = 0
    for chunk, vector in zip(chunks, result.vectors, strict=True):
        is_new = chunk.embedded_content_hash is None
        chunk.embedding = vector
        chunk.embedded_content_hash = chunk.content_hash
        chunk.updated_at = now
        if is_new:
            new_count += 1
        else:
            update_count += 1
    db.commit()
    return (
        f"    ✓ {len(chunks)}건 완료 (신규 {new_count}·갱신 {update_count}, "
        f"model={result.model}, {result.latency_ms}ms)"
    )


def run(
    ldong_codes: list[str],
    batch_size: int,
    *,
    max_chunks: int | None = None,
    gap_sec: float = 0.0,
) -> None:
    """`max_chunks`가 있으면 임베딩이 필요한 청크 중 앞에서 그만큼만 처리한다(일일 한도 보호).
    `gap_sec`은 배치 사이 대기(분당 한도 회피) — 자동 배치에서만 쓰고 수동 실행은 0 이다."""
    client = get_embedding_client()
    db = SessionLocal()
    try:
        all_regions = db.scalars(select(Region)).all()
        region_by_code = {r.ldong_code: r for r in all_regions}
        target_regions = [region_by_code[c] for c in ldong_codes if c in region_by_code]

        missing = set(ldong_codes) - set(region_by_code)
        if missing:
            print(f"⚠️ REGION 에 없는 코드라 건너뜀: {sorted(missing)}")
        if not target_regions:
            raise SystemExit("수집 대상 지역이 하나도 REGION 에 없다.")

        region_ids = [r.id for r in target_regions]

        total_active = db.scalar(
            select(func.count())
            .select_from(PlaceChunk)
            .where(PlaceChunk.region_id.in_(region_ids), PlaceChunk.deleted_at.is_(None))
        )
        pending = _pending_chunks(db, region_ids)
        already_current = total_active - len(pending)

        print(
            f"[대상] {', '.join(r.sigungu_name for r in target_regions)} — "
            f"활성 청크 {total_active}건 중 임베딩 필요 {len(pending)}건 "
            f"(이미 최신 {already_current}건 — API 호출 없이 건너뜀)"
        )
        if not pending:
            print("[집계] 재임베딩 대상 없음 — 종료")
            return
        if max_chunks is not None and len(pending) > max_chunks:
            print(f"[상한] 이번 실행은 {max_chunks}건까지만 처리한다(남은 {len(pending) - max_chunks}건은 다음 실행에서 이어서)")
            pending = pending[:max_chunks]

        failed_batches = 0
        failed_chunks = 0
        for i, batch in enumerate(batched(pending, batch_size), 1):
            print(f"  배치 {i} ({len(batch)}건) 처리 중…")
            msg = _embed_batch(db, client, batch)
            print(msg)
            if msg.startswith("    ✗"):
                failed_batches += 1
                failed_chunks += len(batch)
            elif gap_sec > 0 and i * batch_size < len(pending):
                time.sleep(gap_sec)  # 분당 한도(100건)를 넘지 않게 다음 배치 전에 쉰다

        done = len(pending) - failed_chunks
        print(
            f"[집계] 임베딩 완료 {done}건, 이미 최신이라 건너뜀 {already_current}건"
            + (
                f", 실패 {failed_chunks}건({failed_batches}개 배치 — "
                f"쿼터 복구 후 재실행하면 자동으로 이 청크들만 다시 시도된다)"
                if failed_chunks
                else ""
            )
        )
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--regions", default=None,
        help="쉼표 구분 ldong_code 목록. 생략하면 COLLECT_TARGET_REGIONS(.env) 사용",
    )
    parser.add_argument(
        "--batch-size", type=int, default=None,
        help="한 번의 embed() 호출에 넣을 청크 수. 생략하면 EMBEDDING_BATCH_SIZE(.env) 사용",
    )
    args = parser.parse_args()
    codes = (
        [c.strip() for c in args.regions.split(",") if c.strip()]
        if args.regions else settings.collect_target_region_list
    )
    if not codes:
        raise SystemExit("수집 대상 지역이 없다 — --regions 또는 COLLECT_TARGET_REGIONS 를 확인해라.")

    run(codes, args.batch_size or settings.EMBEDDING_BATCH_SIZE)
