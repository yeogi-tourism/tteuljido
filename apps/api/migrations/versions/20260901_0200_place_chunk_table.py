"""place_chunk table — RAG 청크 (TTJ026)

Revision ID: c3330fd102e7
Revises: 385cac0a66d3
Create Date: 2026-09-01 02:00:00

`data-model.md` 정본(`id`/`place_id`/`content`/`embedding`/`content_hash`/`lang`/
`source_api`/`fetched_at`)보다 컬럼이 늘었다 — `content_id`/`region_id`/`category`
(place로부터 비정규화)와 `chunk_type`/`theme`/`chunk_index`(F-R1 원문엔 없던 축).
근거는 `app/rag/models.py::PlaceChunk` docstring.

pgvector 확장을 이 마이그레이션에서 처음 활성화한다 — `requirements.txt`엔 진작부터
있었지만(`pgvector==0.3.6`) `CREATE EXTENSION`은 실행된 적이 없었다(실측:
`SELECT extname FROM pg_extension`에 `vector` 없음, 이 세션에서 직접 확인).
`embedding` 컬럼은 **차원을 지정하지 않은 `vector`**로 만든다 — 임베딩 모델(그에 따른
차원 수)은 TTJ027이 고른다. 차원이 정해지면 `ALTER COLUMN embedding TYPE vector(N)` +
HNSW 인덱스 생성이 다음 마이그레이션(TTJ027) 몫이다.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = 'c3330fd102e7'
down_revision: Union[str, None] = '385cac0a66d3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')

    op.create_table(
        'place_chunk',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('place_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('place.id', ondelete='CASCADE'), nullable=False),
        sa.Column('content_id', sa.String(length=20), nullable=False),
        sa.Column('region_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('region.id', ondelete='CASCADE'), nullable=False),
        sa.Column('category', sa.String(length=8), nullable=False),
        sa.Column('chunk_type', sa.String(length=10), nullable=False),
        sa.Column('theme', sa.String(length=10), nullable=True),
        sa.Column('chunk_index', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('embedding', Vector(), nullable=True),
        sa.Column('content_hash', sa.String(length=64), nullable=False),
        sa.Column('lang', sa.String(length=5), nullable=False, server_default='ko'),
        sa.Column('source_api', sa.String(length=40), nullable=False),
        sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_place_chunk_place_id', 'place_chunk', ['place_id'], unique=False)
    op.create_index('ix_place_chunk_region_id', 'place_chunk', ['region_id'], unique=False)
    op.create_index('ix_place_chunk_region_lang', 'place_chunk', ['region_id', 'lang'], unique=False)
    op.create_unique_constraint(
        'uq_place_chunk_identity', 'place_chunk',
        ['place_id', 'chunk_type', 'theme', 'source_api', 'chunk_index'],
    )


def downgrade() -> None:
    op.drop_constraint('uq_place_chunk_identity', 'place_chunk', type_='unique')
    op.drop_index('ix_place_chunk_region_lang', table_name='place_chunk')
    op.drop_index('ix_place_chunk_region_id', table_name='place_chunk')
    op.drop_index('ix_place_chunk_place_id', table_name='place_chunk')
    op.drop_table('place_chunk')
    # vector 확장은 내리지 않는다 — 다른 세션/브랜치의 DB가 이미 이 확장에 의존하고
    # 있을 수 있고(TTJ027 등), DROP EXTENSION은 그 상태를 함께 지워 되돌리기 어렵다.
