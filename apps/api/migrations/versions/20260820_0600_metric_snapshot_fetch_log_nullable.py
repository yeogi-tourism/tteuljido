"""metric_snapshot.fetch_log_id nullable — 파생지표는 수집 이력이 없다 (TTJ015)

Revision ID: 3c1f7a9e42b8
Revises: 8afa0c6e6330
Create Date: 2026-08-20 06:00:00

`METRIC_SNAPSHOT`은 원본(TTJ006~008)과 파생(TTJ015)을 한 테이블에 담는다
(`data-model.md`). 원본은 반드시 `API_FETCH_LOG` 한 행에서 나오지만 **파생은 공공API를
부르지 않는다** — 이미 적재된 원본 행들을 읽어 계산할 뿐이다.

`fetch_log_id`를 `NOT NULL`로 둔 채 파생을 넣으려면 (a) 아무 로그나 하나 골라 붙이거나
(b) 가짜 로그 행을 만들어야 하는데, 둘 다 "이 값이 저 호출에서 왔다"는 거짓말이 DB에
남는다. 파생지표의 출처는 `formula` 컬럼에 있는 산출식이고, 그게 이 테이블에서
`fetch_log_id`가 하던 역할을 대신한다.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '3c1f7a9e42b8'
down_revision: Union[str, None] = '8afa0c6e6330'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column('metric_snapshot', 'fetch_log_id',
                    existing_type=sa.UUID(), nullable=True)


def downgrade() -> None:
    # 파생 행(fetch_log_id IS NULL)이 남아 있으면 NOT NULL 로 되돌릴 수 없다.
    op.execute("DELETE FROM metric_snapshot WHERE fetch_log_id IS NULL")
    op.alter_column('metric_snapshot', 'fetch_log_id',
                    existing_type=sa.UUID(), nullable=False)
