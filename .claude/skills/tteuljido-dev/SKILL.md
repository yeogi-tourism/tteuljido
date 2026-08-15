---
name: tteuljido-dev
description: "뜰지도(Next.js+FastAPI) 개발 팀을 조율하는 오케스트레이터. '뜰지도 만들어줘', '과제7 웹 개발', '프론트/백엔드 구현해줘', '대시보드/기획서 생성 기능 만들어줘' 등 초기 개발 요청 시 사용. 후속 작업: 기능 추가, 특정 화면/엔드포인트만 수정, 업데이트, 보완, 재실행, 버그 수정, 이전 결과 기반 개선 요청 시에도 반드시 이 스킬을 사용."
---

# 뜰지도 개발 오케스트레이터

**뜰지도**(공모전 지정과제 7 "관광상품 기획 자동화 서비스"에 대한 출품작)를
Next.js(프론트) + FastAPI(백엔드) 에이전트 팀으로 개발하는 통합 스킬.

> 이름 규칙은 `docs/team-conventions.md` 3-1장. 서비스명은 **뜰지도** 하나이며,
> "트립 빌더"는 주최측 과제명이라 공고문 인용에만 쓴다.

## 실행 모드: 에이전트 팀

## 에이전트 구성

| 팀원 | 에이전트 타입 | 역할 | 스킬 | 출력 |
|------|-------------|------|------|------|
| frontend-developer | 커스텀 | Next.js 화면 구현 | nextjs-frontend-build | `apps/web/`, `_workspace/*_frontend_pages.md` |
| backend-developer | 커스텀 | FastAPI 엔드포인트/공공API/LLM 연동 | fastapi-backend-build | `apps/api/`, `_workspace/*_backend_api-contract.md` |
| qa-inspector | 커스텀 (general-purpose 타입 기반) | 경계면 통합 정합성 검증 | integration-qa | `_workspace/*_qa_report.md` |

## 워크플로우

### Phase 0: 컨텍스트 확인 (후속 작업 지원)

1. `_workspace/` 존재 여부 확인
2. 분기:
   - **미존재** → 초기 실행. Phase 1로 진행
   - **존재 + 부분 수정 요청** (예: "대시보드만 다시", "홍보 카피 생성 로직 고쳐줘") → 부분 재실행. 해당 담당 에이전트만 호출하고 나머지 코드는 그대로 둔다. `_workspace/`의 기존 API 계약·페이지 매핑 문서를 읽게 하여 기존 구조와 충돌하지 않게 한다
   - **존재 + 새 기획/큰 변경** → 기존 `_workspace/`를 `_workspace_{YYYYMMDD_HHMMSS}/`로 이동 후 새 `_workspace/` 생성, Phase 1 진행
3. 부분 재실행 시 해당 에이전트에게 "이전 산출물을 먼저 Read하고 그 위에 수정/추가하라"고 프롬프트에 명시

### Phase 1: 준비

1. 요구사항 원본은 `docs/requirements.md`(배경 문서, Google Sheet 링크 포함) — 세부 FR은 그 안내를 따라 Google Sheet(TTJ001~066)를 canonical로 본다. 에이전트는 웹 접속이 없으므로 `docs/requirements.md`를 먼저 Read하게 한다.
2. `_workspace/00_input/`에는 이번 실행에 한정된 추가 지시사항만 저장 (예: 이번 라운드에서 우선 구현할 FR 범위, 특이 조건). 상시 참조 문서(요구사항·결정사항)는 여기 두지 않는다 — `_workspace/`는 재기획 시 통째로 아카이브되는 휘발성 작업공간이기 때문.
3. `apps/web/`, `apps/api/` 디렉토리가 없으면 생성 (실제 스캐폴딩은 각 담당 에이전트가 Phase 3에서 수행)

### Phase 2: 팀 구성

```
TeamCreate(
  team_name: "tteuljido-team",
  members: [
    { name: "backend-developer", agent_type: "backend-developer", model: "opus",
      prompt: "apps/api/에 FastAPI 백엔드 구현. fastapi-backend-build 스킬을 먼저 읽고 시작. docs/requirements.md를 먼저 Read해 요구사항 배경과 담당 FR 범위를 파악." },
    { name: "frontend-developer", agent_type: "frontend-developer", model: "opus",
      prompt: "apps/web/에 Next.js 프론트 구현. nextjs-frontend-build 스킬을 먼저 읽고 시작. docs/requirements.md를 먼저 Read해 화면·기능 범위를 파악. backend-developer가 공유하는 API 계약을 기다리지 말고 mock으로 우선 화면 완성 후 교체." },
    { name: "qa-inspector", agent_type: "qa-inspector", model: "opus",
      prompt: "integration-qa 스킬을 먼저 읽고, 각 모듈 완성 알림을 받을 때마다 즉시 경계면 검증 수행 (incremental QA, 전체 완료를 기다리지 않는다)." }
  ]
)
```

TaskCreate로 아래 작업 등록 (팀원당 4~6개, 의존성 명시):

```
TaskCreate(tasks: [
  { title: "backend: 프로젝트 스캐폴딩 + LLM 추상화 클라이언트", assignee: "backend-developer" },
  { title: "backend: 공공API 연동 서비스(tour_api.py)", assignee: "backend-developer" },
  { title: "backend: GET /api/trends 구현", assignee: "backend-developer" },
  { title: "backend: POST /api/proposals 구현", assignee: "backend-developer" },
  { title: "backend: POST /api/promo 구현", assignee: "backend-developer" },

  { title: "frontend: 프로젝트 스캐폴딩 + 타입/fetch 유틸", assignee: "frontend-developer" },
  { title: "frontend: 대시보드 화면 (mock)", assignee: "frontend-developer" },
  { title: "frontend: 조건 입력 폼 + 후보 화면 (mock)", assignee: "frontend-developer" },
  { title: "frontend: 홍보 카피 화면 (mock)", assignee: "frontend-developer" },
  { title: "frontend: mock → 실제 API 교체", assignee: "frontend-developer", depends_on: ["backend: GET /api/trends 구현", "backend: POST /api/proposals 구현", "backend: POST /api/promo 구현"] },

  { title: "qa: trends 경계면 검증", assignee: "qa-inspector", depends_on: ["backend: GET /api/trends 구현"] },
  { title: "qa: proposals 경계면 검증", assignee: "qa-inspector", depends_on: ["backend: POST /api/proposals 구현"] },
  { title: "qa: promo 경계면 검증", assignee: "qa-inspector", depends_on: ["backend: POST /api/promo 구현"] },
  { title: "qa: 라우팅·환경변수 전체 대조", assignee: "qa-inspector", depends_on: ["frontend: mock → 실제 API 교체"] }
])
```

> frontend-developer는 백엔드 완료를 기다리지 않고 mock으로 먼저 화면을 만들기 때문에, 백엔드와 병렬 진행된다. `mock → 실제 API 교체` 작업만 백엔드 3개 엔드포인트에 의존한다.

### Phase 3: 개발 (팀원 자체 조율)

**실행 방식:** 팀원들이 공유 작업 목록에서 작업을 claim하고 독립 수행. 리더는 TaskGet으로 진행률을 모니터링.

**통신 규칙:**
- backend-developer는 엔드포인트 하나 완성마다 SendMessage로 frontend-developer에게 즉시 계약 공유
- qa-inspector는 의존 작업이 완료되는 즉시 해당 경계면만 점검 (전체 완료 대기 금지)
- 팀원이 유휴 상태가 되면 리더가 알림을 받고 막힌 지점을 SendMessage로 확인

### Phase 4: 통합 점검 및 마무리 보고

1. 모든 태스크 완료 대기 (TaskGet)
2. `_workspace/*_qa_report.md` 전체를 Read하여 "실패" 항목이 남아있는지 확인
3. 남은 실패 항목이 있으면 해당 에이전트에게 재작업 지시 (1회) → 재검증
4. 사용자에게 요약 보고: 구현된 화면/엔드포인트 목록, 남은 TODO(공공API 키·LLM 키 미연동 등 mock 상태), QA 통과율

### Phase 5: 정리

1. 팀원에게 종료 알림 (SendMessage)
2. `TeamDelete`
3. `_workspace/` 보존 (재실행·부분 수정 시 참고용)

## 데이터 흐름

```
[리더] → TeamCreate → [backend-developer] ─SendMessage(API계약)→ [frontend-developer]
                              │                                        │
                              └──────────← qa-inspector가 양쪽 Read ───┘
                                                  ↓
                                          _workspace/*_qa_report.md
                                                  ↓
                                          [리더: 통합 점검 → 보고]
```

## 에러 핸들링

| 상황 | 전략 |
|------|------|
| backend-developer가 공공API/LLM 키 없이 막힘 | mock 스위치로 우선 구현 진행, 최종 보고서에 "실키 연동 필요" 명시 |
| frontend-developer가 API 계약 지연으로 대기 | mock으로 화면 우선 완성, 계약 도착 시 교체 (블로킹 금지) |
| qa-inspector가 같은 유형 불일치 3회 이상 발견 | 개별 수정 대신 리더에게 패턴 보고 → 스킬(fastapi-backend-build 또는 nextjs-frontend-build)에 원칙 추가 검토 |
| 팀원 1명 응답 없음 | SendMessage로 상태 확인 → 재시작, 실패 시 남은 결과로 진행하고 보고서에 누락 명시 |

## 테스트 시나리오

### 정상 흐름
1. 사용자가 "뜰지도 개발 시작해줘" 요청
2. Phase 0에서 `_workspace/` 없음 확인 → 초기 실행
3. Phase 1에서 기획안 요약 저장
4. Phase 2에서 3명 팀 구성 + 14개 작업 등록
5. Phase 3에서 backend/frontend 병렬 진행, qa가 점진적 검증
6. Phase 4에서 QA 실패 항목 재작업 후 통과, 요약 보고
7. Phase 5에서 팀 정리
8. 예상 결과: `apps/web/`, `apps/api/` 동작 가능한 MVP 코드 + `_workspace/*_qa_report.md`에 통과 기록

### 에러 흐름
1. Phase 3에서 backend-developer가 공공API 키 부재로 응답 지연
2. 리더가 유휴 알림 수신 → SendMessage로 확인
3. mock 스위치(`TOUR_API_MOCK=true`)로 우선 진행하도록 지시
4. frontend-developer는 계약 문서 기준 mock으로 이미 병렬 진행 중이므로 영향 없음
5. Phase 4 최종 보고서에 "공공API 실키 연동 필요 (mock 상태)" 명시
