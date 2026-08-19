"""place_match_log + match_method 컬럼 + merged_from_ids GIN 인덱스

TTJ013(관광지 중복 제거) 적용 대상. 이 요구사항은 실측하고 나서 **두 작업**으로 갈렸다 —
`PLACE` 자체의 중복 병합(실측 2쌍)과 P3 가 남긴 **미매칭 FK 재매칭**(실측 9,867건).
근거는 `app/places/dedupe.py` · `app/places/matching.py` 모듈 docstring.

여기서 만드는 것:

1. **`place_match_log`** — 병합·재매칭 내역. 완료 기준("병합 내역 추적 가능")이 이 테이블이다.
   `target_id` 에 FK 를 걸지 않는다 — `merge` 행은 방금 삭제한 `PLACE` 를 가리키므로
   FK 를 걸면 가장 보존해야 할 기록이 함께 사라진다.
2. **`match_method`** — `place_hub` · `place_theme` · `place_relation`(중심·연관 각각).
   `place_media` 는 TTJ011 때 이미 있다. **기존에 붙어 있던 행의 값을 함께 채운다** —
   안 채우면 "P3 가 붙인 것"과 "아직 못 붙인 것"이 둘 다 NULL 이라 구분되지 않는다.
   - `place_hub` · `place_relation` → `exact_name` (A4·A5 는 명칭 정확 일치로만 붙였다)
   - `place_theme` → `content_id` (A6·A11·A16 은 A1 과 같은 `contentId` 직결이다)
3. **`place.merged_from_ids` GIN 인덱스** — 병합으로 사라진 `content_id` 를 되찾는 경로.
   **TTJ032(생성 장소 검증)가 이 인덱스를 쓴다.** 병합된 ID 를 "존재하지 않는 장소"로
   판정하면 실재하는 장소를 거부하게 된다.

Revision ID: 8afa0c6e6330
Revises: d47b5eb3bd86
Create Date: 2026-08-19 06:34:40.399013
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '8afa0c6e6330'
down_revision: Union[str, None] = 'd47b5eb3bd86'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'place_match_log',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('run_id', sa.UUID(), nullable=False),
        sa.Column('action', sa.String(length=6), nullable=False),
        sa.Column('target_table', sa.String(length=20), nullable=False),
        # 일부러 FK 를 걸지 않는다 (모듈 docstring 2번)
        sa.Column('target_id', sa.UUID(), nullable=False),
        sa.Column('target_field', sa.String(length=24), nullable=True),
        sa.Column('target_source_id', sa.String(length=40), nullable=True),
        sa.Column('target_name', sa.String(length=300), nullable=True),
        sa.Column('place_id', sa.UUID(), nullable=True),
        sa.Column('place_content_id', sa.String(length=20), nullable=True),
        sa.Column('place_name', sa.String(length=300), nullable=True),
        sa.Column('method', sa.String(length=20), nullable=False),
        sa.Column('score', sa.Numeric(precision=4, scale=3), nullable=True),
        sa.Column('distance_m', sa.Numeric(precision=10, scale=1), nullable=True),
        sa.Column('detail', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            'created_at', sa.DateTime(timezone=True),
            server_default=sa.text('now()'), nullable=False,
        ),
        sa.ForeignKeyConstraint(['place_id'], ['place.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_place_match_log_place', 'place_match_log', ['place_id'], unique=False)
    op.create_index('ix_place_match_log_run', 'place_match_log', ['run_id'], unique=False)
    op.create_index(
        'ix_place_match_log_source', 'place_match_log', ['target_source_id'], unique=False
    )
    op.create_index(
        'ix_place_match_log_target', 'place_match_log', ['target_table', 'target_id'], unique=False
    )

    op.add_column('place_hub', sa.Column('match_method', sa.String(length=20), nullable=True))
    op.add_column(
        'place_relation', sa.Column('center_match_method', sa.String(length=20), nullable=True)
    )
    op.add_column(
        'place_relation', sa.Column('related_match_method', sa.String(length=20), nullable=True)
    )
    op.add_column('place_theme', sa.Column('match_method', sa.String(length=20), nullable=True))

    # 기존 행 백필 — 이유는 모듈 docstring 2번
    op.execute(
        "UPDATE place_hub SET match_method = 'exact_name' WHERE place_id IS NOT NULL"
    )
    op.execute(
        "UPDATE place_relation SET center_match_method = 'exact_name' "
        "WHERE center_place_id IS NOT NULL"
    )
    op.execute(
        "UPDATE place_relation SET related_match_method = 'exact_name' "
        "WHERE related_place_id IS NOT NULL"
    )
    op.execute(
        "UPDATE place_theme SET match_method = 'content_id' WHERE place_id IS NOT NULL"
    )

    op.execute(
        "CREATE INDEX ix_place_merged_from_ids ON place "
        "USING gin (merged_from_ids jsonb_path_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_place_merged_from_ids")
    op.drop_column('place_theme', 'match_method')
    op.drop_column('place_relation', 'related_match_method')
    op.drop_column('place_relation', 'center_match_method')
    op.drop_column('place_hub', 'match_method')
    op.drop_index('ix_place_match_log_target', table_name='place_match_log')
    op.drop_index('ix_place_match_log_source', table_name='place_match_log')
    op.drop_index('ix_place_match_log_run', table_name='place_match_log')
    op.drop_index('ix_place_match_log_place', table_name='place_match_log')
    op.drop_table('place_match_log')
