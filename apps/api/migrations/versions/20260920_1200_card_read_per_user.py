"""opportunity_card_read: 회사별 → 사용자별 읽음 상태

Revision ID: 20260920_1200
Revises: 20260919_1300
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260920_1200"
down_revision = "20260919_1300"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "opportunity_card_read",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("app_user.id", ondelete="CASCADE"), nullable=True),
    )
    # 옛 PK (card_id, org_id)가 남아 있으면 같은 회사 직원 수만큼 행을 늘리는 INSERT 가 충돌한다
    op.drop_constraint("opportunity_card_read_pkey", "opportunity_card_read", type_="primary")
    # 기존 회사 단위 읽음은 그 회사의 모든 직원이 읽은 것으로 옮긴다 — 이미 읽은 알림이 다시 안읽음으로 돌아오지 않게
    op.execute(
        """
        INSERT INTO opportunity_card_read (card_id, org_id, read_at, user_id)
        SELECT r.card_id, r.org_id, r.read_at, u.id
        FROM opportunity_card_read r JOIN app_user u ON u.org_id = r.org_id
        WHERE r.user_id IS NULL
        """
    )
    op.execute("DELETE FROM opportunity_card_read WHERE user_id IS NULL")
    op.alter_column("opportunity_card_read", "user_id", nullable=False)
    op.create_primary_key("opportunity_card_read_pkey", "opportunity_card_read", ["card_id", "user_id"])
    op.create_index("ix_opportunity_card_read_org_id", "opportunity_card_read", ["org_id"])


def downgrade() -> None:
    op.drop_index("ix_opportunity_card_read_org_id", table_name="opportunity_card_read")
    # 회사 단위로 되돌리면 같은 (카드, 회사) 행이 여럿이라 하나만 남긴다
    op.execute(
        """
        DELETE FROM opportunity_card_read a USING opportunity_card_read b
        WHERE a.card_id = b.card_id AND a.org_id = b.org_id AND a.user_id > b.user_id
        """
    )
    op.drop_constraint("opportunity_card_read_pkey", "opportunity_card_read", type_="primary")
    op.drop_column("opportunity_card_read", "user_id")
    op.create_primary_key("opportunity_card_read_pkey", "opportunity_card_read", ["card_id", "org_id"])
