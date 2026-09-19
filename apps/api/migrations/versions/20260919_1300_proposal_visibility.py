"""proposal 공개 범위"""
from alembic import op
import sqlalchemy as sa
revision = "20260919_1300"
down_revision = "20260919_1200"
branch_labels = None
depends_on = None
def upgrade() -> None:
    op.add_column("proposal", sa.Column("visibility", sa.String(16), nullable=False, server_default="private"))
    op.create_index("ix_proposal_org_visibility", "proposal", ["org_id", "visibility"])
def downgrade() -> None:
    op.drop_index("ix_proposal_org_visibility", table_name="proposal")
    op.drop_column("proposal", "visibility")
