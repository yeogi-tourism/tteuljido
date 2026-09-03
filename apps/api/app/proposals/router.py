"""요청형 상품 기획 API 라우터."""

from fastapi import APIRouter

from app.auth.deps import CurrentUser, DbSession
from app.proposals import service
from app.proposals.schema import ParseRequest, ParseResponse

proposals_router = APIRouter(tags=["proposals"])


@proposals_router.post("/parse", response_model=ParseResponse)
def parse_proposal_request(
    payload: ParseRequest, ctx: CurrentUser, db: DbSession
) -> ParseResponse:
    """로그인 사용자의 자연어 요청을 실제 LLM과 REGION DB로 구조화한다."""
    return service.parse_request_conditions(db, payload.text)
