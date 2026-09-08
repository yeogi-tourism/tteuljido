"""PRM-02 candidate generation prompt seed

Revision ID: a17c4d8e2100
Revises: c16e0b6a0900
Create Date: 2026-09-08 12:00:00
"""

from typing import Sequence, Union
import uuid

import sqlalchemy as sa
from alembic import op

revision: str = "a17c4d8e2100"
down_revision: Union[str, None] = "c16e0b6a0900"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PROMPT = """역할: 제공된 근거 자료만으로 관광 상품 후보 하나를 만든다.

절대 규칙:
- 모든 장소 contentId는 제공된 places 배열에서 그대로 복사한다.
- 근거에 없는 장소, 운영시간, 요금, 예약 가능 여부를 만들지 않는다.
- 확인할 수 없는 운영 정보는 checkPoints에 남긴다.
- 상품명과 콘셉트는 제공된 후보 유형의 목적을 분명하게 설명한다.
- JSON 스키마에 정의되지 않은 필드를 추가하지 않는다."""


def upgrade() -> None:
    prompt_template = sa.table(
        "prompt_template",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("version", sa.Integer()),
        sa.column("content", sa.Text()),
        sa.column("model", sa.String()),
        sa.column("change_reason", sa.String()),
        sa.column("is_active", sa.Boolean()),
    )
    op.bulk_insert(
        prompt_template,
        [{
            "id": uuid.UUID("9e5cb575-8e99-41b3-836f-819ac8237f5f"),
            "name": "generate_candidate",
            "version": 1,
            "content": PROMPT,
            "model": "gemini-3.7-flash",
            "change_reason": "PRM-02 최초 운영 버전",
            "is_active": True,
        }],
    )


def downgrade() -> None:
    op.execute(
        sa.text("DELETE FROM prompt_template WHERE name = 'generate_candidate' AND version = 1")
    )
