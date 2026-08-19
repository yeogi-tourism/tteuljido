---
name: nextjs-frontend-build
description: "Next.js(App Router, TypeScript) 프로젝트 구조, 타입 안전 fetch 패턴, 트렌드 대시보드/폼/결과화면/PDF 내보내기 구현 가이드. apps/web/ 개발, 대시보드 UI, 폼, 백엔드 API 연동 작업 시 반드시 사용."
---

# Next.js Frontend Build

뜰지도 프론트엔드(`apps/web/`)를 만들 때 따르는 구조와 패턴. frontend-developer 에이전트가 사용한다. 사용자가 Next.js를 처음 써보므로 표준 App Router 구조를 그대로 따르고 불필요한 추상화를 얹지 않는다.

## 프로젝트 구조

`app/`(라우팅)은 Next.js 컨벤션이라 그대로 유지한다. `components/`, `lib/`, `types/`는 백엔드(`docs/spec/backend-structure.md`)와 대칭되게 **도메인별로 분리**한다 — 팀원1(선제형: 대시보드/기회카드)·팀원2(요청형: 조건입력/편집/결과물)가 각자 다른 파일만 건드리게 해 동시 수정 충돌을 줄인다. 상세 근거는 `docs/spec/frontend-structure.md` 참고.

```
apps/web/
├── app/                              # App Router — URL 구조는 UX Flow 그대로
│   ├── layout.tsx
│   ├── page.tsx                      # 랜딩 또는 대시보드 리다이렉트
│   ├── dashboard/page.tsx            # 팀원1 — ① 트렌드 레이더 + 기회카드
│   ├── proposals/
│   │   ├── new/page.tsx              # 팀원2 — ② 조건 입력 폼
│   │   └── [id]/page.tsx             # 팀원2 — ③④ 후보 3개 확인 + 세부 편집
│   └── promo/[proposalId]/page.tsx   # 팀원2 — ⑤ 홍보 카피 결과
│
├── components/
│   ├── dashboard/                    # 팀원1 — 트렌드 카드, 비교 차트, 기회 카드
│   │   ├── TrendCard.tsx
│   │   ├── RegionCompareChart.tsx
│   │   └── OpportunityCard.tsx
│   ├── proposals/                    # 팀원2 — 조건 폼, 후보 비교, 일정표 편집기
│   │   ├── ConditionForm.tsx
│   │   ├── CandidateCompare.tsx
│   │   └── CourseEditor.tsx
│   ├── documents/                    # 팀원2 — 기획서/홍보 카드 결과 화면
│   │   ├── ProposalDocument.tsx
│   │   └── PromoCard.tsx
│   └── ui/                           # 공용 프리미티브 — 도메인 로직 금지
│       ├── Button.tsx
│       ├── Input.tsx
│       └── EvidenceBadge.tsx         # 근거표시 — 양쪽 다 씀 (백엔드 shared/evidence_schema.py 대응)
│
├── lib/
│   ├── api/                          # 백엔드 도메인 폴더와 파일명 1:1
│   │   ├── trends.ts                 # 팀원1 — GET /api/trends
│   │   ├── opportunities.ts          # 팀원1 — GET /api/opportunities
│   │   ├── proposals.ts              # 팀원2 — POST /api/proposals 등
│   │   └── documents.ts              # 팀원2 — GET /api/proposals/{id}/document, POST /promo
│   ├── fetchJson.ts                  # 공용 fetch 유틸
│   └── mocks/                        # 백엔드 미완성 구간용, 도메인 파일명 동일하게
│       ├── trends.ts
│       └── proposals.ts
│
├── types/
│   ├── trends.ts
│   ├── opportunities.ts
│   ├── proposals.ts
│   ├── documents.ts
│   └── evidence.ts                   # 공통 Evidence 타입
│
├── .env.local.example
├── .nvmrc
```

왜 URL 구조가 `dashboard → proposals/new → proposals/[id] → promo/[proposalId]`인가: 기획안 UX Flow(① 대시보드 → ② 조건 입력 → ③ 후보 제안 → ④ 세부 편집 → ⑤ 홍보 카피)를 그대로 라우팅에 매핑해, 데모 시연 동선과 코드 구조가 어긋나지 않게 한다.

## 타입 안전 fetch 패턴

```ts
// lib/fetchJson.ts
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL;

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) throw new Error(`API ${path} failed: ${res.status}`);
  return res.json() as Promise<T>;
}
```

```ts
// types/proposals.ts — backend-developer가 공유하는 API 계약과 반드시 1:1로 맞춘다
export interface ProposalCandidate {
  id: string;
  title: string;
  evidenceCompleteness: number;
  course: CourseItem[];
}
export interface ProposalsResponse {
  candidates: ProposalCandidate[];
}
```

```ts
// lib/api/proposals.ts
import { fetchJson } from "../fetchJson";
import type { ProposalsResponse } from "../../types/proposals";

export function createProposal(conditions: unknown) {
  return fetchJson<ProposalsResponse>("/api/proposals", {
    method: "POST",
    body: JSON.stringify({ conditions }),
  });
}
```

- `lib/api/{도메인}.ts`는 반드시 백엔드 `docs/spec/api-contract.md`(또는 실물 `_workspace/*_backend_api-contract.md`)의 실제 shape을 타입으로 옮긴다 — 배열이라고 추측해서 `ProposalCandidate[]`로 잘못 타이핑하면(실제로는 `{ candidates: [...] }`) 런타임에 `.filter is not a function` 류 에러가 난다
- 백엔드가 아직 없는 엔드포인트는 `lib/mocks/{도메인}.ts`에 동일 타입의 mock 데이터를 두고, 화면 완성 후 실제 `fetchJson` 호출로 교체. mock과 실제 호출이 뒤섞이지 않도록 교체 시 mock import를 반드시 지운다

## 화면별 구현 가이드

**① 대시보드 (`app/dashboard/page.tsx`)**: 급상승 지역·테마·기회카드를 카드/차트로. Server Component로 초기 데이터를 fetch하고, 지역 필터는 Client Component로 분리. `lib/api/trends.ts`, `lib/api/opportunities.ts` 사용.

**② 조건 입력 폼 (`app/proposals/new/page.tsx`)**: 타깃 고객·지역·기간·콘셉트 입력. 제출 시 `lib/api/proposals.ts`의 `createProposal` 호출 — 응답이 수 초 걸릴 수 있으므로 로딩 상태(스켈레톤 또는 진행 메시지)를 반드시 표시한다.

**③④ 후보 확인/편집 (`app/proposals/[id]/page.tsx`)**: 후보 3개를 카드로 비교 표시, 선택 후 일정표에서 관광지 교체/추가. 편집 상태는 클라이언트에서 관리하다가 "기획서 PDF 내보내기" 시점에 저장.

**⑤ 홍보 카피 (`app/promo/[proposalId]/page.tsx`)**: `lib/api/documents.ts` 사용, 채널별(인스타/블로그/포스터 등) 탭 또는 카드로 카피 노출. 복사 버튼 제공.

**PDF 내보내기**: 브라우저 인쇄(`window.print()` + 인쇄 전용 CSS). 서버에서 PDF를 만들면 백엔드 부담이 커지므로 서버측 PDF 생성 라이브러리는 도입하지 않는다 (확정 사항).

## 환경변수

`.env.local.example`에 `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` 등록. `NEXT_PUBLIC_` 접두사가 붙은 값만 브라우저에 노출됨을 인지하고, API 키류는 절대 프론트에 두지 않는다(전부 백엔드 경유).

## 페이지-API 매핑 문서화

페이지를 완성할 때마다 `_workspace/{phase}_frontend_pages.md`에 아래 형식으로 추가한다:

```markdown
| 파일 경로 | URL 경로 | 호출 API |
|-----------|----------|----------|
| app/dashboard/page.tsx | /dashboard | GET /api/trends, GET /api/opportunities |
| app/proposals/new/page.tsx | /proposals/new | POST /api/proposals |
```

qa-inspector가 이 문서로 라우팅/경계면 정합성을 검증한다.
