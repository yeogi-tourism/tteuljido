"""요청형 상품 기획 API 라우터."""

from typing import Literal

from fastapi import APIRouter, Query, Response

from app.auth.deps import CurrentUser, DbSession
from app.proposals import service
from app.proposals import progress
from app.shared.exceptions import AppError
from app.proposals.schema import (
    CourseAlternativesResponse, CourseEditRequest, CourseEditResponse,
    ParseRequest, ParseResponse, ProposalDetail, ProposalHistoryResponse,
    ProposalCreateRequest, ProposalCreateResponse, ProposalListResponse, ProposalRestoreResponse, ProposalUpdateRequest,
    ProposalUpdateResponse,
)
from app.observability.quality import evaluate_proposal
from app.observability.schema import QualityResponse

proposals_router = APIRouter(tags=["proposals"])


@proposals_router.post("", response_model=ProposalCreateResponse, status_code=201)
def create_proposal(
    payload: ProposalCreateRequest, ctx: CurrentUser, db: DbSession
) -> ProposalCreateResponse:
    run_key = progress.key(ctx, payload.requestId) if payload.requestId else None
    if run_key:
        progress.begin(run_key)
    try:
        proposal = service.create_proposal(db, payload, ctx.org_id, ctx.user.id,
            on_progress=lambda stage: progress.update(run_key, stage))
        progress.update(run_key, "completed", proposalId=proposal.id)
    except AppError as exc:
        progress.update(run_key, "failed", error={"code": exc.code, "message": exc.message})
        raise
    except Exception:
        progress.update(run_key, "failed", error={"code": "INTERNAL_ERROR", "message": "기획 처리 중 서버 오류가 발생했습니다. 관리자에게 확인해 주세요."})
        raise
    return ProposalCreateResponse(id=proposal.id)


@proposals_router.get("/generation-progress/{request_id}")
def generation_progress(request_id: str, ctx: CurrentUser):
    return progress.read(progress.key(ctx, request_id))


@proposals_router.post("/{proposal_id}/repair-course", response_model=ProposalDetail)
def repair_course(proposal_id: str, ctx: CurrentUser, db: DbSession):
    return service.repair_proposal(db, proposal_id, ctx.org_id, ctx.user.id)


@proposals_router.post("/parse", response_model=ParseResponse)
def parse_proposal_request(
    payload: ParseRequest, ctx: CurrentUser, db: DbSession
) -> ParseResponse:
    """로그인 사용자의 자연어 요청을 실제 LLM과 REGION DB로 구조화한다."""
    return service.parse_request_conditions(db, payload.text, org_id=ctx.org_id)


@proposals_router.get("", response_model=ProposalListResponse)
def list_proposals(
    ctx: CurrentUser, db: DbSession,
    scope: Literal["mine", "organization"] = "mine",
    status: Literal["draft", "selected", "editing", "confirmed"] | None = None,
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
) -> ProposalListResponse:
    items, total = service.list_proposals(db, ctx.org_id, ctx.user.id, scope=scope, status=status, limit=limit, offset=offset)
    return ProposalListResponse(items=items, total=total)


@proposals_router.delete("/{proposal_id}", status_code=204)
def delete_proposal(proposal_id: str, ctx: CurrentUser, db: DbSession) -> Response:
    service.delete_proposal(db, proposal_id, ctx.org_id, ctx.user.id, is_admin=ctx.is_admin)
    return Response(status_code=204)


@proposals_router.get("/{proposal_id}", response_model=ProposalDetail)
def get_proposal(proposal_id: str, ctx: CurrentUser, db: DbSession) -> ProposalDetail:
    return service.get_proposal(db, proposal_id, ctx.org_id)


@proposals_router.get("/{proposal_id}/quality", response_model=QualityResponse)
def get_proposal_quality(
    proposal_id: str, ctx: CurrentUser, db: DbSession
) -> QualityResponse:
    row = service.get_owned_proposal(db, proposal_id, ctx.org_id)
    detail = service.to_detail(row)
    return QualityResponse.model_validate(
        evaluate_proposal(db, detail, proactive=row.source_card_id is not None)
    )


@proposals_router.patch("/{proposal_id}", response_model=ProposalUpdateResponse)
def update_proposal(
    proposal_id: str, payload: ProposalUpdateRequest, ctx: CurrentUser, db: DbSession,
) -> ProposalUpdateResponse:
    if payload.additionalRequest is not None:
        from app.proposals.course_editing import apply_additional_request

        row = service.get_owned_proposal(db, proposal_id, ctx.org_id)
        proposal, diff = apply_additional_request(
            db, row, ctx.user.id, payload.additionalRequest
        )
        return ProposalUpdateResponse(proposal=proposal, diff=diff)
    proposal, diff = service.update_proposal(db, proposal_id, ctx.org_id, ctx.user.id, payload)
    return ProposalUpdateResponse(proposal=proposal, diff=diff)


@proposals_router.patch("/{proposal_id}/course", response_model=CourseEditResponse)
def edit_proposal_course(
    proposal_id: str, payload: CourseEditRequest, ctx: CurrentUser, db: DbSession,
) -> CourseEditResponse:
    from app.proposals.course_editing import apply_course_operation

    row = service.get_owned_proposal(db, proposal_id, ctx.org_id)
    return apply_course_operation(db, row, ctx.user.id, payload)


@proposals_router.get(
    "/{proposal_id}/course/{item_id}/alternatives",
    response_model=CourseAlternativesResponse,
)
def get_course_alternatives(
    proposal_id: str, item_id: str, ctx: CurrentUser, db: DbSession,
) -> CourseAlternativesResponse:
    from app.proposals.course_editing import alternatives_for_item

    row = service.get_owned_proposal(db, proposal_id, ctx.org_id)
    return CourseAlternativesResponse(
        alternatives=alternatives_for_item(db, row, item_id)
    )


@proposals_router.get("/{proposal_id}/history", response_model=ProposalHistoryResponse)
def get_proposal_history(proposal_id: str, ctx: CurrentUser, db: DbSession) -> ProposalHistoryResponse:
    return ProposalHistoryResponse(items=service.get_history(db, proposal_id, ctx.org_id))


@proposals_router.post("/{proposal_id}/history/{version_no}/restore", response_model=ProposalRestoreResponse)
def restore_proposal_version(
    proposal_id: str, version_no: int, ctx: CurrentUser, db: DbSession,
) -> ProposalRestoreResponse:
    return ProposalRestoreResponse(
        proposal=service.restore_version(db, proposal_id, version_no, ctx.org_id, ctx.user.id)
    )
