"""활성 프롬프트 조회와 안전한 버전 전환을 담당한다."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.proposals.models import PromptTemplate
from app.shared.exceptions import NotFound, ValidationFailed


def get_active_prompt(db: Session, name: str) -> PromptTemplate:
    """이름에 해당하는 단 하나의 활성 프롬프트를 반환한다."""
    prompt = db.scalar(
        select(PromptTemplate).where(
            PromptTemplate.name == name, PromptTemplate.is_active.is_(True)
        )
    )
    if prompt is None:
        raise NotFound(f"활성 프롬프트를 찾을 수 없습니다: {name}")
    return prompt


def activate_prompt_version(db: Session, name: str, version: int) -> PromptTemplate:
    """새 버전 승격과 이전 버전 롤백에 공통으로 쓰는 원자적 전환 함수다."""
    target = db.scalar(
        select(PromptTemplate).where(
            PromptTemplate.name == name, PromptTemplate.version == version
        )
    )
    if target is None:
        raise NotFound("전환할 프롬프트 버전을 찾을 수 없습니다.")
    if not target.content.strip():
        raise ValidationFailed("빈 프롬프트는 활성화할 수 없습니다.", field="content")

    # 같은 이름의 기존 활성 버전을 먼저 내리고 목표 버전 하나만 활성화한다.
    db.execute(
        update(PromptTemplate)
        .where(PromptTemplate.name == name)
        .values(is_active=False)
    )
    target.is_active = True
    db.commit()
    db.refresh(target)
    return target
