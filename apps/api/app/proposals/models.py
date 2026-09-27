"""상품 기획 도메인의 영속 모델."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base

# relationship("AppUser"/"Region") 는 문자열 참조라, 이 모듈이 먼저 import되는 실행 경로(배치
# 스크립트 등 두 모듈을 안 거치는 경로)에서는 레지스트리에 없어 매퍼 설정이 실패한다.
from app.auth.models import AppUser  # noqa: F401
from app.regions.models import Region  # noqa: F401


class PromptTemplate(Base):
    """배포 없이 교체·롤백할 수 있는 버전별 LLM 프롬프트를 보관한다."""

    __tablename__ = "prompt_template"
    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_prompt_template_name_version"),
        Index(
            "uq_prompt_template_active_name",
            "name",
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    version: Mapped[int] = mapped_column(nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    change_reason: Mapped[str] = mapped_column(String(500), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class LlmRunLog(Base):
    """LLM 호출의 재현·사용량·지연 정보를 민감 원문 없이 보관한다."""

    __tablename__ = "llm_run_log"
    __table_args__ = (
        Index("ix_llm_run_log_org_created", "org_id", text("created_at DESC")),
        Index("ix_llm_run_log_feature_created", "feature", text("created_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organization.id", ondelete="CASCADE"), nullable=True
    )
    proposal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("proposal.id", ondelete="SET NULL"), nullable=True
    )
    template_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("prompt_template.id", ondelete="RESTRICT"), nullable=False
    )
    feature: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_version: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    masked_user_input: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_cost: Mapped[float] = mapped_column(Numeric(12, 6), nullable=False, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stop_reason: Mapped[str] = mapped_column(String(30), nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Proposal(Base):
    """마지막 저장본. 상세 구조는 API 계약 그대로 JSONB에 보존한다."""

    __tablename__ = "proposal"
    __table_args__ = (
        Index("ix_proposal_org_status_updated", "org_id", "status", text("updated_at DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    doc_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organization.id", ondelete="CASCADE"), nullable=False)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"), nullable=False)
    region_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("region.id", ondelete="RESTRICT"), nullable=False)
    source_card_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("opportunity_card.id", ondelete="SET NULL"), nullable=True)
    selected_candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("proposal_candidate.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    visibility: Mapped[str] = mapped_column(String(16), nullable=False, default="private")
    conditions: Mapped[dict] = mapped_column(JSONB, nullable=False)
    detail: Mapped[dict] = mapped_column(JSONB, nullable=False)
    unresolved_fields: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    owner = relationship("AppUser")
    region = relationship("Region")
    versions: Mapped[list["ProposalVersion"]] = relationship(back_populates="proposal", cascade="all, delete-orphan")
    candidates: Mapped[list["ProposalCandidate"]] = relationship(
        back_populates="proposal",
        cascade="all, delete-orphan",
        foreign_keys="ProposalCandidate.proposal_id",
    )
    selected_candidate: Mapped["ProposalCandidate | None"] = relationship(
        foreign_keys=[selected_candidate_id], post_update=True
    )


class ProposalVersion(Base):
    """복원을 포함한 모든 저장을 append-only로 기록한다."""

    __tablename__ = "proposal_version"
    __table_args__ = (UniqueConstraint("proposal_id", "version_no", name="uq_proposal_version_no"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    proposal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("proposal.id", ondelete="CASCADE"), nullable=False, index=True)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    diff: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    summary: Mapped[str] = mapped_column(String(500), nullable=False)
    changed_by_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"), nullable=False)
    restored_from: Mapped[int | None] = mapped_column(Integer, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    proposal: Mapped[Proposal] = relationship(back_populates="versions")
    changed_by = relationship("AppUser")


class ProposalCandidate(Base):
    """후보 비교·선택을 FK로 보존하는 정규화된 상품 후보."""

    __tablename__ = "proposal_candidate"
    __table_args__ = (
        UniqueConstraint("proposal_id", "candidate_key", name="uq_proposal_candidate_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    proposal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("proposal.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_key: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    concept: Mapped[str] = mapped_column(String(1000), nullable=False)
    evidence_completeness: Mapped[int] = mapped_column(Integer, nullable=False)
    dispersion_level: Mapped[str] = mapped_column(String(10), nullable=False)
    dispersion_score: Mapped[int] = mapped_column(Integer, nullable=False)
    has_accommodation: Mapped[bool] = mapped_column(Boolean, nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)

    proposal: Mapped[Proposal] = relationship(
        back_populates="candidates", foreign_keys=[proposal_id]
    )
    course_items: Mapped[list["ProposalCourseItem"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )


class ProposalCourseItem(Base):
    """선택 후보의 일정 순서와 검증 대상 PLACE를 행 단위로 보존한다."""

    __tablename__ = "course_item"
    __table_args__ = (
        UniqueConstraint(
            "candidate_id", "day", "slot", "place_id", name="uq_course_item_slot_place"
        ),
        UniqueConstraint("candidate_id", "item_key", name="uq_course_item_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("proposal_candidate.id", ondelete="CASCADE"), nullable=False, index=True
    )
    place_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("place.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    item_key: Mapped[str] = mapped_column(String(200), nullable=False)
    day: Mapped[int] = mapped_column(Integer, nullable=False)
    slot: Mapped[str] = mapped_column(String(10), nullable=False)
    order_in_slot: Mapped[int] = mapped_column(Integer, nullable=False)
    is_pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    operation_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)

    candidate: Mapped[ProposalCandidate] = relationship(back_populates="course_items")


class ProposalEvidence(Base):
    """후보·일정이 화면에 표시한 근거를 원본 ID와 함께 추적한다."""

    __tablename__ = "evidence"
    __table_args__ = (
        UniqueConstraint("owner_type", "owner_id", "evidence_key", name="uq_evidence_owner_key"),
        Index("ix_evidence_owner", "owner_type", "owner_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_type: Mapped[str] = mapped_column(String(30), nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    evidence_key: Mapped[str] = mapped_column(String(100), nullable=False)
    source_api: Mapped[str] = mapped_column(String(100), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("place_chunk.id", ondelete="SET NULL"), nullable=True
    )
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
