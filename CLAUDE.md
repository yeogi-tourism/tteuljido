## 하네스: 뜰지도 (2026 관광데이터 공모전 지정과제 7)

**목표:** 관광상품 기획 자동화 서비스 **뜰지도**를 Next.js(프론트) + FastAPI(백엔드) 팀으로 개발.

**이름 ⚠️ 헷갈리지 말 것 — `docs/team-conventions.md` 3-1장이 원본**

| 이름 | 무엇 | 언제 |
|---|---|---|
| **뜰지도** | **서비스명** | **항상 이것.** 문서·코드·화면·이슈·PR 전부 |
| 트립 빌더 | 주최측 과제명 (지정과제 7) | 공고문 인용할 때만. 우리 제품을 가리키는 말이 아님 |
| 트렌드 레이더 | S2 화면명 (`/dashboard`) | 그 화면을 가리킬 때만. 제품명 아님 |
| 여기 (`yeogi-tourism`) | 팀명 | 서비스명과 다름 |

**트리거:** 개발/구현/수정 관련 요청 시 `tteuljido-dev` 스킬을 사용하라. 단순 질문은 직접 응답 가능.

**마무리 규칙 ⚠️ 세션은 끊기고 레포만 남는다.**
작업이 한 단락 끝날 때마다 **묻지 말고** 아래를 갱신한다. 상세 절차는 `/handoff`.

1. `docs/checklist-team1.md` **0장 「지금 상태」** — 다음 세션이 제일 먼저 보는 곳
2. **이 파일의 변경 이력 표** — 사유 칸에 **"왜"**를 적는다. 근거 없는 결론은 다음 세션이 모르고 되돌린다
3. 실측으로 알게 된 사실은 **코드 주석이 아니라 정본 문서**에 남긴다 (`external-api-spec.md` 등)

커밋은 사용자가 요청할 때만. `git add -A` 금지 — 파일을 지정해서 스테이징한다.

**확정 사항:**
- 스택: Next.js(TypeScript) + FastAPI(Python), 별도 배포(프론트/백 분리)
- LLM API: **Google Gemini 확정 (2026-08-18)** — 무료 티어, 카드 등록 불필요. `app/shared/llm/` 추상화 인터페이스로 격리(교체 시 도메인 코드 무변경). 모델: `gemini-3.7-flash`(프로필 3종 공통, `LLM_MODEL_STRICT/_BALANCED/_CREATIVE`)
- 공공API: 한국관광공사 TourAPI/데이터랩 (방문자수, 집중률예측, 국문관광정보) — 공모전 필수 요건
- 기획안 원본: `../공고문/과제7·9 서비스 기획안.docx`

**변경 이력:**
| 날짜 | 변경 내용 | 대상 | 사유 |
|------|----------|------|------|
| 2026-08-07 | 초기 구성 (frontend-developer, backend-developer, qa-inspector + 4개 스킬 + 오케스트레이터) | 전체 | 과제7 웹 개발 착수 |
| 2026-08-07 | product-planner 에이전트 + service-planning 스킬 추가 | agents/product-planner.md, skills/service-planning/ | 기획 담당 부재 지적 — 개발팀과 별도로 기획/차별화/심사기준 대조를 전담할 역할 필요 |
| 2026-08-07 | 백엔드/프론트 폴더 구조를 도메인별(팀원1: trends/opportunities/rag, 팀원2: proposals/documents) 최상위 분리로 변경. fastapi-backend-build·nextjs-frontend-build·integration-qa 스킬, qa-inspector·frontend-developer 에이전트 동기화 | skills/fastapi-backend-build/, skills/nextjs-frontend-build/, skills/integration-qa/, agents/qa-inspector.md, agents/frontend-developer.md, docs/backend-structure.md, docs/frontend-structure.md | 팀원 2명이 각자 다른 환경에서 병행 개발 — 담당자별 폴더 소유를 명확히 해 동시 수정 충돌 최소화 |
| 2026-08-17 | 공공API 활용매뉴얼 16종 확보·반영. `API_REGISTRY` 실측 경로 채움, `docs/reference/tourapi-guides/` 추가 | apps/api/app/shared/tour_api.py, docs/external-api-spec.md, docs/reference/tourapi-guides/, docs/checklist-team1.md | 승인 후 받는 공식 명세를 확보 — [추정] 항목 소멸. A5는 병목이 아니고 **A3**가 병목임이 드러남 |
| 2026-08-17 | **지역코드를 법정동 시군구 5자리로 전면 전환** (곡성 `38/7`→`46720`, 춘천 `32/1`→`51110`) | docs/data-model.md, docs/api-contract.md, apps/api/(models·schema·seeds·마이그레이션), apps/web/(types·regionContext·koreaProvinces 외) | 구 한국관광공사 코드는 A1 v4.4 에서 코드표(`areaCode2`)가 삭제됐고 **A2·A3·A4·A5·A13·A14·A15 가 아예 받지 않는다** — F-O1 입력 4개가 전부 그 7종에서 나옴 |
| 2026-08-17 | 공공API 첫 연동 점검 완료 — Decoding 키 확정, 매뉴얼 미확정 6건 전부 실측 확정 | docs/external-api-spec.md 4·10장, docs/data-model.md(relation_type), apps/api/scripts/tour_api_smoke.py | 실측 결과 매뉴얼 오기 2건 발견(A13 지표 파라미터명, A5 대분류값) — 가정대로 갔으면 코드가 조용히 틀렸을 것 |
| 2026-08-18 | **`REGION` 시드 방식을 xlsx 파싱 → `ldongCode2` API 실시간 호출로 변경** | docs/checklist-team1.md P2, docs/external-api-spec.md 5장, docs/team-conventions.md 4장 | 공모전 설명회에서 "맞춤형 데이터 다운로드로 받은 정보는 OpenAPI 활용으로 인정 안 함"이 명시됨. 동봉 xlsx는 그 기능과 성격이 다르지만(매뉴얼 부록), 심사에서 구분 안 해줄 리스크가 있어 전 구간을 실시간 호출로 통일 — 아직 미구현 상태라 선제적으로 방향만 수정 |
| 2026-08-18 | **P2 지역 마스터 구현 완료** (`REGION`/`REGION_ALIAS`, `GET /api/regions`) — 실측 중 **광주광역시·전라남도가 `전남광주통합특별시`(코드 `12`)로 통합**된 사실 발견, 곡성군 데모 코드 `46720`→`12720` 정정 | apps/api/app/regions/, apps/api/app/seeds.py, docs/checklist-team1.md P2, docs/data-model.md, docs/team-conventions.md 4장, docs/deployment-spec.md | xlsx v1.0(전국 17개 시도 스냅샷)조차 이 개편 이전 값이라 대조 자료로도 못 믿는다 — **실시간 호출로 통일한 결정(바로 위 항목)이 결과적으로 이 사실을 잡아낸 것.** xlsx 파싱을 그대로 썼다면 곡성군은 존재하지 않는 지역코드로 조용히 남았을 것 |
| 2026-08-18 | **LLM 프로바이더를 Google Gemini로 확정, `shared/llm/` 구현 완료** — `base.py`(계약)·`factory.py`·`mock_provider.py`·`gemini_provider.py`. 실키로 스모크 테스트 성공 | apps/api/app/shared/llm/, apps/api/scripts/llm_smoke.py, apps/api/app/config.py, docs/deployment-spec.md, docs/backend-structure.md, skills/fastapi-backend-build/SKILL.md | 무료 티어(카드 등록 불필요)로 팀원2의 LLM 호출 병목을 P3(공공API 수집) 완료를 기다리지 않고 미리 해소. Gemini SDK가 `client.interactions.create()`로 학습 시점 지식(`generate_content()`)과 달라, 구현 전 공식 문서 4곳을 실측해 확정(`gemini_provider.py` 상단 주석) — 추측대로 짰으면 조용히 틀렸을 것 |
| 2026-08-18 | **P3 착수 — TTJ006(A2 방문자 수 수집) 완료** — `API_FETCH_LOG`·`METRIC_SNAPSHOT` 신설, `collect_visitor.py`로 실호출 검증(269개 지역 매칭 0건 실패) | apps/api/app/shared/fetch_log.py, apps/api/app/metrics/, docs/checklist-team1.md P3 | A2가 A1과 같은 법정동 코드 체계(전남광주통합특별시 반영 포함)를 쓰는지 실측으로 재확인 — 서비스가 달라도 코드 체계 동일성은 매번 확인 대상. 데이터 발행 지연(~1개월)도 실측으로 확인, 스크립트는 날짜 자동추정 대신 명시 인자로 설계 |
| 2026-08-18 | **TTJ008(A3 집중률 30일 예측 수집) 완료** — `collect_concentration.py`, `COLLECT_TARGET_REGIONS`(춘천)로 실호출 검증(27일치, base_date 전량 오늘 일치) | apps/api/app/metrics/collect_concentration.py, apps/api/app/config.py(COLLECT_TARGET_REGIONS 추가), docs/checklist-team1.md P3 | 응답이 지역이 아니라 관광지 단위(춘천 60곳×27일)임을 실측 확인 — METRIC_SNAPSHOT은 지역 단위라 평균으로 축약, 원본은 API_FETCH_LOG 보존. `.env`의 COLLECT_TARGET_REGIONS가 옛 곡성 코드(46720)로 남아있던 것도 실행 중 발견(에러 없이 자동 스킵됨) |
| 2026-08-18 | **TTJ007(A13·A14·A15 관광 수요 지표) 완료** — `collect_demand.py`, 7개 오퍼레이션 전량 실호출 검증 | apps/api/app/metrics/collect_demand.py, docs/data-model.md(metric_type), docs/checklist-team1.md P3, docs/external-api-spec.md | "전체" 코드가 하위지표 나열이 아니라 이미 계산된 값 1건임을 실측으로 확인 — 가중합산 불필요해짐. 반대로 A13 첫 오퍼레이션(`areaTarSvcDemList`)은 인천 신·구 행정구역이 동시에 잡히는 등 데이터 정합성이 다른 6개보다 낮음을 실측으로 발견 — 매뉴얼엔 없는 정보, 코드로 고칠 수 없어 매칭 실패를 조용히 걸러내는 선에서 처리 |
| 2026-08-19 | **TTJ010(A6·A7·A8·A11·A16 테마 관광정보) 완료** — `PLACE_THEME` 신설, `collect_themes.py`, 전 테마 실호출 검증(무장애 148·캠핑 3,090·걷기 144·웰니스 169·반려동물 75). `REGION_ALIAS`에 시도 17종 약칭 추가 | apps/api/app/places/{models,collect_themes}.py, apps/api/migrations/versions/20260819_0346_*, apps/api/app/regions/seed.py, docs/data-model.md, docs/external-api-spec.md 4·5·10장, docs/backend-structure.md, docs/checklist-team1.md P3 | **이전 세션이 남긴 힌트 "A6~A16의 `contentId`를 그대로 붙일 수 있다"가 A7에서만 틀렸다** — A7 고캠핑도 `contentId`라는 **같은 이름의 필드**를 주지만 고캠핑 자체 일련번호라 A1과 겹치지 않는다(3,090건 전량 미매칭). 필드명을 믿고 조인했으면 오류 없이 0건이 됐을 것. 반대로 A6·A11·A16은 진짜 직결이라 TTJ009의 25% 매칭 상한이 재현되지 않았고, 못 붙은 행은 전부 `PLACE`가 안 담는 관광타입(38 쇼핑)과 **정확히 일치**했다 — 즉 손실이 아니라 적재 정책의 반영. 그리고 **A8은 지역이 2글자 약칭(`강원 고성군`)이라 별칭 없이 144개 코스 전부가 매칭 실패(0/144)**했고, A7은 구·신 명칭이 한 데이터셋에 혼재(춘천 `강원도` 35 + `강원특별자치도` 14)해 별칭 없이는 다수가 조용히 사라졌다 — P2의 별칭 설계(구·신 명칭만)가 불충분했음이 A8에서 드러난 것. 그 외 A11 `langDivCd` 누락은 400이 아니라 **조용히 0건**(문서 정정), `wellnessThemaCd`는 매뉴얼에 값 목록이 **있었다**(문서 정정). 춘천·곡성 둘 다 두루누비 코스가 0건이라 **A7·A8·A11은 전국 적재로 결정** — 대상 지역만 담으면 `걷기` 테마가 한 행도 안 생겨 완료 기준을 못 맞춘다 |
| 2026-08-18 | **TTJ009(A1·A4·A5 중심·연관 관광지) 완료** — `PLACE`·**`PLACE_HUB`**·`PLACE_RELATION` 신설, `collect_places.py`, 춘천·곡성 실호출 검증(435/100/1,566행) | apps/api/app/places/, apps/api/migrations/versions/20260818_0841_*, docs/data-model.md, docs/external-api-spec.md 4·6·10장, docs/backend-structure.md, docs/checklist-team1.md P3 | **A4를 `PLACE_HUB`로 분리한 게 이번의 핵심 판단이다** — 곡성군은 A4가 0건인데 A5는 168행이라, A4로 "중심"을 정의하면 소규모 지역의 연관 관계가 통째로 사라진다(춘천에서도 A4·A5 중심 교집합이 25/100뿐). 그리고 **A1↔A4·A5 명칭 매칭률이 25%가 상한**임을 실측으로 확인해(정규화 강화해도 +9/417) `place_id` FK를 nullable로 바꿨다 — NOT NULL로 갔으면 데이터의 3/4가 적재 단계에서 조용히 사라졌을 것. `rlteRank`가 포털 설명과 달리 유형별이 아니라 중심별 통합 순위인 것, A4·A5 최신 `baseYm`이 갱신일이 지나도 "전달"인 것도 실측으로만 드러났다 |
