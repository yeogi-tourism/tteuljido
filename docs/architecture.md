# 아키텍처 구조도

전체 시스템 배치와 백엔드/프론트 내부 모듈 구조. 상세 규격은 각 절 하단 링크 참고.

## 1. 배포 구조 (demo/EC2)

```mermaid
flowchart TB
    subgraph Internet
        Browser["브라우저"]
        TourAPI["한국관광공사 TourAPI/데이터랩"]
        Gemini["Google Gemini API"]
    end

    subgraph EC2["EC2 (docker-compose.demo.yml)"]
        Caddy["caddy:2\n리버스 프록시 · TLS · 접속 로그(JSON)"]
        Web["web (node:20-alpine)\nNext.js standalone, :3000"]
        Api["api (apps/api build)\nFastAPI + Uvicorn, :8000\nCORS 없음(동일 오리진)"]
        Db[("db\npgvector/pgvector:pg16, :5432")]
    end

    Browser -->|"HTTPS :443\ntteuljido.duckdns.org"| Caddy
    Caddy -->|"/api/* → reverse_proxy"| Api
    Caddy -->|"그 외 경로 → reverse_proxy"| Web
    Api -->|"psycopg"| Db
    Api -->|"공공데이터 수집 (jobs)"| TourAPI
    Api -->|"기획서/홍보카피/임베딩"| Gemini
```

- 라우팅 분기는 `Caddyfile` 하나 — `/api/*`는 `api:8000`, 나머지는 `web:3000`. FastAPI 라우터가 이미 `/api` 프리픽스를 갖고 있어 `strip_prefix` 하지 않는다.
- `api` 컨테이너는 외부에 포트를 열지 않는다(Caddy 뒤). 접속 IP는 `X-Forwarded-For`로 읽는다(로그인 IP별 잠금에 사용).
- 로컬 개발은 `docker-compose.yml`(db + api 2서비스만, web은 `npm run dev`로 별도 실행).
- 상세: `docs/spec/deployment-spec.md`

## 2. 백엔드 모듈 구조 (`apps/api/app`)

```mermaid
flowchart LR
    subgraph Routers["라우터 (main.py 등록 순)"]
        Auth["auth / org"]
        Regions["regions"]
        Trends["trends"]
        Opportunities["opportunities"]
        Places["places"]
        Proposals["proposals"]
        Documents["documents\n(URL은 /api/proposals/{id}/document)"]
        Observability["llm 관측"]
    end

    subgraph Domain["도메인 로직"]
        Jobs["jobs\ncollect.py · opportunity.py\n(수집/카드 생성 배치)"]
        Rag["rag\nchunking · embedding · search\nrerank · verification"]
    end

    subgraph Shared["app/shared"]
        LLM["llm/\nbase · factory · gemini_provider\nmock_provider (테스트 전용)"]
        TourClient["tour_api.py\nTourApiClient"]
        DB["db.py (SQLAlchemy)"]
    end

    Routers --> Domain
    Domain --> Shared
    Shared --> Db[("Postgres + pgvector")]
    TourClient --> TourApiExt["한국관광공사 API"]
    LLM --> GeminiExt["Gemini API"]
```

- 도메인별 폴더 = `auth, documents, jobs, metrics, observability, opportunities, places, prompts, proposals, rag, regions, trends` (각각 `router.py`/`models.py`/`schemas.py` 패턴).
- `app/shared/llm/`이 LLM 프로바이더 추상화 계층 — 교체 시 도메인 코드 무변경 원칙(`CLAUDE.md` 확정 사항). `mock_provider`는 외부 호출 없는 단위 테스트·장애 재현 전용, 운영 경로에는 안 쓴다.
- `app/rag/`가 장소 설명 청킹 → 임베딩(`gemini-embedding-2`, 768차원) → 검색/재순위 → 근거 검증까지 담당, 기획서 생성 시 근거(evidence) 붙이는 데 쓰인다.
- `app/jobs/collect.py`가 TourAPI 실측 데이터 수집 배치(cron), `opportunity.py`가 그 결과로 기회 카드 생성.
- 실제 사용 중인 TourAPI 오퍼레이션 전체 목록: `docs/api-summary.md`
- 폴더 구조·라우터 등록 상세: `docs/spec/backend-structure.md`

## 3. 프론트엔드 구조 (`apps/web`)

```mermaid
flowchart LR
    subgraph Pages["app/ (라우트)"]
        Login["login"]
        Home["home"]
        Dashboard["dashboard\n(화면명: 트렌드 레이더)"]
        Proposals["proposals"]
        Promo["promo"]
        Org["org"]
        Admin["admin"]
    end

    subgraph LibApi["lib/api/ (타입 안전 fetch)"]
        AuthTs["auth.ts"]
        TrendsTs["trends.ts"]
        OppTs["opportunities.ts"]
        PropTs["proposals.ts"]
        RegionsTs["regions.ts"]
        PlacesTs["places.ts"]
        DocsTs["documents.ts"]
    end

    Pages --> LibApi
    LibApi -->|"fetch, 쿠키 인증\ncredentials 포함"| BackendApi["/api/* (FastAPI)"]
```

- 쿠키 기반 세션 인증 — `credentials`를 포함해 fetch, 백엔드 CORS 미들웨어는 `allow_credentials=True` 필수(로컬만 오리진이 달라 CORS 필요, demo는 Caddy 뒤 동일 오리진이라 미들웨어 자체가 안 붙는다).
- `components/`는 `ui`(공용, `DataAttribution.tsx` 등) / `dashboard` / `documents` / `proposals`로 화면 단위 분리.
- 상세: `docs/spec/frontend-structure.md`

## 4. 이름 대응 (헷갈림 방지)

| 구조도 표기 | 실제 이름 |
|---|---|
| 서비스 전체 | **뜰지도** |
| `dashboard` 라우트 | 화면명 "트렌드 레이더" |
| EC2 배포 compose | `docker-compose.demo.yml` |
| 로컬 개발 compose | `docker-compose.yml` (db+api만) |

상세는 `docs/team-conventions.md` 3-1장이 원본.
