from fastapi import APIRouter, Query, Request, Response
from xml.etree.ElementTree import ParseError
from .template_service import fill_template, MAX_BYTES
from app.auth.deps import CurrentUser, DbSession
from app.shared.exceptions import AppError
from . import service
from .schema import DocumentResponse, DocumentType, ItineraryResponse, PromoResponse

documents_router = APIRouter()

@documents_router.get('/{proposal_id}/document', response_model=DocumentResponse)
def get_document(proposal_id: str, ctx: CurrentUser, db: DbSession, type: DocumentType = Query(...), outline: str | None = Query(None, max_length=5000)):
    return service.document(db, proposal_id, ctx.org_id, type, outline)

@documents_router.get('/{proposal_id}/itinerary', response_model=ItineraryResponse)
def get_itinerary(proposal_id: str, ctx: CurrentUser, db: DbSession):
    return service.itinerary(db, proposal_id, ctx.org_id)

@documents_router.post('/{proposal_id}/promo', response_model=PromoResponse)
def get_promo(proposal_id: str, ctx: CurrentUser, db: DbSession):
    return service.promo(db, proposal_id, ctx.org_id)

@documents_router.post('/{proposal_id}/document/template')
async def export_template(proposal_id: str, request: Request, ctx: CurrentUser, db: DbSession, filename: str = Query(..., max_length=240)):
    detail = service.proposal_detail(db, proposal_id, ctx.org_id)
    payload = bytearray()
    async for chunk in request.stream():
        payload.extend(chunk)
        if len(payload) > MAX_BYTES:
            raise AppError('양식은 10MB 이하로 업로드해 주세요.', status_code=413, code='PAYLOAD_TOO_LARGE')
    result = service.document(db, proposal_id, ctx.org_id, 'full')
    sections = {s.heading: '\n'.join('\n'.join([b.text, *b.sub]) for b in s.bullets) for s in result.sections}
    values = {'상품명': detail.title, '지역': detail.conditions.regionLabel, '대상': detail.conditions.audience or '일반 관광객', '일정': sections.get('코스 구성', ''), '장소근거': sections.get('장소별 관광 근거', ''), '추진배경': sections.get('추진 배경', ''), '운영개요': sections.get('운영 개요', ''), '확인사항': '\n'.join(result.unverified)}
    values.update(sections)
    try:
        content, extension, count = fill_template(bytes(payload), filename, values)
    except (ValueError, ParseError) as exc:
        raise AppError(str(exc), status_code=422, code='VALIDATION_FAILED') from exc
    mime = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' if extension == 'docx' else 'application/zip'
    return Response(content, media_type=mime, headers={'Content-Disposition': f'attachment; filename="proposal.{extension}"', 'X-Filled-Fields': str(count)})

