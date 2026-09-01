"""notification table (TTJ025)

Revision ID: b47d0e91c6aa
Revises: f2a9c1d5e7b3
Create Date: 2026-08-29 03:00:00

`data-model.md` 정본은 `id`/`card_id`/`created_at`/`read_at` 넷만 적어 뒀지만, 구현은
`reason`·`score`·`score_delta`·`dedup_key` 를 더 둔다 — 근거는 `app/opportunities/models.py`
의 `Notification` 클래스 docstring(요지: 중복 방지를 DB 제약으로 만들려면 "같은 조건"이
무엇인지 행 안에 있어야 하고, 카드의 `score`는 매 배치에서 덮어써져 이력이 안 남는다).
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = 'b47d0e91c6aa'
down_revision: Union[str, None] = 'f2a9c1d5e7b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'notification',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        # 카드가 스테일 삭제되면 알림도 같이 사라진다 — 완료 기준이 "해당 기회 카드 이동"이라
        # 카드 없는 알림은 이동할 곳이 없다(models.py Notification docstring)
        sa.Column('card_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('opportunity_card.id', ondelete='CASCADE'), nullable=False),
        sa.Column('reason', sa.String(length=20), nullable=False),
        sa.Column('score', sa.Numeric(6, 2), nullable=False),
        sa.Column('score_delta', sa.Numeric(6, 2), nullable=True),
        sa.Column('dedup_key', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(op.f('ix_notification_dedup_key'), 'notification', ['dedup_key'], unique=True)
    op.create_index('ix_notification_card_created', 'notification', ['card_id', 'created_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_notification_card_created', table_name='notification')
    op.drop_index(op.f('ix_notification_dedup_key'), table_name='notification')
    op.drop_table('notification')
