# 백엔드 폴더 구조 (`apps/api/`)

> 팀원1(선제형/데이터·RAG축) · 팀원2(요청형/생성형AI·문서화축) 병행 개발을 전제로 설계.
> 도메인별 최상위 분리 = 담당자별 폴더 소유 → 동시 수정 충돌 최소화.
> 폴더명은 `docs/spec/api-contract.md`의 섹션 구성과 1:1 대응.
> 근거: `docs/requirements.md` TTJ001~071, 2장 팀 역할 분담.
>
> 이 문서는 **지금 시점의 구조**만 기술한다. 언제 뭐가 추가됐는지는
> `docs/change-log.md`, 판단 근거는 `docs/spec/functional-spec.md`를 본다.

```
apps/api/
├── app/
│   ├── main.py                    # FastAPI 앱, 라우터 include, CORS
│   ├── config.py                  # pydantic-settings 환경변수
│   ├── seeds.py                   # 회사·관리자 계정 시드 (TTJ067) — 회사 생성 API 없음
│   │
│   ├── auth/                      # 팀원1 — 계정·권한 (TTJ067~071)
│   │   ├── models.py              # ORGANIZATION, APP_USER, APP_SESSION, LOGIN_ATTEMPT
│   │   ├── security.py            # 비밀번호 해시·세션 토큰·임시 비밀번호
│   │   ├── service.py             # 로그인·격리·직원 관리 로직
│   │   ├── deps.py                # CurrentUser / CurrentAdmin — **팀원2가 쓰는 유일한 접점**
│   │   ├── router.py              # /api/auth/*, /api/org/*
│   │   └── schema.py
│   │
│   ├── regions/                   # 팀원1 — 지역 마스터 (TTJ002,012,014)
│   │   ├── models.py              # REGION, REGION_ALIAS, REGION_LEGACY_CODE
│   │   ├── seed.py                # ldongCode2 실시간 호출 시드 (xlsx 파싱 아님)
│   │   ├── seed_legacy_codes.py   # REGION_LEGACY_CODE 시드 — 공공API 미호출, 하드코딩 표 (TTJ014)
│   │   ├── legacy_codes.py        # 2026 행정구역 개편 옛↔새 코드 대응표(27건) + 구조적 매핑불가(8건)
│   │   ├── router.py              # GET /api/regions
│   │   ├── service.py
│   │   └── schema.py
│   │
│   ├── metrics/                   # 팀원1 — 지표 수집·파생·결측 (TTJ006~008, 014, 015)
│   │   ├── models.py              # METRIC_SNAPSHOT
│   │   ├── collect_visitor.py     # A2  — 지역별 방문자 수 (REGION_LEGACY_CODE 폴백 포함)
│   │   ├── collect_demand.py      # A13·A14·A15 — 수요·강도·다양성
│   │   ├── collect_concentration.py  # A3 — 30일 집중률 예측 (no_data 도 행으로 남김, TTJ014)
│   │   ├── backfill_legacy_visitor.py  # 옛 코드 A2 로그 재반영 — 공공API 재호출 없음 (TTJ014)
│   │   ├── derive.py              # F-D4 계산식 5종 — DB 를 모르는 순수 함수 + formula 문자열
│   │   ├── derive_metrics.py      # 파생지표 배치 (공공API 를 부르지 않는 유일한 배치)
│   │   └── service.py             # MetricSnapshot → API 응답 정규화 + 최신성 점수
│   │                               # + latest_snapshot()·national_values() (trends·opportunities 공용 조회)
│   │
│   ├── places/                    # 팀원1 — 장소 수집·전처리·관련성 판정 (TTJ009~011,013,030,055,056)
│   │   ├── models.py              # PLACE, PLACE_HUB, PLACE_RELATION, PLACE_THEME, PLACE_MEDIA, PLACE_MATCH_LOG
│   │   ├── naming.py              # 명칭 정규화 — A1 과 ID 가 조인되지 않는 API 가 절반이다
│   │   ├── matching.py            # 이름으로 PLACE 를 찾는 4단계 판정기 — 좌표는 기록·거부만
│   │   │                           # + usable_coords() — A1 원본 오류 좌표 배제 판정
│   │   ├── completeness.py        # data_completeness 계산식(순수 함수, DB 모름)
│   │   ├── compute_completeness.py # 배치 진입점 `python -m app.places.compute_completeness`
│   │   ├── collect_places.py      # A1·A4·A5
│   │   ├── collect_themes.py      # A6·A7·A8·A11·A16 — 테마 태그
│   │   ├── collect_media.py       # A9·A12·A10 — 사진·수상작·다국어
│   │   ├── dedupe.py              # 배치 — PLACE 병합 + 미매칭 FK 재매칭
│   │   ├── media_relevance.py     # 사진 관련성 판정(F-G3, 순수 함수, DB 모름)
│   │   ├── media_matching.py      # 사진 후보 조회. **팀원2(코스 편집·홍보물) 진입점**
│   │   ├── verify_media.py        # 배치 진입점 `python -m app.places.verify_media`
│   │   └── lang_content.py        # 공식 다국어 콘텐츠 조회(F-G3 다국어 절). `media_matching.py`와 같은 판정 재사용
│   │
│   ├── jobs/                      # 팀원1 — 수집 작업 스케줄링 (TTJ016)
│   │   ├── models.py              # JOB_RUN — job(=collect_*.run() 1회) 단위 실행 이력
│   │   ├── collect.py             # `python -m app.jobs.collect` — EC2 crontab 한 줄(매일 04:00 KST = 서버 UTC `0 19 * * *`).
│   │   │                           # 수집기 6종 + 청킹(`collect_chunks`) + derive_metrics + **기회 카드 재계산(`opportunity_cards`)**
│   │   │                           # + 세션 정리 + **임베딩(`embed_chunks`, 하루 300건 상한)** 을 주기별로 순서대로 호출.
│   │   │                           # 월간 지표(`collect_demand`)·`collect_places`는 weekly(누락 방지), 끄는 스위치는
│   │   │                           # `OPPORTUNITY_JOB_ENABLED`·`EMBEDDING_JOB_DAILY_CAP=0`
│   │   └── opportunity.py         # `python -m app.jobs.opportunity` — 카드 재계산을 수동 1회 실행할 때(같은 `generate_cards()`)
│   │
│   ├── trends/                    # 팀원1 — 대시보드/비교지역 (TTJ017·18)
│   │   ├── router.py              # GET /api/trends?regionCode=
│   │   ├── service.py             # metrics/service.py::to_api_metric() 재사용, base_date 내림차순으로 "최신" 선택
│   │   └── schema.py
│   │
│   ├── opportunities/             # 팀원1 — 기회시그널/기회카드/알림 (TTJ019~025)
│   │   ├── models.py              # OPPORTUNITY_CARD, OPPORTUNITY_PLACE
│   │   ├── scoring.py             # F-O1 점수식 — DB 를 모르는 순수 함수
│   │   ├── themes.py              # F-O2 테마 후보 선정(순수) + LLM 프롬프트 조립·근거 검증
│   │   ├── distribution.py        # F-O3 방문 분산 후보 선정 — DB 를 모르는 순수 함수, LLM 미사용
│   │   ├── cards.py               # F-O4 카드 조립 — DB 를 모르는 순수 함수(dedup_key·reason·
│   │   │                          # role 분배·재알림 판정). LLM `pitch` 는 인용 안 함
│   │   ├── service.py             # MetricSnapshot 조회→scoring.py + PLACE_THEME 집계→
│   │   │                          # themes.py→LLM 호출 + PLACE_HUB·PLACE_RELATION 조회→
│   │   │                          # distribution.py + generate_cards()(F-O1 게이트→
│   │   │                          # cards.py 조립→OPPORTUNITY_CARD/PLACE upsert+스테일 삭제
│   │   │                          # → 같은 트랜잭션에서 notifications.py 이어받아 NOTIFICATION 적재)
│   │   │                          # + mark_card_read()(POST /{id}/read)
│   │   │                          # + build_proposal_conditions()(POST /{id}/to-proposal)
│   │   ├── notifications.py       # F-O4 알림 판정 — DB 를 모르는 순수 함수(사유 분류·dedup_key,
│   │   │                          # cards.py 의 renotify 판정을 이어받음)
│   │   ├── router.py              # GET /api/opportunities + POST /{id}/read + POST /{id}/to-proposal
│   │   └── schema.py              # OpportunityCardOut/OpportunityPlaceOut/NotificationOut
│   │
│   ├── proposals/                 # 팀원2 — 자연어파싱/조건구조화/3안생성/코스편집/저장 (TTJ034~049)
│   │   ├── models.py
│   │   ├── prompt_service.py
│   │   ├── router.py              # /api/proposals/*
│   │   ├── service.py
│   │   └── schema.py
│   │
│   ├── documents/                 # 팀원2 — 기획서/보고서/홍보카피/일정표/양식 채우기 (TTJ050~057). 규칙 기반(LLM 미사용)
│   │   ├── router.py              # /api/proposals/{id}/document|itinerary|promo|document/template
│   │   ├── service.py
│   │   └── schema.py
│   │
│   ├── rag/                       # 팀원1 구축 / 팀원2 소비 — 별도 엔드포인트 없음, 내부 모듈
│   │   ├── chunking.py            # 청킹 — 순수 함수(chunk_text 등), DB 모름
│   │   ├── models.py              # PLACE_CHUNK · RERANK_LOG
│   │   ├── collect_chunks.py      # 배치 진입점 `python -m app.rag.collect_chunks`
│   │   ├── embedding.py           # 순수 함수(needs_embedding·batched), DB 모름
│   │   ├── collect_embeddings.py  # 배치 진입점 `python -m app.rag.collect_embeddings`
│   │   ├── search.py              # F-R3 필터 + F-R4 하이브리드검색 + F-R5 리랭킹 진입점(DB·로그)
│   │   ├── rerank.py              # F-R5 4항목 가중합(순수 함수, DB 모름)
│   │   ├── evidence.py            # F-R6 근거패키지 조립(생성 **전**) + F-E1 교체후보
│   │   ├── verification.py        # F-R7 생성 장소 존재 검증(생성 **후**)
│   │   ├── attribution.py         # 장소별 출처 표시(검증 **후**, 순수 함수)
│   │   ├── coverage.py            # 근거 완전성 % 계산(순수 함수, DB 모름)
│   │   ├── evaluation.py          # 검색 품질 평가셋+지표. 런타임 경로 아님(`scripts/rag_eval.py` 전용)
│   │   └── schema.py              # 팀원1↔팀원2 계약 — 위 파일들이 주고받는 타입 전부
│   │
│   └── shared/                    # 진짜 여러 도메인이 같이 쓰는 것만
│       ├── tour_api.py            # 공공API 클라이언트 (전 도메인 공용)
│       ├── llm/                   # Google Gemini (무료 티어)
│       │   ├── base.py            # LLMClient·EmbeddingClient 계약 (`docs/spec/prompt-spec.md` 0-1장)
│       │   ├── preamble.py        # SP-CORE 공통 시스템 프리앰블
│       │   ├── factory.py         # 환경변수(LLM_PROVIDER) 기반 프로바이더 선택 — 생성·임베딩 공용
│       │   ├── mock_provider.py   # LLM_PROVIDER=mock(기본값) — 실키 없이 개발
│       │   └── gemini_provider.py # 생성·임베딩 둘 다. 타임아웃 설정(TIMEOUT_GENERATION_SEC 등) 적용됨
│       ├── db.py                  # SQLAlchemy 엔진·세션 (repository 계층 대신)
│       ├── fetch_log.py           # API_FETCH_LOG 어댑터 — 공공API 원본 응답 보존
│       ├── evidence_schema.py     # 공통 Evidence 객체 (api-contract.md 0장)
│       └── exceptions.py
│
├── migrations/                    # Alembic. 컨테이너 기동 시 `alembic upgrade head`
├── scripts/                       # 수동 실행 확인용 (배치 아님) — 각 항목의 실측 근거는 functional-spec.md 해당 F-코드
│   ├── tour_api_smoke.py          # 공공API 연동 점검
│   ├── llm_smoke.py               # LLM 프로바이더 점검
│   ├── opportunity_score_smoke.py # F-O1
│   ├── theme_candidate_smoke.py   # F-O2
│   ├── dispersion_opportunity_smoke.py # F-O3
│   ├── opportunity_card_smoke.py  # F-O4
│   ├── notification_smoke.py      # F-O4 알림
│   ├── to_proposal_smoke.py       # TTJ024 카드→기획 변환
│   ├── hard_filter_smoke.py       # F-R3
│   ├── hybrid_search_smoke.py     # F-R4
│   ├── rerank_smoke.py            # F-R5
│   ├── evidence_smoke.py          # F-R6
│   ├── place_verification_smoke.py # F-R7
│   ├── place_attribution_smoke.py # F-R8
│   ├── photo_matching_smoke.py    # F-G3 사진
│   ├── lang_content_smoke.py      # F-G3 다국어
│   ├── evidence_coverage_smoke.py # F-R10
│   └── rag_eval.py                # F-R9 — 실행·스냅샷·베이스라인 대조
├── evals/
│   └── rag_eval_baseline.json     # F-R9 베이스라인 스냅샷 (커밋 대상)
├── .env.example
├── .python-version                # 3.14 — Dockerfile·실행과 항상 같이 바꾼다
├── Dockerfile
└── requirements.txt
```

## 구현 상태

위 트리는 **폴더 소유권 설계**를 보여주는 것이고, 파일이 있다고 다 구현된 건 아니다.

- **구현됨**: `auth/`·`regions/`·`metrics/`·`places/`·`jobs/`·`trends/`·`opportunities/`·`rag/`(전 파일)·`shared/`(전 파일) — 팀원1 소유는 전부 끝났다.
- **구현됨 (팀원2)**: `proposals/`(생성·저장·편집·이력·복원·품질) · `documents/`(문서 3종·일정표·홍보물, 규칙 기반) · `observability/`(LLM 실행 로그). 상세 남은 일은 `checklist-team2.md`.

진행 상태의 원본은 `checklist-team1.md`·`checklist-team2.md` 0장. 언제 무엇이 구현됐는지는 `docs/change-log.md`.

## 설계 이유

- **도메인 최상위 분리 = 담당자별 폴더 소유.** 팀원1은 `trends/`, `opportunities/`, `rag/`, 팀원2는 `proposals/`, `documents/`만 건드림. "두 명이 따로 개발"이라는 팀 구조에 맞춰 git 충돌을 코드 레벨에서 줄이는 게 목적.
- **`rag/`는 독립 모듈.** 팀원1이 만들고 팀원2가 쓰지만 어느 한쪽 소유로 보기엔 비중이 크다. `evidence.py`(생성 전 근거 조립)·`verification.py`(생성 후 장소 검증)·`attribution.py`(검증 후 출처 표시)·`coverage.py`(근거 완전성 %)가 두 사람 사이 계약 지점 — 팀원2는 이 파일들의 함수 시그니처와 `schema.py` 타입만 알면 내부 구현(임베딩·벡터DB·리랭킹)은 몰라도 된다. **파일이 나뉜 이유는 호출 시점이 전부 다르고 의존이 한쪽(표시→검증→조립)으로만 흐르기 때문이다.**
- **`auth/`는 도메인이자 횡단 관심사.** 엔드포인트가 있으니 도메인 폴더로 두되, `deps.py`의 `CurrentUser`·`CurrentAdmin`은 전 도메인이 쓴다. 팀원2는 `deps.py`만 알면 되고 나머지 파일은 안 봐도 된다 — `rag/evidence.py`와 같은 구조다.
- **수집 모듈(`regions/`·`metrics/`·`places/`)은 라우터가 없어도 도메인 폴더다.** 공공API 적재는 화면이 아니라 **테이블 단위**로 나뉘고, `collect_*.py`는 `python -m app.{도메인}.collect_*`로 돌리는 배치 진입점이다. `shared/`에 두지 않는 이유는 도메인 지식(지표 해석·명칭 매칭 규칙)이 들어 있기 때문이다 — `shared/`엔 호출기(`tour_api.py`)와 로그 어댑터(`fetch_log.py`)까지만 둔다.
- **전처리도 같은 자리에 둔다.** `places/dedupe.py`는 API를 부르지 않지만 `collect_*.py`와 같은 배치 진입점이고 같은 테이블을 다룬다. 판정 로직(`matching.py`)은 진입점과 분리한다 — 수집기도 같은 판정기를 써야 매칭 기준이 두 벌로 갈리지 않는다.
- **`repository.py` 없음.** 도메인별 `models.py`에 SQLAlchemy 모델을 두고 `service.py`가 직접 조회한다. 저장소 계층을 한 겹 더 두면 이 규모에서는 코드만 늘어난다. `shared/db.py`가 세션·엔진을 준다.
- **`shared/`엔 진짜 범용 것만.** 공공API 클라이언트, LLM 추상화, 공통 Evidence 스키마, 예외. 도메인 로직은 못 들어온다 — 여기 도메인 로직이 섞이기 시작하면 잘못된 신호.
- **폴더명 = `docs/spec/api-contract.md` 섹션명과 1:1.** `/api/trends` ↔ `trends/`, `/api/proposals` ↔ `proposals/` — 문서와 코드가 어긋나지 않게.

## 라우터 등록 (`main.py`)

등록된 라우터: `auth`·`org`·`regions`·`trends`·`opportunities`·`places`·`proposals`·`documents`(`/api/proposals` 아래)·`observability`(`/api/llm`). 아래는 핵심만 발췌한 것이고 실제 목록은 `app/main.py`가 정본이다.

```python
from fastapi import FastAPI
from app.auth.router import auth_router, org_router
from app.regions.router import regions_router
from app.trends.router import trends_router
from app.opportunities.router import opportunities_router
from app.proposals.router import proposals_router
from app.documents.router import documents_router

app = FastAPI()
app.include_router(auth_router, prefix="/api/auth")
app.include_router(org_router, prefix="/api/org")
app.include_router(regions_router, prefix="/api/regions", tags=["regions"])
app.include_router(trends_router, prefix="/api/trends", tags=["trends"])
app.include_router(opportunities_router, prefix="/api/opportunities", tags=["opportunities"])
app.include_router(proposals_router, prefix="/api/proposals", tags=["proposals"])
app.include_router(documents_router, prefix="/api/proposals", tags=["documents"])
```

> `documents/` 엔드포인트의 프리픽스가 `/api/documents`가 아니라 `/api/proposals`가 될 예정인 것은
> 오타가 아니다. 결과물 생성 엔드포인트는 `GET /api/proposals/{id}/document`,
> `POST /api/proposals/{id}/promo` 형태라 경로상 기획(proposal)에 속한다(`api-contract.md` 3장).
> **폴더는 담당자별로 나누되 URL은 계약을 따른다** — `/api/documents/*`라는 경로는 존재하지 않는다.

## 참고

- `.claude/skills/fastapi-backend-build/SKILL.md`에 동일 구조 반영 — `backend-developer` 에이전트가 이 구조로 코드를 만든다.
