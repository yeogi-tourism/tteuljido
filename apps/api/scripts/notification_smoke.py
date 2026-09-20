"""TTJ025 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 데이터로 알림 생성·중복
방지·읽음 처리가 기대대로 도는지 사람이 눈으로 확인한다. `opportunity_card_smoke.py`
(TTJ022)와 같은 패턴(자동 반영 없음, 사람이 읽고 판단).

    docker compose run --rm api python scripts/notification_smoke.py

로컬 venv 로 돌릴 때는 DB 호스트가 `db` 가 아니라 `127.0.0.1` 이다:

    DATABASE_URL='postgresql+psycopg://tteuljido:localdev@127.0.0.1:5432/tteuljido' \
        .venv/bin/python scripts/notification_smoke.py

확인하는 것 여섯:

1. **알림 이력이 없는 기존 카드가 신규로 알림된다** (`notifications.py` 결정 4) —
   TTJ022 가 `NOTIFICATION` 없던 시절 만든 카드는 재실행해도 `Δscore=0` 이라
   `renotify=False` 다. 이 규칙이 없으면 알림이 영원히 0건임을 함께 보여준다.
2. **재실행 중복 없음** — 데이터 변경 없이 한 번 더 돌리면 알림이 늘지 않는다.
3. **F-O4 재알림(±10)** — 카드 점수를 강제로 내려(=지난 배치가 낮은 점수를 봤던 상황)
   다시 돌리면 `score_changed` 알림이 1건 늘고, **읽음 상태였던 카드가 다시 미읽음으로
   돌아온다**(이게 없으면 S1 알림 영역에 영영 안 뜬다).
4. **같은 조건 중복 방지(완료 기준)** — 3번을 똑같이 한 번 더 반복하면(같은 카드·같은
   사유·같은 점수) `dedup_key` UNIQUE 가 막아 알림이 늘지 않는다.
5. **읽음 처리(완료 기준)** — `service.mark_card_read()` 가 카드와 그 카드의 미읽음
   알림을 같은 시각으로 채우고, 재호출해도 최초 읽은 시각이 유지된다(멱등).
   `unreadOnly=true` 목록에서 그 카드가 빠지는 것까지 확인.
6. **HTTP 계층** — `FastAPI TestClient` 로 `POST /api/opportunities/{id}/read` 가
   204 / 404(없는 id) / 400(UUID 아님) / 401(미로그인) 을 내는지.

**주의: 이 스크립트는 DB 를 바꾼다** (알림 생성, 카드 점수 임시 조작·원복, 읽음 처리).
3·4번 검증을 위해 `opportunity_card.score` 를 임시로 낮췄다가 배치가 원래 값으로
되돌리는 방식을 쓴다 — 배치가 매번 전량 재계산하므로 점수는 스스로 복구된다.

**시작 시 알림 행과 카드 읽음 상태를 지운다**(`--keep` 로 끌 수 있다) — 1번 검증이
"알림 이력이 없는 상태"를 전제하므로 그러지 않으면 두 번째 실행부터 1번이 검증되지
않는다. 지워도 되는 이유: `NOTIFICATION` 은 `OPPORTUNITY_CARD` 와 같은 배치가
다시 만들어 내는 파생물이고(`data-model.md` 4.3 "캐시성"), 다음 줄의
`generate_cards()` 가 즉시 다시 채운다.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import func, select  # noqa: E402

from app.opportunities import notifications as notif  # noqa: E402
from app.opportunities.models import Notification, OpportunityCard  # noqa: E402
from app.opportunities.service import generate_cards, list_cards, mark_card_read  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

OK = "✅"
NO = "❌"


def _counts(db) -> tuple[int, int]:
    return (
        db.scalar(select(func.count()).select_from(OpportunityCard)) or 0,
        db.scalar(select(func.count()).select_from(Notification)) or 0,
    )


def _dump(db) -> None:
    rows = db.execute(
        select(
            OpportunityCard.theme,
            OpportunityCard.product_format,
            OpportunityCard.read_at,
            Notification.reason,
            Notification.score,
            Notification.score_delta,
            Notification.read_at,
        ).join(Notification, Notification.card_id == OpportunityCard.id)
    ).all()
    for theme, fmt, card_read, reason, score, delta, notif_read in rows:
        print(
            f"    - {theme or '(분산)':<8} {fmt:<8} | {reason:<13} score={score} "
            f"delta={delta} | card.read_at={'있음' if card_read else '없음'} "
            f"notif.read_at={'있음' if notif_read else '없음'}"
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--keep",
        action="store_true",
        help="시작 시 알림 행·카드 읽음 상태를 지우지 않는다(기본: 지운다).",
    )
    args = parser.parse_args()

    failures: list[str] = []

    def check(label: str, ok: bool, detail: str = "") -> None:
        print(f"  {OK if ok else NO} {label}{(' — ' + detail) if detail else ''}")
        if not ok:
            failures.append(label)

    db = SessionLocal()

    if not args.keep:
        # docstring 33~37행 — NOTIFICATION 은 OPPORTUNITY_CARD 와 같은 배치가 다시 만드는
        # 파생물이라 지워도 [1]의 generate_cards() 가 즉시 다시 채운다.
        db.execute(Notification.__table__.delete())
        db.execute(OpportunityCard.__table__.update().values(read_at=None))
        db.commit()

    print("\n[0] 시작 상태")
    cards0, notifs0 = _counts(db)
    print(f"    카드 {cards0}장 / 알림 {notifs0}건")

    # ---------------------------------------------------------------- 1
    print("\n[1] 알림 이력 없는 기존 카드 → 신규 알림 (notifications.py 결정 4)")
    s1 = generate_cards(db, call_llm=False)
    print(
        f"    created={s1.cards_created} updated={s1.cards_updated} "
        f"stale={s1.cards_deleted_stale} / 알림 created={s1.notifications_created} "
        f"deduped={s1.notifications_deduped} unread복귀={s1.cards_marked_unread}"
    )
    renotify_true = sum(1 for r in s1.results if r.renotify)
    print(f"    (참고) F-O4 renotify=True 인 카드 {renotify_true}장 — 이 수만 믿으면 알림은 그만큼만 났다")
    cards1, notifs1 = _counts(db)
    check(
        "살아 있는 카드 전부가 알림 이력을 갖는다",
        notifs1 >= cards1 and cards1 > 0,
        f"카드 {cards1}장 / 알림 {notifs1}건",
    )
    check(
        "결정 4가 실제로 일했다(renotify만 봤다면 알림 0건이었을 상황)",
        s1.notifications_created > renotify_true or renotify_true == cards1,
        f"알림 {s1.notifications_created}건 vs renotify {renotify_true}장",
    )
    _dump(db)

    # ---------------------------------------------------------------- 2
    print("\n[2] 데이터 변경 없이 재실행 → 알림 증가 없음")
    s2 = generate_cards(db, call_llm=False)
    cards2, notifs2 = _counts(db)
    check(
        "알림 수 그대로",
        notifs2 == notifs1,
        f"{notifs1} → {notifs2} (created={s2.notifications_created}, deduped={s2.notifications_deduped})",
    )

    # ---------------------------------------------------------------- 3
    print("\n[3] F-O4 ±10 재알림 + 읽음 상태 되돌리기")
    target = db.scalars(select(OpportunityCard).order_by(OpportunityCard.score.desc())).first()
    if target is None:
        check("대상 카드 존재", False, "카드가 0장이라 3~5번을 건너뛴다")
        db.close()
        return 1

    original_score = float(target.score)
    target_key = target.dedup_key
    # 사용자가 이미 읽은 상태를 만든다 — 재알림이 이걸 되돌리는지 보려고
    mark_card_read(db, target.id)
    target = db.scalars(select(OpportunityCard).where(OpportunityCard.dedup_key == target_key)).one()
    check("읽음 처리 후 card.read_at 채워짐", target.read_at is not None)

    # 지난 배치가 낮은 점수를 봤던 것처럼 만든다(배치가 다시 원래 값으로 올린다)
    target.score = original_score - 20
    db.commit()

    s3 = generate_cards(db, call_llm=False)
    cards3, notifs3 = _counts(db)
    target = db.scalars(select(OpportunityCard).where(OpportunityCard.dedup_key == target_key)).one()
    check(
        "score_changed 알림 1건 증가",
        notifs3 == notifs2 + 1 and s3.notifications_created == 1,
        f"{notifs2} → {notifs3}",
    )
    check(
        "읽었던 카드가 다시 미읽음으로 돌아옴",
        target.read_at is None and s3.cards_marked_unread == 1,
        f"cards_marked_unread={s3.cards_marked_unread}",
    )
    check("카드 점수는 배치가 원래 값으로 복구", abs(float(target.score) - original_score) < 0.01)

    # ---------------------------------------------------------------- 4
    print("\n[4] 같은 조건 중복 알림 방지 (완료 기준)")
    target.score = original_score - 20  # 3번과 똑같은 조건을 한 번 더
    db.commit()
    s4 = generate_cards(db, call_llm=False)
    cards4, notifs4 = _counts(db)
    check(
        "같은 카드·같은 사유·같은 점수 → 알림 증가 없음",
        notifs4 == notifs3 and s4.notifications_created == 0 and s4.notifications_deduped == 1,
        f"{notifs3} → {notifs4} (deduped={s4.notifications_deduped})",
    )
    # 순수 함수 자체도 확인 — 키가 무엇으로 갈리는지
    k_same = notif.make_notification_dedup_key("card-key", notif.NOTIFY_REASON_SCORE_CHANGED, 62.43)
    k_score = notif.make_notification_dedup_key("card-key", notif.NOTIFY_REASON_SCORE_CHANGED, 72.43)
    k_reason = notif.make_notification_dedup_key("card-key", notif.NOTIFY_REASON_NEW, 62.43)
    k_round = notif.make_notification_dedup_key(
        "card-key", notif.NOTIFY_REASON_SCORE_CHANGED, 62.4300000001
    )
    check("점수가 다르면 키가 다르다", k_same != k_score)
    check("사유가 다르면 키가 다르다", k_same != k_reason)
    check("부동소수 잔차는 같은 키(소수점 2자리 고정)", k_same == k_round)

    # ---------------------------------------------------------------- 5
    print("\n[5] 읽음 처리 (완료 기준)")
    target = db.scalars(select(OpportunityCard).where(OpportunityCard.dedup_key == target_key)).one()
    unread_before = len(list_cards(db, unread_only=True)["cards"])
    mark_card_read(db, target.id)
    target = db.scalars(select(OpportunityCard).where(OpportunityCard.dedup_key == target_key)).one()
    first_read_at = target.read_at
    notif_read = [n.read_at for n in target.notifications]
    check("카드 읽음 시각 기록", first_read_at is not None)
    check(
        "그 카드의 알림 전부 읽음 처리",
        all(r is not None for r in notif_read) and len(notif_read) > 0,
        f"알림 {len(notif_read)}건",
    )
    # **직전 실측에서 배운 것**: "카드와 알림의 read_at 이 항상 같다"는 틀린 기대였다.
    # 이 카드는 3번에서 한 번 읽혔다가(알림 #1 소비) 재알림으로 미읽음 복귀했으므로,
    # 알림 #1 은 그때의 시각을, 알림 #2 와 카드는 지금 시각을 갖는다. 카드의 `read_at`
    # 은 "현재 미읽음 주기를 언제 닫았는가"이고 알림의 것은 "그 사건을 언제 소비했는가"라
    # 서로 다른 질문이다 — 같은 값이어야 하는 건 **이번에 함께 읽힌 최신 알림**뿐이다.
    latest_notif = max(target.notifications, key=lambda n: n.created_at)
    check(
        "이번에 함께 읽힌 최신 알림의 읽음 시각 = 카드의 읽음 시각",
        latest_notif.read_at == first_read_at,
        f"알림 {len(notif_read)}건의 read_at 이 서로 다른 것은 정상(재알림 주기가 갈렸다)",
    )
    mark_card_read(db, target.id)  # 멱등
    target = db.scalars(select(OpportunityCard).where(OpportunityCard.dedup_key == target_key)).one()
    check("재호출해도 최초 읽은 시각 유지(멱등)", target.read_at == first_read_at)
    unread_after = len(list_cards(db, unread_only=True)["cards"])
    check(
        "unreadOnly 목록에서 빠짐",
        unread_after == unread_before - 1,
        f"{unread_before} → {unread_after}",
    )
    card_out = next(
        c for c in list_cards(db)["cards"] if c["id"] == str(target.id)
    )
    check(
        "카드 응답에 최신 알림 사유가 실린다",
        card_out["notification"] is not None
        and card_out["notification"]["reason"] in notif.NOTIFY_REASONS,
        str(card_out["notification"]),
    )

    # ---------------------------------------------------------------- 6
    print("\n[6] HTTP 계층 (POST /api/opportunities/{id}/read)")
    card_id = str(target.id)
    db.close()
    _http_checks(card_id, check)

    print("\n" + ("=" * 60))
    if failures:
        print(f"{NO} 실패 {len(failures)}건: " + ", ".join(failures))
        return 1
    print(f"{OK} 전부 통과")
    return 0


def _http_checks(card_id: str, check) -> None:
    """`FastAPI TestClient` — 미로그인은 실제 의존성으로, 나머지는 인증만 오버라이드해서 본다.

    비밀번호는 시드 계정마다 다를 수 있어(`app/seeds.py`) 스크립트가 알 수 없다 —
    검증 대상은 인증 자체가 아니라 `POST /{id}/read` 의 상태코드라 `get_active_user`
    하나만 갈아 끼운다(`auth/deps.py` 가 라우터의 유일한 인증 접점이라 가능한 방식).
    """
    from fastapi.testclient import TestClient

    from app.auth.deps import AuthContext, get_active_user
    from app.auth.models import AppUser
    from app.main import app
    from app.shared.db import SessionLocal as _S

    client = TestClient(app)

    r = client.post(f"/api/opportunities/{card_id}/read")
    check("미로그인 → 401", r.status_code == 401, f"{r.status_code} {r.text[:80]}")

    db = _S()
    user = db.scalars(select(AppUser)).first()
    if user is None:
        db.close()
        check("로그인 계정 존재", False, "app_user 가 비어 있어 HTTP 검증을 건너뛴다")
        return
    ctx = AuthContext(user, user.org)
    app.dependency_overrides[get_active_user] = lambda: ctx
    try:
        r = client.post(f"/api/opportunities/{card_id}/read")
        check("정상 → 204", r.status_code == 204, f"{r.status_code} {r.text[:80]}")
        r = client.post("/api/opportunities/00000000-0000-0000-0000-000000000000/read")
        check("없는 카드 → 404", r.status_code == 404, f"{r.status_code} {r.text[:80]}")
        r = client.post("/api/opportunities/not-a-uuid/read")
        check("UUID 아님 → 400", r.status_code == 400, f"{r.status_code} {r.text[:80]}")
        r = client.get("/api/opportunities?unreadOnly=true")
        check(
            "GET 목록도 계속 정상(응답에 notification 필드 포함)",
            r.status_code == 200
            and all("notification" in c for c in r.json()["cards"]),
            f"{r.status_code} 카드 {len(r.json().get('cards', []))}장",
        )
    finally:
        app.dependency_overrides.clear()
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
