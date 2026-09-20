"""rerank_log table (TTJ030, F-R5 리랭킹 평가 로그)

리랭킹 1회 호출 = 행 1개. 후보별 4항목 점수와 최종 순서를 `results` jsonb 배열에
담고, 그 순서를 만든 가중치(`weights`)와 요청 조건(`request`)을 함께 남긴다 —
가중치는 TTJ061~063 평가로 바뀌는 값이라, 어떤 가중치로 나온 순서인지가 없으면
로그가 남아 있어도 보정 전후를 비교할 수 없다. 설계 근거는
`app/rag/models.py::RerankLog` docstring.

**autogenerate 가 함께 제안한 `ix_place_merged_from_ids` DROP 은 삭제했다** —
그 GIN 인덱스는 `20260819_0634_*` 마이그레이션이 손으로 만든 것이고
(`Place.merged_from_ids` docstring 의 `merged_from_ids @> '["2787559"]'` 포함 검색,
TTJ032 가 쓴다), `models.py` 의 `__table_args__` 에 선언돼 있지 않아 metadata 에
없는 것처럼 보였을 뿐이다. 실제로 지우면 병합으로 사라진 `content_id` 검증이
느려지거나 조용히 못 찾게 된다.

Revision ID: d84387079ae1
Revises: 39f2007a8177
Create Date: 2026-09-02 17:45:09.520264
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'd84387079ae1'
down_revision: Union[str, None] = '39f2007a8177'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'rerank_log',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('region_code', sa.String(length=5), nullable=False),
        sa.Column('query', sa.Text(), nullable=True),
        sa.Column('request', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('weights', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('candidate_count', sa.Integer(), nullable=False),
        sa.Column('logged_count', sa.Integer(), nullable=False),
        sa.Column('results', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            'created_at', sa.DateTime(timezone=True),
            server_default=sa.text('now()'), nullable=False,
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_rerank_log_created', 'rerank_log', ['created_at'], unique=False)
    op.create_index(
        'ix_rerank_log_region_created', 'rerank_log',
        ['region_code', 'created_at'], unique=False,
    )


def downgrade() -> None:
    op.drop_index('ix_rerank_log_region_created', table_name='rerank_log')
    op.drop_index('ix_rerank_log_created', table_name='rerank_log')
    op.drop_table('rerank_log')
