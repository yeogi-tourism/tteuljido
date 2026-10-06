"""FastAPI 앱 — 라우터 등록, CORS, 에러 핸들러.

라우터 프리픽스는 `api-contract.md` 를 따른다. 폴더 구조와 URL 이 항상
같지는 않다 — 예: 결과물 생성은 `documents/` 폴더지만 URL 은 `/api/proposals/{id}/document` 다
(`backend-structure.md` 라우터 등록 절).
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.router import auth_router, org_router
from app.documents.router import documents_router
from app.config import settings
from app.opportunities.router import opportunities_router
from app.observability.router import observability_router
from app.places.router import places_router
from app.proposals.router import proposals_router
from app.regions.router import regions_router
from app.shared.db import warm_up_db
from app.shared.exceptions import register_error_handlers
from app.trends.router import trends_router

@asynccontextmanager
async def lifespan(_: FastAPI):
    warm_up_db()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="뜰지도 API",
    description="2026 관광데이터 공모전 과제7 — 관광상품 기획 자동화",
    version="0.1.0",
    # demo 에서는 내부 정보를 덜 흘리도록 디버그를 끈다
    debug=settings.APP_ENV == "local",
    # 라우터가 전부 /api 프리픽스라 문서 경로도 맞춘다 — 기본값(/docs)이면
    # Caddy가 /api/*만 이 앱으로 보내서 프론트(Next.js)로 가 404가 난다.
    # demo 에서는 인증 없이 API 표면이 공개되지 않도록 문서 경로를 끈다
    docs_url="/api/docs" if settings.APP_ENV == "local" else None,
    openapi_url="/api/openapi.json" if settings.APP_ENV == "local" else None,
    redoc_url=None,
)

# local 만 오리진이 다르다. demo 는 Caddy 뒤에서 같은 오리진이라 CORS 가 발생하지 않는다.
# 쿠키 인증이므로 allow_credentials 가 반드시 켜져 있어야 한다 —
# 이게 없으면 브라우저가 세션 쿠키를 실어 보내지 않는다
if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

register_error_handlers(app)

app.include_router(auth_router, prefix="/api/auth")
app.include_router(org_router, prefix="/api/org")
app.include_router(regions_router, prefix="/api/regions", tags=["regions"])
app.include_router(trends_router, prefix="/api/trends", tags=["trends"])
app.include_router(opportunities_router, prefix="/api/opportunities", tags=["opportunities"])
app.include_router(places_router, prefix="/api/places", tags=["places"])
app.include_router(proposals_router, prefix="/api/proposals", tags=["proposals"])
app.include_router(documents_router, prefix="/api/proposals", tags=["documents"])
app.include_router(observability_router, prefix="/api/llm", tags=["llm-observability"])


@app.get("/api/health", tags=["health"])
def health() -> dict:
    """서버 생존 + 데이터 적재 상태(집계 수치만)와 외부 키 설정 여부.

    DB 조회가 실패해도 200 을 유지하고 `status` 를 `degraded` 로 낮춘다(모니터링용).
    """
    from sqlalchemy import func, select

    from app.jobs.models import JobRun
    from app.opportunities.models import OpportunityCard
    from app.places.models import Place
    from app.rag.models import PlaceChunk
    from app.regions.models import Region
    from app.shared.db import SessionLocal

    status_value, data = "ok", None
    try:
        with SessionLocal() as db:
            count = lambda col, *where: db.scalar(select(func.count(col)).where(*where)) or 0  # noqa: E731
            live = PlaceChunk.deleted_at.is_(None)
            data = {
                "regions": count(Region.id),
                "places": count(Place.id),
                "chunks": count(PlaceChunk.id, live),
                "chunksEmbedded": count(PlaceChunk.embedding, live),
                "opportunityCards": count(OpportunityCard.id),
                "lastSuccessfulJobAt": db.scalar(
                    select(func.max(JobRun.finished_at)).where(JobRun.status == "success")
                ),
            }
    except Exception:  # noqa: BLE001 — 상태 조회 실패가 헬스체크 자체를 죽이면 안 된다
        status_value = "degraded"
    return {
        "status": status_value,
        "env": settings.APP_ENV,
        "data": data,
        "keys": {
            "tourApi": bool(settings.TOUR_API_SERVICE_KEY),
            "llm": settings.LLM_PROVIDER == "mock" or bool(settings.LLM_API_KEY),
        },
    }
