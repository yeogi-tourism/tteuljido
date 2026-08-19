# 프론트엔드 폴더 구조 (`apps/web/`)

> `app/`(라우팅)은 Next.js 컨벤션이라 그대로 유지. `components/`, `lib/`, `types/`만
> 백엔드(`docs/spec/backend-structure.md`)와 대칭되게 도메인별로 분리해 담당자 충돌을 줄인다.
> 근거: `docs/requirements.md` TTJ001~066, 2장 팀 역할 분담.
>
> **아래 트리는 2026-08-14 기준 실제 구현과 일치한다.** 최초 설계(2026-08-07) 이후 추가된 것:
> 랜딩(`/`)과 앱 홈(`/home`) 분리, 로그인 화면(`/login`), 목록 화면 2종(`/proposals`, `/promo`).
> 각각의 이유는 `frontend-progress.md` 결정 기록에 있다.

```
apps/web/
├── app/                            # App Router — 폴더 구조가 곧 URL
│   ├── layout.tsx
│   ├── page.tsx                    # 공통 — 랜딩 (심사위원·첫 방문자용)
│   ├── login/page.tsx              # 공통 — S0 로그인 (화면만, 실제 인증 없음)
│   ├── home/page.tsx               # 공통 — S1 앱 홈: 지도·기회 알림·최근 기획 (TTJ001,003,025)
│   ├── dashboard/page.tsx          # 팀원1 — S2 트렌드 레이더 + S3 지역 비교 (TTJ002,017~025)
│   ├── proposals/
│   │   ├── page.tsx                # 팀원2 — 내 기획 목록 (TTJ003)
│   │   ├── new/page.tsx            # 팀원2 — S4 조건입력 (TTJ034~036)
│   │   └── [id]/page.tsx           # 팀원2 — S5 후보비교 / S6 코스편집 (TTJ037~049)
│   └── promo/
│       ├── page.tsx                # 팀원2 — 문서·홍보물 목록
│       └── [proposalId]/page.tsx   # 팀원2 — S7 결과물/홍보 (TTJ050~057)
│
├── components/
│   ├── dashboard/                  # 팀원1
│   │   ├── TrendCard.tsx
│   │   ├── RegionCompareChart.tsx
│   │   └── OpportunityCard.tsx
│   ├── proposals/                  # 팀원2
│   │   ├── ConditionForm.tsx
│   │   ├── CandidateCompare.tsx
│   │   └── CourseEditor.tsx
│   ├── documents/                  # 팀원2
│   │   ├── ProposalDocument.tsx
│   │   └── PromoCard.tsx
│   └── ui/                         # 공용 프리미티브
│       ├── Button.tsx
│       ├── Input.tsx
│       └── EvidenceBadge.tsx       # 근거표시 — 양쪽 다 씀 (백엔드 shared/evidence_schema.py 대응)
│
├── lib/
│   ├── api/                        # 백엔드 도메인 폴더와 파일명 1:1
│   │   ├── trends.ts               # 팀원1 — GET /api/trends
│   │   ├── opportunities.ts        # 팀원1 — GET /api/opportunities
│   │   ├── regions.ts              # 팀원1 — GET /api/regions
│   │   ├── places.ts               # 팀원1 — GET /api/places (장소 검색)
│   │   ├── health.ts               # 팀원1 — GET /api/health (공공API 연결 상태)
│   │   ├── proposals.ts            # 팀원2 — POST /api/proposals 등
│   │   └── documents.ts            # 팀원2 — GET /api/proposals/{id}/document, POST /promo
│   ├── fetchJson.ts                # 공용 fetch 유틸
│   └── mocks/                      # 백엔드 미완성 구간용, 도메인 파일명 동일하게
│       ├── trends.ts
│       ├── opportunities.ts
│       ├── proposals.ts
│       ├── proposalDetail.ts
│       └── store.ts                # mock 저장을 localStorage 로 유지 (시연 중 데이터 소실 방지)
│
├── types/
│   ├── trends.ts
│   ├── opportunities.ts
│   ├── proposals.ts
│   ├── documents.ts
│   └── evidence.ts                 # 공통 Evidence 타입
│
├── .env.local.example
├── .nvmrc
└── package.json
```

## 설계 이유

- **`app/`은 그대로 둠.** Next.js는 폴더 구조가 곧 URL이라 임의로 못 바꿈. 이미 UX Flow(①대시보드→②입력→③후보→④편집→⑤홍보)와 일치하므로 유지.
- **`components/`, `lib/api/`, `types/`를 백엔드처럼 도메인별로 분리.** 팀원1은 `dashboard/` 컴포넌트 + `trends.ts`/`opportunities.ts`(api, types)만, 팀원2는 `proposals/`, `documents/` 컴포넌트 + 대응 파일만 건드림.
- **`lib/api/파일명`이 백엔드 `app/도메인폴더명`과 1:1 대응.** `trends.ts` ↔ 백엔드 `app/trends/`, `proposals.ts` ↔ `app/proposals/`. 어느 화면이 무슨 엔드포인트를 쓰는지 파일명만 보고 바로 알 수 있게 함.
- **`types/evidence.ts`는 백엔드 `shared/evidence_schema.py`와 대칭.** 근거 객체 shape이 어긋나면 QA(`integration-qa` 스킬)에서 바로 걸리게.
- **`ui/EvidenceBadge.tsx`처럼 도메인 안 타는 공용 컴포넌트만 `ui/`에 둠.** 백엔드 `shared/`와 같은 역할 — 도메인 로직이 여기 섞이면 잘못된 신호.

## 타입 안전 fetch 패턴

```ts
// lib/fetchJson.ts
// ?? "" 가 필수다 — demo 배포는 이 값을 비워 상대경로로 호출한다.
// 없으면 "undefined/api/..." 로 요청이 나간다 (deployment-spec.md 5-2)
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) throw new Error(`API ${path} failed: ${res.status}`);
  return res.json() as Promise<T>;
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

## 참고

- `.claude/skills/nextjs-frontend-build/SKILL.md`에 동일 구조 반영 완료 (2026-08-07) — `frontend-developer` 에이전트가 이 구조로 코드를 만든다.
