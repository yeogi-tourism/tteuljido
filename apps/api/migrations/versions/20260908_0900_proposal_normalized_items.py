"""proposal candidate, course item and evidence tables for issue 16."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c16e0b6a0900"
down_revision = "a16f0c93d120"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "proposal",
        sa.Column("unresolved_fields", postgresql.JSONB(), nullable=False, server_default="[]"),
    )
    op.create_table(
        "proposal_candidate",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("proposal.id", ondelete="CASCADE"), nullable=False),
        sa.Column("candidate_key", sa.String(100), nullable=False),
        sa.Column("type", sa.String(30), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("concept", sa.String(1000), nullable=False),
        sa.Column("evidence_completeness", sa.Integer(), nullable=False),
        sa.Column("dispersion_level", sa.String(10), nullable=False),
        sa.Column("dispersion_score", sa.Integer(), nullable=False),
        sa.Column("has_accommodation", sa.Boolean(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.UniqueConstraint("proposal_id", "candidate_key", name="uq_proposal_candidate_key"),
    )
    op.create_index("ix_proposal_candidate_proposal_id", "proposal_candidate", ["proposal_id"])
    op.add_column(
        "proposal",
        sa.Column(
            "selected_candidate_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("proposal_candidate.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_table(
        "course_item",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("candidate_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("proposal_candidate.id", ondelete="CASCADE"), nullable=False),
        sa.Column("place_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("place.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("item_key", sa.String(200), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False),
        sa.Column("slot", sa.String(10), nullable=False),
        sa.Column("order_in_slot", sa.Integer(), nullable=False),
        sa.Column("is_pinned", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("operation_note", sa.Text(), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.UniqueConstraint("candidate_id", "day", "slot", "place_id", name="uq_course_item_slot_place"),
        sa.UniqueConstraint("candidate_id", "item_key", name="uq_course_item_key"),
    )
    op.create_index("ix_course_item_candidate_id", "course_item", ["candidate_id"])
    op.create_index("ix_course_item_place_id", "course_item", ["place_id"])
    op.create_table(
        "evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_type", sa.String(30), nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_key", sa.String(100), nullable=False),
        sa.Column("source_api", sa.String(100), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("chunk_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("place_chunk.id", ondelete="SET NULL"), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.UniqueConstraint("owner_type", "owner_id", "evidence_key", name="uq_evidence_owner_key"),
    )
    op.create_index("ix_evidence_owner", "evidence", ["owner_type", "owner_id"])


def downgrade() -> None:
    op.drop_table("evidence")
    op.drop_table("course_item")
    op.drop_column("proposal", "selected_candidate_id")
    op.drop_table("proposal_candidate")
    op.drop_column("proposal", "unresolved_fields")
