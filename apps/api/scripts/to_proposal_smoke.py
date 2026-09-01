"""TTJ024 실측 검증 — 로컬 DB(`docker compose up -d db`)의 실제 카드로
`POST /api/opportunities/{id}/to-proposal`이 기대대로 도는지 사람이 눈으로 확인한다.
`notification_smoke.py`(TTJ025)와 같은 패턴(DB를 바꾸지 않는 읽기 전용 변환이라
초기화 로직은 없다).

    docker compose run --rm api python scripts/to_proposal_smoke.py

로컬 venv로 돌릴 때는 DB 호스트가 `db`가 아니라 `127.0.0.1`이다:

    DATABASE_URL='postgresql+psycopg://tteuljido:localdev@127.0.0.1:5432/tteuljido' \\
        .venv/bin/python scripts/to_proposal_smoke.py

확인하는 것 다섯:

1. **F-O2(테마) 카드** — `conditions.theme == [card.theme]`, `sourceCard.evidencePlaces`가
   비지 않음(완료 기준 "선제형 근거가 최종 상품에도 유지된다"를 `sourceCard` 블록으로
   확인).
2. **F-O3(분산) 카드** — `card.theme is None`이라 `conditions.theme == []`이고, 이게
   `unresolvedFields`에는 들어가지 않음("몰라서 비움"이 아니라 "테마 개념 자체가 없음").
3. **`period`/`target`는 항상 `null` + `unresolvedFields`에 둘 다 포함** — 카드에
   대응 정보가 없어서(TTJ035 관례).
4. **`mustInclude`/`mustExclude`는 항상 `[]`** — 근거 장소를 옮기지 않는다는 이번 세션
   판단이 실제로 지켜지는지.
5. **HTTP 계층** — `FastAPI TestClient`로 200/404(없는 id)/400(UUID 아님)/401(미로그인).
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select  # noqa: E402

from app.opportunities.models import OpportunityCard  # noqa: E402
from app.opportunities.service import build_proposal_conditions  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402
from app.shared.exceptions import NotFound  # noqa: E402

OK, NO = "✅", "❌"


def main() -> int:
    db = SessionLocal()
    failures: list[str] = []

    def check(label: str, ok: bool, detail: str = "") -> None:
        mark = OK if ok else NO
        print(f"{mark} {label}" + (f" — {detail}" if detail else ""))
        if not ok:
            failures.append(label)

    all_cards = db.scalars(select(OpportunityCard)).all()
    check("카드 존재(사전조건)", len(all_cards) > 0, f"{len(all_cards)}장")
    if not all_cards:
        db.close()
        print(f"{NO} 카드가 없어 검증을 진행할 수 없다 — 먼저 generate_cards() 를 돌릴 것")
        return 1

    theme_card = next((c for c in all_cards if c.theme is not None), None)
    dispersion_card = next((c for c in all_cards if c.theme is None), None)

    if theme_card is not None:
        result = build_proposal_conditions(db, theme_card.id)
        cond = result["conditions"]
        check(
            "F-O2 카드: theme == [card.theme]",
            cond["theme"] == [theme_card.theme],
            f"{cond['theme']} vs [{theme_card.theme}]",
        )
        check(
            "F-O2 카드: sourceCard.evidencePlaces 비지 않음",
            len(result["sourceCard"]["evidencePlaces"]) > 0,
            f"{result['sourceCard']['evidencePlaceCount']}곳",
        )
        check("F-O2 카드: sourceCardId == card.id", result["sourceCardId"] == str(theme_card.id))
    else:
        check("F-O2(테마) 카드 존재", False, "테마 카드가 없어 이 검증을 건너뜀")

    if dispersion_card is not None:
        result = build_proposal_conditions(db, dispersion_card.id)
        cond = result["conditions"]
        check("F-O3 카드: theme == []", cond["theme"] == [])
        check(
            "F-O3 카드: 'theme'이 unresolvedFields에 없음(테마 개념 자체가 없어서)",
            "theme" not in cond["unresolvedFields"],
            str(cond["unresolvedFields"]),
        )
    else:
        check("F-O3(분산) 카드 존재", False, "분산 카드가 없어 이 검증을 건너뜀")

    sample = theme_card or dispersion_card
    result = build_proposal_conditions(db, sample.id)
    cond = result["conditions"]
    check(
        "period/target 항상 null + unresolvedFields 둘 다 포함",
        cond["period"] is None
        and cond["target"] is None
        and set(cond["unresolvedFields"]) == {"period", "target"},
        str(cond),
    )
    check(
        "mustInclude/mustExclude 항상 []",
        cond["mustInclude"] == [] and cond["mustExclude"] == [],
    )

    try:
        build_proposal_conditions(db, "00000000-0000-0000-0000-000000000000")
        check("없는 카드 id → NotFound", False, "예외가 발생하지 않음")
    except NotFound:
        check("없는 카드 id → NotFound", True)

    _http_checks(str(sample.id), check)

    db.close()

    if failures:
        print(f"{NO} 실패 {len(failures)}건: " + ", ".join(failures))
        return 1
    print(f"{OK} 전부 통과")
    return 0


def _http_checks(card_id: str, check) -> None:
    """`FastAPI TestClient` — `notification_smoke.py`와 같은 패턴(미로그인은 실제
    의존성, 나머지는 `get_active_user`만 오버라이드)."""
    from fastapi.testclient import TestClient

    from app.auth.deps import AuthContext, get_active_user
    from app.auth.models import AppUser
    from app.main import app
    from app.shared.db import SessionLocal as _S

    client = TestClient(app)

    r = client.post(f"/api/opportunities/{card_id}/to-proposal")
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
        r = client.post(f"/api/opportunities/{card_id}/to-proposal")
        check(
            "정상 → 200, sourceCardId 일치",
            r.status_code == 200 and r.json()["sourceCardId"] == card_id,
            f"{r.status_code} {r.text[:120]}",
        )
        r = client.post("/api/opportunities/00000000-0000-0000-0000-000000000000/to-proposal")
        check("없는 카드 → 404", r.status_code == 404, f"{r.status_code} {r.text[:80]}")
        r = client.post("/api/opportunities/not-a-uuid/to-proposal")
        check("UUID 아님 → 400", r.status_code == 400, f"{r.status_code} {r.text[:80]}")
    finally:
        app.dependency_overrides.clear()
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
