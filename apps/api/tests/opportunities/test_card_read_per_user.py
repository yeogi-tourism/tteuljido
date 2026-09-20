"""기회 카드 읽음 상태는 사용자별이다 — 같은 회사 직원끼리도 서로 영향이 없다."""

import os
import uuid

import pytest
from sqlalchemy import delete, select

from app.auth.models import AppUser, Organization
from app.opportunities.models import OpportunityCard, OpportunityCardRead
from app.opportunities.service import list_cards, mark_card_read
from app.shared.db import SessionLocal

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_INTEGRATION") != "1",
    reason="RUN_POSTGRES_INTEGRATION=1일 때 실제 PostgreSQL에서 실행",
)


def test_read_state_is_scoped_to_user() -> None:
    db = SessionLocal()
    card = db.scalars(select(OpportunityCard).limit(1)).first()
    if card is None:
        pytest.skip("기회 카드가 없는 DB")
    org = Organization(
        code=f"READTEST{uuid.uuid4().hex[:6]}".upper(), name="읽음 테스트", org_type="gov", ldong_code="51110"
    )
    db.add(org)
    db.flush()
    users = [
        AppUser(org_id=org.id, login_id=f"u{i}", password_hash="x", name=f"직원{i}", role="member")
        for i in range(2)
    ]
    db.add_all(users)
    db.commit()
    user_a, user_b = users
    try:
        mark_card_read(db, card.id, org.id, user_a.id)
        mark_card_read(db, card.id, org.id, user_a.id)  # 멱등

        def visible(user, unread_only):
            return {c["id"]: c for c in list_cards(db, unread_only=unread_only, user_id=user.id)["cards"]}

        assert str(card.id) not in visible(user_a, True)
        assert visible(user_a, False)[str(card.id)]["read"] is True
        # 같은 회사의 다른 직원 화면에는 여전히 미읽음이다
        assert str(card.id) in visible(user_b, True)
        assert visible(user_b, False)[str(card.id)]["read"] is False
    finally:
        db.execute(delete(OpportunityCardRead).where(OpportunityCardRead.org_id == org.id))
        db.rollback()
        db.execute(delete(AppUser).where(AppUser.org_id == org.id))
        db.execute(delete(Organization).where(Organization.id == org.id))
        db.commit()
        db.close()
