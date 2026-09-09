# 백엔드 폴더 구조 (`apps/api/`)

> 팀원1(선제형/데이터·RAG축) · 팀원2(요청형/생성형AI·문서화축) 병행 개발을 전제로 설계.
> 도메인별 최상위 분리 = 담당자별 폴더 소유 → 동시 수정 충돌 최소화.
> 폴더명은 `docs/spec/api-contract.md`의 섹션 구성과 1:1 대응.
> 근거: `docs/requirements.md` TTJ001~071, 2장 팀 역할 분담.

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
│   │   └── service.py             # MetricSnapshot → API 응답 정규화 + 최신성 점수 (TTJ014).
│   │                               # + latest_snapshot()·national_values() (2026-08-27 TTJ019 착수 시
│   │                               #   trends/service.py 에서 이동 — trends·opportunities 공용 조회)
│   │
│   ├── places/                    # 팀원1 — 장소 수집·전처리 (TTJ009~011,013,030,055)
│   │   ├── models.py              # PLACE, PLACE_HUB, PLACE_RELATION, PLACE_THEME, PLACE_MEDIA, PLACE_MATCH_LOG
│   │   ├── naming.py              # 명칭 정규화 — A1 과 ID 가 조인되지 않는 API 가 절반이다
│   │   ├── matching.py            # 이름으로 PLACE 를 찾는 4단계 판정기 (TTJ013) — 좌표는 기록·거부만
│   │   │                           # + usable_coords() (TTJ030) — A1 원본 오류 좌표 배제 판정
│   │   ├── completeness.py        # TTJ030 — data_completeness 계산식(순수 함수, DB 모름)
│   │   ├── compute_completeness.py # 배치 진입점 `python -m app.places.compute_completeness` (TTJ030)
│   │   ├── collect_places.py      # A1·A4·A5
│   │   ├── collect_themes.py      # A6·A7·A8·A11·A16 — 테마 태그
│   │   ├── collect_media.py       # A9·A12·A10 — 사진·수상작·다국어
│   │   ├── dedupe.py              # TTJ013 배치 — PLACE 병합 + 미매칭 FK 재매칭
│   │   ├── media_relevance.py     # TTJ055 — 사진 관련성 판정(F-G3, 순수 함수, DB 모름)
│   │   ├── media_matching.py      # TTJ055 — 사진 후보 조회. **팀원2(코스 편집·홍보물) 진입점**
│   │   └── verify_media.py        # 배치 진입점 `python -m app.places.verify_media` (TTJ055)
│   │
│   ├── jobs/                      # 팀원1 — 수집 작업 스케줄링 (TTJ016)
│   │   ├── models.py              # JOB_RUN — job(=collect_*.run() 1회) 단위 실행 이력
│   │   └── collect.py             # `python -m app.jobs.collect` — cron 03:00 진입점.
│   │                               # 6개 수집기 + derive_metrics 를 주기별로 순서대로 호출
│   │
│   ├── trends/                    # 팀원1 — 대시보드/비교지역 (TTJ017·18 완료 2026-08-24)
│   │   ├── router.py              # GET /api/trends?regionCode=
│   │   ├── service.py             # metrics/service.py::to_api_metric() 재사용, base_date 내림차순으로 "최신" 선택
│   │   └── schema.py
│   │
│   ├── opportunities/             # 팀원1 — 기회시그널/기회카드/알림 (TTJ019~025)
│   │   ├── models.py              # OPPORTUNITY_CARD, OPPORTUNITY_PLACE (TTJ022, 2026-08-28)
│   │   ├── scoring.py             # F-O1 점수식 — DB 를 모르는 순수 함수 (TTJ019, 2026-08-27)
│   │   ├── themes.py              # F-O2 테마 후보 선정(순수) + LLM 프롬프트 조립·근거 검증 (TTJ020, 2026-08-27)
│   │   ├── distribution.py        # F-O3 방문 분산 후보 선정 — DB 를 모르는 순수 함수, LLM 미사용 (TTJ021, 2026-08-27)
│   │   ├── cards.py               # F-O4 카드 조립 — DB 를 모르는 순수 함수(dedup_key·reason·
│   │   │                          # role 분배·재알림 판정). LLM `pitch` 는 인용 안 함 (TTJ022, 2026-08-28)
│   │   ├── service.py             # MetricSnapshot 조회→scoring.py(TTJ019) + PLACE_THEME 집계→
│   │   │                          # themes.py→LLM 호출(TTJ020) + PLACE_HUB·PLACE_RELATION 조회→
│   │   │                          # distribution.py(TTJ021) + generate_cards()(F-O1 게이트→
│   │   │                          # cards.py 조립→OPPORTUNITY_CARD/PLACE upsert+스테일 삭제, TTJ022
│   │   │                          # → 같은 트랜잭션에서 notifications.py 이어받아 NOTIFICATION 적재,
│   │   │                          # TTJ025) + mark_card_read()(POST /{id}/read, TTJ025)
│   │   ├── notifications.py       # F-O4 알림 판정 — DB 를 모르는 순수 함수(사유 분류·dedup_key,
│   │   │                          # cards.py 의 renotify 판정을 이어받음) (TTJ025, 2026-08-29)
│   │   ├── router.py              # GET /api/opportunities(TTJ023) + POST /{id}/read(TTJ025, 2026-08-29)
│   │   └── schema.py              # OpportunityCardOut/OpportunityPlaceOut/NotificationOut (TTJ023·025)
│   │
│   ├── proposals/                 # 팀원2 — 자연어파싱/조건구조화/3안생성/코스편집 (TTJ034~049)
│   │   ├── router.py
│   │   ├── service.py
│   │   └── schema.py
│   │
│   ├── documents/                 # 팀원2 — 기획서/보고서/홍보카피/PDF (TTJ050~057)
│   │   ├── router.py
│   │   ├── service.py
│   │   └── schema.py
│   │
│   ├── rag/                       # 팀원1 구축 / 팀원2 소비 — 별도 엔드포인트 없음, 내부 모듈
│   │   ├── chunking.py            # TTJ026 완료(2026-09-01) — 순수 함수(chunk_text 등), DB 모름
│   │   ├── models.py              # PLACE_CHUNK (TTJ026) · RERANK_LOG (TTJ030)
│   │   ├── collect_chunks.py      # 배치 진입점 `python -m app.rag.collect_chunks` (TTJ026)
│   │   ├── embedding.py           # TTJ027 완료(2026-09-01) — 순수 함수(needs_embedding·batched), DB 모름
│   │   ├── collect_embeddings.py  # 배치 진입점 `python -m app.rag.collect_embeddings` (TTJ027)
│   │   ├── search.py              # TTJ028·029·030 완료 — F-R3 필터 + F-R4 하이브리드검색 + F-R5 리랭킹 진입점(DB·로그)
│   │   ├── rerank.py              # TTJ030 완료(2026-09-02) — F-R5 4항목 가중합(순수 함수, DB 모름)
│   │   ├── evidence.py            # TTJ031 완료(2026-09-02) — F-R6 근거패키지 조립(생성 **전**) + F-E1 교체후보
│   │   ├── verification.py        # TTJ032 완료(2026-09-03) — F-R7 생성 장소 존재 검증(생성 **후**)
│   │   ├── attribution.py         # TTJ033 완료(2026-09-03) — 장소별 출처 표시(검증 **후**, 순수 함수)
│   │   ├── evaluation.py          # TTJ061 완료(2026-09-04) — 검색 품질 평가셋+지표. 런타임 경로 아님
│   │   └── schema.py              # 팀원1↔팀원2 계약 — 위 세 파일이 주고받는 타입 전부
│   │
│   └── shared/                    # 진짜 여러 도메인이 같이 쓰는 것만
│       ├── tour_api.py            # 공공API 클라이언트 (전 도메인 공용)
│       ├── llm/                   # 2026-08-18 확정: Google Gemini (무료 티어)
│       │   ├── base.py            # LLMClient 계약 (`docs/spec/prompt-spec.md` 0-1장)
│       │   ├── preamble.py        # SP-CORE 공통 시스템 프리앰블
│       │   ├── factory.py         # 환경변수(LLM_PROVIDER) 기반 프로바이더 선택
│       │   ├── mock_provider.py   # LLM_PROVIDER=mock(기본값) — 실키 없이 개발
│       │   └── gemini_provider.py
│       ├── db.py                  # SQLAlchemy 엔진·세션 (repository 계층 대신)
│       ├── fetch_log.py           # API_FETCH_LOG 어댑터 — 공공API 원본 응답 보존
│       ├── evidence_schema.py     # 공통 Evidence 객체 (api-contract.md 0장)
│       └── exceptions.py
│
├── migrations/                    # Alembic. 컨테이너 기동 시 `alembic upgrade head`
├── scripts/                       # 수동 실행 확인용 (배치 아님)
│   ├── tour_api_smoke.py          # 공공API 연동 점검
│   ├── llm_smoke.py               # LLM 프로바이더 점검
│   ├── opportunity_score_smoke.py # F-O1 점수 재현성·경계값·분포 실측 검증 (TTJ019, 2026-08-27)
│   ├── theme_candidate_smoke.py   # F-O2 완료기준·게이팅·재현성·LLM 근거검증 실측 (TTJ020, 2026-08-27)
│   ├── dispersion_opportunity_smoke.py # F-O3 재현성·게이팅·완료기준(중심·연관 표시) 실측 (TTJ021, 2026-08-27)
│   ├── opportunity_card_smoke.py  # F-O4 게이트·근거범위·재현성·재알림·역할분배·스테일삭제 실측 (TTJ022, 2026-08-28)
│   ├── notification_smoke.py      # 알림 생성·중복방지·읽음처리·HTTP 계층 실측 (TTJ025, 2026-08-29)
│   └── hard_filter_smoke.py       # F-R3 필수 필터 위반 0건·SQL EXISTS 컴파일 실측 (TTJ028, 2026-09-01)
├── .env.example
├── .python-version                # 3.14 — Dockerfile·실행과 항상 같이 바꾼다
├── Dockerfile
└── requirements.txt
```

> **빈 파일이 많다 [2026-09-01 갱신, TTJ028 반영].**
> 위 트리는 **폴더 소유권 설계**를 보여주는 것이고 구현 상태와는 다르다.
> 지금 내용이 있는 것은 `auth/` · `regions/` · `metrics/` · `places/` · `jobs/` · `trends/`(TTJ017·18) ·
> **`opportunities/{models,scoring,themes,distribution,cards,notifications,service,router,schema}.py`**
> (TTJ019~025, 2026-08-27~2026-09-01, TTJ024 포함) ·
> `shared/`(`rag/evidence.py`·`schema.py` 포함) ·
> **`rag/{chunking,models,collect_chunks,embedding,collect_embeddings,search,rerank,evidence,verification}.py`**
> (TTJ026~032, 2026-09-01~03 — `rag/`는 이제 TTJ033만 남았다)까지고, **`proposals/` ·
> `documents/` 전 파일은 아직이다.** 파일을 미리 만들어 둔 것은 담당 경계를 먼저
> 못박기 위해서지 구현됐다는 뜻이 아니다.
> TTJ022로 `OPPORTUNITY_CARD`/`OPPORTUNITY_PLACE` 테이블·`generate_cards()` 배치 함수가 생겼고,
> TTJ025(2026-08-29)가 `NOTIFICATION` 테이블과 `POST /{id}/read`를 더했다 — 알림 적재는 `generate_cards()`와
> 같은 트랜잭션이라 별도 호출 지점이 없다. TTJ024(2026-09-01)가 `POST /{id}/to-proposal`을 더해
> `opportunities` 엔드포인트 3개가 전부 등록됐다 — `POST /api/proposals`의 `sourceCardId` 수신은
> 여전히 팀원2 몫. `app.jobs.collect` 스케줄러 등록은 아직(그 모듈 "하지 않는 것" 절 참고) — 지금은
> `python -c "..."` 또는 `scripts/{opportunity_card_smoke,notification_smoke,to_proposal_smoke,
> hard_filter_smoke,hybrid_search_smoke}.py`로만 실행된다. **`rag/search.py`는 F-R3 필수(hard) 필터 +
> F-R4 하이브리드 검색까지 구현했다(TTJ029, 2026-09-01)** — `apply_hard_filters()`(실행 없이 필터가
> 걸린 `Select`만 반환)를 `hybrid_search(db, EvidenceRequest) -> list[SearchMatch]`가 그대로 이어받아
> 키워드(FTS)·벡터(pgvector HNSW) 정렬 조건만 얹고 RRF로 결합, `PLACE_RELATION` 중심·연관 가산점을
> 더한다.
> **[2026-09-02, TTJ030 반영] F-R5 리랭킹까지 구현됐다** — `rag/rerank.py`(순수 함수, 4항목 가중합)
> + `rag/search.py::rerank(db, request, matches) -> list[RerankedMatch]`(DB 조회·정렬·`RERANK_LOG`
> 기록). `rag/models.py`에 `RerankLog` 추가(마이그레이션 16번째), `places/{completeness,
> compute_completeness}.py` 신설(`PLACE.data_completeness`가 그동안 전량 NULL이었다 — F-R5가 그
> 값을 가중합 입력으로 요구해 계산식을 이번에 처음 정의했다).
> **[2026-09-02, TTJ031 반영] `rag/evidence.py` 본체가 구현됐다 — P6 파이프라인 전 구간(F-R3→F-R4
> →F-R5→F-R6)이 이어졌다.** `build_evidence_package(db, EvidenceRequest) -> EvidencePackage |
> EvidenceUnavailable` · `get_replacement_candidates(...)`(F-E1/TTJ045 몫도 같은 파일이라 함께).
> **새 테이블·마이그레이션 없고 `rag/schema.py`(팀원1↔팀원2 계약)도 안 바꿨다** — 필요한 값은
> 전부 기존 필드 안에서 풀었다. `rag/search.py`는 두 가지만 바뀌었다: `_log_row`·`_weights`를
> 공개(`build_rerank_log_row`·`rerank_weights`)로 바꿔 `evidence.py`가 같은 모양의 로그 행을 조립할
> 수 있게 했고, `apply_hard_filters()`에 `excludePlaceIds` SQL 배제를 더했다(F-E1이 성립하려면
> 제외 장소가 top-K 자리를 먼저 차지하면 안 된다 — 기본값이 빈 목록이라 TTJ028 동작은 불변).
> **`RERANK_LOG` 커밋 책임을 «`evidence.py`가 독립 세션에서 즉시 커밋»으로 확정**했다(TTJ030이
> 남긴 결정 사항 — `data-model.md` RERANK_LOG절 참고). 이로써 **`proposals/`(팀원2)가 mock 없이
> 실데이터로 붙는다** — `proposals/service.py::get_evidence_package`가 호출부 수정 0줄로 동작함을
> 실측 확인. 검증은 `scripts/evidence_smoke.py`.
> **[2026-09-03, TTJ032 반영] `rag/verification.py` 신설 — F-R7 생성 장소 존재 검증.**
> `verify_generated_places(db, [GeneratedPlaceRef...], request=, package=) ->
> PlaceVerificationResult`. **`evidence.py`가 아니라 별도 파일로 뒀다** — 의존이 한쪽으로만
> 흐르고(검증→조립), 호출 시점이 반대다(생성 **전** ↔ **후**). re-export로 한 파일처럼
> 보이게 하면 순환 import를 규칙으로 아슬아슬하게 피하는 구조가 된다. 팀원2의 표면은 두 모듈
> 합쳐 함수 셋(`build_evidence_package`·`get_replacement_candidates`·`verify_generated_places`).
> **새 테이블·마이그레이션 없다** — `LLM_RUN_LOG`(F-R7 3단계가 요구)는 TTJ064 소유라 만들지
> 않았고, 대신 `PlaceVerificationResult.log_payload()`가 그 테이블 jsonb에 그대로 넣을 모양을
> 돌려준다(영속화는 호출부 책임 — TTJ030이 `RERANK_LOG`를 넘긴 방식과 같다).
> `rag/schema.py`는 F-R7 타입 5종을 **추가**만 했다(기존 정의 불변).
>
> **[2026-09-03, TTJ033 반영] `rag/attribution.py` 신설 — 장소별 출처 표시. P6 마지막 항목.**
> `attribute_places(result, package, request=) -> PlaceAttributionResult`. **DB를 모르는 순수
> 함수만** 있다(`metrics/derive.py`·`opportunities/scoring.py`·`places/completeness.py`·
> `rag/rerank.py`와 같은 분리) — 필요한 값이 이미 `EvidencePlace`·`PlaceVerdict` 안에 전부
> 있어 조회할 것이 없었다. **또 파일을 나눈 기준은 TTJ032가 세운 것 그대로다** — 이 모듈은
> `verification.py`·`evidence.py`의 결과를 읽기만 하고 어느 쪽도 이 모듈을 부르지 않으며,
> 호출 시점이 셋 다 다르다(생성 **전** 조립 → 생성 **후** 검증 → 검증 **후** 표시).
> 출력 형태는 `screen-design.md` M1(근거 상세 모달)의 여섯 줄과 1:1이다. **새 테이블·
> 마이그레이션 없고 아무것도 저장하지 않는다**(`log_payload()`로 TTJ064에 넘긴다).
> `rag/schema.py`는 TTJ033 타입 6종을 **추가**만 했다(기존 정의 불변).
> `rag/evidence.py`는 두 가지: `_api_category`→`api_category` 공개, 그리고
> `get_replacement_candidates`에서 «유형+제외목록»만 받는
> `get_replacement_candidates_by_category`를 갈라냈다 — F-R7 4단계가 **존재하지 않는 장소**를
> 대체하므로 유형을 얻을 `PLACE` 행이 없기 때문이다. 기존 시그니처·동작은 불변
> (`evidence_smoke.py` 재실행으로 회귀 없음 확인). 검증은 `scripts/place_verification_smoke.py`.
> 남은 미구현은 **`proposals/` · `documents/` 전 파일(팀원2)과 `rag/`의 TTJ033**이다.
> 진행 상태의 원본은 `checklist-team1.md` 0장 · `checklist-team2.md` 0장.
>
> **[2026-09-04, TTJ061 반영] `rag/evaluation.py` 신설 — 검색 품질 평가셋+지표.**
> `evaluate(db, questions, k_values)`. **런타임 경로가 아니다** — 어떤 라우터·서비스도
> 이 모듈을 부르지 않고, 진입점은 `scripts/rag_eval.py` 하나뿐이다. `rag/` 안에 둔 이유는
> 측정 대상(`search`·`rerank`)의 내부 타입(`SearchMatch`·`RerankedMatch`·`RerankComponents`)을
> 직접 읽어야 해서다 — `scripts/`에 두면 그 타입 의존이 스크립트로 새어 나간다.
> 새 테이블·마이그레이션 없고 **`RERANK_LOG`에 쓰지 않는다**(`persist_log=False`) — 평가
> 실행이 프로덕션 감사 로그를 오염시키지 않게. 회차 간 비교의 기록 매체는
> `apps/api/evals/rag_eval_baseline.json`(커밋 대상)이다. 근거와 첫 측정값은
> `functional-spec.md` F-R9.
>
> **[2026-09-10, P9 반영] `rag/coverage.py` 신설 — 근거 완전성 % 계산.**
> `compute_evidence_coverage(items) -> EvidenceCoverage`. `rag/attribution.py`와
> 같은 자리(DB를 모르는 순수 함수)에 뒀다 — 프론트가 하던 계산(`evidenceCoverage.ts`)을
> 서버로 옮기되, 팀원2 계약 타입(`CourseItem`)을 직접 참조하지 않도록 최소 입력
> 타입(`CourseItemEvidenceStatus`)을 새로 뒀다. **새 테이블·마이그레이션 없고
> 아무것도 저장하지 않는다** — 문서 생성 시점에 값을 고정 저장하는 건 호출부
> (`proposals/`·`documents/`, 팀원2) 몫이다. `rag/schema.py`는 타입 2종을
> **추가**만 했다(기존 정의 불변). 검증은 `scripts/evidence_coverage_smoke.py`
> (순수 함수라 DB 불필요). 근거는 `functional-spec.md` F-R10.

## 설계 이유

- **도메인 최상위 분리 = 담당자별 폴더 소유.** 팀원1은 `trends/`, `opportunities/`, `rag/`, 팀원2는 `proposals/`, `documents/`만 건드림. "두 명이 따로 개발"이라는 팀 구조에 맞춰 git 충돌을 코드 레벨에서 줄이는 게 목적.
- **`rag/`는 독립 모듈.** 팀원1이 만들고 팀원2가 쓰지만 어느 한쪽 소유로 보기엔 비중이 큼(TTJ026~033, 6개 항목). `evidence.py`(생성 전 근거 조립)·`verification.py`(생성 후 장소 검증)·`attribution.py`(검증 후 출처 표시)가 두 사람 사이 계약 지점 — 팀원2는 이 세 파일의 함수 시그니처와 `schema.py` 타입만 알면 내부 구현(임베딩·벡터DB·리랭킹)은 몰라도 됨. **파일이 셋인 이유는 호출 시점이 전부 다르고 의존이 한쪽(표시→검증→조립)으로만 흐르기 때문**이다(TTJ032 판단 1 · TTJ033 판단 1).
- **`auth/`는 도메인이자 횡단 관심사.** 엔드포인트가 있으니 도메인 폴더로 두되, `deps.py`의 `CurrentUser`·`CurrentAdmin`은 전 도메인이 쓴다. **팀원2는 `deps.py`만 알면 되고 나머지 파일은 안 봐도 된다** — `rag/evidence.py`와 같은 구조다.
- **수집 모듈(`regions/`·`metrics/`·`places/`)은 라우터가 없어도 도메인 폴더다** *(2026-08-18 추가 — 실제 구현을 문서에 반영)*.
  공공API 적재는 화면이 아니라 **테이블 단위**로 나뉘고, `collect_*.py`는 `python -m app.{도메인}.collect_*`로
  돌리는 배치 진입점이다. `shared/`에 두지 않는 이유는 도메인 지식(지표 해석·명칭 매칭 규칙)이 들어 있기 때문이다 —
  `shared/`엔 호출기(`tour_api.py`)와 로그 어댑터(`fetch_log.py`)까지만 둔다.
- **전처리(P4)도 같은 자리에 둔다** *(2026-08-19 추가)*. `places/dedupe.py`는 API를 부르지 않지만
  `collect_*.py`와 같은 배치 진입점이고 같은 테이블을 다룬다. **판정 로직(`matching.py`)은 진입점과
  분리한다** — 수집기(`collect_*.py`)도 앞으로 같은 판정기를 써야 매칭 기준이 두 벌로 갈리지 않는다.
- **`repository.py` 없음.** 도메인별 `models.py`에 SQLAlchemy 모델을 두고 `service.py`가 직접 조회한다. 저장소 계층을 한 겹 더 두면 이 규모에서는 코드만 늘어난다. `shared/db.py`가 세션·엔진을 준다 (2026-08-14 확정).
- **`shared/`엔 진짜 범용 것만.** 공공API 클라이언트, LLM 추상화, 공통 Evidence 스키마, 예외. 도메인 로직은 못 들어옴 — 여기 도메인 로직이 섞이기 시작하면 잘못된 신호.
- **폴더명 = `docs/spec/api-contract.md` 섹션명과 1:1.** `/api/trends` ↔ `trends/`, `/api/proposals` ↔ `proposals/` — 문서와 코드가 어긋나지 않게.

## 라우터 등록 (`main.py`) — **최종 형태**

> **지금 `main.py`에 실제로 등록된 것은 `auth_router` · `org_router` · `regions_router` ·
> `trends_router` · `opportunities_router` 다섯이다** [2026-08-28, TTJ023]. 아래 2개
> (`proposals`·`documents`)는 `router.py`가 빈 파일이라 import하면 그 자리에서 기동이
> 실패한다. **각 도메인을 구현하는 사람이 자기 줄을 추가한다.** 그때 `regions_router`
> (`prefix="/api/regions"`)·`trends_router`(`prefix="/api/trends"`)·`opportunities_router`
> (`prefix="/api/opportunities"`)와 `GET /api/health`도 이미 등록돼 있다는 것을 알고 있으면 된다.

```python
from fastapi import FastAPI
from app.auth.router import auth_router, org_router   # /api/auth/*, /api/org/*
from app.regions.router import regions_router
from app.trends.router import trends_router            # 실제 구현 — 변수명은 router 가 아니라 도메인명_router
from app.opportunities.router import opportunities_router  # 실제 구현 (TTJ023, 2026-08-28)
from app.proposals.router import router as proposals_router
from app.documents.router import router as documents_router

app = FastAPI()
app.include_router(auth_router, prefix="/api/auth")
app.include_router(org_router, prefix="/api/org")
app.include_router(regions_router, prefix="/api/regions", tags=["regions"])
app.include_router(trends_router, prefix="/api/trends", tags=["trends"])
app.include_router(opportunities_router, prefix="/api/opportunities", tags=["opportunities"])
app.include_router(proposals_router, prefix="/api/proposals", tags=["proposals"])
app.include_router(documents_router, prefix="/api/proposals", tags=["documents"])
```

> **`documents_router`의 프리픽스가 `/api/proposals`인 것은 오타가 아니다.** 결과물 생성 엔드포인트는
> `GET /api/proposals/{id}/document`, `POST /api/proposals/{id}/promo` 형태라 경로상 기획(proposal)에 속한다
> (`api-contract.md` 3장). **폴더는 담당자별로 나누되 URL은 계약을 따른다** — `/api/documents/*` 라는 경로는 존재하지 않는다.

## 참고

- `.claude/skills/fastapi-backend-build/SKILL.md`에 동일 구조 반영 완료 (최종 동기화 2026-08-19) — `backend-developer` 에이전트가 이 구조로 코드를 만든다.
