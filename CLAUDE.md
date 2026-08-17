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

**확정 사항:**
- 스택: Next.js(TypeScript) + FastAPI(Python), 별도 배포(프론트/백 분리)
- LLM API: 프로바이더 미확정 — `services/llm/` 추상화 인터페이스로 격리, 나중에 Claude/OpenAI 중 결정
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
