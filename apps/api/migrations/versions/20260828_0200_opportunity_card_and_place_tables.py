"""opportunity_card / opportunity_place tables (TTJ022)

Revision ID: f2a9c1d5e7b3
Revises: 385cac0a66d3
Create Date: 2026-08-28 02:00:00

`app/opportunities/models.py`에 확장 근거가 있다 — `data-model.md` 정본 대비
`opportunity_card.pitch`/`pitch_status`, `opportunity_place.place_name`/`source_api`/`rank`
가 추가됐다(근거는 각 컬럼 옆 모델 docstring).
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = 'f2a9c1d5e7b3'
down_revision: Union[str, None] = '385cac0a66d3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'opportunity_card',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('region_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('region.id', ondelete='CASCADE'), nullable=False),
        sa.Column('theme', sa.String(length=50), nullable=True),
        sa.Column('product_format', sa.String(length=20), nullable=False),
        sa.Column('score', sa.Numeric(6, 2), nullable=False),
        sa.Column('score_inputs', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('pitch', sa.Text(), nullable=True),
        sa.Column('pitch_status', sa.String(length=20), nullable=True),
        sa.Column('review_by', sa.Date(), nullable=False),
        sa.Column('dedup_key', sa.String(length=64), nullable=False),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('computed_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f('ix_opportunity_card_region_id'), 'opportunity_card', ['region_id'], unique=False)
    op.create_index(op.f('ix_opportunity_card_dedup_key'), 'opportunity_card', ['dedup_key'], unique=True)
    op.create_index('ix_opportunity_card_region_score', 'opportunity_card', ['region_id', 'score'], unique=False)

    op.create_table(
        'opportunity_place',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('card_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('opportunity_card.id', ondelete='CASCADE'), nullable=False),
        sa.Column('place_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('place.id', ondelete='SET NULL'), nullable=True),
        sa.Column('role', sa.String(length=20), nullable=False),
        sa.Column('place_name', sa.String(length=200), nullable=False),
        sa.Column('source_api', sa.String(length=4), nullable=True),
        sa.Column('rank', sa.Integer(), nullable=True),
    )
    op.create_index('ix_opportunity_place_card', 'opportunity_place', ['card_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_opportunity_place_card', table_name='opportunity_place')
    op.drop_table('opportunity_place')

    op.drop_index('ix_opportunity_card_region_score', table_name='opportunity_card')
    op.drop_index(op.f('ix_opportunity_card_dedup_key'), table_name='opportunity_card')
    op.drop_index(op.f('ix_opportunity_card_region_id'), table_name='opportunity_card')
    op.drop_table('opportunity_card')
