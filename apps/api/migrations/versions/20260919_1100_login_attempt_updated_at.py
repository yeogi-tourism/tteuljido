"""login_attempt: updated_at 추가 (오래된 행 정리·IP 단위 상한)

Revision ID: 20260919_1100
Revises: 20260919_1000
"""

from alembic import op
import sqlalchemy as sa

revision = "20260919_1100"
down_revision = "20260919_1000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "login_attempt",
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("login_attempt", "updated_at")
