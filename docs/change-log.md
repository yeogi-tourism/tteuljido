# 뜰지도 변경 이력

> **이 파일은 세션 시작 시 필수로 읽는 파일이 아니다.** `CLAUDE.md`가
> 핵심 원칙만 담게 되면서(2026-09-03), 과거 판단의 "왜"를 찾아볼 때만
> 참고하는 아카이브로 옮겼다 — 특정 결정을 되돌리려 할 때, 또는 특정
> TTJ/날짜의 근거를 확인할 때 grep으로 찾아 쓴다.
>
> **새 항목 추가 규칙(`CLAUDE.md`에서 이전됨, 그대로 유지):** 작업이
> 한 단락 끝날 때마다 여기에 한 줄 추가한다. **사유 칸이 핵심이다** —
> "무엇을"이 아니라 **"왜"**를 적는다. 근거 없는 결론은 다음 세션이
> 모르고 되돌린다. 상세 절차는 `/handoff`.

## 2026-08-07

### 초기 구성(에이전트 3종+스킬 4종+오케스트레이터)

- **대상:** 전체
- **사유:** 과제7 웹 개발 착수

### product-planner 에이전트 + service-planning 스킬 추가

- **대상:** agents/product-planner.md, skills/service-planning/
- **사유:** 기획 담당 부재 — 개발과 별도로 기획/차별화/심사기준 대조 역할 필요

### 백엔드/프론트 폴더 구조를 도메인별(팀원1: trends/opportunities/rag, 팀원2: proposals/documents) 최상위 분리로 변경

- **대상:** skills/{fastapi-backend-build,nextjs-frontend-build,integration-qa}/, agents/{qa-inspector,frontend-developer}.md, docs/spec/{backend-structure,frontend-structure}.md
- **사유:** 팀원 2명이 각자 병행 개발 — 담당자별 폴더 소유로 동시 수정 충돌 최소화

---

## 2026-08-17

### 공공API 활용매뉴얼 16종 확보·반영, `API_REGISTRY` 실측 경로 채움

- **대상:** apps/api/app/shared/tour_api.py, docs/spec/external-api-spec.md, docs/reference/tourapi-guides/
- **사유:** 승인 후 공식 명세 확보 — A5가 아니라 A3가 병목임이 드러남

### 지역코드를 법정동 시군구 5자리로 전면 전환(곡성 `38/7`→`46720`, 춘천 `32/1`→`51110`)

- **대상:** docs/spec/{data-model,api-contract}.md, apps/api/(models·schema·seeds), apps/web/(types·regionContext)
- **사유:** A1 v4.4에서 구 코드표가 삭제됐고 A2·A3·A4·A5·A13~15가 신코드만 받는다 — F-O1 입력 4개가 전부 이 7종에서 나옴

### 공공API 첫 연동 점검 완료 — Decoding 키 확정, 매뉴얼 미확정 6건 실측 확정

- **대상:** docs/spec/{external-api-spec,data-model}.md, apps/api/scripts/tour_api_smoke.py
- **사유:** 실측으로 매뉴얼 오기 2건 발견(A13 파라미터명, A5 대분류값) — 가정대로 갔으면 조용히 틀렸을 것

---

## 2026-08-18

### `REGION` 시드 방식을 xlsx 파싱 → `ldongCode2` API 실시간 호출로 변경

- **대상:** docs/checklist-team1.md, docs/spec/external-api-spec.md, docs/team-conventions.md
- **사유:** 공모전 설명회에서 "맞춤형 다운로드 데이터는 OpenAPI 활용 인정 안 함" 명시 — 아직 미구현이라 선제적으로 방향만 수정

### P2 지역 마스터 구현 완료(`REGION`/`REGION_ALIAS`, `GET /api/regions`) — 광주·전남이 `전남광주통합특별시`(코드 `12`)로 통합된 사실 발견, 곡성 데모 코드 `46720`→`12720` 정정

- **대상:** apps/api/app/regions/, apps/api/app/seeds.py, docs/spec/data-model.md
- **사유:** xlsx v1.0(전국 시도 스냅샷)조차 이 개편 이전 값이라 대조 자료로도 못 믿는다 — 실시간 호출 전환(직전 항목)이 이 사실을 잡아냈다

### LLM 프로바이더를 Google Gemini로 확정, `shared/llm/` 구현 완료

- **대상:** apps/api/app/shared/llm/, apps/api/app/config.py, docs/spec/deployment-spec.md
- **사유:** 무료 티어로 팀원2 LLM 호출 병목을 P3 완료 전에 미리 해소. SDK가 학습 시점 지식과 달라 공식 문서 4곳 실측 후 확정

### P3 착수 — TTJ006(A2 방문자수 수집) 완료

- **대상:** apps/api/app/shared/fetch_log.py, apps/api/app/metrics/
- **사유:** A2가 A1과 같은 법정동 코드 체계인지 재확인 필요 — 서비스가 달라도 코드 체계 동일성은 매번 확인 대상. 발행 지연 ~1개월도 실측 확인

### TTJ008(A3 집중률 30일 예측 수집) 완료

- **대상:** apps/api/app/metrics/collect_concentration.py, apps/api/app/config.py
- **사유:** 응답이 지역이 아니라 관광지 단위(춘천 60곳×27일)임을 실측 확인 — `METRIC_SNAPSHOT`은 평균으로 축약, 원본은 `API_FETCH_LOG` 보존

### TTJ007(A13·A14·A15 관광 수요 지표) 완료

- **대상:** apps/api/app/metrics/collect_demand.py, docs/spec/data-model.md
- **사유:** "전체" 코드가 이미 계산된 합성치임을 실측 확인 — 가중합산 불필요. A13 첫 오퍼레이션은 신·구 행정구역이 동시에 잡히는 등 정합성이 낮음(매뉴얼에 없는 정보)

### TTJ009(A1·A4·A5 중심·연관 관광지) 완료 — `PLACE`·`PLACE_HUB`·`PLACE_RELATION` 신설

- **대상:** apps/api/app/places/, docs/spec/data-model.md
- **사유:** A4를 `PLACE_HUB`로 분리 — 곡성은 A4가 0건이라 A4만으로 "중심"을 정의하면 소규모 지역 연관관계가 사라진다. A1↔A4·A5 명칭 매칭률 25%가 상한임을 실측, `place_id` FK를 nullable로. 상세: `data-model.md` PLACE_HUB절

---

## 2026-08-19

### TTJ010(A6·A7·A8·A11·A16 테마 관광정보) 완료

- **대상:** apps/api/app/places/{models,collect_themes}.py, docs/spec/data-model.md
- **사유:** A7(고캠핑)의 `contentId`는 같은 필드명이지만 다른 ID 공간(3,090건 전량 미매칭). A8은 지역이 2글자 약칭이라 별칭 없이 매칭 0/144. 대상 지역 두루누비 코스 0건이라 A7·A8·A11은 전국 적재로 결정. 상세: `data-model.md`

### TTJ011(A9·A12·A10 사진·다국어) 완료 — P3 공공API 수집 전체 종료

- **대상:** apps/api/app/places/{models,naming,collect_media}.py, docs/spec/external-api-spec.md
- **사유:** A10 `contentId`가 국문과 같은 체계라던 기존 문서가 틀렸다(교집합 0, 자기 대조군으로 확인) — 영문 제목 괄호 안 국문명으로 대체 매칭. A9는 목록과 검색이 다른 집합(목록만 받으면 95% 손실). 상세: `external-api-spec.md`

### P4 착수 — TTJ013(관광지 중복 제거) 완료 — `PLACE_MATCH_LOG` 신설, 4단계 판정기+배치

- **대상:** apps/api/app/places/{matching,dedupe,models}.py, docs/spec/data-model.md
- **사유:** 실제 대상은 `PLACE` 자체 중복(2쌍)이 아니라 P3가 남긴 미매칭 FK 9,867건 — TTJ009의 "25% 상한"은 절반만 맞았다(표기 차이가 커버리지 차이의 상당 부분). 좌표는 매칭 근거로 못 쓴다(0.8m도 남남, 4km도 동일 장소 사례). 상세: `data-model.md`

### 하네스 점검·동기화 — 깨진 스킬 참조 제거, 프로젝트 트리 최신화

- **대상:** .claude/agents/*.md, .claude/skills/fastapi-backend-build/SKILL.md, docs/spec/backend-structure.md
- **사유:** 사용자 지적 — 트리거 안 되는 스킬 참조는 조용한 실패라 알아채기 어렵다

### 설계 정본 10개를 `docs/spec/`으로 이동

- **대상:** docs/spec/, 참조 파일 전부
- **사유:** 문서가 평평하게 쌓여 스펙과 상태 파일 구분이 안 됨. 체크리스트류는 경로 안정성 위해 이동 안 함

### 문서 최신성 감사 — 13개 문서 + 코드 주석 7곳 정정

- **대상:** docs/spec/*.md, docs/*.md, apps/api/app/{auth/security,shared/llm/*}.py
- **사유:** 오래된 문서=틀린 지시. 존재하지 않는 `SESSION_SECRET`·`TOUR_API_MOCK` 스위치가 실재하는 것처럼 적혀 있었고, 이미 제거된 [체험 계정] 버튼을 만들라고 지시하고 있었다 — 판단 기준은 "미구현이냐"가 아니라 "사실과 다르냐"

---

## 2026-08-20

### TTJ015(파생지표 계산) 완료

- **대상:** apps/api/app/metrics/{derive,derive_metrics,models}.py, docs/spec/{functional-spec,data-model}.md
- **사유:** F-D4 계산식 5개 중 3개가 실측과 어긋남(상세: F-D4). 증감률 검증 중 2026년 행정구역 개편이 전년 동월 비교를 조용히 끊는 걸 발견 — 곡성처럼 뒷자리가 우연히 보존된 사례로 일반화하면 광양·고흥 같은 반례를 놓친다(상세: `data-model.md`)

---

## 2026-08-24

### TTJ014(결측값·최신성 처리) 완료 — P4 결측 3유형 정리

- **대상:** apps/api/app/regions/{models,legacy_codes,seed_legacy_codes}.py, apps/api/app/metrics/backfill_legacy_visitor.py, docs/spec/functional-spec.md(F-D3-2)
- **사유:** 행정구역 개편 중 전남+광주 통합(27곳)만 이름 기반 대응표로 복구 가능, 화성·인천 재획정(8곳)은 구조적으로 불가능 — 옛 코드 원본이 `API_FETCH_LOG.raw_response`에 남아 있어 재수집 없이 backfill. 상세: F-D3-2

### TTJ016(수집 작업 스케줄링) 완료 — P4 전체 종료

- **대상:** apps/api/app/jobs/{models,collect}.py, docs/spec/functional-spec.md(F-D5)
- **사유:** 수집기 절반은 "이미 수집됨" 스킵이 없어 매일 돌리면 한도만 태움 — job 단위 주기 게이팅으로 해결. 착수 전 `derive_theme_fit` 중복 누적 버그(706행)부터 수정. 상세: F-D5

### P5 착수 — TTJ017(지역 현황 대시보드) 완료

- **대상:** apps/api/app/trends/{router,service,schema}.py
- **사유:** `to_api_metric()` 재사용 확인. 예측형 지표(`concentration_risk`)의 "최신" 판정은 `target_date`(미래일 수 있음)가 아니라 `base_date` 기준이어야 함을 발견

### TTJ018(비교 지역 분석) 완료

- **대상:** apps/api/app/trends/{service,schema,router}.py
- **사유:** min-max 정규화 붕괴가 비교 화면에서 재현(중위권 3곳이 거의 겹침) — `diversity_gap`도 반대쪽 끝에서 같은 패턴. `concentration_risk`는 전국 표본이 1곳뿐이라 `hi<=lo` 분기로 값과 무관하게 항상 50.0. 정규화 방식 자체는 TTJ019 몫으로 넘김

---

## 2026-08-27

### 정규화 방식을 min-max → 백분위 순위(percentile rank)로 전환 확정

- **대상:** apps/api/app/metrics/{derive,derive_metrics}.py, apps/api/app/trends/service.py, docs/spec/functional-spec.md(10장)
- **사유:** TTJ015·018이 쌓은 실측 근거(A15 극단 이상치가 정규화 범위를 독점)로 확정. 저장값(F-O1 입력)과 비교 화면 표시값 둘 다 같은 함수로 통일. 상세: F-D4

### TTJ019(기회 시그널 산출, F-O1) 완료

- **대상:** apps/api/app/opportunities/{scoring,service}.py
- **사유:** `concentration_risk`는 계산 가능할 때만 포함하고 아니면 재정규화(전국 표본 1곳이라 항상 제외됨을 실측). `fetch_failed` 차단 조건이 파생 계층에선 결코 발생하지 않는 죽은 코드임을 확인해 `status != "ok"` 전체로 재정의. 상세: F-O1

### TTJ020(상품 테마 후보 추론, F-O2) 완료 — LLM 도메인 코드 첫 실사용

- **대상:** apps/api/app/opportunities/{themes,service}.py, docs/spec/prompt-spec.md(PRM-09)
- **사유:** LLM 응답 근거 검증에 JSON Schema `enum` 제약을 1차 방어선으로 사용(자유 텍스트 대신 evidence 이름 집합 자체가 스키마). 곡성은 테마 3개가 `PLACE_THEME` 자체가 0건이라 후보가 구조적으로 최대 2개. 상세: F-O2

### TTJ021(방문 분산 기회, F-O3) 완료

- **대상:** apps/api/app/opportunities/{distribution,service}.py
- **사유:** 원문의 "장소 단위 집중률"이 데이터에 없어 지역 단위 절대값 게이팅 + `PLACE_HUB`/`PLACE_RELATION` 대체 신호로 재설계. A4·A5가 같은 Tmap POI 코드 공간임을 실측 발견(25% 매칭 상한이 여기 적용 안 됨). 상세: F-O3

---

## 2026-08-28

### TTJ022(기회 카드 생성, F-O4) 완료 — 신규 테이블(`OPPORTUNITY_CARD`/`OPPORTUNITY_PLACE`)

- **대상:** apps/api/app/opportunities/{models,cards,service}.py
- **사유:** F-O1 임계치가 카드 개별 항목이 아니라 카드 생성 자체의 게이트임을 확정 — 실측으로 곡성(58.7<60)이 카드 0장을 실제로 시연. `reason`은 LLM `pitch`를 인용하지 않는 설계를 실키 전량 실패 상황에서 증명. 상세: F-O4

### TTJ023(기회 카드 목록/필터) 완료

- **대상:** apps/api/app/opportunities/{router,schema,service}.py
- **사유:** `regionCode`를 `trends`와 달리 목록 필터로 재해석(없는 지역코드도 404 아닌 빈 배열). `sortBy` 파라미터를 정본에 없던 것으로 추가. 상세: F-O4

---

## 2026-08-29

### TTJ025(신규 기회 알림) 완료 — `NOTIFICATION` 테이블 신설

- **대상:** apps/api/app/opportunities/{models,notifications,service,router}.py
- **사유:** 알림 생성을 카드 생성과 같은 트랜잭션에 묶음(별도 트랜잭션이면 재알림 유실 위험). 재알림 시 `read_at`을 되돌려야 함을 실측으로 발견. 검증 스크립트 자체의 초기화 로직 누락 버그도 잡음. 상세: F-O4

---

## 2026-09-01

### TTJ024(아이디어로 상품 만들기, 팀원1 몫) 완료 — P5 팀원1 몫 전부 종료

- **대상:** apps/api/app/opportunities/{router,service,schema}.py
- **사유:** 근거 장소를 `mustInclude`로 강제하지 않기로 결정(코스 길이 초과+매칭률 낮아 F-R3 완료 기준을 못 지킴) — 근거 유지는 `sourceCardId`(FK)로. `POST /api/proposals`의 수신 형식은 팀원2 확인 필요로 문서에만 명시. 상세: F-O4

### P6 착수 — TTJ026(관광정보 청킹) 완료 (브랜치 `feat/p6-ttj026-chunking`, 이후 P5 병합분 위로 rebase) — `app/rag/{chunking,models,collect_chunks}.py` 신규. `PLACE_CHUNK` 신규 테이블(`CREATE EXTENSION vector` 첫 활성화). 춘천·곡성 435곳 전량 검증(소개문 436청크+테마 158청크=594청크)

- **대상:** apps/api/app/rag/{chunking,models,collect_chunks}.py, apps/api/app/config.py, apps/api/migrations/{env.py,versions/20260901_0200_*}, docs/spec/{functional-spec,data-model,backend-structure}.md, docs/checklist-team1.md
- **사유:** F-R1이 가리키는 소개문 데이터가 실측 전엔 한 번도 수집된 적이 없었다(`detailCommon2` 미호출) — 이번에 처음 호출해 채웠다. 테마 상세도 A6·A11은 서술형 필드 자체가 없어 억지로 지어내지 않고 최소 문장으로만 처리했다. 문단 구분 없는 텍스트는 강제로 300~600자에 맞추지 않고 그대로 1청크로 두는 규칙을 우선했다. 상세 판단·실측 수치: `functional-spec.md` F-R1.

### TTJ027(벡터 임베딩 생성) 완료 — P6 계속 (브랜치 `feat/p6-ttj026-chunking`) — `app/rag/{embedding,collect_embeddings}.py` 신규, `EmbeddingClient` 프로토콜 추가. `place_chunk.embedding`을 `vector(768)`로 확정 + HNSW 인덱스. 594청크 전량 실키 임베딩 검증

- **대상:** apps/api/app/rag/{embedding,collect_embeddings,collect_chunks,models}.py, apps/api/app/shared/llm/{base,mock_provider,gemini_provider,factory}.py, apps/api/app/config.py, apps/api/migrations/versions/20260901_0300_*, docs/spec/{functional-spec,data-model}.md, docs/checklist-team1.md
- **사유:** 임베딩 모델은 `gemini-embedding-2`(3072차원→768 축소, 실측 확정). 문자열 리스트를 그대로 넘기면 텍스트별 벡터가 아니라 뭉친 벡터 1개가 오는 SDK 함정을 실측으로 잡았다(`types.Content`로 감싸야 함) — 몰랐으면 594청크가 조용히 1개짜리로 뭉개졌을 것. `content_hash`가 즉시 덮어써져 변경 감지가 안 되는 문제라 `embedded_content_hash` 스냅샷 컬럼을 별도로 뒀다. 상세: F-R2.

### TTJ028(메타데이터 필터 검색, F-R3) 완료 — P6 계속 (브랜치 `feat/p6-ttj026-chunking`) — `app/rag/search.py` 신규. `apply_hard_filters(db, EvidenceRequest) -> Select` + `filter_chunks()`. `scripts/hard_filter_smoke.py` 신규

- **대상:** apps/api/app/rag/search.py, apps/api/scripts/hard_filter_smoke.py, docs/spec/{functional-spec,data-model,backend-structure}.md, docs/checklist-team1.md
- **사유:** 반려동물·무장애 필터를 청크의 `theme` 컬럼으로 걸면 검증된 장소의 소개문 청크까지 잘못 걸러진다는 게 핵심 발견 — `PLACE_THEME`에 대한 EXISTS 서브쿼리로 장소 단위 판정을 모든 청크에 균일 적용했다. `Select`를 실행 안 하고 반환하는 이유는 TTJ029가 그 위에 순위 조건을 SQL 레벨로 이어 걸어야 해서다. 상세: F-R3.

### TTJ029(하이브리드 검색, F-R4) 완료 — P6은 TTJ030부터 계속 (브랜치 `feat/p6-ttj026-chunking`) — `search.py`에 `hybrid_search()` 추가(RRF). `config.py`에 `RRF_K`·`HYBRID_SEARCH_TOP_K` 등 신설. `scripts/hybrid_search_smoke.py` 신규

- **대상:** apps/api/app/rag/search.py, apps/api/app/config.py, apps/api/scripts/hybrid_search_smoke.py, docs/spec/{functional-spec,data-model,backend-structure}.md, docs/checklist-team1.md
- **사유:** 한국어 FTS(`simple` 토크나이저)가 조사 결합 질의에서 구조적으로 0건이 되는 걸 실측으로 확인(`'반려동물과'`≠`'반려동물'`) — 형태소 분석기 도입은 스코프 밖이라 RRF 결합으로 흡수(벡터 채널이 채움). 관계 가산점은 여러 중심에 걸려도 합산하지 않고 최선 하나만 반영(순위 조작 방지). 상세: F-R4.

---

## 2026-09-02

### TTJ030(검색 결과 리랭킹, F-R5) 완료 — P6은 TTJ031만 남음 (브랜치 `feat/p6-ttj026-chunking`) — `app/rag/rerank.py` 신규(순수함수) + `search.py::rerank()`. `RERANK_LOG` 신설(테이블 21개). `places/{completeness,compute_completeness}.py` 신규(`data_completeness` 전량 NULL이던 것 발견·적재)

- **대상:** apps/api/app/rag/{rerank,search,models}.py, apps/api/app/places/{completeness,compute_completeness,matching,models}.py, apps/api/app/config.py, apps/api/migrations/versions/20260902_1745_*, apps/api/scripts/rerank_smoke.py, docs/spec/{functional-spec,data-model,backend-structure}.md, docs/checklist-team1.md
- **사유:** F-R5 4항목 중 `theme_fit`을 지역 단위 지표(F-D4)로 그대로 쓰면 같은 지역 후보 전원이 같은 값이라 가중치가 죽는다 — 장소 단위(검증된 테마 태그 종류 수)로 새로 정의했다. `EvidenceRequest.categories`(계약 어휘)와 `PLACE.category`(저장값)가 다른 어휘임을 실측으로 발견(대응표 없인 0건 매칭). 좌표 오류 장소(남중국해 좌표 실측 발견) 배제 로직(`usable_coords()`)도 추가. 상세: F-R5, `data-model.md` RERANK_LOG절.

### TTJ031(LLM 컨텍스트 구성, F-R6 근거 패키지 조립) 완료 — P6 파이프라인 전 구간 연결 (브랜치 `feat/p6-ttj026-chunking`) — `app/rag/evidence.py`(`build_evidence_package`·`get_replacement_candidates`). `rag/schema.py`는 안 바꿈

- **대상:** apps/api/app/rag/{evidence,search}.py, apps/api/app/config.py, apps/api/scripts/evidence_smoke.py, docs/spec/{functional-spec,data-model,backend-structure}.md, docs/checklist-team1.md
- **사유:** `RERANK_LOG` 커밋을 호출부(팀원2)에 맡기지 않고 독립 세션에서 즉시 커밋하기로 함 — 팀원2 호출부가 실제로 아무것도 커밋 안 하는 걸 확인했기 때문. `PLACE.content_type_id`(원본 보존 컬럼)로 계약의 7종 카테고리를 복원(4종 저장값 역매핑은 불가능). 좌표 없는 장소는 패키지에서 제외(계약이 float 필수라 null 표현 불가). 팀원2 진입점에 mock 대신 실구현을 물려 호출부 수정 0줄로 동작 확인. 상세: F-R6.

---

## 2026-09-03

### TTJ032(생성 장소 존재 검증, F-R7) 완료 — P6은 TTJ033만 남음 (브랜치 `feat/p6-ttj026-chunking`) — `app/rag/verification.py` 신규. `scripts/place_verification_smoke.py` 신규

- **대상:** apps/api/app/rag/{verification,schema,evidence}.py, apps/api/scripts/place_verification_smoke.py, docs/spec/{functional-spec,data-model,backend-structure}.md, docs/checklist-team1.md
- **사유:** F-R7 존재 판정 범위를 원문보다 양쪽으로 넓혔다 — `merged_from_ids`(병합 이력)도 봐야 실재 장소를 오검출 안 하고, 반대로 명칭 매칭은 요청 지역 안으로 좁혀야 타 지역 동명 장소를 "찾았다"고 오통과시키지 않는다. 이 과정에서 🚨 **TTJ013 회귀(재수집이 병합을 되돌림)를 발견** — `places/` 소유라 미수정, `data-model.md`에 기록. 상세: F-R7.

### TTJ033(장소별 출처 표시) 완료 — 🎉 P6(RAG 검색) 전체 종료 (브랜치 `feat/p6-ttj026-chunking`) — `app/rag/attribution.py` 신규. `scripts/place_attribution_smoke.py` 신규

- **대상:** apps/api/app/rag/{attribution,schema}.py, apps/api/scripts/place_attribution_smoke.py, docs/spec/functional-spec.md(F-R8 신설), docs/checklist-team1.md
- **사유:** `replaced` 항목(존재하지 않아 대체된 장소)의 추천 이유를 원래 LLM이 말한 장소 근거로 만들면 "존재하지 않는 장소의 근거"가 실재 장소 이유로 둔갑하는 함정을 발견·차단(`selection="system_replaced"`로 감추지 않고 표시). TTJ032가 찾은 TTJ013 회귀를 "같은 이름·다른 contentId"로 실제 재현, `duplicateNames`로 드러내는 쪽 택함(임의 병합 안 함). 상세: F-R8.

### `app/rag/` 6개 파일 코드 주석 실무 스타일로 정리 — 모듈 docstring 624→105줄

- **대상:** apps/api/app/rag/{search,evidence,rerank,verification,attribution,chunking}.py, docs/spec/functional-spec.md(F-R1), docs/checklist-team1.md, CLAUDE.md
- **사유:** 서술형 주석 대부분이 정본 문서(F-R1~F-R8)와 중복이었음을 확인해 역할 분리(코드=1~3줄, 문서=근거). 반환 문자열(`RERANK_LOG.reasons`에 실제 저장되는 문구)을 주석인 줄 알고 지울 뻔한 걸 AST 비교로 잡음 — 이후 이 프로젝트의 주석 정리 규칙이 됨.

---

## 2026-09-04

### `app/rag/` 주석 2차 압축 + CLAUDE.md/체크리스트 하네스 전면 재구성 — 변경 이력을 이 파일(`change-log.md`)로 분리

- **대상:** apps/api/app/rag/*.py, CLAUDE.md, docs/change-log.md(신규), docs/checklist-team1.md
- **사유:** CLAUDE.md 763줄(130KB)이 매 세션 로드 부담이라 변경 이력 41행을 분리, Agent 위임 원칙 신설 계기(서브에이전트 토큰 소진 97% 경고). sonnet으로 바꿔도 토큰 수 자체는 안 줄고 계정 한도 소진 무게만 다르다는 걸 실측으로 확인(성급한 기대가 틀렸음).

### P7 착수 — TTJ055(관광사진 후보 매칭, F-G3) 완료 (브랜치 `feat/p7-ttj055-photo-matching`) — `app/places/{media_relevance,media_matching,verify_media}.py` 신규. `scripts/photo_matching_smoke.py` 신규

- **대상:** apps/api/app/places/{media_relevance,media_matching,verify_media}.py, apps/api/scripts/photo_matching_smoke.py, docs/spec/{functional-spec,data-model,backend-structure}.md, docs/checklist-team1.md
- **사유:** F-G3 "관련성 확인" 기준을 이번에 처음 정의 — 제목/촬영지 경로+이름 정확일치+지역 일치 3조건 전부일 때만 true(자동 선택은 사람이 안 보고 나가는 경로라 불확실 허용 안 함). TTJ013 병합 회귀가 `PLACE_MEDIA` FK에서도 재현됨을 발견(재수집이 링크를 되돌림, 142건 차이) — 저장은 하되 조회는 재판정하는 구조로 우회. 상세: F-G3.

### TTJ056(공식 다국어 정보 매칭, F-G3) 완료 (브랜치 `feat/p7-ttj056-lang-matching`, TTJ055 브랜치 위 스택) — `app/places/lang_content.py` 신규. `scripts/lang_content_smoke.py` 신규

- **대상:** apps/api/app/places/{lang_content,media_matching}.py, apps/api/scripts/lang_content_smoke.py, docs/spec/functional-spec.md(F-G3 다국어 절), docs/checklist-team1.md
- **사유:** 실제 수집된 다국어는 "en"(A10) 하나뿐임을 실측 확인 — 그 외 언어는 항상 미제공. TTJ055 판정 로직 그대로 재사용, 반환 shape만 목록→단일값으로 새로 설계(번역은 후보가 아니라 그대로 쓰는 값이라). 같은 TTJ013 회귀가 다국어에서도 재현(32 vs 35건 차이). 상세: F-G3 다국어 절.

### TTJ061(RAG 검색 품질 평가) 완료 — 🎉 P7(TTJ055·056·061) 전체 종료 (브랜치 `feat/p7-ttj061-rag-eval`) — `app/rag/evaluation.py`+`scripts/rag_eval.py`+`apps/api/evals/rag_eval_baseline.json`. 새 테이블 없음, 런타임 경로 아님

- **대상:** apps/api/app/rag/evaluation.py, apps/api/scripts/rag_eval.py, apps/api/evals/rag_eval_baseline.json, docs/spec/functional-spec.md(F-R9 신설), docs/checklist-team1.md
- **사유:** 정답을 사람이 안 고르고 `PLACE_THEME.verified=true`에서 파생 — 데이터 늘면 정답도 같이 는다. 키워드(FTS) 채널이 21문항 중 19문항 0건(AND 결합 문제, TTJ029가 예상 못한 부분), 정답을 맞혀도 그 테마 근거를 못 물고 오는 문제(`evidenceThemeHit`) 발견 — TTJ062·063 튜닝 대상으로 남김. 베이스라인: rerank P@5 0.575. 상세: F-R9.

---

## 2026-09-07

### 프론트 실제 API 연결 — auth·org·regions·trends·opportunities (브랜치 `feat/web-real-api-integration`, 프론트 전용) — 타입 재작성, `/dashboard`(S2)·S3·기회 카드·홈 알림을 실응답으로 교체, 광주+전남 지도 병합

- **대상:** apps/web/types/{trends,opportunities,evidence}.ts, apps/web/lib/{trendMetrics,opportunityCard,koreaProvinces}.ts, apps/web/lib/api/*.ts, apps/web/app/dashboard/page.tsx, apps/web/components/dashboard/*.tsx, docs/frontend-progress.md
- **사유:** `USE_MOCK=false` 켜는 순간 타입 불일치로 화면이 에러 없이 깨지는 상태였음(응답 shape과 프론트 타입이 처음부터 안 맞았음, `concentrationRisk` 등) — 타입 재작성 + Evidence 뱃지 복원. 24/24 실측 통과, mock 경로 8/8도 안 깨졌음을 확인. 상세: `frontend-progress.md`.

---

## 2026-09-10

### P9 — "근거 완전성 % 서버 이관" 완료 (브랜치 `feat/p9-evidence-coverage`, PR #38) — `app/rag/coverage.py` 신규(`compute_evidence_coverage()`, 순수 함수). `rag/schema.py`에 타입 2종 추가

- **대상:** apps/api/app/rag/{coverage,schema}.py, apps/api/scripts/evidence_coverage_smoke.py, docs/spec/functional-spec.md(F-R10 신설), docs/checklist-team1.md
- **사유:** `CourseItem`(팀원2 계약)을 직접 안 받고 최소 입력 타입만 받게 설계 — 팀원2 스키마 변경에 안 얽히게. 저장은 안 함(TTJ031·032·033과 같은 원칙, 문서 생성 시점 고정은 호출부 책임). 남은 건 팀원2가 `proposals/`·`documents/`에 연결 + 프론트 `evidenceCoverage.ts` 제거(이슈 #11에 인계). 상세: F-R10.

### TTJ066(응답시간 기준) 완료 (브랜치 `feat/p8-ttj066-response-time`, PR #40) — 대시보드·RAG 검색 실측, `gemini_provider.py`에 타임아웃 추가

- **대상:** apps/api/app/config.py, apps/api/app/shared/llm/gemini_provider.py, docs/spec/functional-spec.md(F-Q4 구현 정정), docs/checklist-team1.md
- **사유:** 대시보드(0.002~0.054초)·RAG 검색(mock 0.05~0.10초, 실키 0.53~0.90초) 둘 다 이미 F-Q4 목표(2초/3초) 안이라 캐싱·K축소는 안 넣음. `gemini_provider.py`에 타임아웃이 아예 없던 걸 발견·추가(`TIMEOUT_GENERATION_SEC`·`EMBEDDING_TIMEOUT_SEC`). 팀원2 몫(상품생성·문서생성 응답시간)은 미착수.

### 세션 마무리 — PR #35·#38·#39·#40 전부 머지 확인, 체크리스트 0장 포인터 정정

- **대상:** docs/checklist-team1.md
- **사유:** 0장이 "PR 대기"로 남아있던 걸 실제 머지 상태로 정정. `apps/api/.env.example`은 `.env*` 패턴이라 Claude 세션 권한이 접근을 막아 TTJ066이 추가한 설정 두 줄을 못 넣었다(코드 기본값 있어 동작엔 지장 없음) — 사람이 직접 추가할 것.

### 문서 역할 재분리 — change-log/backend-structure/functional-spec 3종 압축(PR #41)

- **대상:** docs/change-log.md, docs/spec/{backend-structure,functional-spec}.md
- **사유:** 세 문서가 같은 판단 서사를 반복 서술하며 점점 길어지던 문제(change-log 159KB, functional-spec 180KB) — 실무 ADR/스펙/체인지로그 3분리 관례를 적용해 정본은 지금 사실만, 서사는 change-log 한 줄로 역할을 나눴다. 압축 전 spec 문서에 실측값이 실제로 다 옮겨져 있는지 grep으로 개별 확인 후 진행(정보 손실 없음), 설정값 상수는 config.py 소스와 재대조. `checklist-team1.md` 0장에도 같은 문제가 남아 있어 다음 정리 후보로 남김

---

## 2026-09-11

### 이슈 #18 실제 RAG·기회카드→상품 연결 완료 — 기획 생성은 `build_evidence_package()`→후보 3안 단일 Gemini 호출→PostgreSQL 저장, 기회카드 목록·읽음·전환은 프론트에서 실 API 고정

- **대상:** apps/api/app/proposals/{service,candidate_generation}.py, apps/web/lib/api/{proposals,opportunities}.ts, apps/web/app/proposals/, docs/frontend-progress.md
- **사유:** 운영 mock 분기와 데모 localStorage 초기화 UI를 제거했다. 429는 재호출하지 않고 `LLM_RATE_LIMITED`로 반환해 무료 티어 호출을 보호한다. 테스트 provider는 외부 호출 없는 단위·장애 검증에만 유지한다.

---

## 2026-09-12

### 실키 연동 실측 + P0 재점검 + stale 체크박스 2건 정정

- **대상:** docs/checklist-team1.md
- **사유:** 사용자가 채운 실키(TourAPI·Gemini)로 로컬 스택을 직접 띄워 GOKSEONG·CHUNCHEON 두 조직 로그인 포함 백엔드 8개 엔드포인트+프론트 빌드를 실측 통과시켰다. 이 과정에서 CHUNCHEON admin 로컬 비번이 유실 상태였던 걸 발견 — 시드가 멱등이라 새 `SEED_ADMIN_PASSWORD`가 기존 계정에 소급 적용 안 됨을 실측으로 확인, `admin123`으로 DB 직접 재설정(로컬 전용). 이어서 P0 4항목을 사용자와 재확인: 콘텐츠랩 가입·`COLLECT_TARGET_REGIONS` 확정은 완료로 반영, 운영계정 트래픽 증설·개발/운영키 분리는 "데모 범위가 애초에 2개 지역뿐이라 필요 자체가 없다"는 근거로 불필요 재분류(전국 확장 시 재검토 조건부). TTJ001 체크박스도 "백엔드 연결 대기"로 방치돼 있었으나 P9(PR #35)에서 이미 연결 끝난 stale 상태였음을 코드로 확인해 정정 — **체크리스트를 실제 작업 순서로 오인해 안 해도 될 일을 할 뻔한 사례**라 다음 세션은 P0/P9 재작업 불필요.

### `InMemoryQuotaTracker` → `DbQuotaTracker`(`API_FETCH_LOG` 집계) 교체 (브랜치 `fix/api-quota-db-persistence`) — `fetch_log.py`에 신규 클래스 추가, `TourApiClient()` 생성부 8곳(수집기 7개+`regions/seed.py`) 전환, `regions/seed.py`의 `fetch_provinces`·`fetch_sigungu`에 누락됐던 `record_fetch` 추가

- **대상:** apps/api/app/shared/{fetch_log,tour_api}.py, apps/api/app/{metrics/collect_{visitor,demand,concentration},places/collect_{places,media,themes},rag/collect_chunks,regions/seed}.py, apps/api/tests/shared/test_fetch_log_quota.py, docs/checklist-team1.md
- **사유:** 프로세스 재시작(크래시→도커 재기동 등)에 카운트가 0으로 리셋돼 정지선(800/1000)이 무력화되는 문제 — DB 집계로 바꾸면 재시작에도 유지된다. 구현체를 `tour_api.py`가 아니라 `fetch_log.py`에 둔 이유는 순환 import 회피. `record()`를 no-op으로 둔 이유는 `record_fetch()`가 이미 기록해서 중복 집계 방지. 재시도 단위 정밀 카운트는 포기(허용 범위는 정지선의 20% 마진). 로컬 PostgreSQL로 오늘/어제 구분·API별 합산·재시작 시뮬레이션 검증(5건 통과), 기존 회귀 테스트 69+6건도 안 깨짐 확인

### 실키로 수집 job 재실행 → `visitor_change_rate` 269개 지역 전체 `no_data` 발견·2025-08 백필로 복구

- **대상:** apps/api/app/metrics/collect_visitor.py(호출만, 코드 변경 없음), docs/spec/functional-spec.md(F-D3-2 참고 절 추가)
- **사유:** 기준월이 7월→8월로 넘어가며 "전년 동월(2025-08) 방문자수가 DB에 원래부터 없었다"는 게 드러남 — `collect_visitor`(F-D5)가 올해 쪽 날짜만 자동 전진시키고 작년 동월은 스케줄러가 절대 안 채우는 구조라, 지금까지는 초기 개발 테스트 때 우연히 남은 2025-07 3일치로 근근이 버텨온 것뿐이었다(코드 버그 아님, 이번 실행이 유발한 문제도 아님 — 시간이 지나 기준월이 바뀌면 언제든 터질 잠재 결함이었음). `collect_visitor.run(2025-08-01, 2025-08-31)` 수동 백필(공공API 재조회, 조작 아님) + `derive_metrics` 재계산으로 261/269 `ok` 복구(나머지 8곳은 인천·화성 재획정으로 원래 영구 매핑 불가, F-D3-2 유형1). **매달 반복될 패턴**이라 재발 시 대응 절차를 `functional-spec.md` F-D3-2에 남김 — 자동화는 아직 안 함.

### 지역 셀렉터에 검색 자동완성 추가

- **대상:** apps/web/components/ui/RegionSelector.tsx
- **사유:** 269개 지역을 네이티브 `<select>` 스크롤로 고르던 게 불편하다는 사용자 지적 — 검색 콤보박스(타이핑 시 시도·시군구 부분일치 필터, 방향키 이동, Enter 선택, Esc/바깥클릭 닫힘)로 교체. 헤더·지역비교·조건입력폼 등 4곳이 공유하는 컴포넌트라 한 파일 수정으로 전체 반영. 초성 검색은 안 넣음(라이브러리 없이 정확도 낮게 구현하느니 없는 게 나음). effect 안 동기 setState 린트 에러를 열기 버튼 클릭 핸들러로 옮겨 해결.

---

## 2026-09-13

### 이슈 #17·#18 실제 프론트 E2E 재검증 및 일정 배치 보강

- **대상:** apps/api/app/proposals/candidate_planning.py, apps/api/tests/proposals/test_candidate_generation.py, apps/web/lib/mocks/proposalDetail.ts
- **사유:** `origin/develop`을 반영한 로컬 스택에서 조건 파싱→실제 RAG 근거 패키지→Gemini 후보 3안→PostgreSQL 저장→후보 선택→새로고침·목록 복원을 브라우저로 통과했다. 음식 장소가 오후 슬롯을 초과하는 실데이터 조합을 발견해 제한 슬롯을 먼저 배정하고, 초과분은 RAG 패키지의 차순위 비음식 장소로 결정론적으로 보완하도록 수정했다(추가 LLM 호출 없음). 기회카드는 실데이터 점수 게이트로 현재 0건임을 API·화면 양쪽에서 확인했으며 mock 카드는 만들지 않았다.

---

## 2026-09-14

### LLM 모델을 `gemini-3.7-flash`→`gemini-3.5-flash-lite`로 전환 + 429 응답에 `retryAfterSec` 실측값 반영 (브랜치 `fix/llm-model-and-rate-limit-message`)

- **대상:** apps/api/app/config.py, apps/api/app/shared/llm/{base,gemini_provider}.py, apps/api/app/proposals/{service,candidate_generation}.py, apps/api/tests/proposals/test_parse_service.py, docs/spec/{prompt-spec,deployment-spec,api-contract}.md, CLAUDE.md
- **사유:** AI Studio `aistudio.google.com/rate-limit` 이 프로젝트 실측(사용자 제공): `gemini-3.7-flash` 무료 티어가 RPM 5·RPD 20인데 최근 28일 관측 최대 RPM 9·RPD 49로 둘 다 상시 초과 — 하루 한도 소진 시 당일 복구 불가. 모델 ID는 추측하지 않고 `ai.google.dev/gemini-api/docs/models`(및 `.md.txt` 원문, 모델별 개별 페이지) 3회 교차 조회로 `gemini-3.5-flash-lite` 존재·정확한 문자열을 확정(정확한 무료 티어 RPD 수치는 공식 문서에 없음 — AI Studio 대시보드 전용). `.env`가 이 워크트리에 없어 **실키 스모크는 못 함** — mock 프로바이더 배선·회귀 테스트로만 검증. 부수로 `LLMResult`에 `retry_after_sec` 필드가 애초에 없어(임베딩 쪽만 있었음) 429여도 항상 "잠시 후"로 뭉개지던 걸 발견 — `gemini_provider.py`가 이미 파싱해 두던 `_parse_retry_after_sec()`를 `generate()` 예외 경로에 연결하고, `proposals/service.py`(자연어 파싱)·`candidate_generation.py`(3안 생성) 두 429 발생 지점 모두에 `details={"retryAfterSec": N}`으로 반영(이슈 브리프는 전자만 지목했으나 후자도 같은 결함이라 함께 수정). `AppError.details`가 `_body()`에서 `error` 객체에 평탄하게 병합됨을 코드로 확인해 계약 문서엔 `error.retryAfterSec`(중첩 아님)로 정확히 표기.

### 기획 만들기 화면 — 지역·기간·테마·대상·장소·체크박스를 파싱 없이 상시 입력 가능한 폼으로, 자유텍스트는 `extraNote`(참고용 보조 서술)로 격하 (브랜치 `feat/proposal-new-ux-integration`, 병렬 서브에이전트 4개 결과를 손으로 통합)

- **대상:** apps/web/app/proposals/new/page.tsx, apps/web/components/proposals/ConditionForm.tsx, apps/web/types/proposalDetail.ts, apps/api/app/proposals/schema.py, apps/api/app/proposals/service.py(`_build_evidence_query`), apps/api/migrations/versions/20260914_1400_candidate_prompt_extranote.py, apps/api/tests/proposals/test_evidence_boundary.py, docs/spec/api-contract.md
- **사유:** 종전엔 "조건 분석"(LLM 파싱) 성공 전엔 기간·테마·대상 폼 자체가 안 보였고, 파싱 실패(429 등)하면 아무것도 못 채웠다 — 구조화 가능한 값은 LLM 없이도 바로 입력 가능하게 폼을 상시 노출하고, "조건 분석"은 비어 있는 필드만 채우는 편의 기능으로 낮췄다(`key` 리마운트 대신 render-time state 조정 패턴으로 병합 — 사용자가 이미 채운 값은 안 덮어씀). 자유텍스트는 구조화 필드로 못 담는 요청("수영장 있는 호텔" 등)을 위해 남기되, 파싱 여부와 무관하게 `Conditions.extraNote`로 항상 함께 전송해 상품 생성 프롬프트에 참고 정도로만 반영(강제 매칭 아님 — 지어낸 장소 금지 원칙 그대로). 지역 드롭다운 상시화 + 대상 나이대/동반유형 칩화는 이 작업 전 라운드에서 별도 서브에이전트가 만들었는데 base가 서로 달라 자동 병합이 안 돼(각각 develop 기준 worktree) 4개 결과물을 diff 직접 읽고 손으로 합쳤다. 브라우저 실측으로 "텍스트 전혀 안 쓰고 지역+기간만 채워 바로 생성"(`/api/proposals/parse` 호출 0회) 경로와 "직접 고른 테마가 재파싱에도 안 사라지는" 병합 동작을 둘 다 확인.

### 지도 클릭 시 헤더 지역이 안 바뀌는 버그 + 상품 생성 실패 시 입력값이 초기화되는 버그 수정

- **대상:** apps/web/components/dashboard/KoreaMap.tsx, apps/web/app/proposals/new/page.tsx
- **사유:** ①`KoreaMap`이 `router.push('/dashboard?area=...')`로만 이동시켰는데 `RegionProvider`는 `?area=` 쿼리를 최초 마운트 시 한 번만 읽는 구조(레이아웃 상주라 페이지 이동으론 안 바뀜) — 지도에서 다른 지역을 클릭해도 이전 지역이 계속 보였다. `setArea()`(이미 이 용도로 존재하던 context 함수)를 직접 호출하도록 수정, 아무도 안 읽던 `sessionStorage.setItem("tj:area", ...)` 죽은 코드도 제거. ②`if (creating) return <GeneratingScreen/>` 조건부 리턴이 폼 전체를 다른 트리로 갈아치워, 상품 생성 실패 후 되돌아오면 `ConditionForm`이 새로 마운트되며 로컬 state(기간·테마·대상 등 방금 입력한 값)가 전부 날아갔다 — 위 폼 상시노출 작업으로 사용자가 채우는 양이 늘면서 피해가 커져 같이 고침. `creating`이어도 폼을 언마운트하지 않고 `hidden` 속성으로만 가리도록 변경(React가 같은 트리 위치의 컴포넌트를 유지하므로 state 보존이 구조적으로 보장됨).

### 이슈 #19 코스 편집·추가 요청·재검증 실제 API 연결

- **대상:** apps/api/app/{places/router.py,proposals/course_editing.py}, apps/web/components/proposals/{CourseEditor,PlacePickerModal}.tsx, apps/web/lib/api/{places,proposals}.ts
- **사유:** 순서 변경·동일 유형 교체·추가·제외·우천 실내 대체·숙박 제외를 실제 `PLACE`·`PLACE_CHUNK`·`PLACE_THEME`와 버전 저장에 연결했다. 대체 후보는 팀원1의 `get_replacement_candidates()`를 재사용하되 유형·조건 요청에는 임베딩 질의를 만들지 않아 Gemini 호출을 0회로 유지한다. 편집마다 거리·충돌·테마를 서버에서 재검증하며 미해결 상태의 확정 요청은 서버도 거부한다.

---

## 2026-09-15

### 지역 비교(S3) "추가해도 결과 안 바뀌는" 버그 수정 + 파생지표 근거 문구를 개발자용 수식에서 사용자 문장으로 교체 (사용자=팀원1)

- **대상:** apps/web/components/dashboard/RegionCompare.tsx, apps/api/app/metrics/derive.py, apps/api/app/trends/service.py, docs/spec/functional-spec.md
- **사유:** ①`RegionCompare`가 비교 지역 칩을 추가해도 화면이 최초 로드 시점 결과만 계속 보여줬다 — `useAsync`가 "마운트 시점에 함수를 한 번만 캡처"하는 설계라(`lib/useAsync.ts`) `others`가 바뀌어도 재요청이 안 나갔다. 데이터를 불러오는 부분을 `key={codes.join(",")}`로 분리해 목록이 바뀔 때마다 리마운트하도록 수정(`TrendCards`가 이미 쓰는 패턴 재사용). "최대 3곳"이 기준 지역 포함이라는 것도 안 보여서 "두 개밖에 안 된다"는 혼란이 있었다 — 라벨을 "현재 지역 포함 최대 3곳"으로 명시. ②`visitor_change_rate`/`demand_score`/`diversity_gap`/`concentration_risk`의 `formula`(=근거 상세 모달의 "추천 이유")가 `(3,033,765.00 − 2,942,639.00)/2,942,639.00×100=3.10%` 같은 원본 수식 그대로였다 — 사용자가 처음 봤을 때 "개발자가 알아야 할 내용"이라고 지적, 계산 결과는 그대로 두고 설명 문장만 사람이 읽게 바꿨다(F-D4 완료조건은 "산출 근거 표시"지 "수식 그대로 노출"까지는 아니라고 판단 — `functional-spec.md` F-D4에 변경 근거 기록). 지역 비교의 `comparisonBasis`/`normalizationNote`도 같은 이유로 다시 씀. **DB에 이미 저장된 `METRIC_SNAPSHOT.formula`는 코드만 고쳐서는 안 바뀐다** — `docker compose exec api python -m app.metrics.derive_metrics`(공공API 재호출 없음, 저장된 원본 재계산만) 재실행해서 반영, 브라우저로 새 문구 확인 완료.

### 데이터 수집 범위에 서울 강남구(11680) 추가 — 춘천·곡성 2곳뿐이던 실사용 가능 지역을 3곳으로 확대 (사용자=팀원1)

- **대상:** apps/api/app/config.py(`COLLECT_TARGET_REGIONS` 기본값), apps/api/.env(`COLLECT_TARGET_REGIONS`, 세션 권한상 직접 못 건드려 사용자가 값 추가)
- **사유:** 공모전인데 데모 지역이 2곳뿐이면 인상이 안 좋다는 지적 — 전국 269개 확장은 RAG 임베딩 무료 티어가 병목이라(장소 수만큼 Gemini 임베딩 호출 필요, 분당 100건 한도) 마감(9/21) 리스크가 커서 보류하고, 시연 때 실제로 눌러볼 법한 지역부터 하나씩 늘리기로 했다. 강남구로 전체 파이프라인 실행: `collect_places`(A1 408건 반영, A4/A5), `collect_themes`(A6 무장애 74곳·A16 반려동물 2곳 매칭 — A7/A8/A11은 원래 전국 수집이라 재실행 불필요), `rag.collect_chunks`(487청크), `rag.collect_embeddings`(임베딩 429 쿼터에 걸려 백그라운드 재시도 루프로 7회 만에 완료, 총 소요 약 6분 — 실측: 청크 400여 개 규모 지역 하나 확장에 이 정도 걸린다). **새로 발견한 필수 단계 둘**: ① `compute_completeness`를 안 돌리면 새로 넣은 장소의 `data_completeness`가 전부 NULL이라 장소 검색(`search_place_options`가 이 컬럼을 필터로 씀)에서 전부 빠진다 — A1 수집 뒤 반드시 같이 돌릴 것. ② `is_place_collected()`(`app/metrics/service.py`)가 `COLLECT_TARGET_REGIONS` 화이트리스트로 지역을 한 번 더 걸러서, DB에 데이터가 다 있어도 이 목록에 없으면 "아직 수집 대상이 아니다"로 거부한다 — 설정 갱신 필수. `.env`는 Claude 세션 권한(Read/Edit 전부)이 막아서 사용자가 직접 값을 추가했고, **`docker compose restart`로는 `env_file` 재주입이 안 돼 `docker compose up -d --force-recreate api`가 필요했다**(재현 가능한 환경 문제로 기록). 브라우저 실측으로 강남구 장소 검색(고움·까폼·리애 등 실제 음식점/관광지) + 상품 3안 생성(`POST /api/proposals` 201)까지 전부 확인 — 단 "웰니스" 테마로 좁히면 강남구 매칭 부족으로 거부됨(정상 동작, 테마 없이는 통과). `data_completeness` 확인 중 발견: 콘텐츠ID 264570 "강남"(관광지, 압구정동)은 지역구와 이름이 같은 실재 공식 콘텐츠였다(버그 아님, DB 직접 대조로 확인).

### 테마 선택지를 "이 지역에서 실제 근거가 있는 것"만 보이게 + RAG 검색 top_k 30→60 + 대상(나이·동반유형) 필터는 유지 결정 (사용자=팀원1)

- **대상:** apps/api/app/places/router.py(신규 `GET /api/places/theme-availability`), apps/api/app/proposals/schema.py(`ThemeAvailability*`), apps/web/lib/api/places.ts, apps/web/components/proposals/ConditionForm.tsx, apps/api/app/config.py(`HYBRID_SEARCH_TOP_K`), apps/api/app/proposals/service.py(`build_evidence_request` limit)
- **사유:** 강남구+웰니스 조합이 "근거 장소 최소 7곳" 미달로 계속 실패하는 걸 사용자가 겪음 — 원인 진단: 무장애·반려동물(A6·A16)만 RAG에서 하드 필터고 웰니스·걷기·캠핑(A11·A7·A8)은 재랭킹 가중치(0.25)일 뿐이라, 데이터가 적은 지역+테마 조합은 사용자가 미리 알 방법이 없었다. **top_k(재순위 후보 풀)를 30→60으로 넓혀서 먼저 검증했는데 강남구 웰니스는 여전히 실패** — 문제가 탐색 폭이 아니라 그 지역에 진짜 데이터가 거의 없는 것(강남구 웰니스 실측 1곳)임을 실측으로 확인, top_k 확대만으론 해결 안 됨을 먼저 검증하고 다음 단계로 넘어갔다(그래도 top_k 60은 부작용 없어 유지 — Gemini 호출 횟수엔 영향 없음, 검색어 임베딩은 요청당 1회 그대로이고 늘어나는 건 이미 저장된 벡터에서 DB로 더 뽑아오는 것뿐). **대상(나이대·동반유형) 필터는 반대로 없애자는 논의도 나왔으나 유지로 결론** — 실패 원인이 아니었음(코드 확인: `EvidenceRequest`에 구조적 필드로 안 들어가고 검색 쿼리 텍스트에만 묻어 들어가 대상 자체가 실패를 일으키지 않는다). 진짜 손댄 건 **테마 발견성** — 새 엔드포인트로 지역별 실제 검증된 장소 수(`PLACE_THEME.verified=true` + `place_id` 연결된 것만, 최소 7곳 휴리스틱)를 노출해 "테마 추가" 드롭다운이 그 지역에서 실제로 될 것만 보여주게 했다(필수/제외 장소 검색과 같은 원칙 — 안 될 걸 아예 못 고르게). **부수 발견**: 걷기·캠핑(A8·A7)은 원본이 `PLACE`에 구조적으로 안 붙는 출처(고캠핑은 별도 ID 체계, 두루누비는 장소가 아니라 코스)라 **춘천·곡성·강남구 어디든 상시 0곳** — 지역 문제가 아니라 이 두 테마 자체가 지금 아키텍처에서 근거로 못 쓰인다는 구조적 문제, 별도 과제로 남김(팀원1 영역, `app/places/collect_themes.py`·`PlaceTheme` 모델 docstring에 이미 기록돼 있던 사실을 이번에 실사용으로 재확인). 브라우저 실측: 강남구 드롭다운엔 "무장애(74곳)"만, 춘천은 "반려동물(22곳)·무장애(112곳)"만 뜨는 것, 지역 바꾸면 재조회되는 것 확인. tsc/lint/build·pytest 100 passed 전부 통과.

### 배포 절차에 로컬 DB → EC2 pg_dump 이관 단계(6-1a) 추가 + 로컬 DB 백업 (사용자=팀원1)

- **대상:** docs/spec/deployment-spec.md(6-1, 6-1a), backup/db-2026-09-15.sql.gz(git 미추적), .gitignore(`/backup/`)
- **사유:** `deployment-spec.md` 6-1 기존 절차(⑬ 마이그레이션·시드 → ⑭ 수집 배치 실행)대로면 EC2가 로컬에서 이미 청킹·임베딩 끝낸 지역(춘천·곡성·강남구, 청크 1081개 전부 임베딩 완료 — 오늘 로컬 DB 실측 확인)까지 처음부터 재수집·재임베딩해 Gemini 무료 티어 할당량을 배포 시점에 한 번 더 통째로 소모하게 된다. 로컬 `pgdata`를 `pg_dump`→EC2 `psql` restore로 먼저 옮기고, 수집 배치는 로컬에 없는 신규 지역만 증분으로 돌리도록 절차를 바꿨다(`collect_embeddings.py`가 `content_hash` 기준으로 이미 된 청크는 건너뛰어 재실행해도 안전하다는 점을 근거로 확인). 아직 실제 EC2 프로비저닝 전이라 문서만 선반영 — 배포 착수 전에 반드시 이 순서(⑬→⑭ restore→⑮ 증분 수집)를 따를 것. 로컬 백업본(`backup/db-2026-09-15.sql.gz`, 17MB)은 실수 커밋 방지 위해 `.gitignore`에 `/backup/` 추가, git엔 안 올림.

---

## 2026-09-16

### 데이터 수집 범위에 부산 해운대구(26350)·서울 종로구(11110)·대구 중구(27110) 추가 — A1 일일 쿼터 소진으로 청킹·임베딩은 중단, 다음 세션에서 이어서 돌려야 함 (사용자=팀원1)

- **대상:** apps/api/app/config.py(`COLLECT_TARGET_REGIONS` 기본값, `51110,12720,11680,26350,11110,27110`), apps/api/.env(동일 키, 세션 권한상 직접 못 건드려 사용자가 값 추가 — 강남구 때와 동일)
- **사유:** 강남구에 이어 데모 지역을 3곳→6곳으로 늘리는 요청. `collect_places`(A1/A4/A5)·`collect_themes`(A6/A16, A7·A8·A11은 전국 수집이라 재실행 불필요)·`compute_completeness`까지는 세 지역 모두 정상 완료(해운대구 A1 194건, 종로구 A4 100건·A5 1476행, 중구 A4 100건·A5 384행 — 종로구·중구는 A1이 "오늘 이미 수집됨"으로 스킵됐는데 `compute_completeness`가 "569행 동일"로 보고한 걸 보면 이 두 지역은 오늘 세션 이전에 이미 A1이 한 번 돌아 있었던 상태였다, 버그 아님). 문제는 그다음 `rag.collect_chunks --regions 26350,11110,27110`(대상 896곳) — 138건째쯤에서 `QuotaExceededError: A1 오늘 예산 소진 (800/1000, 정지선 80%)`로 중단. 강남구 확장 때는 청크 수집까지 하루 안에 끝났는데(487청크, A1 소모가 그만큼 적었음), 이번엔 신규 지역 3곳(896곳, 강남구 확장 때의 거의 2배)을 한 번에 돌려 A1 콜이 chunk당 1회(`detailCommon2`)씩 나가는 구조라 하루 한도(1000, 정지선 800)를 다 못 채웠다. **현재 상태(실측, `place_chunk` 지역별 카운트)**: 해운대구 0청크(전혀 시작 못 함, 대상 목록에서 알파벳/코드 순으로 밀려 있었던 걸로 추정), 종로구 124청크, 중구 14청크 — 세 지역 다 미완. **`rag.collect_embeddings`는 아예 시작도 못 함.** A1 쿼터는 "내일까지 복구되지 않는다"(당일 자정 리셋으로 추정, 정확한 리셋 시각은 미확인) — 오늘은 여기서 중단하고 다음 세션에서 `docker compose exec api python -m app.rag.collect_chunks --regions 26350,11110,27110`부터 이어서 돌릴 것(이미 있는 청크는 건너뛰는 구조라 재실행 안전 — `collect_embeddings.py`와 동일한 `content_hash` 스킵 패턴인지는 다음 세션에서 `collect_chunks.py` 재확인 필요). **교훈**: 신규 지역을 한 번에 여러 곳 묶어서 청킹하면 A1 하루 한도에 걸릴 수 있다 — 강남구처럼 지역 하나씩 순차로 돌리거나, 하루 예산(1000, 정지선 800)을 감안해 지역 수를 미리 나눠 돌리는 게 안전. `config.py`는 6개 지역으로 커밋 전(사용자 확인 대기), `.env`는 사용자가 이미 반영·컨테이너 재생성 완료.

### 서울 종로구 등 신규 14곳 파이프라인 실행 — 수집·테마매칭·완성도까지 완료, 청킹은 A1 쿼터 재소진으로 다시 중단 (사용자=팀원1)

- **대상:** apps/api/app/places/{collect_places,collect_themes,compute_completeness}.py(실행만, 코드 변경 없음), apps/api/app/rag/collect_chunks.py(실행만)
- **사유:** 사용자가 제시한 17개 시도별 대표 지역 후보를 실측 검증하며 이어서 확장했다. **세종(36110)은 A1 0건 — 관광지 데이터 자체가 없어 후보에서 제외.** 수원·청주·천안·전주는 "시" 상위코드가 A1 0건임을 실측으로 확인(TourAPI가 구 단위로만 데이터를 가짐) — 관광지 많은 하위 구로 대체(수원→팔달구 41115, 청주→상당구 43111, 천안→동남구 44131, 전주→완산구 52111). 인천 "제물포구"(28125)는 미추홀구(28177)와 별개로 실재하는 유효 코드임을 확인(예상과 달리 무효가 아니었다). 최종 15개 신규 지역(11110·26500·27110·28125·12210·30200·31170·12130·47130·48310·50130·41115·43111·44131·52111)으로 `collect_places`→`collect_themes`→`compute_completeness`까지 전부 정상 완료(장소 4,259건 신규 반영, 테마 전부 A6/A16 정상 매칭). **`collect_chunks --regions <15곳>` 실행 중 A1 일일 예산(800/1000 정지선)에 다시 걸려 798개 overview에서 중단** — 바로 위 항목(해운대구 등 3곳 확장)이 이미 그날 예산을 일부 썼던 상태 위에서 추가로 시도한 것이라 소진이 더 빨랐다. 신규 15곳 테마 청크는 전부 0건(overview 단계에서 죽어 테마 단계 진입 자체를 못함). **다음 세션은 A1 예산 복구 후 `collect_chunks --regions 11110,26500,27110,28125,12210,30200,31170,12130,47130,48310,50130,41115,43111,44131,52111`를 그대로 재실행**(이미 만든 overview는 건너뛰는 구조라 안전) — 남은 overview 약 3,461건, 하루 800건 기준 최소 5일 더 필요. ⚠️ **작업 시작 시 `config.py`에 이미 해운대구·종로구·중구를 추가한 uncommitted diff가 있는 걸 발견했다 — 이 세션이 만든 게 아니다.** 위 15곳 목록과 그 3곳(26350 해운대구·11110 종로구·27110 대구중구 — 뒤 둘은 이번 15곳과 겹침)을 합쳐 최종 `COLLECT_TARGET_REGIONS`를 사용자와 다시 정리해야 한다.

---

## 2026-09-17

### 두 세션이 같은 작업 디렉토리에서 동시에 지역 확장 중이었던 걸 발견 — `config.py`/`.env`를 19개 지역으로 병합·확정 + A1 쿼터 복구분(800건) 청킹 진행 (사용자=팀원1)

- **대상:** apps/api/app/config.py(`COLLECT_TARGET_REGIONS`), apps/api/.env(동일 키, 사용자가 직접 반영)
- **사유:** 09-16 세션(위 두 항목)이 각각 독립적으로 지역을 확장하다 서로의 uncommitted diff를 발견 — **같은 워크트리가 아니라 진짜 같은 작업 디렉토리를 팀원1이 세션 두 개로 동시에 쓰고 있었다.** 한쪽(이 세션)은 부산 대표로 `26350`(해운대구)을, 다른 쪽은 `26500`(수영구)을 골랐고, 다른 쪽은 이미 수원·청주·천안·전주를 구 단위 코드(41115·43111·44131·52111)로 교정하고 세종(36110, A1 0건)을 제외한 상태였다. **둘 다 이미 A1 쿼터를 써서 실제 DB에 두 부산 지역 다 place 데이터가 있어**(해운대 194건·수영구 85건) 어느 한쪽도 버리지 않고 **19개 지역 전부 유지**로 병합(사용자 확인). 최종값: `51110,12720,11680,26350,26500,11110,27110,28125,12210,30200,31170,41115,43111,44131,52111,12130,47130,48310,50130`. `.env`는 이번에도 세션 권한이 막아 사용자가 반영했는데, **첫 번째·두 번째 시도 모두 컨테이너 안 실제 값(`docker compose exec api env | grep COLLECT_TARGET_REGIONS`)으로 재확인하니 반영이 안 돼 있었다** — 세 번째 시도에서야 실제 반영 확인됨(원인 불명, 파일 저장 누락 또는 다른 세션이 그 사이 값을 되돌렸을 가능성). **교훈: `.env` 변경은 사용자가 "완료함"이라고 답해도 컨테이너 안에서 실제 값을 재확인하기 전엔 믿지 말 것.**
- **청킹 진행 상황:** 쿼터 리셋(UTC 자정) 후 신규 16개 지역(`26350,26500,11110,27110,28125,12210,30200,31170,41115,43111,44131,52111,12130,47130,48310,50130`) 대상 `rag.collect_chunks` 실행 — 오늘도 800건째에서 다시 `QuotaExceededError`로 중단(재실행은 idempotent라 안전). 전체 19개 지역 청크 수(실측, `place_chunk` 지역별 카운트): 종로구 204·강남구 487(완료)·여수시 169·동구(광주) 32·곡성군 117(완료)·해운대구 70·수영구 29·중구(대구) 31·제물포구 51·유성구 106·동구(울산) 22·수원팔달구 58·청주상당구 36·천안동남구 57·경주시 203·거제시 148·서귀포시 267·춘천시 477(완료)·전주완산구 120. **`place` 총 5,296건 대비 아직 다수 지역 미완** — 하루 800건 페이스로 최소 3~4일 더 필요(전날 추정과 동일 수준). **다음 세션은 A1 쿼터 복구 후 위와 같은 `collect_chunks --regions <16곳>` 명령 그대로 재실행**, 19개 지역 전부 청크 완료되면 `rag.collect_embeddings`로 넘어갈 것(임베딩은 분당 쿼터라 청킹과 별개 제약 — 강남구 확장 때처럼 재시도 루프 필요할 수 있음).

### EC2 배포 착수 — 인스턴스 생성 + demo 배포용 실물 파일 3개 신규 작성 (사용자=팀원1)

- **대상:** docker-compose.demo.yml(신규), Caddyfile(신규), scripts/deploy-web.sh(신규), .gitignore(`/web-build/` 추가)
- **사유:** 제출 마감(9/21)이 4일 앞인데 `deployment-spec.md`는 계획 문서일 뿐 EC2 프로비저닝 자체를 아직 시작 안 한 상태였다(09-15 로그에 이미 기록돼 있던 사실을 09-17에 재확인). 배포 착수를 미루면 나머지 기능이 다 돼도 제출물이 접속 가능한 URL로 안 나온다 — 최우선으로 판단해 바로 시작. AWS 콘솔은 Claude Code가 계정 생성·결제 정보를 다룰 수 없어 사용자가 직접 클릭, Claude in Chrome으로 화면을 보며 실시간 안내 + 일부 폼 입력(이름·보안그룹 규칙·스토리지 크기)은 대행. **IAM 사용자(`tteuljido`, `AmazonEC2FullAccess` 직접 정책 연결) → EC2 인스턴스(`i-0bd500a34e5d9cdce`, 서울 리전, `t3.micro`, Ubuntu 26.04, gp3 20GiB, 키페어 `tteuljido.pem`) 순서로 생성 완료.** AMI는 스펙 문서가 22.04로 적어놨지만 콘솔 Quick Start 기본값이 이미 26.04(2026년 시점 최신 LTS)라 그대로 진행 — 프리티어 자격은 동일하게 유지됨(실측 확인). 보안그룹은 SSH만 생성 시점 접속 IP로 제한, HTTP·HTTPS는 전체 허용, 3000·8000·5432는 열지 않음(스펙 4-2 그대로). 로컬에는 `deployment-spec.md` 4-3·4-4가 코드 블록으로만 갖고 있던 demo 배포용 규격을 실제 파일로 처음 옮겼다 — `docker-compose.demo.yml`(caddy+web+api+db 4서비스, 로컬 개발용 `docker-compose.yml`은 그대로 둠), `Caddyfile`(`/api/*` → FastAPI, strip_prefix 안 함), `scripts/deploy-web.sh`(로컬 빌드 → rsync 전송, `NEXT_PUBLIC_API_BASE_URL` unset·`NEXT_PUBLIC_DATA_SOURCE=api` export 고정). **아직 안 끝난 것**: Elastic IP 미할당(현재 퍼블릭 IP `54.180.99.89`는 재부팅 시 바뀌는 임시값), DuckDNS 서브도메인 미생성, SSH 접속 이후 단계(스왑·docker 설치·repo clone·`.env` 작성·pg_dump 이관·마이그레이션) 전부 다음 세션 몫. `apps/api/.env`·`.env.example`은 이번에도 세션 권한이 막아 직접 못 건드림 — 5-1절 표 기준으로 사용자가 직접 채워야 한다.

## 2026-09-18

### 상품생성 실패 버그 수정 — Conditions.flags.lodging 강제 덮어쓰기 제거 + 죽은 코드(_make_schedulable) 삭제 (사용자=팀원1)

- **대상:** apps/api/app/proposals/schema.py, apps/api/app/proposals/candidate_generation.py, apps/api/app/proposals/candidate_planning.py, apps/api/tests/proposals/test_candidate_generation.py
- **사유:** 사용자가 거제시 캠핑 기회카드에서 "이 아이디어로 상품" 클릭 시 상품 생성이 실패한다고 스크린샷으로 제보(에러: "필수 조건은 만족하지만 검색 질의에 맞는 관광정보를 찾지 못했습니다"). `Conditions.validate_period()`가 `self.flags.lodging = self.nights > 0`로 **사용자가 체크했는지와 무관하게** 1박 이상이면 숙박 플래그를 강제로 켜고 있었고, 이 플래그가 그대로 `service.py::build_evidence_request()`의 RAG 검색 `categories`/검색어에 들어가 "숙박" 쪽으로 편향시켰다. 필수 장소(mustPlaces)가 음식점 등 다른 카테고리면 검색 결과가 0건이 되는 구조였다. 이 로직은 `develop` 병합으로 들어온 팀원 코드라 임의로 고치지 않고 원인을 설명한 뒤 사용자 승인을 받아 수정했다. **강제 덮어쓰기 줄을 삭제**하고, `flags.lodging`은 사용자가 실제로 체크한 값 그대로 두도록 바꿨다. 대신 "다박 여행인데 숙박 장소가 후보에 없으면 실패시켜야 한다"는 원래 의도는 `candidate_generation.py`의 검증 두 곳에 `conditions.nights > 0`을 OR 조건으로 추가해 유지했다(`course_editing.py`가 이미 이 패턴이라 그걸 기준으로 맞췄다). **실측**: 거제시(48310)·2박3일·무장애·필수장소="바릇"(음식점)·제외장소="앵산" 조건으로 실제 로컬 DB against `get_evidence_package()`를 직접 호출 — 수정 전엔 `categories=['숙박']`·쿼리에 "숙박 포함"이 강제로 들어갔던 것이, 수정 후엔 `categories=[]`·해당 문구 없음으로 바뀌었고 160개 장소(필수장소 "바릇" 포함)가 정상 반환됨을 확인.
- 같은 작업 중 `candidate_planning.py::_make_schedulable()`(하루 음식점 상한 초과 시 다른 카테고리 장소로 "대체"하려던 함수)가 `plan_candidate()` 어디서도 호출되지 않는 죽은 코드임을 발견 — `candidate_rules.py::select_places_for_candidate()`의 역할별 상한(`limits`)이 선택 단계에서 이미 상한 초과분을 걸러내고 있어 같은 문제를 다른 방식(치환이 아니라 배제)으로 대체하고 있었다(직접 계산·실행으로 확인). 함수를 삭제하고, 이를 전제로 짜여 있던 테스트(대체 발생을 기대하던 `test_planning_replaces_food_over_daily_limit_without_another_llm_call`)를 실제 동작(배제, 대체 없음)에 맞춰 `test_planning_excludes_food_over_daily_limit_without_another_llm_call`로 재작성했다.
- pytest 전체 실행 결과 108 passed·6 skipped, 관련 항목 전부 통과. **무관한 사전 존재 실패 1건**(`test_storage_service.py::test_confirm_rejects_theme_failure_and_unacknowledged_warnings`)을 발견했으나 오늘 수정 전 develop 병합본에서도 이미 실패함을 `git stash`로 대조 확인 — 오늘 스코프 밖이라 손대지 않고 팀원 확인이 필요한 별도 이슈로 남긴다.
- 로컬 admin 로그인 비번도 이번에 재확인·재설정했다: EC2 덤프를 로컬로 복원한 이후 GOKSEONG·CHUNCHEON 두 admin 계정의 해시가 이 문서 2026-09-12 기록(`admin123`)과 달라져 있어 401이 났다(실측). `hash_password('admin123')`로 재해시해 DB 직접 UPDATE, curl 로그인 200으로 재확인했다 — 로컬 전용, 코드/정본 문서에는 값 자체를 남기지 않는다(기존 원칙 유지).
- 이 변경은 로컬에만 적용했고 아직 커밋·배포 전이다(브랜치 `feat/region-expansion-and-deploy-start`, `develop` 병합 커밋 `9821566` 위 uncommitted). 커밋 여부는 다음 세션에서 사용자 확인 후 진행한다.

### GitHub Dependabot 취약점 대응 — next.js 16.3.0→16.3.5, js-yaml override 4.3.2 (사용자=팀원1)

- **대상:** apps/web/package.json, apps/web/package-lock.json, apps/api/requirements-dev.txt
- **사유:** 직전 커밋(9a74c7d) 푸시 직후 GitHub이 default 브랜치에 dependabot 경고 7건(critical 2·high 4·moderate 1)을 띄웠다. `gh api repos/.../dependabot/alerts`로 전수 확인한 결과: **critical 2건(#4·#6)이 전부 `next` 16.3.0의 알려진 RCE**(AVIF 이미지 최적화 시 libheif 경유 RCE, Windows 호스팅 시 경로순회 RCE — 후자는 EC2가 Linux라 직접 위험도는 낮지만 GitHub 심각도 판정과 무관하게 최신 패치가 있어 같이 해결)였고, high 1건(#2, `sharp`)도 next가 내부적으로 물고 있는 버전이라 next만 올리면 같이 해결됨. 패치 버전(`16.3.3`) 이상이 이미 나와 있어 **최신 안정판 `16.3.5`로 업그레이드**(`eslint-config-next`도 버전 맞춰 동반 업그레이드). js-yaml(high, #7)은 eslint 개발 의존성(`eslint→@eslint/eslintrc→js-yaml`)이라 런타임에는 안 실리지만, `package.json`에 `overrides: {"js-yaml": "^4.3.2"}`를 추가해 패치 버전으로 강제 고정했다. pytest(medium, #1)는 `requirements-dev.txt`에서 `8.3.5`→`9.0.3`으로 올렸다 — 로컬 `.venv`에 설치해 전체 테스트(114개) 재실행, 결과 동일(108 passed·6 skipped·기존에도 있던 무관 실패 1건 그대로)해서 호환성 문제 없음을 확인했다. **image-size(high, #8·#9)는 `pptxgenjs@4.0.1`이 내부에서 물고 있는 버전인데, 두 CVE 다 `first_patched_version: null`(2026-09-18 기준 업스트림에 패치 자체가 없음) — 지금은 고칠 방법이 없어 그대로 남긴다.** 프론트 검증: `npx tsc --noEmit`·`npm run lint`·`npm run build` 셋 다 통과(라우트 12개 정상 생성, Turbopack 빌드 이상 없음).
- **남은 것:** image-size 취약점은 업스트림 패치 나올 때까지 대기 — 주기적으로 `npm audit` 재확인 필요. 그 외 6건은 이번에 전부 해결.

## 2026-09-19

### 지역 선택 버그 8개 수정 — 근본 원인은 곡성군이 지역 필터에서 빠져 있던 것 (사용자=팀원1)

- **대상:** apps/web/lib/api/regions.ts, apps/web/lib/regionContext.tsx, apps/web/components/dashboard/KoreaMap.tsx, apps/web/components/ui/AppShell.tsx, apps/web/components/ui/RegionSelector.tsx(삭제), apps/web/app/dashboard/page.tsx, apps/web/app/proposals/new/page.tsx, apps/web/app/login/page.tsx
- **사유:** 사용자가 조직(춘천/곡성)을 바꿔가며 로그인해도 화면 지역이 안 바뀌고, 지도·기회알림 클릭이 엉뚱한 지역으로 가고, 로그인 화면에서 런타임 에러가 뜬다고 제보 — 콘솔 디버그 로그(`orgValid: false`)로 추적한 결과 `getActualRegions()`의 통합 특별시 예외 필터가 곡성군(`12720`)을 빠뜨려 **전 지역 선택기 목록에서 곡성군 자체가 사라져 있었다**(곡성은 춘천과 함께 이 프로젝트의 원래 데모 대상 지역, `mockRegions`에도 항목이 없었다). 이게 유효성 검사 기준 목록이라 곡성 조직 로그인 시 관할 지역이 "목록에 없는 값"으로 판정돼 기본값(춘천)으로 밀려났다 — 지역 셀렉터 부재와 로그인 시 기본지역 오류가 같은 원인이었다. 필터에 `12720` 추가, `mockRegions`에도 곡성군 항목 추가.
- 같은 세션에서 함께 고친 것들: ① 지도/기회알림 클릭이 시도의 "첫 지역"이 아니라 그 시도 안에서 기회 카드가 가장 많은 시군구로 이동하도록(`KoreaMap.tsx`) — 부산 수영구가 기회지역인데 부산 중구로 가던 문제. ② 헤더의 `<RegionSelector />`를 전 화면에서 제거하고 `RegionSelector.tsx` 파일 자체를 삭제 — 대시보드·기획만들기가 각자 자체 선택기를 갖고 있어 헤더 것과 중복돼 이질감이 있었다(사용자 지적). ③ 트렌드 레이더·기획만들기의 지역 선택 UI를 검색 콤보박스에서 **광역/기초 2단 `<select>`로 통일** — 사용자가 "서울로 이전에는 서울 선택만 하면 됬었잖아 그렇게 하고 싶다고"로 명시적으로 정정, 두 화면 다 같은 패턴으로 맞췄다. ④ `regionContext.tsx`의 sessionStorage 키를 조직별로 분리(`tj:region:{orgCode}`)하고, 조직 전환 가드에서 `current !== DEFAULT_LDONG` 조건을 제거 — 이 조건이 "새로고침 없이 로그아웃 후 다른 조직으로 로그인"한 경우 이전 조직이 남긴 값을 "이미 정해진 값"으로 오판해 새 조직 기본값 적용을 막고 있었다(곡성 로그인 후 새로고침 없이 춘천으로 바꿔도 화면이 곡성으로 남던 원인). ⑤ `getRegions()`를 `orgCode`가 있을 때만 호출하고 `ApiError`의 `UNAUTHENTICATED`를 방어적으로 catch — 로그인 전 페이지에서도 무조건 호출되면서 401이 안 잡힌 예외로 Next.js 에러 오버레이가 뜨던 버그였다.
- 총 8개 커밋(`ba42262 → 27b3e46`). `regions.ts` 필터 버그 자체는 두 번째 시도에서야 잡혔다 — 첫 커밋(`8be5732`)은 sessionStorage 복원 타이밍만 고쳤는데 여전히 재현돼서, 콘솔 로그로 `orgValid: false`를 직접 찍어 확인하고서야 진짜 원인(필터 누락)을 발견했다(`6dd7c86`).

### EC2 배포 상태 실측 재확인 — Elastic IP·DuckDNS·컨테이너 이미 정상 가동 중 (사용자=팀원1)

- **대상:** docs/checklist-team1.md(0장 배포 행)
- **사유:** 문서(09-17 기록)는 "Elastic IP 할당이 다음 필수 단계"로 남아 있었는데, 오늘 SSH로 직접 접속(`43.202.243.90`)해 확인하니 Elastic IP·DuckDNS(`tteuljido.duckdns.org`) 연결과 `docker compose ps` 기준 api/caddy/web/db 4개 컨테이너 20시간+ 가동이 이미 끝나 있었다. 언제 누가 마쳤는지는 기록에 없다 — 실측이 문서보다 앞서 있던 사례라 문서만 실제 상태로 정정. EC2에는 아직 오늘 지역버그 수정 8개 커밋과 develop 병합(PR #60)이 반영 안 된 구버전이 올라가 있어 재배포가 남았다.

### Gemini 임베딩 일일 쿼터(1,000건) 첫 실측 — 정본 문서 정정 (사용자=팀원1)

- **대상:** docs/spec/functional-spec.md(F-R2)
- **사유:** 청킹은 19개 수집 대상 지역 전부 100% 완료(DB 카운트로 확인)됐고 임베딩을 이어 돌리다 3,056/6,274건(약 49%)에서 멈췄다. 원인은 분당 100건 쿼터가 아니라 **일일 1,000건 쿼터**(`EmbedContentRequestsPerDayPerProjectPerModel-FreeTier`)로, 오늘 처음 실제로 걸려봤다 — 기존 F-R2엔 "일일 한도 없음"으로 잘못 적혀 있었다. 이 상태로 방치하면 다음 세션이 "임베딩은 분당 쿼터만 있으니 그냥 돌리면 된다"고 잘못 판단해 계속 실패를 반복할 것 — 청킹(A1)과 같은 "다음날까지 복구 불가" 제약임을 정본에 남겼다. 오늘은 루프(`embed_loop.sh`) 정지, 남은 3,218개 청크는 내일 쿼터 리셋 후 재개.

### 관광데이터 공모전 운영계정(A1·A3 트래픽 증설) 신청 착수 — 심사 필수 아님을 확인 (사용자=팀원1)

- **대상:** (레포 외부, data.go.kr 신청 폼)
- **사유:** 주최측이 "운영계정 신청 시 승인이 간헐적으로 보류되는 포털 오류가 있다"는 공지 메일을 보내와, 사용자가 운영계정이 API 호출량을 늘려주는지 문의했다. 확인 결과 **운영계정 전환은 심사와 무관한 선택 사항이며, 전환 안 하고 개발계정으로 심사 자료를 제출해도 불이익이 없다**(주최측 공지 원문 그대로) — 그래도 남은 수집·재현 작업이 트래픽 여유가 있으면 편해지므로 신청은 계속 진행. 서비스명·설명·기능설명·썸네일까지 입력했으나 최종 제출 여부는 이번 세션에서 확인 못 함 — 다음 세션에서 사용자에게 확인 필요.

### 백엔드 점검 수정 ① — 확정 시 미확인 경고 차단(BUG-01) + 로그인 잠금 IP 단위화(SEC-01) (사용자=팀원1)

- **대상:** `proposals/service.py::update_proposal`, `auth/{models,service,router}.py`, 마이그레이션 `20260919_1000`, `seeds.py`, `docker-compose.demo.yml`, `api-contract.md` 4장·PATCH 절, `functional-spec.md` F-A1
- **사유:** ① 명세(F-E3·api-contract)는 "모든 경고를 확인해야 확정"인데 코드는 `acknowledgedWarningIds`를 버려 `unverified-*` 경고가 확인 없이 확정됐고, 테스트 1건이 빨간 채 남아 있었다 — 명세가 정답이라 코드를 고쳤다(하드 경고는 확인 무관 계속 차단). ② 잠금 키가 `(회사코드, 아이디)`뿐이라 회사코드와 `admin`만 알면 누구든 10회 실패로 시연 계정을 10분간 잠글 수 있었고 해제 수단이 없었다 → 키에 접속 IP를 추가(`client_ip`, 유니크 재정의)하고, 관리자 `POST /api/org/members/{id}/unlock`을 추가, 시연 시드 아이디를 `gs_ops`/`cc_ops`로 변경(기존 DB의 `admin`은 그대로 남고 시드 재실행 시 새 계정이 추가됨), demo uvicorn에 `--proxy-headers --forwarded-allow-ips=*`(api 포트가 외부에 안 열려 있고 Caddy가 클라이언트 XFF를 덮어써 위조 불가). 검증: pytest 전부 통과, IP A 11회 실패 후 IP B 로그인 200·A는 401, unlock(204) 후 A 로그인 200을 실제 uvicorn+curl로 확인.

### 요청형 근거 경로 RAG 우선 + 카탈로그 폴백으로 복구(DOC-01, A안) (사용자=팀원1)

- **대상:** `proposals/service.py::get_evidence_package`(+`_operational_package`, `_verify_generated_places`), `functional-spec.md` F-R6, `api-contract.md` 2장 머리말
- **사유:** 2026-09-17 커밋 `3f0ca50`이 임베딩 무료 티어 쿼터(일 1,000건 — 6,274청크 중 49% 완료) 때문에 운영 경로를 `catalog_evidence`(지역 PLACE 전량 규칙 선별)로 우회했는데 문서·docstring은 계속 "RAG"라고 적혀 있어 코드 대조 시 불일치였다. RAG 단독 전환은 임베딩 미완이라 위험하므로 **RAG 우선 → 청크 없음/예외/일정 구성 불가면 카탈로그 폴백**(응답 `relaxedConditions=["evidenceSource:catalog"]`+`fallbackMessage`)으로 절충했다. **발견한 함정:** `build_evidence_request`가 식사·숙박 플래그를 `categories` 하드 필터로 바꿔 RAG 결과가 음식점뿐이 돼 항상 폴백됐다 — RAG 시도에서는 categories를 비운다(플래그는 선호). 생성 후 F-R7 검증도 실제 호출로 연결. 검증(복제 DB, mock LLM): 춘천 생성 시 `LLM_RUN_LOG.evidence_ids`에 `ev-chunk-*` 포함·`RERANK_LOG` +1, 청크를 지운 곡성은 폴백 메시지 반환. **실키 Gemini 임베딩 경로는 쿼터 소진으로 미검증.**

### 추천 이유 규칙 기반 전환·근거 표시 정리(DOC-05+UX-01, TTJ058 1차) (사용자=팀원1)

- **대상:** `proposals/candidate_planning.py`, `observability/quality.py`, `shared/llm/preamble.py`, `proposals/{schema,candidate_generation,course_editing}.py`, `documents/service.py`, `functional-spec.md` F-Q1
- **사유:** 추천 이유가 Gemini 자유 문장이라 영어가 섞이고 근거 대조가 없었으며 기획서에 `place:…:fetch:<uuid>` 같은 내부 ID가 그대로 찍혔다. 이미 있던 `attribution.build_reasons()`를 연결해 이유를 검증 테마·중심/연관·순위·충족도로 조립한 한국어 문장으로 채웠고(카탈로그 폴백 패키지에는 순위 문장 생략 — 리랭킹을 안 거쳤으므로), 후보 title·concept의 근거 밖 수치는 "(수치 확인 필요)"로 치환, SP-CORE 8번(한국어)·라틴 문자 40% 초과 시 폴백 추가. `CourseEvidence.reason` 상한은 리포트의 300이 아니라 500 — 서버 조립 문장이 300자를 넘을 수 있어서다. `update_proposal`은 제목·콘셉트를 바꾸지 못하므로 치환은 create·repair에만 적용. 프론트(`CourseStory.tsx:22`, `EvidenceModal`)는 이 세션 범위 밖이라 미수정.

### 문서·홍보물은 LLM 미사용으로 최종 확정 + 명세 최소 충족(DOC-02) (사용자=팀원1)

- **대상:** `documents/{service,promo,schema}.py`, `config.py`(`PROMO_CHANNELS`·`SUMMARY_MAX_CHARS`), `api-contract.md` 3장 재작성, `prompt-spec.md` 1장(PRM-04~07 미사용 표기), `functional-spec.md` F-G1·F-G2
- **사유:** 명세는 PRM-04~07 LLM 생성이었으나 구현은 규칙 기반이라 문서·코드가 어긋났다. 남은 기간에 프롬프트 품질·무료 티어 쿼터를 검증할 수 없고 규칙 기반이 재현 가능·환각 0이라 **LLM 미사용을 최종 결정**하고 문서를 맞췄다. 코드는 채널을 `PROMO_CHANNELS` 설정(기본 150/800/1000/45)으로 옮기고 정보량이 다른 변형 중 상한 안에 드는 가장 풍부한 것을 고르도록 했다(기존 2200/10000/3000/90 + `charLimit=max(limit,len)`은 초과가 절대 보고되지 않는 구조였다) — **그 결과 채널 카피가 이전보다 훨씬 짧아졌다**(예: 인스타 67자). 카드뉴스 제목 20·본문 80자, `photos`(A9·A12, 미검증은 자동 선택 안 함)·`languages`(A10) 연결, `document` 응답 `validation` 추가, 코스 밖 장소명이 든 채널은 고정 문구로 대체. 채널 키는 리포트의 `sms` 대신 기존 프론트 호환을 위해 `message` 유지.

### 입력 상한(SEC-03)·demo API 문서 비공개(SEC-04)·기회 카드 재계산 배치(OPS-01) (사용자=팀원1)

- **대상:** `proposals/schema.py`, `main.py`, `Caddyfile`, `jobs/opportunity.py`(신규), `deployment-spec.md` 7-2
- **사유:** ① 필수/제외 장소·경고·코스 배열에 상한이 없어 프롬프트 토큰 폭증·JSONB 비대화가 가능했다(장소 20개·항목 100자, 코스 120 — 15일 일정의 정상 상한이 100을 넘어 리포트의 60 대신 120, 경고 100, 근거 이유 500) + Caddy `/api/*` 본문 1MB(양식 업로드 경로만 11MB 예외). ② demo에서 `/api/docs`·`/api/openapi.json`이 인증 없이 열려 있었다 → `APP_ENV != local`이면 404. ③ 기회 카드 재계산 호출부가 스모크 스크립트뿐이라 `review_by`가 지나도 갱신·재알림이 안 됐다 → `python -m app.jobs.opportunity`(JOB_RUN 기록, 03:30 cron). 검증: 복제 DB에서 실행해 `job_run` 성공 행·`opportunity_card.computed_at` 갱신 확인, demo 모드 uvicorn에서 docs 404·local 200, 상한 초과 요청 400.

### Gemini 임베딩 재개 시도 — 일일 쿼터 소진으로 0건 진행 (사용자=팀원1)

- **대상:** (코드 변경 없음) 로컬 DB `place_chunk`
- **사유:** 사용자가 "이어서 하던 임베딩 작업 마저 해"라고 해 `docker exec tteuljido-api-1 python -m app.rag.collect_embeddings`를 실행했으나 `EmbedContentRequestsPerDayPerProject` 일일 1,000건이 이미 소진돼 41개 배치 전부 429, 신규 임베딩 0건(DB는 3,056/6,274 그대로, 남은 3,218). 한도는 UTC 자정(KST 09:00)에 리셋되므로 그 뒤 같은 명령을 재실행하면 남은 청크만 처리된다(해시 기준 idempotent). 실키는 컨테이너 환경(`LLM_API_KEY`)에 설정돼 있음을 확인했다(값은 열람하지 않음).

### 백엔드 점검 수정 ② — 남은 Medium 8건 (SEC-02·SEC-05·OPS-02~05·DOC-03·DOC-04) (사용자=팀원1)

- **대상:** `proposals/{service,candidate_generation,candidate_planning,course_editing}.py`, `auth/cleanup.py`(신규)·`jobs/collect.py`, `shared/fetch_log.py`·`config.py`, `README.md`, `api-contract.md`·`backend-structure.md`·`deployment-spec.md`·`functional-spec.md`
- **사유:** ① SEC-02 — `PATCH`의 `course[]`가 `evidence`·`placeName`·`unverified`를 클라이언트 값 그대로 저장·인쇄해 "공식 출처" 위조가 가능했다 → 저장 전에 이미 저장된 후보·코스에서 같은 `contentId`의 값을 찾아 덮고, 처음 보는 장소는 실제 PLACE·청크로 재조립(없으면 400). 위조 `sourceApi`로 PATCH 후 GET·문서에 위조 문구 0건 실측. ② OPS-03 — 3안 중 하나만 일정 배치·재검증에 실패해도 전체 400이던 것을 후보별로 처리해 실패 유형만 빼고 1~3안 반환(사유는 `conditionSummary.relaxed`, 전부 실패면 기존처럼 400). 단 근거 부족(관광지·식사 최소 수)은 3안 공통이라 여전히 전체 실패다. ③ OPS-02 — AI 생성 실패 시 조용히 규칙 기반으로 바꾸던 것에 `fallbackMessage`를 붙이고 폴백 제목·콘셉트를 `audience`·테마로 조립("가족" 하드코딩 제거; 무장애 결정적 경로는 설계상 그대로라 메시지 없음). mock LLM 출력이 스키마를 못 맞춰 실제로 폴백 메시지가 뜨는 것을 확인. ④ OPS-04 — 코스 편집 후보 조회 쿼리 200회 안팎 → 4회(최신 청크 `DISTINCT ON` + 테마 일괄), 이력은 `selectinload`. ⑤ SEC-05 — 만료 세션과 실패 카운터 0·잠금 끝난 시도 행을 지우는 `cleanup_auth` 일일 job을 `app.jobs.collect`에 등록. **한계:** `login_attempt`에 시각 컬럼이 없어 "30일 지난 행" 삭제와 IP 전체 시도 상한은 못 넣었다(필요하면 컬럼 추가 마이그레이션). ⑥ OPS-05 — 포털이 KST 자정에 리셋하는지 **확인하지 못했다**(리포트도 추정) → 기본 동작은 그대로 두고 `QUOTA_RESET_TZ`(기본 UTC)만 설정으로 뺐다. 확인되면 `Asia/Seoul`로 바꾼다. ⑦ DOC-03 — api-contract 2장 `/parse`·`POST /proposals`·`/to-proposal` 응답을 실제 shape으로 재작성(flags 키는 한글 alias), backend-structure 구현 상태, `LLM_RETRY_MAX`를 코드값 0으로 통일(F-Q2에 현재 정책 병기). ⑧ DOC-04 — README에 데이터 적재 절(덤프 복원 A안은 빈 DB에 실제로 복원해 place 843·region 269·chunk 1081 확인, B안은 명령 순서).

### 백엔드 점검 수정 ③ — 남은 Low 전부 + SEC-05 잔여 + /api/health 확장 + 의존성 상향 (사용자=팀원1)

- **대상:** `auth/*`(cleanup·service·router·models), `opportunities/*`(회사별 읽음), `observability/service.py`, `shared/tour_api.py`·collect 8종, `proposals/*`, `documents/router.py`, `main.py`, `config.py`, `Dockerfile`·`.dockerignore`·`docker-compose.demo.yml`, `requirements.txt`, 마이그레이션 `20260919_1100`·`20260919_1200`, 관련 명세
- **사유:** 사용자가 "7장 제외 남은 건 Low 포함 전부 마무리"라고 지시. ① SEC-05 잔여 — `login_attempt.updated_at`을 추가해 30일 넘은 행 정리와 "한 IP가 10분 안에 서로 다른 계정 20개로 실패하면 그 IP 차단"을 구현(계정 대입 방지). ② SEC-06 — 카드 읽음이 전 회사 공용이라 곡성군청이 읽으면 춘천투어 알림도 사라지던 것을 `opportunity_card_read(card_id, org_id)`로 회사별 분리(기존 읽음은 모든 회사가 읽은 것으로 이전, 재알림은 모든 회사 읽음 해제). `scripts/notification_smoke.py`는 옛 `card.read_at` 기준이라 낡음. ③ BUG-02/03 — 비밀번호 변경 후 재로그인 대신 세션 직접 발급, 첫 시도 유니크 충돌은 `ON CONFLICT DO NOTHING`. ④ QUAL-04 — LLM 로그를 호출자 세션이 아니라 독립 세션에 커밋. ⑤ OPS-07 — 주입 없는 `TourApiClient`가 HTTP 클라이언트를 재사용하고 수집기가 `aclose()`. ⑥ OPS-06·SEC-07 — demo api가 기동 시 `alembic upgrade head` 실행(uvicorn 워커 1개 전제 주석), Dockerfile non-root(uid 10001)+`.dockerignore`에 tests/scripts/evals(빌드·id·import 확인). ⑦ DEP-01 — `pip-audit` 결과 직접 의존성은 이상 없으나 fastapi 0.115가 고정하던 starlette 0.41.3에 취약점 7건(수정 1.3.1) → fastapi 0.141.1·starlette 1.6.0으로 상향, 스크래치 venv에서 pytest 전체와 실서버 로그인·생성·읽음 흐름 통과 후 반영. ⑧ QUAL-01/02/03 — 죽은 `COLLECT_TARGET_REGIONS` 첫 정의·`__import__("uuid")`·무의미 `hasattr` 분기·`python-docx`·미사용 후보 생성 함수 2개 삭제, 라우터의 private 함수 호출은 `get_owned_proposal`/`to_detail`/`proposal_detail`로 공개화, 문서 라우터 `HTTPException`→`AppError`(에러 계약 통일), 검색어 `%`·`_` 이스케이프. ⑨ `/api/health`에 적재 건수·외부 키 설정 여부 추가(DB 실패 시 degraded). **미확인:** OPS-05 포털 KST 리셋 여부, `rag/attribution·coverage` 런타임 연결(7-5).

### 프론트 디자인·UX 다듬기 T1~T26 + N1·N2·N6 — 브랜치 `feat/web-design-polish` (사용자=팀원1)

- **대상:** apps/web 전반(`design-system/tokens.css`, `components/ui/Toast.tsx` 신설 외), docs/spec/screen-design.md, docs/requirements.md
- **사유:** 리포트(`리포트/work-order.md`)의 점검 결과 반영. 핵심만 적는다. ① **팔레트 A안**(틸 유지) — 틸 하나가 CTA·링크·근거를 겸해 제품 차별점(근거)이 안 보인다는 점검(C1)에 따라 `--tj-evidence`를 인디고로 분리하고 살구 `--tj-accent`를 추가. B안(전면 교체)은 변경 범위가 크고 브랜드 아이콘 재출력이 필요해 채택 안 함. 다크 팔레트는 토글 계획이 없어 삭제. ② **합니다체 통일** — 공공 도구라서. "상품"→"기획"은 제품 정의가 "기획안을 만드는 도구"라서(서비스 부제 "관광상품 기획 자동화"는 유지). ③ **기간 칩**(T8) — `일 = 박 + 1`을 사용자가 맞추게 하던 입력이 유일한 오류 상태였고, 칩 + 파생으로 오류 상태 자체를 없앴다. ④ **자동저장 라벨**(T9) — 실제로는 저장 성공 시각만 아는데 "자동저장"이라 적어 거짓 안심을 줬다. ⑤ **초안 기획의 경고 카드 숨김**(T3) — 후보 선택 전에는 평가할 장소가 없는데 빨강 0% 카드가 첫인상이 되던 문제. ⑥ **토스트**(T13)는 전역 Provider 1개만 예외로 추가. ⑦ 죽은 코드(`lib/mocks/proposalDetail.ts`, `parseRequest`, `PagePlaceholder`) 삭제 — 참조 0건 확인 후. 건너뜀: T26 숫자 카운트업(값이 단위 포함 문자열이라 파싱 위험), N7·N8(백엔드 `CourseItem.lat/lng`·`promo.photos[].url` 없음). 충돌: T12(뱃지 "근거 · A5")와 N1(API 코드 화면 노출 금지)이 서로 모순 — 뱃지는 T12대로 두고 N1 UI에는 코드를 쓰지 않았다.

### 프론트 후속 — 확정 흐름 막다른 길 2건 수정, 근거 뱃지 코드 제거 (사용자=팀원1)

- **대상:** apps/web `CourseEditor.tsx`, `lib/fetchJson.ts`, `EvidenceBadge.tsx`, `ProposalDocument.tsx`, `CourseStory.tsx`, `tokens.css`, docs/spec/screen-design.md
- **사유:** 실제 데이터로 끝까지 눌러 보니 ① 서버가 확정을 거부할 때 `conflicts`(6건)를 주는데 프론트는 일반 문구만 보여 사유를 알 수 없었고 ② 미확인 경고(장소별 `unverified-<contentId>`)가 하나라도 있으면 `acknowledgedWarningIds`를 보내는 UI가 없어 **어떤 기획도 확정할 수 없었다**(춘천 14곳 기획으로 재현). 화면설계서 S6이 이미 "확인함 체크 후 활성"을 요구하고 있어 확인 모달로 구현. 근거 뱃지의 "근거 · A5"는 N1의 "API 코드 화면 노출 금지"와 충돌해 후자를 택했다(코드는 사람이 못 읽고, 사용 API 이름은 모달에 있음). 1p 요약에는 기획서용 장문(CourseStory)이 붙던 것을 full 문서로 한정, 본문의 근거 ID 노출 제거. `--tj-danger`는 danger-bg 위 4.41:1로 AA 미달이라 `#D02020`으로 조정.

### 시연 지역을 기회 카드 있는 곳 기준으로 전환 — 랜딩 예시·기본 지역 변경 (사용자=팀원1)

- **대상:** apps/web `app/page.tsx`, `lib/regionContext.tsx`, docs/team-conventions.md
- **사유:** 춘천·곡성은 임시 시연지였고 지금 기회 카드가 0장이라 "카드에서 시작하는" 주 흐름이 비었다. DB 실측으로 카드는 거제·유성구·대구 중구·수영구에만 있고, 실제로 유성구·대구 중구는 카드 경로로 3안 생성이 됐다(곡성은 숙박 3곳뿐이라 실패). 프론트에는 지역 고정 로직이 없어 랜딩 예시 문구와 기본 지역(춘천→유성구)만 바꿨다.

### 이전 세션 worktree 2개 삭제 — 미처리로 남아 있던 항목 종결 (사용자=팀원1)

- **대상:** `.claude/worktrees/agent-a075ab6bd270dcdf1`, `agent-ab6ba9374da4d7832`(+ 브랜치 `worktree-agent-*`), docs/checklist-team1.md 0장
- **사유:** 09-17 세션의 서브에이전트 격리 실행이 남긴 폴더로, base `9446e9f`(09-15)에서 커밋 없이 미커밋 수정만 들고 있었고 원격에도 없었다(`.gitignore`가 `.claude/worktrees/`를 무시). 하던 일(카드→3안 생성, TTJ024 후속)은 develop에 이미 구현돼 있어 남길 이유가 없다고 사용자가 판단해 삭제. 복구용 diff는 임시로 `backup/`에 뒀다가 불필요해 폴더째 삭제했다.

### EC2 demo 재배포 — develop `9298c02`(PR #60~#63) 반영 (사용자=팀원1)

- **대상:** EC2 `43.202.243.90`(`tteuljido.duckdns.org`) — api 이미지 재빌드, DB 마이그레이션, Caddy 설정, web-build
- **사유:** 백엔드 점검 수정(PR #61·#62)과 사이드바 메뉴 숨김(#63)을 시연 서버에 반영. 순서: ① `pg_dump` 백업(`~/backup/db-pre-deploy-2026-09-19-1226.sql.gz`, 28MB) ② EC2 작업 트리에 git 에 없는 수정 5개+새 파일 1개(`opportunities/candidate_generation.py`)가 있어 **버리지 않고 `git stash`(`ec2-uncommitted-before-deploy-2026-09-19`)로 보관** ③ **EC2 는 GitHub 에 접근 못 해**(SSH 키 없음, `git fetch` 실패) 로컬 `develop`을 `git bundle`로 전송해 `deploy-develop` 브랜치로 체크아웃 ④ `docker compose build api` → `up -d api`(기동 시 alembic 이 `b28d5f1a3300`→`20260919_1200` 5개 적용) ⑤ Caddy `reload`(요청 본문 상한 반영) ⑥ `deploy-web.sh`(기존 `web-build`는 `web-build.prev`로 보관). 검증: `/api/health` 200(`env=demo`, 지역 269·장소 5,296), `/api/docs`·`/api/openapi.json` 404, `/`·`/login`·`/home`·`/dashboard` 200, 잘못된 로그인 401, 컨테이너 4개 정상. **롤백:** 백엔드는 `git checkout dd4d4b1`(이전 브랜치 HEAD)+재빌드+백업 복원(마이그레이션이 컬럼을 추가했으므로 옛 코드는 그대로 동작하나 `downgrade` 필요 없음), 프론트는 `web-build.prev`. **미실행:** 시드(`gs_ops`/`cc_ops` 계정 생성 — demo compose 는 시드를 안 돌린다), EC2 crontab(수집·`app.jobs.opportunity`), 실키 로그인 흐름 눈확인.

### 로컬 청크·임베딩을 EC2 DB로 병합 이관 — EC2 임베딩 1,081 → 3,056 (사용자=팀원1)

- **대상:** EC2 `place_chunk`(데이터만, 코드 변경 없음)
- **사유:** 재배포 직후 `/api/health`가 EC2 청크 5,001·임베딩 1,081이라고 나왔는데, 로컬은 6,274·3,056(49%)이었다 — EC2 에 올라가 있던 건 2026-09-15 덤프 기반의 옛 상태였다(`deployment-spec.md` 6-1a 의 "로컬에서 끝낸 임베딩을 EC2 가 다시 하지 않는다" 원칙이 이번엔 안 지켜진 상태). Gemini 임베딩 일일 1,000건 한도 때문에 EC2 에서 다시 만들 수 없어 로컬 값을 옮겼다. **전체 덤프 복원은 EC2 에 쌓인 데이터(계정·기획·job_run)를 덮으므로 쓰지 않고 병합했다:** ① 두 DB 의 `place` id 집합 해시가 같음을 확인(같은 id 로 병합 가능) ② 로컬 `place_chunk`를 `COPY`로 내보내 EC2 에서 임시 테이블에 적재 ③ 한 트랜잭션에서 EC2 에 없는 청크 1,273개 INSERT(`place`·`region` FK 존재 조건, `ON CONFLICT DO NOTHING`) + **`content_hash`가 같은 청크에만** 임베딩 1,895개 UPDATE(내용이 다르면 벡터를 옮기지 않는다). 결과 EC2 청크 6,274·임베딩 3,056 = 로컬과 동일. 기존 EC2 데이터는 삭제·덮어쓰기 없음, 배포 전 백업(`~/backup/db-pre-deploy-2026-09-19-1226.sql.gz`)이 있다. **남은 일:** 나머지 3,218 청크는 Gemini 일일 한도 리셋(KST 09:00) 후 로컬에서 `collect_embeddings`로 만든 뒤 같은 방법(로컬 `COPY` → EC2 병합)으로 다시 이관한다. 임베딩이 절반인 지역(곡성 등)은 RAG 검색이 일부 장소를 못 찾을 수 있다.

## 2026-09-20

### 신규 기회 알림 — 카드 사유 문구 순한국어화, "읽음 처리" 버튼·"보기" 자동 읽음

- **대상:** apps/api/app/opportunities/cards.py(`build_theme_card`·`build_dispersion_card`의 `reason`), apps/web/components/dashboard/OpportunityAlerts.tsx, docs/spec/api-contract.md(`reason` 예시 2곳)
- **사유:** 홈 알림 카드마다 "지역 기회 점수 68.07점(임계치 60 이상)", "집중률 예측 1.6753(임계치 1.3 이상)"처럼 내부 기준 숫자가 그대로 보여, 사용자에게는 이 기준이 무엇인지 알 수 없는 거부감 요소였고 전 카드에 똑같이 반복됐다. `reason`은 화면·근거 모달·기획 `sourceCard`가 그대로 인용하므로(TTJ022 규칙 기반 문장) **프론트에서 정규식으로 잘라 내지 않고 생성 지점에서 고쳤다** — 테마 카드는 "OO 테마로 확인된 근거 장소가 N곳 있어 기획 후보로 적합합니다.", 분산 카드는 "일부 관광지에 방문이 몰릴 것으로 예측되어 방문 분산을 제안합니다. 근거: … 중심 관광지 N곳과 함께 둘러볼 분산 후보 M곳."으로 바꿨다. 점수·집중률·임계치는 `score_inputs`에 그대로 남아 있어 추적성은 유지된다(사용자 문구에서만 뺐다). 저장된 카드는 배치를 다시 돌려야 바뀌므로 `python -m app.jobs.opportunity`를 실행해 14장을 갱신했다(기존 알림 중복 0). 알림 행의 "읽음"은 상태 표시처럼 읽혀 "이미 읽음으로 떠 있다"는 오해를 낳아 체크 아이콘 + "읽음 처리"(상단은 "모두 읽음 처리")로 바꿨고, 상세로 가는 "보기"를 눌러도 알림이 안읽음으로 남던 것을 "보기" 클릭 시 함께 읽음 처리하도록 했다. 근거 뱃지의 모달은 재현 결과 정상 동작이라 지우지 않았다(첫 클릭이 안 먹은 것은 로드 직후 하이드레이션 전 클릭으로 추정, 콘솔 에러 없음). **검증:** 브라우저에서 새 문구·버튼 이름 확인, `tsc --noEmit` 통과. **미검증:** 백엔드 pytest(API 컨테이너에 pytest 미설치; 기존 테스트에 `reason` 문구를 검사하는 것은 없음을 grep으로 확인), "보기" 클릭 시 읽음 처리(실데이터 알림이 바뀌어 눌러 보지 않음).

### EC2 재배포(팀원 PR #66 + 프론트 PR #65·#67) — 배포 절차 함정 3건 문서화 (사용자=팀원1)

- **대상:** docs/spec/deployment-spec.md 6장 "실제 배포 시 함정", 서버 `~/tteuljido-api`(코드 `fb66096`, DB `20260919_1300`)
- **사유:** 프론트 다듬기(#65)와 팀원의 기획 공개 범위·확정 모달(#66, 마이그레이션 `20260919_1300` 포함), 그 머지 때 되돌려진 변경의 복원(#67)을 한 번에 배포했다. 프론트만 올리면 새 프론트가 확정 요청에 `visibility`를 실어 보내는데 옛 백엔드가 모르므로 백엔드·마이그레이션을 같이 올렸다(pg_dump 백업 후). 그 과정에서 ① 작업 폴더의 미커밋 수정이 배포 빌드에 섞일 수 있고 ② 스크립트 없이 수동으로 하면 빌드 환경변수·`-f` 옵션을 빠뜨리기 쉽고 ③ bundle 반영 방법이 문서와 달랐다 — 다음 배포가 같은 데서 막히지 않게 적었다.

### 수영구 시연 준비 — 시드 계정·청킹/임베딩·기획 생성 사전 점검·회사 단위 초기화 스크립트

- **대상:** apps/api/app/seeds.py(`SUYEONG`/`sy_ops`, 수영구청, `26500`), apps/api/scripts/reset_demo_org.py(신규), 로컬 DB(`place_chunk` 데이터·마이그레이션 적용)
- **사유:** 시연 지역을 부산 수영구로 정했다. ① **계정** — 기존 두 회사와 같은 방식으로 시드에 추가(`gov`, 관광진흥과 과장). 첫 로그인 때 비밀번호 변경이 강제되므로 시연 전에 한 번 로그인해 바꿔 둔다. ② **청킹·임베딩** — 수영구는 장소 85곳·청크 85개·임베딩 36개로 다른 시연 지역보다 얇았다. `collect_chunks --regions 26500 --details`로 청크를 136개로 늘리고(상세 소개문은 이미 있어 A1 신규 호출 0회) `collect_embeddings --regions 26500`으로 임베딩 100건을 채워 **136/136 완료**. 장소 수(85곳) 자체는 그대로다 — 장소 수집(`collect_places`)은 이번에 건드리지 않았다. 테마 데이터는 무장애 15·반려동물 5·웰니스 2곳뿐이고 걷기·캠핑은 0곳이다. ③ **사전 점검** — 수영구청 계정으로 실제 생성 경로(`service.create_proposal`, Gemini 실호출)를 3조건으로 돌렸다: 1박2일 무장애(후보 3안, 근거 패키지를 못 만들어 **카탈로그 폴백 안내가 뜸**), 당일 반려동물(2안, 방문 분산형은 일정 조건 미충족으로 제외), 1박2일 테마 없음(2안, 체류시간 연장형 제외). 셋 다 후보 선택 후 코스 생성·검증(`conflicts 0`)까지 통과했지만 장소가 3~10곳으로 적고 모든 항목이 "확인 필요"다. 무장애 코스 첫 장소가 "금련산청소년수련원"으로 나온 점은 시연 전에 보고 판단할 부분이다. **발견한 함정:** 로컬 DB가 마이그레이션 `20260919_1300`(proposal.visibility)에 못 미쳐 있어 기획 생성이 `UndefinedColumn`으로 실패했다 — 컨테이너를 재시작하면 `alembic upgrade head`가 돌지만 재시작 없이 코드만 갱신되는 경우(`--reload`) 놓친다. `alembic upgrade head`로 적용했다(컬럼·인덱스 추가만). ④ **초기화** — `docker compose down -v`는 수집 데이터·임베딩(일일 한도 때문에 재생성이 어렵다)까지 지우므로 쓰지 않는다. 대신 회사 단위로 기획(후보·버전은 CASCADE)과 기회 카드 읽음 기록만 지우는 스크립트를 만들었다(기본 dry-run, `--yes`로 실행). `llm_run_log`는 일일 예산 집계가 읽으므로 일부러 남긴다. 점검용 기획 3건을 이 스크립트로 지워 삭제 경로도 확인했고 곡성군청 기획 5건은 그대로임을 확인했다. **미완:** EC2에는 아직 아무것도 반영하지 않았다 — 수영구 청크·임베딩은 로컬에만 있으므로 이전 병합 절차(로컬 `COPY` → EC2 병합)로 옮기고 시드도 EC2 DB에서 돌려야 한다.

### 홈 신규 기회 알림 — "N건 더 보기"를 제자리 펼침으로 변경

- **대상:** apps/web/components/dashboard/OpportunityAlerts.tsx
- **사유:** "9건 더 보기"가 `/dashboard`로 이동하고 있었다. 그러면 트렌드 레이더가 **이전에 조회한 지역**으로 열리는데, 알림은 관할 지역 우선·점수순으로 상위 5건만 보이고 나머지를 접어 둔 것이라 숨겨진 카드는 대부분 다른 지역 카드다 — 눌러도 방금 접힌 알림이 보이지 않아 "더 보기"의 기대(펼침)와 어긋났다. 같은 자리에서 펼치고 접는 토글로 바꿨고(`aria-expanded`), 펼친 알림에도 "읽음 처리"·"보기"가 그대로 붙는다. 트렌드 레이더 링크는 사이드바에 이미 있어 뺐다. **검증:** 브라우저에서 5→14건 펼침·접기·페이지 유지 확인, `tsc --noEmit`·eslint 통과. 이 화면 수정을 EC2 배포 전에 반영하려고 배포 순서 앞에 끼워 넣었다.

### 시연 조직을 수영구청 → 한국관광공사로 변경, 직위 6단계 시드

- **대상:** apps/api/app/seeds.py(`SUYEONG` 삭제 → `KTO` 추가, 직원(`staff`) 시드 지원·`_ensure_user`), 로컬 DB(`organization`·`app_user` 제자리 변경)
- **사유:** 시연 조직을 지자체(수영구청)로 두면 "관할 지역 안에서 무엇을 할까"라는 시나리오가 되는데, 이 서비스의 취지는 "어디가 뜨는지 보고 상품을 만든다"이고 한국관광공사는 전국 기관이라 그쪽이 더 맞다는 판단이다. 코드에서 회사의 관할 지역(`ldong_code`)은 접근 제한이 아니라 처음 열 때의 기본 지역(지역 선택기·홈 알림 우선순위)으로만 쓰이는 것을 확인했다 — 서버에서 회사 지역으로 데이터를 거르는 곳이 없다. 그래서 회사는 `KTO`(한국관광공사, 유형 `dmo`=관광재단·DMO), 기본 지역은 시연 지역인 수영구(`26500`)로 두었다. **직위는 사원 → 대리 → 과장 → 차장 → 부장 → 임원(본부장) 6단계를 모두 넣었다**(사용자 지정). 부서명은 2025~2026년 공개 인사 발령 기사에 나온 실제 팀·본부(국민관광본부, 관광데이터허브팀, 지역균형관광팀, 관광데이터서비스팀, 국민관광전략팀), 이름은 가상이다. **확인하지 못한 것:** 한국관광공사 3~5급 호칭과 급수별 직책은 공개 자료로 확인하지 못했고(기사에는 1급=실장·센터장·지사장, 2급=팀장만 나온다), 팀이 어느 실 소속인지도 몰라 "실" 단위는 적지 않았다 — 직함은 표시값이라 나중에 바꿀 수 있다. 권한은 기존대로 admin/member 둘뿐이고 부장(`kto_ops`)만 관리자다. 이미 비밀번호를 바꾼 `sy_ops` 계정은 삭제하지 않고 제자리에서 `kto_ops`로 바꿔 비밀번호를 유지했다. 나머지 5명은 초기 비밀번호가 `SEED_ADMIN_PASSWORD`이고 첫 로그인 때 변경이 필요하다. 시드는 이미 있는 계정을 건드리지 않는다. **EC2에는 아직 반영하지 않았다**(로컬 확인 후 배포).

### 지역 선택기 — 임시 비밀번호 상태 오류 수정, 로그아웃 시 저장된 지역 초기화

- **대상:** apps/web/lib/regionContext.tsx
- **사유:** ① 임시 비밀번호 상태로 로그인하면 `RegionProvider`가 `/api/regions`를 바로 불렀고 서버가 403(`PASSWORD_CHANGE_REQUIRED`)으로 막았는데 그 에러를 그대로 던져 개발 화면에 런타임 에러 오버레이가 떴다. 비밀번호를 바꿔도 `orgCode`가 그대로라 지역 목록을 다시 안 불러 조직 관할 지역 기본값이 적용되지 않는 부수 문제도 있었다 — 임시 비밀번호 상태에서는 부르지 않고 `mustChangePassword`를 의존성에 둬 변경 후 다시 불러오게 했고, 해당 에러 코드는 무시한다. ② 마지막으로 고른 지역이 `sessionStorage`에 남아 로그아웃 후 재로그인해도 이전 지역으로 열렸다(시연·검수 때 첫 화면이 매번 달라짐). 로그인돼 있다가 로그아웃되는 전이에서만(`prevOrg` ref) 저장값을 지우고 `appliedOrg`를 비워, 다음 로그인은 조직 관할 지역(수영구)에서 시작한다. `orgCode`가 null 인 것만 보면 새로고침 직후에도 걸려 선택이 지워져서 전이로 잡았다. **검증:** `tsc`·eslint 통과. **미검증:** 로그인·로그아웃 실제 흐름(비밀번호가 필요해 직접 못 눌러 봄).

### 기회 카드 읽음을 사용자 단위로 변경, 알림 행은 "보기"만 남김

- **대상:** apps/api/app/opportunities/(models·service·router), apps/api/migrations/versions/20260920_1200_card_read_per_user.py(신규), apps/api/tests/opportunities/test_card_read_per_user.py(회사 단위 테스트 대체), apps/web/components/dashboard/OpportunityAlerts.tsx
- **사유:** 읽음이 회사 단위(`opportunity_card_read(card_id, org_id)`)라 한 직원이 읽으면 같은 회사 직원 모두에게 읽음으로 보여 다른 직원이 알림을 못 본 채 지나갈 수 있었다. 여러 계정으로 시연·검수할 때도 직관에 어긋나 "내 알림" 개념(사용자 단위)으로 바꿨다. PK 를 `(card_id, user_id)`로 바꾸고 `org_id`는 회사 단위 정리(`reset_demo_org.py`)·CASCADE 용으로 남겼다. **마이그레이션은 기존 회사 단위 읽음을 그 회사의 모든 직원이 읽은 것으로 펼쳐 옮긴다**(이미 읽은 알림이 다시 안읽음으로 돌아오지 않게). 옛 PK 를 먼저 떼지 않으면 펼치는 INSERT 가 PK 충돌로 실패해 순서를 그렇게 잡았다(로컬에서 실제로 한 번 실패 후 수정). 알림 행의 개별 "읽음 처리" 버튼은 뺐다 — "보기"가 읽음 처리를 겸하고 상단 "모두 읽음 처리"가 남아 있어 보지 않고 치우는 경로는 유지된다. **검증:** 실제 PostgreSQL 통합 테스트 통과, 마이그레이션 로컬 적용(14건→곡성 직원 5명×14건). 전체 테스트 14건 실패는 변경 전에도 동일하게 실패(proposals 저장 테스트 + 마이그레이션 head 하드코딩 테스트)해 이번 변경과 무관함을 확인했다.

### 시연용 기회 카드는 로컬 스냅샷을 EC2에 그대로 복사한다 (재계산하지 않는다)

- **대상:** EC2 `opportunity_card`·`opportunity_place`·`notification`(데이터만)
- **사유:** 카드는 지표에서 계산해 저장해 둔 스냅샷이다. 2026-09-20 EC2 에서 카드 배치(`app.jobs.opportunity`)를 돌렸더니 EC2 가 새벽에 수집한 최신 지표로 점수가 다시 계산돼 수영구(60.54→58.86)·거제(68.07→54.80) 카드가 삭제되고 수원시 팔달구 카드가 생겼다 — **문구만 바꾸려던 작업이 점수 자체를 다시 계산한다는 것을 돌리기 전에 로컬과 비교해 확인하지 않은 실수**다. 로컬과 EC2 의 지표 데이터가 다르기 때문(방문자 증감률이 수영구 +1.69 → −0.61 등)에 "로컬과 똑같이"가 카드에서는 성립하지 않는다. 카드 재계산은 점수를 흔들어 시연 화면을 바꿀 수 있으므로(수영구는 로컬에서도 60.54로 기준선 60 바로 위) **시연용으로는 로컬에서 확인한 카드를 EC2 에 복사해 고정한다.** 기준선(60)은 명세 값이라 바꾸지 않았다. **주의:** ① 카드 배치는 EC2 크론에 없다(수집 배치만 있음) — 시연 전까지 EC2 에서 다시 돌리지 말 것. 돌리면 카드가 최신 지표 기준으로 즉시 바뀐다. ② 복사한 카드의 점수·기준일은 로컬 지표 시점이라 EC2 트렌드 레이더의 최신 지표 숫자와 어긋날 수 있다(카드와 트렌드 화면을 나란히 비교하지 말 것). ③ 시연 후 운영 자동화는 크론 등록 여부를 따로 결정한다.

### 알림 "보기" 클릭 시 뜨던 `Failed to fetch` 오류 — 원인과 방어 추가

- **대상:** apps/web/components/dashboard/OpportunityAlerts.tsx
- **사유:** "보기"를 누르면 개발 화면에 `Runtime TypeError: Failed to fetch`가 떴다. 원인은 서버 500 이었다 — 로컬 API 가 **읽음을 사용자 단위로 바꾸기 전의 옛 코드**로 돌고 있어(테스트 결과를 변경 전과 비교하려고 변경을 잠시 stash 한 순간 `--reload`가 옛 코드를 잡았고 pop 뒤에도 그대로였다) `user_id` 없이 INSERT 하다 `NotNullViolation`으로 500 이 났고, 500 응답에는 CORS 헤더가 없어 브라우저가 "Failed to fetch"로 보고했다. API 를 재시작하면 정상(읽음 호출 204, `rlaalswo` 사용자 1건만 기록, 같은 회사 다른 직원은 그대로 안읽음)임을 실제 화면과 DB로 확인했다. 별개로 읽음 호출이 실패해도 처리되지 않은 예외로 오버레이가 뜨지 않도록 `markRead`·`markAllRead`가 실패를 잡아 목록을 되돌리고 토스트로 알리게 했다(`Promise.allSettled`). **교훈:** `--reload` 개발 컨테이너에서 브랜치를 바꾸거나 stash 하면 재시작 시점의 코드가 잡힐 수 있으니 그 뒤에는 API 를 재시작해 확인한다.

### 2026-09-20 EC2 배포 — 한국관광공사 조직·읽음 사용자 단위·카드 스냅샷 (`24a80a2`)

- **대상:** EC2 백엔드·프론트·DB(`organization`·`app_user`·`opportunity_card`·`opportunity_place`·`notification`), `web-build`
- **사유:** 로컬에서 확인한 변경(한국관광공사 조직, 직위 6단계, 읽음 사용자 단위, 카드 문구, 알림 UI, 지역 초기화)과 팀원 PR #74(기간 직접 입력 복원)를 함께 배포했다. 순서: DB 백업(`~/backup/db-pre-deploy2-2026-09-20-0640.sql.gz`) → 코드 번들 전송(`a1e57d6..24a80a2`) → api 빌드·마이그레이션(`20260920_1200`)·재시작 → `web-build.prev` 보관 후 `deploy-web.sh` → 조직 이름 변경(`SUYEONG`→`KTO`, `sy_ops`→`kto_ops` 제자리, 비밀번호 상태 유지) + 시드 → **카드 스냅샷 복사**(EC2 카드 10장을 삭제하고 로컬 카드 14장·근거 장소 293·알림 14를 한 트랜잭션으로 넣음, 건수 검증 실패 시 롤백). 카드를 지워도 기획 쪽 연결은 끊기기만 하는데 EC2 기획 중 카드 유래는 0건이었다. **검증(EC2):** 수영구 무장애 카드 → 조건 변환 → 기획 생성(10.7초, 3안) → 코스 확정(11곳, `conflicts 0`)까지 통과, 검증용 기획은 삭제했다. 근거 패키지를 못 만들어 카탈로그 폴백 안내가 뜨는 것은 로컬과 같다. **함정:** ① `.dockerignore`가 `scripts/`를 배포 이미지에서 빼므로(`tests/`·`evals/`도) EC2 컨테이너에는 `reset_demo_org.py`가 없다 — `docker compose -f docker-compose.demo.yml run --rm --no-deps -v $PWD/apps/api/scripts:/app/scripts:ro api python scripts/reset_demo_org.py KTO [--yes]`처럼 서버 폴더를 마운트해 실행한다. ② 카드 배치(`app.jobs.opportunity`)는 EC2 크론에 없다 — 돌리면 카드가 EC2 최신 지표로 다시 계산돼 스냅샷이 사라진다(수영구 60.54→58.86, 거제 68.07→54.80). ③ 이 시드는 `gs_ops`·`cc_ops`도 EC2에 새로 만들었다(EC2에는 원래 `admin`·`park`·`kim`만 있었다). **미확인:** EC2 실제 로그인 화면(비밀번호가 필요해 직접 못 봄).

### 기회 카드 임계치 60 → 55, 월간 지표 신선도 기준 분리, 수요강도·다양성 8월 치 수집

- **대상:** apps/api/app/config.py(`OPPORTUNITY_SCORE_THRESHOLD` 60→55, `METRIC_MONTHLY_PUBLISH_GRACE_DAYS` 신설), apps/api/app/metrics/service.py(`compute_freshness`에 `metric_type`, `MONTHLY_METRIC_TYPES`, `monthly_next_due`), apps/api/app/opportunities/scoring.py(docstring), docs/spec/functional-spec.md(F-O1·신선도), apps/api/tests/metrics/test_freshness_monthly.py(신규), 로컬 DB(`metric_snapshot` 수집·복사, `opportunity_card` 재계산)
- **사유(수집):** 수요강도·다양성 보완도가 7월 기준(81일 경과)으로 "확인 필요"가 떴다. API 에 직접 물어보니 **8월 치는 이미 공개**돼 있었다(9월 치만 없음). 월 배치가 9/12 에 8월 치를 요청했을 때는 0건이었는데 그 실행이 "성공"으로 기록돼(월 배치는 이번 달 성공이 있으면 건너뜀) 다음 실행이 10월이고 그때는 9월 치를 요청해 **8월 치가 영영 안 모이는 구조**다(배치 보완은 아직 안 함). 로컬에서 `collect_demand --base-ym 202608`로 수집해 세 월간 지표가 모두 8월 기준이 됐다. 수집 전 로컬 DB 백업 `backup/local-pre-collect-2026-09-20.sql.gz`. **로컬과 EC2 지표를 맞추려고** EC2 가 이미 수집한 `visitor_count` 2,152건·`concentration_30d` 1,122건을 API 재호출 없이 로컬로 복사(`fetch_log_id`는 NULL)하고 `derive_metrics`를 다시 돌렸다. 그 결과 방문자 변화가 수영구 +1.7→−0.6%, 거제 +2.5→−2.0%로 감소세가 돼 점수가 크게 바뀌었다(수영구 60.54→57.53, 거제 68.07→56.63).
- **사유(임계치):** 점수는 4개 지표 백분위의 가중평균이라 중앙값이 약 50이다(248곳, 50.1). 60점은 전국 상위 약 20%인데 카드 재료(장소 데이터)가 있는 19곳 중 통과 지역이 3곳뿐이라 사용자가 비교해 고를 폭이 없었고, 최신 지표로는 수영구·거제·해운대가 모두 빠졌다. **55점 = 전국 248곳 중 상위 약 3분의 1(83곳)** 이고 19곳 중 10곳(카드 31장)이 통과한다. 수영구 여유폭 2.5점. "50점 이상 중 상위 3분의 1"이 아니다(그건 약 62점, 41곳). 시연에 맞춘 조정이 아니라는 점을 분명히 하려고 분포·근거를 명세와 여기에 함께 남긴다. 다른 값(57·58)도 검토했으나 57은 수영구 여유폭 0.5점, 58은 수영구를 제외해 목적에 맞지 않았다.
- **사유(신선도):** 월간 지표는 기준일이 월 1일이고 공개가 월말 2~3주 뒤라 일 단위 기준(45일)이면 정상 데이터도 상시 "확인 필요"였다. 처음에는 경과일 기준을 늘리는 안(55/80일)을 만들었는데, 사용자가 "다음 달 치를 받기 전까지는 최신으로 나와야 하지 않느냐"고 지적했고 맞는 말이라 **경과일이 아니라 "다음 달 치가 나올 때"로 판단**하게 바꿨다 — 기준월 M 의 값은 `M+1월 말일 + 25일`(`METRIC_MONTHLY_PUBLISH_GRACE_DAYS`)까지 `fresh`, 그 뒤에도 최신값이면 `stale`(중간 `aging` 없음). 7월→9/25, 8월→10/25, 9월→11/25. 80일 같은 고정값이면 다음 달 치가 아직 안 나온 정상 최신값에 "확인 필요"가 뜨는 오탐이 생길 수 있었다. 25일은 실측(8월 치가 9/12 에는 없고 9/20 에는 있음)이 두 번뿐인 추정치라 9월 치가 실제로 나오는 시점을 보고 조정한다. 한계: 이 규칙은 "기한이 지났는데 못 받았나"를 보는 것이지 새 달이 공개됐는지 직접 감지하는 게 아니라, 기한 전에 더 새 값이 공개돼 있어도 라벨은 "최신"으로 남는다(수집 배치 보완으로 메운다). 일 단위·예측 지표 기준(14/45일)은 그대로.
- **검증(로컬):** 카드 재계산(`app.jobs.opportunity`) — 게이트 통과 83곳, 카드 생성 17·갱신 14(총 31장, 10개 지역), 알림 21건, Gemini 카드 소개 문구 23회(입력 약 1.9만·출력 약 2.6천 토큰). 신선도 단위 테스트 9개 통과, 전체 테스트 14건 실패는 변경 전과 동일. **미완:** ① EC2 에는 아직 반영하지 않았다(EC2 지표는 여전히 수요강도·다양성 7월) — 백업 → 8월 수집 → 배포 → 재계산 → 로컬과 카드 비교 순서로 진행한다. ② 월 배치가 누락을 되풀이하지 않게 전달과 그 이전 달을 함께 시도하도록 고치는 것. ③ 카드의 "검토 시기"(`review_by` = 계산일 + 30일)는 재계산이 없으면 지나 버린다.

### 기회 카드·트렌드 레이더 화면 정리 (검토 시기 제거, 정렬, 분산 제안 요약, 지역 미선택 상태, 알림 지역 표기)

- **대상:** apps/web/components/dashboard/OpportunityList.tsx, OpportunityAlerts.tsx, apps/web/lib/opportunityCard.ts(`dispersionSummary`), apps/web/lib/regionContext.tsx, apps/web/app/dashboard/page.tsx
- **사유:** ① **"검토 시기" 제거** — 점수가 기준(55) 밑이면 재계산 때 카드가 정리되는 구조라 사용자에게 "검토 시기 ~10.19"는 뜻이 불분명했다. 화면에서만 지웠고(정렬 "검토 임박 순"도 옵션이 하나만 남아 드롭다운째 제거) 백엔드 `review_by`·API 필드는 남겼다 — 컬럼 삭제는 마이그레이션·API 계약·명세 변경이라 카드 재계산 자동화가 자리잡은 뒤 별도로 한다. ② **점수 필터 → 정렬**: "점수 N+"(60/70/80) 선택지는 카드 점수가 55~66이라 무의미해서 "점수 높은 순/낮은 순"으로 바꿨다(서버는 높은 순, 낮은 순은 화면에서 뒤집음). ③ **카드 높이·버튼**: 설명 유무로 카드 높이가 달라 버튼 위치가 제각각이던 것을 `h-full` + 푸터 `mt-auto`로 정렬. ④ **분산형 "분산 제안 요약"**: 방문 분산형(F-O3)은 규칙 기반이라 LLM `pitch`가 원래 없다(설계 결정 5). 테마 카드의 "AI 참고 설명" 자리에 근거 장소(중심·연관 관광지 이름)만으로 조립한 요약을 같은 모양·같은 배경색으로 보여준다. AI 가 쓴 글이 아니므로 "AI"라고 적지 않고, 근거 밖 지명은 쓰지 않는다. 문장 틀만 고정이고 이름·개수는 카드별 데이터다(수영구·유성구·거제 실측 확인). LLM 설명을 붙이는 안은 프롬프트 마이그레이션이 필요해 시연 뒤로 미뤘다(호출량은 재계산당 약 +10회로 크지 않음). ⑤ **홈 알림에 광역+기초 표기**("부산광역시 수영구") — 대구 중구·부산 중구처럼 이름이 같은 지역이 구분되지 않았다. 화면의 지역 목록에서 찾아 붙이며 없으면 기초 이름만 쓴다. ⑥ **지역 선택기 버그**: "기초 지역 선택" 안내 항목이 빈 값으로 선택돼 현재 지역이 비면 화면 전체가 "지역을 찾을 수 없습니다"가 되고 아무것도 못 고르던 문제. 처음에는 안내 항목을 선택 불가로 막았는데 사용자가 "누를 수는 있어야 한다"고 지적해, **빈 값 = "지역 미선택" 상태로 허용**하고 트렌드 영역은 오류 대신 "지역을 선택해 주세요" 안내를, 기회 카드는 전국 카드를 보여주게 했다. **검증:** 실제 화면에서 미선택 시 안내 표시·오류 없음·카드 31장 확인, 알림 지역 표기·블록 색 일치 확인, `tsc`·eslint 통과.

### 정정 — 로컬 API 컨테이너는 코드를 자동으로 다시 읽지 않는다(`--reload` 없음)

- **대상:** docker-compose.yml(수정 안 함, 원인만 기록), 앞선 change-log 항목 "알림 '보기' 클릭 시 뜨던 `Failed to fetch` 오류"의 원인 설명
- **사유:** 로컬 compose 의 api 실행 명령에 `--reload`가 **없다**(주석은 "코드를 고치면 --reload 가 잡아준다"고 적혀 있어 오해하기 쉽다). 그래서 백엔드 코드를 고쳐도 `docker compose restart api` 전까지 서버는 옛 코드로 돈다. 앞 항목에서 "stash 하는 순간 `--reload`가 옛 코드를 잡았다"고 쓴 원인 설명은 **틀렸다** — 실제로는 자동 재시작 자체가 없었고 읽음을 사용자 단위로 바꾼 코드가 서버에 올라오기 전이라 옛 코드가 `user_id` 없이 INSERT 해 500 이 났다. 같은 원인으로 월간 신선도 수정(방문자 변화 8/1 값)도 화면에 반영되지 않아 "확인 필요"가 그대로 떴다. api 재시작 후 네 지표 모두 "별도 미확인 항목 없음"으로 정상 표시됨을 화면으로 확인했다. **교훈:** 백엔드를 고친 뒤에는 로컬에서도 `docker compose restart api`를 하고 확인한다. compose 에 `--reload`를 넣을지는 별도로 정한다.

### 근거 모달의 "확인 필요" 행과 운영시간·요금 안내를 필요한 곳에만 표시

- **대상:** apps/web/components/dashboard/EvidenceModal.tsx(`variant`), apps/web/app/proposals/[id]/page.tsx(`variant="place"`)
- **사유:** 근거 모달(`EvidenceModal`)은 트렌드 레이더·홈 알림·기획 상세가 공용으로 여는데, 문제없는 지표에도 "확인 필요 — 이 지표에 별도 미확인 항목 없음"(제목과 내용이 모순)과 "운영시간·요금·예약·이동시간은 공공데이터로 확정할 수 없어 …"(통계 지표와 무관한 문구)가 항상 붙어 "왜 여기 있죠?" 질문을 부를 수 있었다. **원칙("확정할 수 없는 것은 단정하지 않는다")은 유지**하고 표시만 조건부로 바꿨다 — `variant="metric"`(기본: 트렌드 지표·기회 카드/알림)은 "확인 필요" 행을 실제 이유(`note`: 기준일이 오래됨, 일부 근거 장소 미매칭 등)가 있을 때만 보이고 운영시간 안내는 붙이지 않는다. `variant="place"`(기획 상세의 코스·후보 장소 근거)는 지금처럼 행과 안내를 항상 보여준다. 기획서 코스의 장소별 "확인 필요" 태그, 후보 비교의 이동시간 안내, 랜딩의 원칙 소개는 그대로다. **검증(로컬 화면):** 4개 지표 모달은 행·안내 모두 없음, 수영구 기회 카드 3개 모달은 근거 장소 미매칭 `note` 때문에 "확인 필요" 행만 있고 운영시간 안내는 없음, `tsc`·eslint 통과. **미검증:** 기획 상세(`place`) 모달 — 로컬 한국관광공사 계정에 기획이 없어 화면으로는 못 열어 봤다(코드상 `variant="place"`가 전달됨).

### 근거 모달 "확인 필요" 행 모양 정리 (알약 제거, 블록으로 통일, 문구 쉽게)

- **대상:** apps/web/components/dashboard/EvidenceModal.tsx, apps/web/lib/opportunityCard.ts(`cardEvidence`의 `note`)
- **사유:** 행 제목 "확인 필요", 옆의 "⚠ 확인 필요" 알약, 설명 문장이 세 번 반복되고 설명이 알약 아래 줄로 떨어져 서로 무관한 글처럼 보였다(사용자 지적). 알약을 없애고 경고 아이콘과 설명을 카드의 "AI 참고 설명"·"분산 제안 요약"과 같은 배경의 블록 하나에 넣었다. 문구도 내부 용어("국문 관광정보와 이름이 매칭되지 않아")를 풀어 "일부 근거 장소는 관광공사 장소 정보에서 같은 이름을 찾지 못해, 주소·분류 같은 상세 정보를 함께 보여 드리지 못했습니다."로 바꿨다(사유 자체는 카드 근거 장소 중 `place_id`가 없는 행이 있을 때). **검증:** 로컬 화면에서 블록 표시 확인, `tsc`·eslint 통과. 문구 변경 뒤 화면은 다시 열어 보지 않았다.

### 2026-09-20 EC2 배포 2차 — 임계치 55·월간 신선도·화면 개선, 카드는 스냅샷 복사 없이 EC2에서 직접 계산 (`220505e`)

- **대상:** EC2 백엔드·프론트·DB(`metric_snapshot`, `opportunity_card`·`opportunity_place`·`notification`), `web-build`
- **사유:** PR #76 을 배포했다. 순서: DB 백업(`~/backup/db-pre-deploy3-2026-09-20-0935.sql.gz`, 42MB, 테이블 30개) → 코드 번들 전송(`24a80a2..220505e`, 마이그레이션 없음) → api 빌드·재시작(EC2 에서 임계치 55.0·월간 신선도 코드 확인) → `web-build.prev` 보관 후 `deploy-web.sh`(번들에 `localhost:8000` 0건) → **수요강도·다양성 8월 치 수집**(`collect_demand --base-ym 202608`, 112호출·실패 0) + `derive_metrics` → **카드 재계산 수동 1회**(`app.jobs.opportunity`). 이전 배포처럼 로컬 카드를 복사(스냅샷)하지 않았다 — 로컬 지표를 EC2 가 수집한 원본(`visitor_count`·`concentration_30d`)으로 맞춰 둔 상태라 EC2 가 자기 데이터로 계산해도 로컬과 같아야 했고, 실제로 **10개 지역·31장의 지역별 카드 수와 점수가 로컬과 완전히 일치**했다(게이트 통과 83곳, 카드 생성 17·갱신 14, 알림 21건). 카드 소개 문구(Gemini)는 23회. 이어서 양쪽 DB 에서 테스트로 생긴 한국관광공사(`KTO`)의 기획(EC2 4·로컬 2)과 읽음 기록을 `reset_demo_org.py`로 지워 초기 상태로 되돌렸다(계정·비밀번호·수집 데이터·카드는 그대로, 곡성군청 기획 6건은 그대로). **주의:** ① EC2 크론에는 카드 배치가 없다 — 그대로 두면 카드는 이 시점 값으로 고정되고, 시연 직전 필요하면 수동으로 1회 다시 계산한다(경계 지역 수영구 57.5·해운대 56.4 는 하루 ±1~3점 흔들려 들어가고 빠질 수 있다). ② 월 배치(`collect_demand`)는 "전달"만 요청해 10월 실행 때 9월 치가 아직 없으면 0건이 성공으로 기록돼 또 한 달을 놓친다 — 시연이 10월 하순 이후면 배치 보완이 먼저다(미완). ③ 이번에 기획 생성·근거 모달(`place`)·로그인 이후 화면은 EC2 에서 직접 확인하지 못했다(네가 확인).

### 자동 배치 확장 — 카드 매일 재계산, 월간 수집 누락 보완, 청킹·임베딩 유지

- **대상:** apps/api/app/jobs/collect.py(`JOBS`·`_demand_months`·`_run_target`·`SystemExit` 방어), apps/api/app/config.py(`OPPORTUNITY_JOB_ENABLED`·`EMBEDDING_JOB_DAILY_CAP`·`EMBEDDING_JOB_BATCH_GAP_SEC`), apps/api/app/rag/collect_embeddings.py(`max_chunks`·`gap_sec`), apps/api/tests/jobs/test_collect_schedule.py(신규), docs/spec/deployment-spec.md
- **사유:** 사용자가 "항상 최신으로 유지되게, 기회 카드도 항상 바뀌게" 요청(임계치 55라 카드가 넉넉히 뜨니 매일 갱신해도 된다는 판단). ① **카드 자동 재계산** — `derive_metrics` 직후 `opportunity_cards` job 추가. 별도 crontab 줄 대신 기존 `app.jobs.collect` 한 줄에 통합해 EC2 crontab 변경이 필요 없다. 카드는 제자리 갱신이라 사용자별 읽음 기록이 유지되고, 알림은 새 카드·점수 ±10 변동일 때만 생긴다. 시연 중 카드가 바뀌면 곤란할 때는 서버 `.env`에 `OPPORTUNITY_JOB_ENABLED=false`. 경계 지역(수영구 57.5·해운대 56.4)은 하루 ±1~3점 흔들려 카드가 생겼다 사라질 수 있다. ② **월간 수집 누락 보완** — `collect_demand`·`collect_places`를 `monthly`→`weekly`로, 수요 지표는 전달과 그 이전 달을 함께 요청. 공개 전에 돈 실행이 "성공(0건)"으로 기록돼 한 달을 영영 놓치던 구조를 없앴다(주 1회 재시도, 이미 받은 달은 호출 없이 건너뜀, 주당 수십 호출). ③ **청킹·임베딩 유지** — `collect_chunks`(주 1회, 상세 소개문 API 호출 없이 이미 받은 데이터로만)와 `embed_chunks`(매일 300건 상한, 배치 사이 62초 대기, 맨 뒤에 실행해 다른 job 을 막지 않음). 기획 생성 때 조건을 임베딩하는 호출 몫과 손으로 돌리는 임베딩 몫을 남기려고 상한을 둔다(`EMBEDDING_JOB_DAILY_CAP=0`으로 끔). ④ 수집기 일부가 `SystemExit`로 중단해 오케스트레이터 전체가 죽을 수 있어 job 단위로 잡는다.
- **검증(로컬):** 자동 배치 job 4개(`collect_demand`·`collect_chunks`·`opportunity_cards`·`embed_chunks`)를 실제 오케스트레이터 경로로 실행 — 카드 재계산 31장 갱신·알림 0건(변화 없음), 임베딩 20건 처리·상한 메시지 확인, `JOB_RUN` 기록 확인. 단위 테스트 5개 추가, 전체 실패 14건은 기존 그대로. **부작용(정직하게 기록):** 검증 스크립트의 첫 시도가 도중에 실패하기 전에 `collect_chunks`를 수집 대상 19개 지역 전체에 실행해 로컬 청크가 6,325→9,239개로 늘었고 임베딩 대기분이 약 5,300건이 됐다(자동 배치가 어차피 하게 될 일을 먼저 한 것). **미확인:** EC2 에서 새 배치가 처음 도는 결과(내일 13:00 KST 크론), 메모리(여유 약 400MB)에서 청킹·카드·임베딩을 한 번에 돌릴 때의 여유. 임베딩은 로컬과 EC2 가 같은 API 키를 쓰면 일일 한도가 합산된다(같은 키인지 미확인).

### EC2 배치 크론 시각 수정 — 낮 13:00 KST → 새벽 04:00 KST

- **대상:** EC2 crontab(`0 4 * * *` → `0 19 * * *`, 서버에서만 바뀜, 백업 `~/crontab.backup-20260920`), docs/spec/deployment-spec.md 7-1
- **사유:** 배포 명세는 배치를 트래픽 없는 새벽에 돌리라고 하는데(4-1의 메모리 여유 약 400MB 경고 포함), EC2 crontab 은 `0 4 * * *`이고 **서버 시간대가 UTC**라 실제로는 한국 시간 **낮 13:00**에 돌고 있었다. 이번에 배치에 카드 재계산·청킹·임베딩(배치 사이 대기 포함)이 들어가 더 오래 걸리게 됐고, 시연이 낮·저녁에 있으면 시연 도중 카드가 바뀔 수 있어 새벽으로 옮겼다. 다음 실행은 서버 19:00 UTC = 한국 04:00(2026-09-21 새벽)이다. 명세에도 "UTC 서버라 KST 04:00 = `0 19 * * *`"를 적었다.
- **검증:** `crontab -l`로 변경 확인. **미확인:** 새 시각의 첫 실행 결과(내일 오전 `job_run`·`~/collect.log`로 확인한다).

### 청킹 9,239개 무결성 확인 (로컬)

- **사유:** 자동 배치 검증 중 `collect_chunks`가 수집 대상 지역 전체에 실행돼 청크가 6,325→9,239개로 늘어 데이터가 꼬였는지 점검했다. 결과: 같은 키(place·유형·테마·출처·순번) 중복 0건, 장소가 없는 고아 청크 0건, **5,296개 장소 전부가 소개문 청크를 가짐**(이전에는 일부 장소에 청크가 없었다), 소개문 7,745·테마 1,494. 이미 임베딩된 청크는 그대로 유지됐고(3,979개, 내용이 바뀐 1건만 재임베딩 대상), 임베딩 대기분이 약 5,260건으로 늘었다. 원래 새 청크는 전용 유니크 키로 upsert 하고 이미 소개문 청크가 있는 장소는 건너뛰므로 기존 데이터를 덮어쓰지 않는다.

### 문서 전면 점검 — 시연 조직(곡성·춘천 → 한국관광공사) 반영, 낡은 서술 정리, 평문 비밀번호 제거

- **대상:** README.md, CLAUDE.md, docs/requirements.md(5.2·5.4), docs/team-conventions.md, docs/spec/{screen-design,api-contract,data-model,deployment-spec,test-plan,backend-structure}.md, docs/frontend-progress.md, docs/checklist-team1·2.md(이력 배너), apps/api/app/seeds.py, docker-compose.yml(주석)
- **사유:** 오늘 바뀐 기능(시연 조직 KTO, 읽음 사용자 단위, 카드 임계치 55·화면·근거 모달, 월간 신선도, 자동 배치, 크론 시각, `reset_demo_org.py`)이 문서에 반영돼 있지 않거나 옛 서술과 어긋나 있었다. ① **시연 조직**: 처음에 예시로 만든 곡성군청·춘천투어(`GOKSEONG`·`CHUNCHEON`, `gs_ops`·`cc_ops`)를 시드에서 제거하고 문서의 시연 계정·지역 서술을 한국관광공사(`KTO`)·기본 지역 수영구로 바꿨다 — README 시드 계정, CLAUDE.md 데모 지역, requirements 5.2·5.4, team-conventions 로그인 식별자, screen-design 로그인·조직 관리 목업, data-model·api-contract 예시, deployment-spec 시연 계정·`COLLECT_TARGET_REGIONS`(19개 지역), test-plan 9.3(초기 선정은 "초기 기록"으로 남기고 현재 시연 안내 추가). **곡성·춘천 실측 근거(A4 0건 등)·테스트 데이터·평가셋·수집 대상 지역 목록은 지우지 않았다** — 데이터 적재 결정의 근거이거나 실제 수집 지역이다. ② **기능 서술 갱신**: screen-design S1(알림 UI)·S2(지역 미선택·카드 설명 블록·검토 시기 제거·M1 모달 variant), api-contract·data-model 읽음(회사별→사용자별), backend-structure jobs(자동 배치 구성), README 자동 배치·초기화 절, "uvicorn --reload" 서술 정정(compose 에 `--reload`가 없어 백엔드 수정 뒤 `docker compose restart api` 필요). ③ **이력 문서 표기**: 체크리스트 2종에 "그 시점 기록이라 현재와 다를 수 있다" 배너, frontend-progress 갱신. ④ **평문 비밀번호 제거**: `docs/frontend-progress.md`에 시드 계정 `CHUNCHEON/admin`의 변경된 비밀번호가 평문으로 적혀 있었다(과거 커밋에는 남는다). 문서에서 지웠고 문서·저장소에 비밀번호를 적지 않는 규칙을 README·deployment-spec 에 명시했다. **후속 필요:** 그 비밀번호를 쓴 계정이 남아 있는 환경(로컬·EC2)에서 비밀번호를 폐기하거나 계정 자체를 삭제한다(아래 DB 정리 항목).
- **하지 않은 것:** 로컬·EC2 DB 에 이미 있는 곡성군청·춘천투어 조직·계정·기획의 삭제(데이터 삭제라 별도 확인 후 진행), 체크리스트·external-api-spec 등의 이력·실측 서술 개정.

### 공모전 규정 대응 — 화면의 공사 지칭 제거, 심사용 공개 계정, 홍보물 사진·다국어 계약 수정

- **대상:** `apps/web/app/{page,home/page,login/page}.tsx`, `apps/web/components/ui/AppNav.tsx`, `apps/web/components/documents/PromoPanel.tsx`, `apps/web/lib/opportunityCard.ts`, `apps/web/types/proposalDetail.ts`, `apps/api/app/seeds.py`
- **사유:** 공모전 공지가 **"개발 서비스 내 «한국관광공사»·«KTO» 등 공사 지칭 단어·로고 사용 금지"**를 명시하는데, 화면 4곳(랜딩 뱃지·근거 문단, 홈 뱃지, 사이드바 «데이터 근거 우선 원칙»)과 시연 조직(`KTO`/"한국관광공사" + 실제 팀명 5개)이 그대로 노출되고 있었다. 조직명·부서명은 헤더에 상시 표시돼 사칭으로도 읽힌다. 문구는 "공공 관광데이터"로 바꿨다 — 기관명이 아니라 데이터 종류를 가리키는 말이라 규정에 걸리지 않으면서 출처는 유지된다. 홈 뱃지는 h1·사이드바와 3중 중복이라 문구를 바꾸는 대신 지웠다. **금지 대상은 기관을 식별하는 말이지 "관광" 같은 일반명사가 아니다**(공모전 명칭과 지정과제 자체가 관광이다) — 조직명은 특정 기관을 가리키지 않는 일반명사 조합(`DEMO`/"관광기획센터")으로 뒀다.
- **심사용 계정:** 공지가 지정 형식(`openapi` / `2026openapi!`)의 테스트 계정을 요구하고, 없으면 "서비스 확인 불가"로 심사 제외 사유가 된다. 이 계정만 `must_change_password=False` 로 둔다 — 임시 비밀번호 상태면 첫 로그인이 변경 화면에서 막히고(`auth/deps.py::get_active_user`), 심사위원이 비밀번호를 바꾸는 순간 제출 서류의 값이 무효가 되며 세션도 전부 끊긴다(`change_password`). 비밀번호 찾기가 없어 되돌릴 경로도 없다. 같은 이유로 이 계정만 별도 비밀번호를 쓴다 — 직원 계정과 `SEED_ADMIN_PASSWORD` 를 공유하면 하나를 공개하는 순간 전부 열린다.
- **조직 이관:** 새 조직을 만들고 옛 조직을 두면 거기 달린 기획(`Proposal.org_id`, CASCADE)이 화면에서 사라진다. `_migrate_legacy_org()` 로 `KTO` 행의 코드·이름을 갱신해 기존 데이터를 그대로 들고 온다. 이관하면 옛 계정(`kto_*` 6개)도 따라오는데 부서명이 실존 팀명이라 조직 관리 화면에 그대로 노출된다 — `_drop_legacy_users()` 로 지우되, 기획을 가진 계정은 `owner_user_id` 가 RESTRICT 라 건너뛰고 경고만 남긴다.
- **로그인 회사코드:** 공지가 제출하게 하는 자격증명은 ID·PW 둘뿐인데 폼은 회사코드까지 3칸이라, 심사위원이 그 값을 모르면 로그인 자체가 불가능했다. 조직은 시드로만 생기고(`Organization(` 호출부가 `seeds.py` 하나뿐) 현재 하나뿐이라, 입력 칸을 없애고 `ORG_CODE` 상수로 채워 보낸다. **백엔드는 무변경** — `LoginRequest.orgCode` 가 `min_length=1` 필수라 값 자체는 계속 보내야 한다. 조직이 둘 이상 생기면 상수를 지우고 칸을 되살린다.
- **홍보물 계약 불일치(버그):** `PromoResponse.photos`·`languages` 가 `list[dict]` 라 스키마가 키 이름을 잡아 주지 않는데, 프론트 타입이 백엔드가 실제로 만드는 키와 달랐다(`name`/`source` ↔ `placeName`/`sourceApi`, `code`/`label`/`available` ↔ `lang`/`sourceApi`/`availablePlaces`). 그래서 데이터가 있어도 화면에 `undefined` 가 찍혔고 다국어는 항상 "미제공"으로 보였다. 타입을 응답에 맞추고, 썸네일은 **`thumbUrl ?? url` 폴백**으로 띄운다 — A9 는 `thumb_url` 이 0%·`url` 이 100%라 폴백이 없으면 사진이 한 장도 안 뜬다(실측 7,059행). 외부 URL이라 `next/image` 대신 `<img>` 를 쓴다(도메인을 `next.config.ts` 에 등록하지 않아도 되고, 등록하면 공사 도메인이 설정에 남는다). 프론트 `SOURCE_API_LABEL` 에 A9·A10·A12 가 빠져 있어 코드(`"A9"`)가 그대로 노출되던 것도 백엔드 `API_LABEL` 과 맞췄다.
- **검증:** `tsc --noEmit`·`eslint`·`next build` 통과(`<img>` 경고 1건은 위 사유로 의도한 것). 로컬 시드 2회 실행 — 이관·생성·삭제 모두 정상, 재실행 안전. 확정 기획안으로 `promo()` 직접 호출해 사진 2건·영문 1건 반환 확인, 썸네일 URL HTTP 200(319KB·403KB) 실측. 배포 산출물(`web-build/`)과 `.next/{static,server/app}` 금지어 전수 0건. **개발 기간 중 배포본(18:37)에는 `dashboard.html`·`home.html`·`org.html`·`proposals.html` 에 금지어가 pre-rendered 돼 있었다** — 재빌드로 교체했다.
- **미확인:** EC2 반영(배포 후 `openapi` 실제 로그인, 옛 `kto_*` 삭제 결과). 사진·영문 커버리지는 코스 장소의 9%·2.6%로 낮다 — 사진은 A1(음식점·업소 위주)과 A9(관광명소 위주)가 다른 집합이라 구조적이고, 영문은 A10 수집이 대상 지역 2곳 시절(2026-08-19)에 멈춰 있어 재수집 대상이다.

### 근거 모달 문구의 «한국관광공사» 제거 (`catalog_evidence.py`)

- **대상:** `apps/api/app/proposals/catalog_evidence.py`
- **사유:** 공지의 "개발 서비스 내 공사 지칭 단어 사용 금지"에 걸린다. 이 `note` 는 프론트 `EvidenceModal` 이 그대로 렌더링해 심사위원이 «근거 보기»를 열면 보인다. 직전 점검이 **프론트 소스·배포 HTML 만** 봐서 백엔드가 만들어 내려주는 문자열을 놓쳤다 — 화면 문자열은 백엔드 응답 안에도 있다. "공공 관광데이터"로 바꿨다.
- **검증:** EC2 `evidence` 에 옛 문구 198행이 있으나 전부 삭제된 기획의 고아 행이다(`owner_type`이 다형이라 FK CASCADE 없음). 살아 있는 기획과 연결된 행은 0이라 화면에 나오지 않는다 — 지우지 않았다.

### 홍보물 사진 촬영자 표기의 공사 지칭 제거, «관련성 확인» 라벨 정리

- **대상:** `apps/api/app/documents/service.py`, `apps/web/components/documents/PromoPanel.tsx`
- **사유:** A9 `galPhotographer` 는 «한국관광공사 이범수»처럼 **기관명 + 이름**으로 오는데(사진 16,858장 중 10,246장, 61%) 썸네일 UI 가 그대로 화면에 찍어 "개발 서비스 내 공사 지칭 단어 사용 금지"에 걸렸다. 썸네일을 새로 만들면서 생긴 노출이라 이전 점검에서는 없었다. 백엔드 `_photo_credit()` 에서 «한국관광공사»·«KTO» 를 떼고 개인 이름만 남긴다(기관명 단독 11건은 표기 생략). **`부산관광공사`(649건)는 다른 기관이라 그대로 둔다.** 프론트에서 정규식으로 가리면 그 단어가 JS 번들에 들어가 화면 노출은 아니어도 배포 산출물 금지어 0건 기준이 깨지고 응답 JSON 에도 원문이 남아 백엔드에서 처리했다.
- **라벨:** «관련성 확인»은 확인된 사진 대부분에 붙는 표시라 잡음이었다. 확인된 사진은 표시를 없애고, 미확인만 «확인 필요»로 남긴다 — `CLAUDE.md` 하드룰(확인 필요 표기)을 지키되 정보가 없는 쪽은 뺐다.
- **검증:** `_photo_credit` 단위 확인('한국관광공사 이범수'→'이범수', '한국관광공사'→None, '부산관광공사' 유지, None→None). `tsc`·`build` 통과, `web-build` 금지어·localhost 0건.

### 공모전 제출 직전 EC2 반영 기록·실측·인수인계, 로그인 실패 문구 정정

- **대상:** `apps/api/app/auth/service.py`(로그인 실패 문구), `README.md`·`CLAUDE.md`·`docs/{requirements,team-conventions,checklist-team1,frontend-progress}.md`·`docs/spec/{api-contract,data-model,screen-design,deployment-spec,test-plan,functional-spec,external-api-spec}.md`
- **사유(문구):** 회사코드 입력칸을 화면에서 뺐는데 실패 문구가 여전히 «회사코드, 아이디 또는 비밀번호가…»라 심사위원이 비밀번호를 틀리면 화면에 없는 칸을 가리켰다. «아이디 또는 비밀번호가 올바르지 않습니다.»로 바꿨다 — 어느 쪽이 틀렸는지 구분해 알려주지 않는 F-A1 원칙은 그대로다(두 분기 모두 같은 문구). 문구를 단언하는 테스트는 없다(전수 grep).
- **사유(문서):** 시연 조직이 `KTO`/한국관광공사에서 `DEMO`/관광기획센터로 바뀌고 로그인 화면에서 회사코드 칸이 사라져 README·요구사항·화면설계·API 계약·데이터 모델·배포 명세의 시연 계정·로그인 서술이 낡았다. 실존 팀명 5개도 문서 목업에서 일반명으로 통일했다. `CLAUDE.md` 확정 사항에 **«화면에 나가는 문자열에 공사 지칭 금지»**를 하드룰로 올렸다 — 프론트 소스만 점검해서 백엔드 응답 문자열(근거 `note`)과 공공API 원문(촬영자)을 놓친 일이 두 번 있었다.
- **EC2 수동 작업 기록(2026-09-20 밤):** ① `pg_dump` 백업 `~/backup-pre-compliance-20260920-1235.sql.gz`(41MB) ② 코드 `cfeecc6`→`120d2d5`→`bd49234`→`65db1ff` 를 `git bundle` 로 전달 ③ api `build`+`up -d`, `web-build` rsync+web 재시작 ④ `python -m app.seeds` 로 `KTO`→`DEMO` 이관·`openapi` 생성·옛 `kto_*` 5개 삭제 ⑤ 기획을 가진 `kto_ops` 는 RESTRICT 라 남았고 **사용자 승인 후** 그 기획 2건(편집이력 6건 CASCADE)과 계정을 SQL 로 삭제했다 — 수집 데이터(청크·임베딩·미디어·지표)는 그대로임을 행 수로 확인 ⑥ `collect_media --regions 27110,26500 --only A10 --eng-overview` 재수집(개발 기간 호출건수 집계 안에 들도록 마감 전에 돌렸다). **실수 1건:** `git fetch origin` 이 실패했는데 이어 쓴 `git reset --hard origin/develop` 가 낡은 ref 로 후퇴시켰다 — reflog 로 즉시 복구, 컨테이너 재기동 전이라 영향 없음(`deployment-spec.md` 6-2 에 기록).
- **실측(판단 근거):**
  - **로컬과 EC2 는 서로 다른 데이터를 가진다.** 청크 로컬 9,239 vs EC2 6,325, 임베딩 3,979 vs 3,703, `place_media` 로컬 7,452 vs EC2 19,515, 지표 36,471 vs 36,501. 어느 한쪽 덤프도 전부를 담지 않는다 — 팀원 전달 시 이 점을 안다(`checklist-team1.md` 0장 5번).
  - **사진·영문 커버리지**는 코스 장소의 약 10~25%·10~15%(EC2 기획안 8건). 지역별로는 경주·서귀포·종로·해운대가 넉넉하고 전주 완산·수원 팔달·청주 상당·천안 동남은 사진 0. 기회 카드가 있으면서 풍부한 곳은 해운대구(카드 3·둘 다 18곳)와 대구 중구(카드 3·9곳)다. 근거·표는 `functional-spec.md` F-G3.
  - **기능설명서 API 목록은 15개**(13 + A9 + A10, **A12 제외**): A9·A10 은 기획안 8건 모두에서 실제로 홍보물에 붙었고 A12 는 0건이었다. 잘못 적으면 인증키 호출 기록과 대조돼 허위 기재로 보일 수 있어 적은 쪽이 안전하다.
  - **Gemini 사용량:** EC2 오늘 39건(기획 3안 9·카드 소개문 배치 30)·오류 0, 앱 상한 300. 홍보물은 LLM 을 쓰지 않는다. 배치는 매일 30~46건. 구글 쪽 정확한 무료 티어 한도는 대시보드에만 있어 **미확인**.
  - **홍보물 사진·영문은 기획 생성·RAG·기회 카드에 영향이 없다**(`place_media` 를 읽는 곳이 `documents/service.py` 하나).
- **결정:** 서비스명은 `뜰지도 — 관광데이터 기반 AI 여행상품 기획 지원 서비스` 로 콘텐츠랩 입력·PDF 표지·PDF 2쪽을 통일한다. 스크린샷은 배치로 카드가 바뀌어도 그대로 제출한다(카드를 콕 집어 설명하지 않는다).
- **미확인:** 브라우저에서 `openapi` 로그인·썸네일 실제 표시, 기능설명서 공식 양식 대조, 인증키 제출값. 남은 일 전체는 `checklist-team1.md` 0장 «2026-09-20 밤 인수인계».

### 팀원 PR #84 가 다시 넣은 «한국관광공사 공식 관광정보» 문구 제거 (`documents/service.py`, `CourseStory.tsx`)

- **대상:** `apps/api/app/documents/service.py`(운영 기획서 일정·근거·데이터 근거 문장 3곳), `apps/web/components/documents/CourseStory.tsx`(코스 스토리 문장·출처 라벨 2곳)
- **사유:** 공모전 공지의 "개발 서비스 내 공사 지칭 단어 사용 금지". 팀원 PR #84(`feat/promo-studio-current`)가 내 머지 사이에 들어와 **이미 지웠던 문구를 문서 생성기와 화면에 다시 넣었다**(«…한국관광공사 공식 관광정보를 N월 N일에 조회했습니다» 등). 내 PR #85 의 백엔드 재빌드에 그 변경이 함께 실려 **라이브 서비스가 그 문구로 운영 기획서를 만들고 있었다**(발견 직후 수정). «공공 관광데이터»로 바꿨다. OpenAPI 스키마 `description`(`/api/docs` 는 demo 에서 꺼짐)과 `regions/seed.py` 독스트링은 화면에 안 나가 두었다.
- **교훈:** 이 규칙은 코드가 아니라 **사람이 모르면 다시 깨진다.** `CLAUDE.md` 확정 사항에 하드룰로 올렸지만 팀원이 읽어야 효력이 있다 — 팀원에게 알린다. 배포 직전에는 소스가 아니라 **빌드 산출물과 실제 문서 생성 결과**를 검사한다.
- **함께 배포된 팀원 변경(#84):** `documents/{service,router,schema,template_service}.py`(홍보 스튜디오·양식 업로드), `config.py`(`PROMO_CHANNELS` 글자 상한 인스타 150→1200·블로그 800→3000·보도자료 제거, `SUMMARY_MAX_CHARS` 삭제 — 참조처 없음 확인), `scripts/regional_readiness.py`, 프론트 `CourseStory`·`CourseEditor`·`PromoPanel` 등 22개. 나는 이 변경을 리뷰하지 않았다 — 홍보물 화면은 배포 뒤 직접 확인이 필요하다.

### 일정 미리보기 장소별 «확인 필요» 알약 제거, 근거 모달의 빈 «확인 필요» 행 숨김 (`CandidateCompare.tsx`, `EvidenceModal.tsx`)

- **대상:** 기획 상세 일정 미리보기(`CandidateCompare`)의 장소별 `UnverifiedTag`, 근거 모달(`EvidenceModal`)의 «확인 필요: 이 근거에 별도 미확인 항목 없음» 행
- **사유:** 모든 장소에 «▲ 확인 필요»가 똑같이 붙어(운영시간·요금·예약은 어느 장소든 공공데이터로 확정 못 하므로) 정보가 없는 반복 잡음이 됐다. 원칙(TTJ047·048 «단정하지 않는다»)은 유지하고 **표시 방식만** 바꿨다 — 장소별 알약은 없애고 목록 하단 한 줄 안내(«운영시간·요금·예약은 공공데이터로 확정할 수 없어 방문 전 확인이 필요합니다»)로 모았다. 모달은 실제 사유(`note`)가 있을 때만 «확인 필요» 행을 보이고, 하단 안내 문단은 그대로 둔다.
- **그대로 둔 것:** 문서 하단 «확인 필요» 섹션(TTJ048 고정), [확정] 전 미확인 경고 체크(TTJ047), 사진 «확인 필요»·기획 품질 카드의 «근거 확인 필요» — 확정 차단 규칙과 문서 계약에 연결돼 있다.

### 장소별 «추천 이유»에서 내부 점수·순위 숫자 제거, 기회 카드 근거와 같은 평문으로 통일 (`rag/attribution.py`)

- **대상:** `attribution.build_reasons`(추천 이유 조립), `proposals/candidate_planning._reason_text`(이음 문자 `; `→공백), 테스트 `tests/rag/test_attribution_reasons.py`(신규)·`test_candidate_generation.py`, 스모크 `place_attribution_smoke.py`
- **사유:** 근거 모달 «추천 이유»에 «조건 적합도 5위 / 근거 후보 16곳 (리랭킹 점수 0.725); 데이터 충족도 0.71 — 주소·분류·이미지·좌표·소개문 기재 비율», «기초지자체 중심 관광지(A4)» 같은 내부 지표가 그대로 나갔다. **09-20 에 지운 것은 기회 카드(`cards.py`)의 `reason` 뿐이었고 장소별 추천 이유(`build_reasons`, TTJ058 1차)는 손대지 않았다** — 다시 들어온 게 아니라 처음부터 남아 있었다(그때 «내부 기준 숫자가 사용자에게 거부감»이라는 판단을 다른 생성 지점에 일반화하지 못한 내 누락). 테마·중심·분산 후보는 «…로 확인된 장소입니다.» 형태의 평문으로, 순위는 상위 5위 이내일 때만 숫자 없는 «요청 조건과 특히 잘 맞는 상위 후보입니다.»로 바꿨고, «데이터 충족도» 바닥 문장은 다른 이유가 없을 때만 «공공 관광데이터에서 확인된 장소입니다.»로 둔다. 순위·점수는 `rerankScore`·`dataCompleteness` 필드에 그대로 남아 추적성은 유지된다.
- **프론트가 이 문장을 키워드로 검색한다**(`CandidateCompare`·`CourseEditor` 필터, `coursePresentation`) — 테마 이름은 문장에 그대로 남겼다.
- **저장된 기획은 옛 문장 그대로다:** 추천 이유는 기획 생성 시점에 저장되므로 이미 만든 기획(스크린샷의 수영구 기획 등)은 옛 문장이 남는다. 새로 만든 기획부터 바뀐다 — 시연용 기획은 다시 만들어야 한다.

### 기획서 «장소별 관광 근거» 에서 장소 설명 중복 제거 (`documents/service.py`)

- **대상:** `evidence_by_place`(운영 기획서 «장소별 관광 근거» 섹션)
- **사유:** 같은 장소 설명이 «코스 구성»과 «장소별 관광 근거» 두 섹션에 똑같이 나가 읽는 사람이 같은 문장을 두 번 읽었다. 팀원 PR #92 가 «장소 설명은 한 번만» 테스트(`test_document_keeps_each_place_description_once`)를 추가했지만 코드를 고치지 않은 채 머지돼 `develop` 에서 실패하고 있었다. 설명은 일정에 어울리므로 «코스 구성»에 두고, «근거» 섹션은 선정 이유·조회 시각만 남겼다.

### 팀원 PR #92 가 또 넣은 «한국관광공사» 화면 문구와, 이전에 놓친 «관광공사» 3곳 제거

- **대상:** `documents/service.py`(장소 설명·선정 근거 «정보 출처»), `opportunities/cards.py`(기회 카드 근거 문장), `web/lib/fetchJson.ts`(오류 토스트), `web/lib/opportunityCard.ts`(근거 안내 문장), 테스트 `test_place_explanation_separates_description_and_reason`
- **사유:** 공모전 공지의 "공사 지칭 단어 사용 금지". 팀원 PR #92 의 신규 «장소 설명·선정 근거» 화면이 «정보 출처»에 «한국관광공사 국문 관광정보»를 그대로 내보냈다(PR #84 에 이어 세 번째 재발). 나머지 3곳은 이전 점검이 «한국관광공사»만 검색해 짧은 표기 «관광공사»를 놓친 **내 누락**이다. «공공 관광데이터»로 통일했다.
- **DB 값도 남아 있다:** `opportunity_card.reason` 에 «근거: 관광공사 데이터로…» 8건(로컬·EC2 동일)이 저장돼 있어 코드만 고쳐서는 이미 만든 카드에 남는다 — 배포 때 함께 갱신한다. 이전 점검은 코드 문자열만 봤고 저장된 값을 보지 않았다.
- **교훈:** 검색어는 «한국관광공사»가 아니라 **«관광공사»·«KTO»** 로 넓히고, 소스뿐 아니라 **DB 저장 문자열**(`opportunity_card.reason` 등)과 빌드 산출물까지 본다.
- **참고(범위 밖):** `develop` 에서 `test_document_keeps_each_place_description_once` 가 원래 실패 중이다 — 팀원 PR #92 의 «장소 설명은 한 번만» 테스트인데 문서 생성기가 코스 구성과 장소별 근거에 설명을 두 번 넣는다.

### 소개문이 없는 장소는 «⚠️ API에 확인된 장소 설명이 없습니다» 대신 주소·종류 문장 (`documents/service.py`)

- **대상:** `_place_overviews`(소개문 없는 장소에 `_PlaceFact` 채움), `_card_description`·`place_description`(사실 문장은 소개문이 아니라고 표기)
- **사유:** 일정표·홍보물에 «⚠️ API…» 경고가 그대로 나가 «근거 완전성 100%»와 어긋나 보였다. 원인은 두 가지였다. ① 소개문 수집 스크립트가 주소만 담은 목록 청크를 «이미 받았다»고 착각해 건너뜀(팀원 PR #92 가 `source_api` 조건으로 고침), ② 그래도 공공API 에 소개문 자체가 없는 장소(수집을 끝낸 7개 지역에서 8곳, 전부 기회 카드 밖)는 남는다. 후자는 DB 의 **주소·종류만으로** 문장을 만든다 — Gemini 호출·추측 없음. 줄을 빼면 일정표에서 한 곳만 다르게 보이고, «방문 전 공식 관광정보에서 확인해 주세요» 같은 안내는 어색해서 택하지 않았다.
- **팀원 코드와의 접점:** `place_description` 이 소개문 유무만 보고 출처를 «장소 상세 소개»로 표기하므로, 사실 문장을 소개문처럼 내보내지 않게 `_PlaceFact` 타입으로 구분했다(출처 «장소 기본 정보(주소·종류)»).
- **소개문 수집(로컬, 09-21):** 해운대·중구·수영구·종로·광주 동구와 기회 카드 근거 장소 235곳을 채웠다(오늘 TourAPI 771콜). 강남·춘천·곡성·종로에 API 원본에 소개문이 없는 곳 8곳이 남는다(`no_data`·빈 값 — 재호출해도 안 나온다).

### 2026-09-21 새벽 배포(develop `c5fb410`) — 소개문 청크 병합·문서 종류 축소 확정·저장 문구 정리 (사용자=팀원1)

- **배포한 것:** 팀원 PR #92(장소 설명·홍보 사진 카드뉴스) + 내 PR #95(공사 지칭 4곳)·#97(설명 중복)·#98(추천 이유 숫자 제거)·#99(«확인 필요» 알약)·#100(주소·종류 폴백). api 재빌드·`web-build` 교체(마이그레이션 없음). EC2 DB 는 소개문 청크 **2,449→3,236(+787)** 병합, `opportunity_card.reason` 8건 갱신. 백업 `~/backup/db-pre-deploy5-2026-09-20-1657.sql.gz`. `/api/health` 200·`web-build` 전수 grep 0건·API 로그 오류 0.
- **결정 — 문서 종류 «1페이지 요약»·«개조식 보고서» 삭제를 유지한다(사용자 판단):** 이전 코드에서 둘은 `full` 과 같은 `common` 섹션(상품 개요·코스·근거)을 소제목만 바꿔 다시 조립한 것이라 **내용이 새로 늘지 않았다.** 되살리기(B)보다 기능설명서 PDF 를 서비스에 맞춰 고치는 쪽(A)이 마감(09-21 16:00) 안에 안전하고 «없는 기능을 적으면 허위 기재»를 피한다. **보도자료 채널이 함께 빠진 것은 별개다** — 인스타·블로그·문자와 문체가 달라 중복이 아니다. 팀원이 일부러 뺀 건지 **아직 못 물어봤다.**
- **왜 «⚠️ API에 확인된 장소 설명이 없습니다»가 떴나 — 두 겹이었다:** ① 수집 스크립트가 주소만 담은 **목록 청크**(`A1:areaBasedList2`)를 «소개문을 이미 받았다»로 착각해 건너뜀(둘 다 `chunk_type=overview`) → 소개문 보유 46%. 팀원 PR #92 가 같은 방식(`source_api` 조건)으로 이미 고쳐서 내 수정은 버렸다. ② 그래도 공공API 에 소개문 자체가 없는 장소는 남는다(수집한 7개 지역 8곳, 전부 기회 카드 밖) → 주소·종류 문장 폴백(#100). «근거 완전성 100%»는 «장소가 공공API 에 실재한다»를 세고 소개문 유무는 안 보므로 둘은 모순이 아니다.
- **내 진단이 틀렸던 것:** ① «EC2 접속을 못 한다»고 잘못 말했다 — 키(`~/Downloads/tteuljido.pem`)를 찾아 읽기 전용 조회로 `place` id 해시가 로컬·EC2 에서 **동일**함을 확인했고 병합이 가능했다. ② 추천 이유의 내부 숫자(«리랭킹 점수 0.725»)를 «다시 들어온 것»으로 오해했으나 09-20 에 지운 건 기회 카드 `reason` 뿐이고 장소별 `build_reasons` 는 **처음부터 안 지웠다.**
- **«확인 필요»는 다 없애지 않았다:** TTJ047·048 하드룰(운영시간·요금·예약은 단정하지 않는다, [확정] 전 경고 체크). 장소마다 붙던 알약만 하단 안내 한 줄로 모았다.
- **남은 리스크(배포 후):** ① **브라우저 E2E 를 못 했다**(로컬·운영 모두) — 수영구 기획을 새로 만들어 문서·홍보물·근거 모달·일정 미리보기를 봐야 한다. ② 새 787청크는 임베딩이 NULL(서버 배치가 채운다). ③ 소개문 원문 12청크 안에 사업자가 쓴 «한국관광공사가 선정한…» 문장이 있고 장소 설명에 그대로 나올 수 있다(필터 없음). ④ 팀원의 새 문장 처리는 원문 말투(«~이다»)와 전각 쉼표(«，»)를 그대로 낸다. ⑤ 팀원 코드는 소개문 없는 장소를 **문서를 열 때마다 TourAPI 로 다시 호출**한다(결과를 기억하지 않음).

### EC2 청크·임베딩을 로컬과 병합, 팀원용 `fullDump.dump` 생성 (2026-09-21 02:40 KST)

- **대상:** EC2 `place_chunk`(청크 7,113→**10,027**·임베딩 3,703→**3,979**), 로컬 `backup/fullDump.dump`(40MB, git 에 없음)
- **사유:** 로컬과 EC2 어느 쪽도 상위집합이 아니었다 — 로컬은 청크 10,026·임베딩 3,979·사진 7,059·다국어 298, EC2 는 청크 7,113·임베딩 3,703·사진 16,763·다국어 2,657. **EC2 에 청킹·임베딩 배치(`collect_chunks`·`collect_embeddings`)가 한 번도 안 돌았다**(`job_run` 0건) — 09-20 에 추가한 배치가 UTC 오해 크론(낮 13시) 때문에 돌지 못했고 첫 실행이 09-21 04:00 KST 이다. 그래서 EC2 는 09-19 병합에서 멈춰 있었고 로컬은 내가 목록 청킹·소개문 수집·임베딩을 직접 돌렸다.
- **EC2 병합:** 백업(`db-pre-merge6-2026-09-20-1733.sql.gz`, 42MB) → 드라이런(롤백) → 적용. 없는 청크 2,914행 `INSERT … WHERE NOT EXISTS`(`theme is not distinct from`), 임베딩이 NULL 인 EC2 청크 276행은 **내용 해시가 같은 행만** `UPDATE`(다른 행은 EC2 것이 최신일 수 있어 건드리지 않음). id 충돌 0·장소 누락 0.
- **`fullDump.dump`:** 로컬 DB 복제본에 EC2 의 사진·다국어를 합쳐(사진 19,515건 = EC2, 지역·장소 id 해시 동일 확인) `pg_dump -Fc` 로 만들었다. **계정·세션·로그인시도·조직·기획 관련 11개 테이블은 구조만 두고 데이터는 뺐다**(비밀번호 해시 포함 — 팀원이 api 를 띄우면 시드가 계정을 다시 만든다). 새 DB 에 `pg_restore` 해 검증했다. 복원은 `psql` 이 아니라 `pg_restore -U tteuljido -d tteuljido --no-owner < fullDump.dump` 이다(`README` «데이터 적재» A 는 `.sql.gz` 방식이라 명령이 다르다).
- **남은 차이(미미):** EC2 에만 있는 소개문 청크 1개(임베딩 없음), 목록 청크 4개는 내용 해시가 다름(EC2 가 최신), `metric_snapshot` EC2 36,501 vs 덤프 36,471.

### 수영구 기획이 카탈로그 폴백으로 만들어진 원인 — RAG 검색어 편향으로 식사 후보 0곳 → 역할별 보충 (`proposals/service.py`)

- **대상:** `_operational_package`(RAG 우선 + 카탈로그 폴백), 신규 `_supplement_missing_roles`, 테스트 `test_rag_role_supplement.py`
- **사유:** 근거 모달의 고정 문장(«공공 관광데이터 장소 목록 원본 근거…»)과 «장소 역할» 전부 «연관 관광지»를 보고 **수영구 기획이 RAG 가 아닌 카탈로그 폴백으로 만들어졌음**을 의심했고 로컬에서 같은 조건(2일·1박·테마 없음·숙박 포함)을 그대로 돌려 확정했다. 검색어가 «숙박 포함» 한 마디라 RAG 가 숙박 9·관광지 6·문화시설 1만 가져오고 **식사 0곳** → 코스 규칙 «2일 일정에는 식사 장소가 최소 2곳» 검증 탈락 → 폴백. 수영구 음식점 39곳은 전부 임베딩돼 있어 **데이터 문제가 아니라 검색어 문제**였다(임베딩 70%라는 내 첫 추측은 틀렸다). RAG 근거가 심사 항목인데 **시연 기본 지역이 폴백되고 있었다.**
- **수정 전후(로컬, 같은 조건):** 수영구·해운대·종로 2일 숙박 폴백 **True→False**(중구·강남은 원래 False). 수영구 당일·숙박+식사·체험, 해운대 반려동물, 강남 3일 2박까지 8개 시나리오 모두 폴백 없이 세 후보 유형이 구성된다.
- **방식:** 부족한 역할(관광·식사·숙박)만 카테고리 하드 필터로 재검색해 합친다. 검색어를 바꾸지 않은 이유 — 다른 조건(식사만·체험만)에서 반대쪽이 비는 같은 문제가 재현되는데 역할별 보충이 그 모두를 덮고, 기존 순위·근거 ID 계약을 안 건드린다. 비용은 모자랄 때만 임베딩 호출 +1~2회.
- **남은 것:** ① 근거 패키지의 장소 역할 라벨은 여전히 «중심 관광지/연관 관광지» 둘뿐이다(`cards.py` 결정 3). ② 임베딩 없는 장소는 RAG 후보가 못 되므로 EC2 임베딩 배치가 채워야 더 좋아진다. ③ `반송공원(2907087)` 은 좌표(`lat=19.69 lng=117.99`)가 이상해 근거 패키지에서 제외된다 — 원본 데이터 오류로 보이며 확인하지 않았다.



### 추천 이유에 일정 위치·후보 유형·앞 장소와의 직선거리 반영, 근거 모달 «확인 필요» 행 제거 (`candidate_planning.py`, `attribution.py`, `EvidenceModal.tsx`)

- **대상:** `candidate_planning._reason_text`(일차·시간대·종류·후보 유형·직선거리), `attribution.build_reasons`(`with_floor`), 프론트 `EvidenceModal`(place 변형의 «확인 필요» 행 제거·빈 «테마 조건» 행 숨김·하단 안내 통일), 테스트 `test_course_reason.py`
- **사유:** PR #98 로 내부 숫자를 걷어낸 뒤 서버에 저장된 실제 기획을 보니 **11곳 중 7곳이 «공공 관광데이터에서 확인된 장소입니다.»라는 바닥 문장**이었다 — 숫자를 뺀 자리에 남긴 최소 문장이라 어떤 장소든 똑같아 «왜 이 장소인지»가 안 보였다(사용자 지적). 추천 이유를 만드는 시점에 이미 있는 값만 쓴다: **일정 위치**(«2일차 오전 체험 일정입니다.»)·**후보 유형**(체류시간 연장형이면 «체험·숙박 비중을 높인…»)·**앞 장소와의 직선거리**(«앞 일정(광안리해수욕장)에서 직선 약 0.5km입니다.»). 테마·중심·분산 문장은 그대로 두고 프론트 키워드 검색이 쓰는 테마 이름도 남겼다. 소개문 내용(메뉴·체험)은 «장소 설명»이 이미 보여 주므로 이유에는 넣지 않는다.
- **근거 모달 «확인 필요»:** 장소마다 같은 문장(«공공 관광데이터 장소 목록 원본 근거. 상세 운영정보와 테마 적합성은 별도 확인 필요»)이 반복돼 정보가 없었다. place 변형에서는 이 행을 없애고 하단 안내 한 줄(«운영시간·요금·예약은 공공데이터로 확정할 수 없어 방문 전 확인이 필요합니다. 이동시간은 직선거리 기준입니다.»)로 모아 일정 미리보기 하단 문장과 통일했다. 지표(metric) 변형은 실제 사유(`note`)가 있을 때만 행을 보이므로 그대로 둔다.
- **⚠ 열린 문제 — 수영구 기획이 카탈로그 폴백으로 만들어졌을 가능성:** 근거 모달의 그 고정 문장은 `catalog_evidence.py:69`(RAG 실패 시 지역 PLACE 목록으로 만드는 폴백)에만 있다. 이번 수영구 기획의 «장소 역할»이 11곳 모두 «연관 관광지»였던 것도 같은 방향이다. 수영구 임베딩은 70%(136/193)라 RAG 가 가능해야 하는데 폴백된 이유는 **확인하지 못했다**(서버 로그에 단서 없음, `relaxedConditions` 는 후보 payload 가 아니라 패키지에 있음). 다음 세션은 `proposal` 생성 흐름에서 `evidenceSource:catalog` 표시와 폴백 사유(청크 미적재·검색 실패·일정 구성 불가 중 무엇인지)를 확인한다 — RAG 근거가 심사 항목이라 시연 지역에서 폴백되면 안 된다.
- **새로 만드는 기획에만 적용된다**(추천 이유는 생성 시점에 저장됨).

### 2026-09-21 오전 2차 배포(develop `acc5198`)

- **배포한 것:** PR #104(추천 이유에 일정 위치·후보 유형·직선거리, 근거 모달 «확인 필요» 행 제거)·#105(RAG 결과에 식사·관광·숙박이 모자라면 카탈로그 폴백 대신 부족한 역할 보충). api 재빌드·`web-build` 교체, 마이그레이션 없음. 백업 `~/backup/db-pre-deploy7-2026-09-20-1836.sql.gz`(43MB). 라이브 `/` `/login` `/home` 200·`/api/health` ok·서버 `web-build` 공사 지칭 0건·`openapi` 로그인 200.
- **폴백 여부는 화면에서 알 수 있다:** 카탈로그 폴백으로 만들어진 기획은 기획 상세 맨 위에 «정밀 검색 근거를 만들 수 없어 지역 관광정보 목록을 기준으로 구성했습니다.» 배너가 뜬다(`proposals/[id]/page.tsx`, `fallbackMessage`). 이 배너가 없고 근거 모달의 추천 이유에 «요청하신 … 테마로 확인된 장소입니다.»·«N일차 … 일정입니다.» 문장이 있으면 RAG 로 만들어진 것이다.

### 로그인 화면 소개 문구를 현재 서비스에 맞게 정정하고 «서비스 소개 다시 보기» 링크 제거 (`login/page.tsx`)

- **대상:** 로그인 왼쪽 소개 영역(`Intro`) — 부제·세 번째 항목·링크
- **사유:** «소속에 맞는 문서: 지자체는 보고서, 여행사는 운영 기획서와 홍보 카피로 나옵니다»는 **소속별로 문서가 달라지는 기능이 없고 보고서 종류는 삭제됐으므로**(09-21 «요약·개조식 삭제 유지» 결정) 없는 기능을 적은 셈이다. 부제의 «보고 문서까지»도 같은 이유. 실제 결과물인 «기획서·일정표·홍보 콘텐츠(인스타그램·블로그·문자)»로 바꿨다. «서비스 소개 다시 보기»(`/` 로 가는 링크)는 사용자 판단으로 뺐다 — **`/` 소개 페이지 자체는 제출한 서비스 URL 의 첫 화면이라 그대로 둔다.**
- **남은 것:** `/` 소개 페이지(`app/page.tsx` 118행)에 «자료 찾기부터 보고서 작성까지» 표현이 있다(경미, 손대지 않음).

### 루트(`/`) 소개 화면 제거 — 곧장 로그인 화면으로 이동 (`apps/web/app/page.tsx`)

- **대상:** `app/page.tsx` 를 `redirect("/login?next=/home")` 한 줄짜리로 교체(팀원이 09-17~18 에 넣은 랜딩 화면 제거)
- **사유:** 사용자 판단 — 제출한 서비스 URL(`https://tteuljido.duckdns.org`)로 들어오면 소개 화면이 아니라 바로 로그인이 보이는 게 심사·시연 흐름에 낫다. 소개 화면에만 있던 «공공 관광데이터 기반 · 2026» 배지도 다른 화면에는 없어 어색해 함께 사라진다. 09-21 에 로그인 화면의 «서비스 소개 다시 보기» 링크를 뺐으므로 이 페이지로 가는 링크가 이제 없다.
- **주의:** 루트를 삭제하지 않고 **리다이렉트**로 바꿨다 — 삭제하면 제출 URL 이 404 가 된다. 로그인하면 `next=/home` 으로 홈에 들어간다. 랜딩에서만 쓰던 코드는 이 페이지와 함께 없어졌고 `KoreaMap` 등 공용 컴포넌트는 다른 화면이 쓴다.

### 무장애·반려동물 테마 청크에 상세 조건 채움 — `detailWithTour2`·`detailPetTour2` 수집 (`places/collect_theme_details.py`)

- **대상:** 신규 `app/places/collect_theme_details.py`, `rag/chunking.py`(A6·A16 서술 필드·HTML 정리), 테스트 `test_theme_detail_text.py`·`test_collect_theme_details.py`, 로컬 `place_theme.detail`·`place_chunk`
- **사유:** 사용자가 «캠핑·걷기가 청킹됐으면 웰니스·반려동물·무장애도 더 청킹해 달라»고 했다. 먼저 **연결 가능한 테마 원본은 이미 전부 청킹**돼 있음을 확인했다(웰니스 22/22·무장애 1,302/1,422·반려동물 170/1,367 — 못 붙은 행은 전부 관광타입 38 쇼핑·15 축제로 `PLACE` 적재 정책(12·14·28·32·39)이 담지 않는 종류). 다만 **청크 내용이 태그 한 줄**이라 «조건을 뒷받침하는 근거»가 아니었다. 그래서 «더 청킹»을 «상세 API 로 내용을 채우기»로 했다 — 상세 API 는 한 번도 호출한 적이 없었다.
- **결과(로컬):** 반려동물 170곳(동반 범위 151·기타 안내 141곳)·무장애 우선순위 8개 지역(수영구·해운대·중구·종로·강남·춘천·곡성·광주 동구) 527곳. 상세가 들어간 청크 **무장애 504·반려동물 164개**, 임베딩 548개 완료. 무장애 나머지 지역(약 775곳)은 일일 한도(A6 1,000)·시간상 이번엔 받지 않았다.
- **Gemini 임베딩 한도:** 무료 티어는 **분당 100건**과 **일일 1,000건**(프로젝트·모델별)이다. 668개 중 548개를 넣은 뒤 일일 한도로 나머지 120개가 429 였다. **서버는 다른 키를 써서 영향이 없음을 확인했다**(서버에서 임베딩 1건 정상). 남은 120개는 서버 병합 후 서버 배치(`collect_embeddings`)가 내용 해시 불일치로 다시 임베딩한다.
- **한계:** 웰니스(대상 지역 22곳)는 상세 API 가 목록에 이미 있는 값 이상이 없어 손대지 않았다. 걷기(A8)는 여전히 장소가 아니라 못 잇는다(`change-log.md` 캠핑 항목). 쇼핑(38)까지 `PLACE` 를 넓히면 반려동물 1,197곳이 더 붙지만 코스 규칙(관광·식사·카페·숙박)에 쇼핑 역할이 없어 이번엔 하지 않았다.


### 캠핑 테마 데이터 연결 — 고캠핑(A7)을 이름+좌표로 장소에 잇고 테마 청크 생성 (`places/match_camping.py`)

- **대상:** 신규 `app/places/match_camping.py`(+`collect_themes.collect_camping` 이 수집 직후 호출), 테스트 `tests/places/test_match_camping.py`, 로컬 `place_theme`(A7 43행 `place_id` 채움)·`place_chunk`(A7 테마 청크 43개+임베딩)
- **사유:** 캠핑·걷기 테마를 골라도 근거가 안 붙었다. 청크가 0개라 «수집·청킹이 안 된 줄» 알았지만 **원본은 이미 수집돼 있었고(A7 3,141행·A8 144행) `place_id` 가 전부 NULL** 이라 테마 판정과 청크가 안 만들어진 것이다. A7 은 A1 과 ID 공간이 달라 의도적으로 못 잇게 했었다(설계 결정 1). 그래서 ID 조인이 아니라 **이름 유사도+좌표 근접도**로만 잇는다 — `naming.py` 머리말이 «유사도는 좌표까지 함께 보고 판단»이라고 남긴 자리다.
- **실측 오탐이 조건을 정했다:** 좌표 300m 이내만 보면 88건이 붙었지만 `돈내코 야영장→원앙폭포`·`엘리시안 강촌 캠핑파크→스키장`·`구조라항캠핑장→수변공원` 같은 **이웃 시설이 섞였다**. 그래서 이름 유사도 0.7 이상(30m 안이면 0.5)에 캠핑장으로 볼 수 있는 종류(체험·숙박 또는 이름에 캠핑어, 스키·폭포·해변 등은 제외)를 더해 **43건**으로 좁혔다. 오탐(존재하지 않는 장소를 추천, TTJ032)이 누락보다 나쁘다고 판단했다.
- **결과(로컬, 수정 전후):** 춘천 캠핑 → 캠핑 테마 장소 **0→14곳**, 곡성 **0→11곳**, 경주 **0→4곳**, 폴백 없이 RAG 로 구성. **한계:** 대상 A7 201건 중 158건은 A1 에 그 야영장이 없어 연결이 불가능하다(수영구·해운대·중구 같은 도시 지역은 A7 원본 자체가 없다).
- **걷기는 못 잇는다(데이터 한계):** 두루누비 코스는 대상 지역 11건(경주·거제·해운대·여수)뿐이고 장거리 코스(장소 아님)·좌표 없음. `place_chunk.place_id` NOT NULL 이라 청크도 못 만든다 — 걷기는 «미확인»으로만 표시된다. 해결하려면 GPX(`gpxpath`)로 경로를 받아 그 근처 장소를 잇는 별도 설계가 필요하다.
- **Gemini 임베딩 429:** 44청크를 한 번에 보내자 분당 한도(429)가 났다. 1건 호출은 정상이었다 — 15개씩 나눠 3초 간격으로 성공. 자동 배치(`collect_embeddings`)는 `gap_sec` 로 이미 간격을 둔다.


### 2박 3일 기획이 «일정 조건을 충족할 수 없습니다»로 실패 — RAG 패키지에 `visitRole`(카페 판정) 누락 (`places/roles.py`, `rag/evidence.py`)

- **대상:** 신규 `app/places/roles.py`(음식점을 식사/카페로 가르는 기준을 한 곳으로), `rag/evidence.py`(`EvidencePlace.visitRole` 채움), `proposals/catalog_evidence.py`(같은 함수 사용), 테스트 `tests/places/test_roles.py`
- **사유:** 사용자가 «해운대가 2박 3일이 안 된다»고 했다. 서버와 로컬에서 실제 생성 흐름(근거 → LLM 후보 → 일정 배치·검증)을 저장 없이 그대로 돌려 **계획 단계 검증에서 탈락**함을 잡았다(`2일차 카페는 최대 1곳까지 배치할 수 있습니다`, 수영구 2박 3일은 **3/3 실패**). 원인은 **카페 판정이 두 곳에서 달랐다** — 계획기(`candidate_rules.visit_role`)는 `EvidencePlace.visitRole` 로 카페를 가르는데 그 값은 **카탈로그 폴백 패키지에서만 채워지고 RAG 패키지에서는 비어 있었다.** 그래서 계획기는 카페를 전부 «식사»로 세어 식사 3곳으로 일정을 짜고, 검증기(`course_editing`)는 DB 분류(음식점 39 + 소분류 `FD05`)로 그중 카페를 «카페»로 세어 «식사 없는 날»·«카페 2곳인 날»이 생겼다.
- **왜 이제 드러났나:** 이전에는 시연 지역이 카탈로그 폴백으로 만들어져(→ #105 로 고침) `visitRole` 이 채워져 있어 가려져 있었다. **RAG 를 정상적으로 쓰게 되자 잠복 결함이 나타났다** — 수정이 새 결함을 드러낸 사례.
- **수정 전후(로컬, 같은 조건 3회씩):** 수영구 2박 3일 실패 **3/3 → 0/3**, 해운대 2일·2박 3일은 계속 성공. RAG 패키지도 같은 기준으로 `visitRole` 을 채우니 `_supplement_missing_roles` 도 카페를 식사로 잘못 세지 않는다.
- **팀원 PR #108(API 기반 캠핑·걷기 테마 감지)과의 관계:** #108 은 `place_id` 가 비어 있는 A7/A8 행 중 **이름이 정확히 같은 것**을 요청 시점에 잇는다. 내 `match_camping`(좌표+이름 유사도)은 `place_id` 를 **저장**한다. 저장된 행은 #108 경로(`place_id IS NULL`)에서 자연히 빠져 **중복 집계가 없고**, 서로의 빈틈을 메운다.

### 2026-09-21 오전 3차 배포(develop `d5ce80b`) — 캠핑 연결·테마 상세 청킹·2박 3일 수정·로그인 직행

- **배포한 것:** PR #109(고캠핑 이름+좌표 연결)·#110(루트 → 로그인 직행)·#111(무장애·반려동물 상세 조건 청킹)·#112(RAG `visitRole` — 2박 3일 검증 탈락)과 팀원 #108(API 기반 캠핑·걷기 테마 감지). api 재빌드·`web-build` 교체, 마이그레이션 없음. 백업 `~/backup/db-pre-deploy10-2026-09-20-2008.sql.gz`(48MB). 라이브 `/`→`/login?next=/home`(307)·`/api/health` ok·서버 `web-build` 공사 지칭 0건.
- **서버 데이터 병합(배포 전 완료):** 캠핑 A7 43행 `place_id`+테마 청크 43개(임베딩 포함), 무장애·반려동물 `place_theme.detail` 697행+상세 청크 668개(임베딩 548개). 각각 백업→드라이런→적용. 로컬과 대조해 **일치**(임베딩 수 차이는 로컬에만 남은 «내용이 바뀌어 낡아진 임베딩»이라 서버가 더 정확).
- **운영 서버에서 2박 3일 검증(저장 없이 생성 흐름 그대로, 각 3회):** 수영구 2박 3일·해운대 2일 1박·해운대 2박 3일 **9/9 성공**(수영구 2박 3일은 수정 전 0/3).
- **⚠ Gemini 임베딩 일일 한도(1,000건)가 소진됐다 — 로컬·서버가 같은 프로젝트 한도를 쓴다.** 내가 청크 약 700개(캠핑 44·상세 668)를 임베딩하며 썼다. 서버 임베딩 호출이 429 이고, **기획 생성은 폴백 없이 RAG 로 되지만 질의 임베딩을 못 써서 키워드 검색으로만 돌아간다**(검색 품질 저하, 실패는 아님). 무료 티어 일일 한도는 태평양 시각 자정에 풀려 **09-21 16:00 KST(제출 마감과 같은 시각)** 부근이다. 그 전에는 임베딩을 더 쓰지 말고, 기획 생성만 한다. 분당 한도(100건)도 있어 15개씩 10초 간격으로 넣어야 한다.
- **남은 임베딩:** 상세가 채워진 청크 중 120개는 임베딩이 비어 있다(서버 배치 `collect_embeddings` 가 내용 해시 불일치로 다음 실행에 채움). 무장애 상세는 8개 우선 지역 527곳만 받았고 나머지 약 775곳은 미수집이다(A6 일일 한도·시간).
- **한계 재확인:** 걷기(A8)는 대상 지역 코스 11건이 장거리 코스(장소 아님)·좌표 없음이라 잇지 못한다. 캠핑은 A1 에 없는 야영장 158건이 연결 불가.

### 내 기획 목록에 기획 삭제 추가 (`DELETE /api/proposals/{id}`, `ProposalTable`)

- **대상:** `proposals/service.delete_proposal`·라우터 `DELETE /api/proposals/{proposal_id}`(204), 프론트 `deleteProposal`·«내 기획» 목록의 «삭제» 버튼(홈의 최근 기획 표에는 없음), 테스트 `test_delete_proposal.py`
- **사유:** 사용자 요청 — 테스트로 만든 기획을 지우려고 **배포·DB 초기화를 반복하지 않아도 되게** 한다. 본인이 만든 기획이나 관리자만 지울 수 있다(다른 구성원은 403). 편집 이력·후보·코스 항목은 FK CASCADE 로 함께 지워지고, `evidence` 는 `owner_type`+`owner_id` 다형 소유라 CASCADE 가 없어 **주인을 잃은 근거 행을 SQL 로 함께 지운다**(안 지우면 고아로 쌓인다 — 09-21 에 1,156행을 손으로 정리했다). 실제 로컬 DB 에서 삭제 후 개수(기획 8→7·이력 13→11·후보 24→21·코스 258→235·근거 746→470)와 롤백 복구를 확인했다.
- **한계:** 삭제는 되돌릴 수 없다(확인 창을 띄운다). 소프트 삭제가 아니다.

### 공모전 공지 재확인 — 데이터 출처 텍스트 표기(`출처: ⓒ한국관광공사`)는 금지 대상이 아니라 필수임을 확정, `DataAttribution` 전 화면 반영 (팀원 PR #115)

- **대상:** `CLAUDE.md`(공사 지칭 금지 규정에 예외 추가), `apps/web/components/ui/DataAttribution.tsx`(신규, 팀원 작업)
- **사유:** 공모전 공지 Q&A를 사용자가 재확인 — "«한국관광공사»·«KTO» 지칭 금지"는 **"공사가 직접 만든 서비스처럼 보이는 것"을 막는 규정**이지 데이터 출처 명시를 막는 게 아니다. 오히려 **정해진 형식(`출처: ⓒ한국관광공사`, 텍스트만·로고 이미지 금지)의 출처 표기는 필수**다. 팀원이 같은 공지를 보고 `DataAttribution.tsx`(상수 `DATA_ATTRIBUTION` 하나로 통일)를 만들어 전역 푸터·근거 모달·기획서·PPTX 등 9곳에 반영했다(PR #115, 커밋 `1071d86`) — 기존 3차례 «공사 지칭 재발» 수정과는 반대 방향이라 배포 전 정책을 먼저 재확인했다.
- **CLAUDE.md 갱신:** 금지 규정에 "`DATA_ATTRIBUTION` 상수를 통한 정해진 형식의 출처 표기는 예외" 조항 추가. **이 예외 밖의 문자열**(근거 `note`, 사진 촬영자, DB 조직명 등)은 여전히 금지 — 표기는 «공공 관광데이터» 그대로. 배포 전 `web-build` 전수 grep 기준도 "0건"에서 **"DATA_ATTRIBUTION 문구를 제외하고 0건"**으로 바뀐다 — `deployment-spec.md` 6-2의 grep 검사 방법은 아직 갱신 전이니 다음에 손볼 것.

### `app/proposals/models.py` 문자열 `relationship("AppUser"/"Region")` 미해결 — `opportunity_cards`·`embed_chunks`·`cleanup_auth` 배치가 2026-09-20부터 매일 조용히 실패

- **대상:** `apps/api/app/proposals/models.py`(AppUser·Region import 2줄 추가)
- **발견 경위:** 사용자가 "청킹·임베딩 계속 되고 있냐"고 물어서 EC2 `job_run` 테이블을 조회하다 발견. `embed_chunks`(daily)는 **한 번도 실행 기록이 없었고**, `opportunity_cards`는 2026-09-20 19:00부터 매일 같은 에러로 실패 중이었다: `Mapper[Proposal(proposal)]` 설정 실패 — `expression 'AppUser' failed to locate a name`.
- **원인:** `Proposal.owner`·`ProposalVersion.changed_by`가 `relationship("AppUser")`(문자열 참조)이고 `Proposal.region`이 `relationship("Region")`인데, `AppUser`·`Region` 클래스가 **이 프로세스에서 한 번도 import된 적이 없으면** SQLAlchemy가 매퍼 설정 시점에 그 이름을 못 찾는다. `python -m app.jobs.collect`(배치 진입점)는 두 모듈을 안 거치다가, `opportunity_cards` job이 LLM 호출 경로에서 `from app.proposals import prompt_service`를 처음 import하는 순간 `proposals.models`가 로드되며 터진다. `JOBS` 리스트에서 `opportunity_cards` 뒤에 오는 `cleanup_auth`·`embed_chunks`는 **매퍼 레지스트리가 이미 깨진 채로 시작**해 `JobRun` 행조차 못 만들고 조용히 같이 죽는다(`_run_job` 진입 전에 예외 발생 → 상위 `except`만 로그를 찍고 행이 안 남는다).
- **영향(사용자 확인 필요했던 질문에 대한 답):** 사이트가 죽거나 500이 나지는 않는다. 다만 ① 홈 화면 기회 카드 점수가 09-20 이후 최신 지표를 반영 못 하고 멈춰 있었고, ② `place_chunk` 10,074개 중 5,817개(58%)가 임베딩 없이 쌓여 RAG 유사도 검색 후보에서 빠지고 있었다(에러는 아니고 근거 품질 저하). ③ `cleanup_auth` 미실행은 무해(테이블만 조금 커짐).
- **수정:** `proposals/models.py` 상단에 `from app.auth.models import AppUser`·`from app.regions.models import Region`(둘 다 `# noqa: F401`, 순환 import 없음 확인)를 추가해 이 모듈이 어디서 먼저 import되든 두 클래스가 레지스트리에 있게 한다. 로컬 컨테이너에서 `from app.proposals import prompt_service; configure_mappers()`로 재현·수정 확인(AppUser만 고쳤을 때 Region 에러가 새로 드러나 둘 다 필요했다).
- **판단 근거(대회 일정):** 사용자가 "9/21 대회 끝난 거 아니냐"고 물어 공고문(6p)을 다시 봤다 — 서비스 개발 기간은 **~9월**, 1차 심사·최종심사는 **10월 중**, 시상식 11월 중이라 심사가 아직 남아 있다. change-log의 "제출 마감(9/21)"은 팀이 잡은 자료 제출 시점으로 보이며 서비스 자체는 계속 살아 있어야 한다 — 그래서 이 버그를 고쳐 자동 배치를 정상화하는 쪽으로 판단했다(끄면 심사 시점에 9월 데이터로 멈춘 화면을 보여주게 된다).
- **후속 필요:** 배포 후 `embed_chunks`가 실제로 하루 상한(`EMBEDDING_JOB_DAILY_CAP`) 안에서 밀린 5,817건을 며칠에 걸쳐 소화한다(무료 티어 일일 1,000건 한도 고려하면 6일 이상). 급하면 수동으로 `collect_embeddings.run()`을 여러 번 나눠 돌려 앞당길 수 있다.

### 브라우저 E2E로 출처 표기 확인 중 라벨 중복 발견·수정 — "기관 출처: 출처: ⓒ…" (`EvidenceModal.tsx`·`PlaceExplanation.tsx`·`SourceTrust.tsx`)

- **대상:** 세 파일의 `Row`/`dt` 라벨 텍스트만 "기관 출처" → "제공 기관"
- **사유:** `agent-browser`로 로그인 페이지·홈 화면 하단 푸터, 근거 뱃지 모달, 확정 기획서 문서 4곳에서 `DATA_ATTRIBUTION`(`출처: ⓒ한국관광공사`)이 실제로 뜨는지 확인하던 중, 위 세 곳은 라벨 자체가 "기관 출처"라 값과 합쳐지면 "기관 출처: 출처: ⓒ한국관광공사"로 "출처"가 겹쳐 보였다. `PlacePickerModal`처럼 문장형으로 쓰는 곳은 겹치지 않아 그대로 뒀다.
- **검증:** `tsc --noEmit` 통과. 화면 재확인은 다음 세션 몫(코드 변경은 배포까지 끝났다).
- **함께 확인한 것:** 장소 소개문(공공API 원문) 텍스트 안에 «한국관광공사»가 섞여 나오는 사례는 이번에 연 기획(해운대)에서는 없었다 — 과거 한 지역에서 있었던 사례라 계속 주의 대상.

### Caddy 접속 로그 활성화(PR #119) — 그 과정에서 단일 파일 bind mount의 inode 고정 문제 발견

- **대상:** `Caddyfile`(`log { format json }` 추가)
- **사유:** 사용자가 "AWS에서 누가 들어와서 사용해봤는지 알 수 있냐"고 물었다. 확인해보니 `Caddyfile`에 `log` 지시어가 없어 **접속 로그가 아예 안 남고 있었다** — `app_user.last_login_at`은 계정당 최근 1건만 덮어쓰고 IP가 없고, `login_attempt`은 실패한 시도만 IP를 남긴다(성공 로그인은 어디에도 IP·시각이 안 남는다). 요청 본문(비밀번호 포함)은 Caddy 기본 접속 로그에 안 찍히므로 `log` 지시어만 추가해도 보안 문제 없이 IP·시각·요청 경로·상태코드를 남길 수 있다고 판단해 추가했다. 계정명까지 남기려면 앱 코드에 별도 로그인 성공 기록 기능이 필요한데, 어차피 외부 공개 계정이 `openapi` 하나뿐이라(공모전 지정 형식) 계정명 자체는 구분력이 없어 이번엔 안 했다. 클릭 단위 추적(어느 버튼을 눌렀는지)도 별도 프론트 이벤트 수집이 필요해 범위 밖으로 뒀다 — API 경로가 화면별로 다르므로 접속 로그만으로도 "몇 시에 어떤 기능을 썼는지"는 대략 재구성된다.
- **배포 중 발견한 문제(중요):** `docker-compose.demo.yml`이 `Caddyfile`을 단일 파일로 bind mount하는데(`./Caddyfile:/etc/caddy/Caddyfile:ro`), **Docker의 단일 파일 bind mount는 컨테이너 생성 시점의 inode에 고정된다.** `git merge`/`git checkout`은 파일을 그 자리에서 고치는 게 아니라 새 inode로 교체하므로, 컨테이너가 재생성되지 않는 한 **호스트 파일을 아무리 바꿔도 컨테이너 안에는 옛 내용이 계속 보인다.** `caddy reload`는 컨테이너 안 파일을 다시 읽을 뿐이라 이 문제를 못 잡는다("config is unchanged"로만 나온다). 실측: `caddy-1` 컨테이너가 **12일간 재생성되지 않은 상태**였고, 그 안의 `Caddyfile`엔 이번 `log` 블록은 물론 **PR #104의 업로드 용량 제한(`request_body max_size`)조차 없었다** — 즉 그사이 `Caddyfile`을 고친 배포가 실제로는 반영 안 됐을 가능성이 있다(다른 컴포넌트는 `build`+`up -d`라 이 문제가 없다). `docker compose -f docker-compose.demo.yml up -d --force-recreate caddy`로 재생성해 해결, 재생성 후 컨테이너 안 파일과 호스트가 일치함을 `grep`으로 확인했다.
- **검증:** 재생성 후 실접속(`curl /api/health`, 잘못된 로그인 1건)으로 `docker compose logs caddy`에 `remote_ip`·`uri`·`status`·`ts` 필드가 찍히는 것을 확인, `bytes_read`만 있고 본문 내용은 안 남는 것도 확인.
- **후속 필요:** **앞으로 `Caddyfile`을 고치는 배포는 `caddy reload`가 아니라 `up -d --force-recreate caddy`를 써야 한다** — `deployment-spec.md`의 배포 절차 문서가 `reload`로 적혀 있어 갱신 필요(다음 세션 숙제로 남긴다).

### 임베딩 백로그(PR #116 이후) 실측 재확인 — 방치 결정대로 매일 정상 소화 중

- **대상:** 없음(EC2 `job_run`·`place_chunk` 조회만, 코드 변경 없음)
- **사유:** 사용자가 "청킹·임베딩 잘 되고 있냐" 재확인 요청. `embed_chunks`가 cron(매일 19:00 UTC = KST 04:00, `python -m app.jobs.collect`)으로 09-27·09-28 전부 성공, 하루 상한 300건씩 소화 중임을 `job_run.summary`로 확인. 총 청크 10,079건 중 임베딩 완료 **4,938건**(전날 기록 4,556건에서 증가) — `docs/checklist-team1.md` 09-28 항목에 적은 "급하지 않으니 방치" 결정대로 자동으로 잘 줄어드는 중, 남은 5,141건은 이 속도면 10월 중순 소진 예상(기존 예측과 일치, 악화 없음).

### 방문자 증감률 기준월을 «전년 동월과 비교 가능한 달»로 고르게 수정 — 기회 카드 0장·홈 지도 빈 화면 복구 (이슈 #122, PR #123)

- **대상:** `metrics/derive_metrics.py`(`pick_visitor_base_month` 신설, 기준월 이후 `no_data` 행 정리), `config.py`(`VISITOR_CHANGE_MIN_SHARED_DAYS=7`), `tests/metrics/test_visitor_base_month.py`
- **사유:** 사용자가 «홈 지금 뜨는 지역이 안 나온다»고 해서 확인했다. EC2 `opportunity_card`가 0장이었다. 방문자 원본이 2026-09-03까지 들어오며 `derive_visitor_change_rate`가 `max(target_date)`의 달(2026-09, 3일치)을 기준월로 잡았고, 전년 동월(2025-09)은 적재 0일이라 269곳 전부 `no_data`가 됐다. 이 9월 행이 8월 정상값보다 «최신»이라 F-O1 필수 지표 결측 → 게이트 통과 0곳 → 카드 정리 배치가 기존 카드를 전부 삭제. 배치 로그는 «success»라 눈에 안 띄었다. 트렌드 레이더의 «방문자 변화: 정보없음»도 같은 원인이다.
- **수정 근거:** 일 단위 공통 일수 비교(`visitor_change_rate`)는 이미 옳아서 기준월 선택만 바꿨다 — 최신 월부터 내려가며 전년 동월과 겹치는 날이 7일 이상인 첫 달. 기준월보다 새 달의 `no_data` 행은 가리지 않도록 같은 배치에서 지운다(손으로 DB를 고치지 않아도 스스로 복구된다).
- **데이터 사실:** `visitor_count`가 2025-07·08 두 달만 있어 9월은 다 차도 비교 기준이 없었다 — 그래서 2025-09·10을 추가 수집했다(A2는 날짜 1콜에 전국, 61일 = 61콜, 261개 지역 반영·3곳 옛 인천 코드 미매칭은 7·8월과 동일). 이제 2026-09가 7일 이상 쌓이면 배치가 **자동으로 9월 기준으로 넘어간다**.
- **검증:** 단위 테스트 5건 추가 통과, 전체 스위트는 develop과 같은 기존 실패 14건(`tests/proposals/*` — 이 변경과 무관) 외 신규 실패 0. 로컬 DB 복제본에 9월 3일치를 넣어 버그 재현(게이트 0곳·카드 0장) → 수정 후 기준월 2026-08, 게이트 83곳·카드 31장 복구, 재실행 시 정리 0건·카드 갱신만(멱등). **EC2:** 배포 후 `derive_metrics` 수동 실행(기준월 2026-08, ok 261·no_data 8, 9월 `no_data` 269건 정리) → `app.jobs.opportunity` 수동 실행 → **게이트 79곳·카드 27장(9개 시도)**, 라이브 홈 지도에 9곳 강조·트렌드 레이더 방문자 변화 -2.0% 표시 확인. 로컬 31장과 EC2 27장 차이는 지표 갱신 시점 차이다.
- **함께 발견한 것:** ① 배포 직후 api 컨테이너 재시작 후 첫 동시 요청 2건(`/api/auth/me`·`/api/opportunities`)이 `cannot adapt type 'UUID'`로 500이 한 번 났다(11:48:47 UTC). 이후 요청은 전부 200이고 로컬에서 재시작 5회 반복으로는 재현되지 않았다 — **원인 미확정**, 재시작 직후 첫 요청에서만 나는 것으로 보인다. ② 같은 시각 `opportunity` 수동 실행 중 Gemini 무료 티어 분당 15건 429가 한 번 났지만 카드 생성은 영향이 없었다. ③ 전체 스위트의 기존 실패 14건은 이 PR과 별개로 남아 있다.

### tests/proposals 기존 실패 14건 정리 — 13건은 낡은 테스트, 1건은 확정 차단이 꺼져 있다는 신호 (이슈 #124)

- **대상:** `tests/proposals/test_storage_service.py`·`test_storage_migration.py`·`test_evidence_boundary.py` (코드 변경 없음)
- **사유:** #122 작업 중 전체 스위트에서 develop에도 있던 14건 실패를 발견했다. 원인별로 정리했다 — ① 12건: `Proposal` 가짜 행에 `visibility`가 없어 `ProposalDetail` 검증이 실패(실제 DB는 기본값 `private`이 채운다) → 테스트 데이터에 `visibility="private"` 추가. ② 1건: 마이그레이션 head를 특정 리비전 문자열로 박아 새 마이그레이션마다 깨졌다 → 테스트 이름이 말하는 «head가 하나»만 검사. ③ 1건: `build_evidence_request`가 `barrierFree`·`petAllowed`를 의도적으로 `None`으로 보낸다(동반 조건은 검색 필터가 아니라 후보 정렬에 반영, 코드 주석) → 테스트 기대를 현행 계약에 맞춤.
- **남긴 1건(`test_confirm_rejects_theme_failure_and_unacknowledged_warnings`):** 테스트가 맞고 코드가 규칙을 어기고 있다. `update_proposal`의 확정 차단(F-E3·TTJ047, `api-contract.md` 478행)이 팀원의 공개 범위 기능 커밋 `3b3feb7`에서 `if False and`로 꺼진 채 남아 있다. `xfail(strict=True)`로 표시해 근거를 남겼다 — 차단을 다시 켜면 이 테스트가 XPASS로 실패해 표시를 지우게 만든다.
- **왜 차단을 복구하지 않았나:** 복구해 로컬 화면(실제 FastAPI+DB+브라우저)에서 확정 흐름을 눌러 보니, 확정 → 공개 여부 모달 → «비공개로 확정»이 400(확인하지 않은 경고)으로 막히고, `일정 검증` 창에서 경고 14개에 «확인했습니다»를 일일이 체크해야 확정됐다. 프론트도 `canConfirm = true`로 바뀌어 있어 «한 번에 확정»을 의도한 변경으로 보인다. EC2의 실제 기획 6건은 충돌·하드 경고가 0이고 `unverified-*` 경고만 있어 데이터 때문에 막히지는 않지만, 심사 중인 시연 흐름이 한 단계 늘어나는 변경이라 사용자·팀원 확인 없이 배포하지 않았다.
- **결정 필요:** 확정에서 경고 확인을 요구할지(명세 복구) 아니면 명세를 «확인은 선택»으로 고칠지. 후자면 `if False` 죽은 코드와 `api-contract.md`·`functional-spec.md` F-E3을 같이 정리한다.

### 확정 차단 복구 + 경고 확인을 확정 창의 체크박스 한 번으로 통합 (이슈 #124)

- **대상:** `proposals/service.py`(`update_proposal`의 `if False and` 제거), `CourseEditor.tsx`(확정 창에 단일 체크박스·차단 안내, 검증 창의 장소별 체크박스 제거, 충돌이 있는데 «충돌 없음»으로 나오던 조건 수정, 거부 시 창이 겹치던 문제), `lib/fetchJson.ts`(확정 거부 응답의 경고를 `validation`에 실음), `test_storage_service.py`(`xfail` 제거), `functional-spec.md` F-E3
- **사유:** 확정 차단(F-E3·TTJ047)이 공개 범위 기능 커밋 `3b3feb7`에서 `if False and`로 꺼져 있어 명세와 다르게 경고 확인 없이 확정되고 있었다(#124). 그대로 켜면 확정 → 공개 여부 창이 400으로 막히고 일정 검증 창에서 경고 14개(장소마다 같은 «운영시간 확인 필요»)를 하나씩 체크해야 확정돼, 확인이 형식적으로 변하고 심사 시연 흐름이 막힌다고 판단했다. 그래서 **규칙(서버 검증)은 복구하되 확인은 확정 창의 체크 한 번으로 받는다.**
- **동작:** 안내성 경고가 있으면 확정 창에 «확인이 필요한 항목 N건은 방문 전에 직접 확인해야 함을 이해했습니다» 체크박스가 나오고 체크해야 확정 버튼이 켜진다(체크하면 경고 ID 전체를 보낸다). 필수 조건 충돌·하드 경고는 확정 창에 빨간 안내와 «일정 검증 보기»만 나오고 버튼이 꺼진다. 서버가 저장 시점 이후 재검증으로 새 충돌을 찾아 거부하면 확정 창을 닫고 일정 검증 창에 사유를 보여준다.
- **검증:** 백엔드 전체 스위트 201 통과(실패 0, xfail 제거), `tsc`·`eslint` 통과. 로컬 DB를 복사본으로 바꿔 끼우고(검증 후 원본 복원, 기획 상태·버전 수 원상 확인) 실제 화면으로 확인했다 — ① 경고 14건 기획: 체크 전 버튼 비활성 → 체크 → «비공개로 확정» → PATCH 200 → 홍보 화면 이동, ② 충돌이 있는 기획: 서버 거부 후 일정 검증 창에 충돌 5건이 나오고 확정 창은 닫힌다(처음엔 두 창이 겹치고 «충돌 없음»으로 잘못 표시돼 이번에 같이 고쳤다). EC2 실제 기획 6건은 충돌·하드 경고가 0이라 데이터 때문에 막히지 않는다.

### 운영 로그 오류 2건 정리 — web 이미지 캐시 ENOENT, api 재시작 직후 UUID 500 (이슈 #127)

- **대상:** `docker-compose.demo.yml`(web `tmpfs: /app/.next/cache`), `scripts/deploy-web.sh`(마운트 지점 생성), `app/shared/db.py`(`warm_up_db`)·`app/main.py`(lifespan 워밍업), `tests/shared/test_db_warm_up.py`, `deployment-spec.md` 6-2
- **web 이미지 캐시:** web 컨테이너가 `/app`을 읽기 전용(`:ro`)으로 마운트해 next/image가 캐시 폴더를 만들지 못하고 `mkdir '/app/.next/cache'` ENOENT·unhandledRejection을 로그에 쌓았다(배포 전부터, 재시작은 없음 — 페이지는 정상, 이미지만 캐시 없이 매번 처리). 쓰기 가능한 `tmpfs`를 그 경로에 얹었다. **함정(로컬 실측):** 마운트 지점 폴더가 호스트 `web-build` 안에 없으면 tmpfs만 얹어도 컨테이너 생성이 `read-only file system`으로 실패한다 — 그래서 `deploy-web.sh`가 빈 폴더를 만들고, 수동 배포 때도 `rsync --delete` 뒤 `restart web` 앞에 `mkdir -p`가 필요하다(rsync가 빈 폴더를 지운다).
- **api UUID 500:** 10-04 재시작 직후 첫 동시 요청 2건이 `cannot adapt type 'UUID'`로 한 번 500이었다. 로컬에서 재시작 20회·동시 요청 60개씩 반복해도 재현되지 않았고 원인은 **확정하지 못했다.** 첫 UUID 파라미터 쿼리 때 드라이버가 어댑터를 처음 로드하는 시점의 경합으로 추정할 뿐이라, 기동 시 UUID 쿼리를 한 번 실행해 미리 로드하는 **방어책만** 넣었다(실패해도 기동은 막지 않는다). 효과는 다음 재시작 뒤 로그로만 확인할 수 있다.
- **검증:** 백엔드 전체 202 통과(실패 0), 로컬 api 재시작 후 기동 로그 정상·`warm_up_db()` True.


## 2026-12-14

### 트렌드 레이더 지역 선택을 네이티브 `<select>`에서 공통 드롭다운으로 교체

- **대상:** `apps/web/components/ui/Select.tsx`(신규), `apps/web/app/dashboard/page.tsx`(광역·기초 지역 선택 2곳)
- **사유:** 네이티브 `<select>` 목록은 macOS가 선택된 항목을 select 위치에 맞춰 얹어서, 항목이 많으면(부산의 구 16개) 목록이 위로 밀려 올라가 브라우저 주소창까지 덮었고, 광역·기초 목록이 서로 다른 위치·모양으로 열렸다. 맥이 다크 모드면 목록이 어두운 회색으로 떠서 화면 디자인과도 어긋났다. 항상 트리거 바로 아래로 열리고 길면 목록 안에서 스크롤되는 공통 컴포넌트로 바꿔 두 목록의 모양·동작을 통일했다. 선택 로직(안내 항목 → 지역 미선택, 광역 변경 시 기본 시군구 선택)은 그대로다.
- **범위 밖(남김):** 지역 비교 추가(`RegionCompare`)·테마/정렬 필터·기획 만들기 폼의 `<select>`는 아직 네이티브다. 같은 문제가 있으면 `Select`로 바꾼다.
- **검증:** `tsc`·`eslint`(오류 0, 기존 경고 2건은 `PromoPanel.tsx`)·`next build` 통과. 로컬 화면에서 광역 목록·부산 구 목록·대전 기초 목록 열림 위치와 키보드(↑↓·Enter) 선택 확인.
