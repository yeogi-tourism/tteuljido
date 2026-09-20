"""login_attempt: 잠금 키에 client_ip 추가

Revision ID: 20260919_1000
Revises: 20260915_1700
"""

from alembic import op
import sqlalchemy as sa

revision = "20260919_1000"
down_revision = "20260915_1700"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "login_attempt",
        sa.Column("client_ip", sa.String(length=45), server_default="", nullable=False),
    )
    op.drop_constraint("uq_login_attempt", "login_attempt", type_="unique")
    op.create_unique_constraint(
        "uq_login_attempt_ip", "login_attempt", ["org_code", "login_id", "client_ip"]
    )


def downgrade() -> None:
    op.execute("DELETE FROM login_attempt WHERE client_ip <> ''")
    op.drop_constraint("uq_login_attempt_ip", "login_attempt", type_="unique")
    op.create_unique_constraint("uq_login_attempt", "login_attempt", ["org_code", "login_id"])
    op.drop_column("login_attempt", "client_ip")
