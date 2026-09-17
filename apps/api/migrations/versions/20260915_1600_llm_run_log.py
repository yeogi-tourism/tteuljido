"""add LLM run log

Revision ID: 20260915_1600
Revises: b28d5f1a3300
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260915_1600"
down_revision = "b28d5f1a3300"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(sa.text("""
        INSERT INTO prompt_template
            (id, name, version, content, model, change_reason, is_active)
        VALUES
            ('bced8c47-9f60-4c44-a5bd-8d0f886d1649', 'generate_theme_pitch', 1,
             '근거 장소만 사용해 지역 테마 상품화 설명을 생성한다.',
             'gemini-3.5-flash-lite', '기회 테마 pitch 실행 로그 계측용 초기 버전', true)
        ON CONFLICT (name, version) DO NOTHING
    """))
    op.create_table(
        "llm_run_log",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("template_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("feature", sa.String(80), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("prompt_version", sa.Integer(), nullable=False),
        sa.Column("evidence_ids", postgresql.JSONB(), nullable=False),
        sa.Column("masked_user_input", sa.Text(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("estimated_cost", sa.Numeric(12, 6), server_default="0", nullable=False),
        sa.Column("latency_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("stop_reason", sa.String(30), nullable=False),
        sa.Column("retry_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organization.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposal.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["template_id"], ["prompt_template.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_llm_run_log_request_id", "llm_run_log", ["request_id"])
    op.create_index("ix_llm_run_log_org_created", "llm_run_log", ["org_id", sa.text("created_at DESC")])
    op.create_index("ix_llm_run_log_feature_created", "llm_run_log", ["feature", sa.text("created_at DESC")])


def downgrade() -> None:
    op.drop_index("ix_llm_run_log_feature_created", table_name="llm_run_log")
    op.drop_index("ix_llm_run_log_org_created", table_name="llm_run_log")
    op.drop_index("ix_llm_run_log_request_id", table_name="llm_run_log")
    op.drop_table("llm_run_log")
    op.execute(sa.text("DELETE FROM prompt_template WHERE name='generate_theme_pitch' AND version=1"))
