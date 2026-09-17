"""align already-applied LLM log with batch calls

Revision ID: 20260915_1700
Revises: 20260915_1600
"""

from alembic import op
import sqlalchemy as sa

revision = "20260915_1700"
down_revision = "20260915_1600"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("llm_run_log", "org_id", existing_type=sa.UUID(), nullable=True)
    op.execute(sa.text("""
        INSERT INTO prompt_template
            (id, name, version, content, model, change_reason, is_active)
        VALUES
            ('bced8c47-9f60-4c44-a5bd-8d0f886d1649', 'generate_theme_pitch', 1,
             '근거 장소만 사용해 지역 테마 상품화 설명을 생성한다.',
             'gemini-3.5-flash-lite', '기회 테마 pitch 실행 로그 계측용 초기 버전', true)
        ON CONFLICT (name, version) DO NOTHING
    """))


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM prompt_template WHERE name='generate_theme_pitch' AND version=1"))
    op.alter_column("llm_run_log", "org_id", existing_type=sa.UUID(), nullable=False)
