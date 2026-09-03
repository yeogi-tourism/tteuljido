"""prompt template table and PRM-01 seed (TTJ043, issue #15)

Revision ID: d8c1f40a2b71
Revises: b47d0e91c6aa
Create Date: 2026-09-02 01:00:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d8c1f40a2b71"
down_revision: Union[str, None] = "b47d0e91c6aa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Alembic은 배포 산출물에서 앱 파일이 누락돼도 재현 가능해야 하므로, 아래 문자열은
# app/prompts/parse_conditions_v1.txt 정본의 불변 스냅샷으로 함께 보관한다.
PARSE_CONDITIONS_PROMPT = """역할: 사용자의 여행 상품 요청 문장에서 조건을 추출한다.

추출 규칙:
- 문장에 명시되지 않은 값은 추론하지 말고 null로 둔다.
- 지역은 원문 표현 그대로 regionText에 담고 코드를 만들지 않는다.
- 기간은 N박M일 또는 당일만 인정하며 애매하면 null로 둔다.
- theme은 웰니스, 반려동물, 무장애, 걷기, 캠핑, 음식, 체험, 역사만 사용한다.
- 목록 밖 테마는 extraConditions에 원문으로 남긴다.
- null인 필드명은 unresolvedFields에 모두 나열한다."""


def upgrade() -> None:
    """버전 테이블을 만들고 최초 PRM-01을 활성 상태로 시드한다."""
    table = op.create_table(
        "prompt_template",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("change_reason", sa.String(500), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("name", "version", name="uq_prompt_template_name_version"),
    )
    op.create_index("ix_prompt_template_name", "prompt_template", ["name"])
    op.create_index(
        "uq_prompt_template_active_name",
        "prompt_template",
        ["name"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )
    op.bulk_insert(
        table,
        [{
            "id": "79a89688-981f-4cc3-8d9d-e68fd88648b4",
            "name": "parse_conditions",
            "version": 1,
            "content": PARSE_CONDITIONS_PROMPT,
            "model": "gemini-3.7-flash",
            "change_reason": "PRM-01 최초 운영 버전",
            "is_active": True,
        }],
    )


def downgrade() -> None:
    """프롬프트 버전 테이블과 시드 데이터를 함께 제거한다."""
    op.drop_index("uq_prompt_template_active_name", table_name="prompt_template")
    op.drop_index("ix_prompt_template_name", table_name="prompt_template")
    op.drop_table("prompt_template")
