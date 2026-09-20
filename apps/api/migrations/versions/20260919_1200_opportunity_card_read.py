"""opportunity_card_read: 회사별 기회 카드 읽음 상태

Revision ID: 20260919_1200
Revises: 20260919_1100
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260919_1200"
down_revision = "20260919_1100"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "opportunity_card_read",
        sa.Column("card_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("opportunity_card.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organization.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("read_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    # 기존에는 읽음이 전 회사 공용이었다 — 읽힌 카드는 현재 모든 회사가 읽은 것으로 옮긴다
    op.execute(
        """
        INSERT INTO opportunity_card_read (card_id, org_id, read_at)
        SELECT c.id, o.id, c.read_at FROM opportunity_card c CROSS JOIN organization o
        WHERE c.read_at IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_table("opportunity_card_read")
