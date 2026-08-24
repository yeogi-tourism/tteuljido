"""job_run table — 수집 작업 스케줄링 실행 이력 (TTJ016)

Revision ID: 385cac0a66d3
Revises: 6b2e1d4f9a7c
Create Date: 2026-08-24 09:00:00

`app/jobs/collect.py`가 job(=collect_*.run() 1회 호출) 단위로 시작·종료·상태를 기록한다.
`API_FETCH_LOG`(HTTP 콜 1건 단위)와는 다른 층위 — 자세한 구분은 `app/jobs/models.py` 참고.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '385cac0a66d3'
down_revision: Union[str, None] = '6b2e1d4f9a7c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'job_run',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('job_name', sa.String(length=64), nullable=False),
        sa.Column('frequency', sa.String(length=16), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.String(length=16), nullable=False, server_default='running'),
        sa.Column('attempt', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('error_message', sa.String(length=500), nullable=True),
        sa.Column('summary', sa.Text(), nullable=True),
    )
    op.create_index(op.f('ix_job_run_job_name'), 'job_run', ['job_name'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_job_run_job_name'), table_name='job_run')
    op.drop_table('job_run')
