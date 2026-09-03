"""place_chunk embedding 차원 확정 + soft delete 컬럼 (TTJ027)

Revision ID: 39f2007a8177
Revises: c3330fd102e7
Create Date: 2026-09-01 03:00:00

**차원 768 확정 근거** (2026-09-01 실측, `app/shared/llm/gemini_provider.py` 모듈
docstring "임베딩" 절). 모델은 `gemini-embedding-2` — `text-embedding-004`는
2026-01-14 종료됐다(Google 공식 릴리스노트). 기본 차원 3072를 MRL로 768까지
축소해도(`output_dimensionality=768`) 정상 동작함을 실측 확인 — Google 권장
축소값(768/1536/3072) 중 가장 작은 값을 택해 저장 비용·HNSW 인덱스 성능을 확보했다.

TTJ026 시점엔 `place_chunk.embedding`이 전량 NULL이라(임베딩 전 단계) 이 컬럼
타입 변경은 데이터 변환이 필요 없다 — `USING` 절 없이 그냥 `ALTER COLUMN ... TYPE`
으로 충분하다(NULL 은 어떤 vector(N) 으로도 그대로 유지된다).

**`embedded_content_hash`**: F-R2 증분 갱신 키. `content_hash`(청크의 "현재" 내용
해시)와 별도로 둔 이유는 `app/rag/models.py::PlaceChunk` docstring 참고 — 요약하면
`collect_chunks.py`가 내용이 바뀔 때마다 `content_hash`를 즉시 덮어써서, "임베딩
시점의" 해시를 별도로 남기지 않으면 증분 판정이 불가능하다.

**`deleted_at`**: F-R2 소프트 삭제. 검색(TTJ029)이 `WHERE deleted_at IS NULL`로
제외한다. HNSW 인덱스도 같은 조건의 부분 인덱스로 만들어 애초에 삭제된 청크가
인덱스에 들어가지 않게 한다.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '39f2007a8177'
down_revision: Union[str, None] = 'c3330fd102e7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # embedding 은 이 시점 전량 NULL 이라 USING 캐스트가 필요 없다.
    op.execute('ALTER TABLE place_chunk ALTER COLUMN embedding TYPE vector(768)')

    op.add_column(
        'place_chunk',
        sa.Column('embedded_content_hash', sa.String(length=64), nullable=True),
    )
    op.add_column(
        'place_chunk',
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )

    # HNSW + 코사인 거리, deleted_at IS NULL 부분 인덱스 (F-R4 벡터 검색 준비, TTJ029).
    op.execute(
        "CREATE INDEX ix_place_chunk_embedding_hnsw ON place_chunk "
        "USING hnsw (embedding vector_cosine_ops) WHERE deleted_at IS NULL"
    )


def downgrade() -> None:
    op.execute('DROP INDEX IF EXISTS ix_place_chunk_embedding_hnsw')
    op.drop_column('place_chunk', 'deleted_at')
    op.drop_column('place_chunk', 'embedded_content_hash')
    # NULL 컬럼이라 원복도 USING 없이 가능하다. 차원 없는 vector 로 되돌린다
    # (TTJ026 상태 재현 — 실제로 임베딩된 데이터가 있는 상태에서 이 downgrade 를
    # 돌리면 벡터값 자체는 그대로 남고 차원 제약만 풀린다).
    op.execute('ALTER TABLE place_chunk ALTER COLUMN embedding TYPE vector')
