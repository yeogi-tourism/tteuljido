"""PRM-02 candidate generation prompt v2 — extraNote guidance

Revision ID: b28d5f1a3300
Revises: a17c4d8e2100
Create Date: 2026-09-14 14:00:00
"""

from typing import Sequence, Union
import uuid

import sqlalchemy as sa
from alembic import op

revision: str = "b28d5f1a3300"
down_revision: Union[str, None] = "a17c4d8e2100"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PROMPT = """역할: 제공된 근거 자료만으로 관광 상품 후보 하나를 만든다.

절대 규칙:
- 모든 장소 contentId는 제공된 places 배열에서 그대로 복사한다.
- 근거에 없는 장소, 운영시간, 요금, 예약 가능 여부를 만들지 않는다.
- 확인할 수 없는 운영 정보는 checkPoints에 남긴다.
- 상품명과 콘셉트는 제공된 후보 유형의 목적을 분명하게 설명한다.
- JSON 스키마에 정의되지 않은 필드를 추가하지 않는다.
- conditions.extraNote는 가능하면 참고하되 확정 조건처럼 강제 반영하지 않는다.
  없는 장소나 시설을 지어내지 말고, 실제 근거 장소 중 조건에 맞는 것을 우선한다."""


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
    # 활성 유니크 인덱스(uq_prompt_template_active_name) 때문에 새 버전을
    # 활성화하기 전에 기존 활성 버전을 먼저 내려야 한다.
    op.execute(
        sa.text(
            "UPDATE prompt_template SET is_active = false "
            "WHERE name = 'generate_candidate' AND is_active = true"
        )
    )
    op.bulk_insert(
        prompt_template,
        [{
            "id": uuid.UUID("c3a9f2d6-4b71-4e0a-9c3d-2f8e6a1b5d90"),
            "name": "generate_candidate",
            "version": 2,
            "content": PROMPT,
            "model": "gemini-3.7-flash",
            "change_reason": "extraNote(자유 텍스트 보조 조건) 참고 안내 추가",
            "is_active": True,
        }],
    )


def downgrade() -> None:
    op.execute(
        sa.text("DELETE FROM prompt_template WHERE name = 'generate_candidate' AND version = 2")
    )
    op.execute(
        sa.text(
            "UPDATE prompt_template SET is_active = true "
            "WHERE name = 'generate_candidate' AND version = 1"
        )
    )
