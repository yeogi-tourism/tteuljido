---
name: integration-qa
description: "트립 빌더 프론트-백엔드 통합 정합성 검증 절차. API 응답 shape과 프론트 타입 교차 비교, 라우팅 매칭, 환경변수 대조 방법을 제공. QA, 통합 검증, 경계면 버그 점검 작업 시 반드시 사용."
---

# Integration QA

qa-inspector 에이전트가 트립 빌더의 프론트(`apps/web/`)-백엔드(`apps/api/`) 경계면을 검증할 때 따르는 절차. `references/qa-agent-guide.md`(하네스 스킬)의 통합 정합성 검증 방법론을 이 프로젝트 구조에 맞게 구체화한 버전이다.

## 검증 절차

### 1. API 응답 shape ↔ 프론트 타입 교차 검증
1. `apps/api/app/{도메인}/router.py`(trends/opportunities/proposals/documents 각각)에서 엔드포인트의 Pydantic response 모델 또는 실제 return 딕셔너리 구조를 추출
2. `apps/web/types/{같은 도메인}.ts`에서 대응 타입을 찾아 필드명·중첩 구조를 나란히 비교 — 도메인 폴더명·파일명이 백엔드와 1:1 대응이므로 짝을 못 찾으면 그 자체가 구조 위반
3. `_workspace/*_backend_api-contract.md`와 `_workspace/*_frontend_pages.md`를 함께 읽어 어느 페이지가 어느 엔드포인트를 쓰는지 매핑을 먼저 파악한 뒤, 해당 쌍만 정밀 비교
4. 불일치 시 파일:라인 단위로 기록 — "백엔드가 `{ candidates: [...] }` 반환하는데 프론트가 `ProposalCandidate[]`로 타이핑함 (types/proposals.ts:12)"처럼 구체적으로

### 2. 라우팅 정합성
1. `apps/web/app/` 하위 `page.tsx` 파일 경로 전체를 나열해 실제 URL 목록 생성 (route group `(...)` 은 URL에서 제거, `[id]`는 동적 세그먼트로 표기)
2. `grep -rn "href=\|router.push(\|redirect(" apps/web/` 로 코드 내 모든 이동 경로 수집
3. 각 값이 1번 목록의 실제 페이지와 매칭되는지 대조

### 3. 환경변수 정합성
1. `grep -rn "os.getenv\|settings\." apps/api/` 로 백엔드가 참조하는 env var 전체 수집
2. `grep -rn "process.env" apps/web/` 로 프론트가 참조하는 env var 전체 수집
3. 각각 `.env.example` / `.env.local.example`에 등록되어 있는지 대조 — 코드는 참조하는데 example 파일에 없는 키를 "누락"으로 표시

### 4. LLM/공공API 추상화 누출 확인
1. `apps/api/app/{trends,opportunities,proposals,documents,rag}/`(`shared/llm/` 제외)에서 `anthropic`, `openai` 문자열을 grep
2. 하나라도 발견되면 도메인 코드가 `get_llm_client()` 팩토리를 우회하고 있다는 뜻 — fastapi-backend-build 스킬의 추상화 원칙 위반으로 기록
3. 같은 폴더들에서 `httpx.get(`/`requests.get(` 직접 호출도 grep — `shared/tour_api.py`를 거치지 않고 공공API를 직접 호출하고 있다는 뜻이므로 함께 위반으로 기록

## 리포트 형식

`_workspace/{phase}_qa_report.md`:

```markdown
## 통과
- [항목]: 근거

## 실패
- [항목]: 무엇이 어긋났는지 (파일:라인) → 어느 쪽을 어떻게 고쳐야 하는지

## 미검증
- [항목]: 아직 구현되지 않아 검증 불가
```

- 실패 항목은 반드시 담당 에이전트(frontend-developer/backend-developer)를 명시해 SendMessage로 전달할 수 있게 한다
- "양쪽 다 고쳐야 할 수도 있음" 같은 모호한 결론 금지 — 계약의 기준(먼저 확정된 쪽)을 정하고 한쪽을 고치도록 판정한다. 일반적으로 백엔드가 먼저 계약을 명시했으면 프론트를 맞추고, 그 반대면 백엔드를 맞춘다
