"""region_legacy_code table — 2026 행정구역 개편 옛 코드 대응표 (TTJ014)

Revision ID: 6b2e1d4f9a7c
Revises: 3c1f7a9e42b8
Create Date: 2026-08-24 03:00:00

전남+광주 통합으로 시도 코드만 바뀐 27곳의 옛 법정동코드 → 현재 `region.id` 대응표.
화성시 분구·인천 구역 재획정은 1:1 대응이 없어 이 표에 넣지 않는다
(`app/regions/legacy_codes.py` 상단 주석 참고).
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '6b2e1d4f9a7c'
down_revision: Union[str, None] = '3c1f7a9e42b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'region_legacy_code',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('legacy_ldong_code', sa.String(length=5), nullable=False),
        sa.Column('legacy_name', sa.String(length=50), nullable=False),
        sa.Column('region_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('note', sa.String(length=200), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['region_id'], ['region.id'], ondelete='CASCADE'),
    )
    op.create_index(
        op.f('ix_region_legacy_code_legacy_ldong_code'),
        'region_legacy_code', ['legacy_ldong_code'], unique=True,
    )
    op.create_index(
        op.f('ix_region_legacy_code_region_id'),
        'region_legacy_code', ['region_id'], unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_region_legacy_code_region_id'), table_name='region_legacy_code')
    op.drop_index(op.f('ix_region_legacy_code_legacy_ldong_code'), table_name='region_legacy_code')
    op.drop_table('region_legacy_code')
