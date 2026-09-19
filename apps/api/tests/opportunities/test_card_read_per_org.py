"""SEC-06 — 기회 카드 읽음 상태는 회사별이다."""

import os
import uuid

import pytest
from sqlalchemy import delete, select

from app.auth import models as _auth  # noqa: F401
from app.auth.models import Organization
from app.opportunities.models import OpportunityCard, OpportunityCardRead
from app.opportunities.service import list_cards, mark_card_read
from app.shared.db import SessionLocal

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_INTEGRATION") != "1",
    reason="RUN_POSTGRES_INTEGRATION=1일 때 실제 PostgreSQL에서 실행",
)


def test_read_state_is_scoped_to_organization() -> None:
    db = SessionLocal()
    card = db.scalars(select(OpportunityCard).limit(1)).first()
    if card is None:
        pytest.skip("기회 카드가 없는 DB")
    orgs = [
        Organization(code=f"READTEST{uuid.uuid4().hex[:6]}".upper(), name="읽음 테스트", org_type="gov", ldong_code="51110")
        for _ in range(2)
    ]
    db.add_all(orgs)
    db.commit()
    org_a, org_b = orgs
    try:
        mark_card_read(db, card.id, org_a.id)
        mark_card_read(db, card.id, org_a.id)  # 멱등

        def visible(org, unread_only):
            return {c["id"]: c for c in list_cards(db, unread_only=unread_only, org_id=org.id)["cards"]}

        assert str(card.id) not in visible(org_a, True)
        assert visible(org_a, False)[str(card.id)]["read"] is True
        # 다른 회사의 화면에는 여전히 미읽음이다
        assert str(card.id) in visible(org_b, True)
        assert visible(org_b, False)[str(card.id)]["read"] is False
    finally:
        db.execute(delete(OpportunityCardRead).where(OpportunityCardRead.org_id.in_([o.id for o in orgs])))
        for org in orgs:
            db.delete(org)
        db.commit()
        db.close()
