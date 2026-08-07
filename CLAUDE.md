## 하네스: 트립 빌더 (2026 관광데이터 공모전 과제7)

**목표:** 과제7 "관광상품 기획 자동화 서비스(트립 빌더)"를 Next.js(프론트) + FastAPI(백엔드) 팀으로 개발.

**트리거:** 개발/구현/수정 관련 요청 시 `trip-builder-dev` 스킬을 사용하라. 단순 질문은 직접 응답 가능.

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
