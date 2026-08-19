# 뜰지도 프론트엔드 (apps/web)

> 이 파일은 Claude Code 가 **세션 시작 시 자동으로 읽는다.** 잘 안 바뀌는 것만 둔다.
> **진행 상황·다음 할 일·결정 기록은 `../../docs/frontend-progress.md` 에 있다. 작업 시작 전에 그 파일을 먼저 읽을 것.**
> (경로만 적어둔 이유: `@` 를 붙이면 import 라 매 세션 자동으로 함께 읽혀 무거워진다)

## 프로젝트

2026 한국관광데이터랩 공모전 **지정과제 7 — 관광상품 기획 자동화** 출품작.
서비스명 **뜰지도** / 팀명 여기. 팀원 2명.

> 이름은 **뜰지도** 하나로 쓴다. "트립 빌더"는 주최측 과제명이라 공고문 인용에만,
> "트렌드 레이더"는 S2 화면(`/dashboard`) 이름이라 그 화면을 가리킬 때만.
> 원본은 `../../docs/team-conventions.md` 3-1장.

지자체·여행사 담당자가 관광 데이터에서 상품 기회를 발견하고, 조건을 입력하면
근거가 붙은 기획안과 행정문서·홍보물까지 만드는 도구.

**제품의 전제**: 추천하는 모든 장소는 한국관광공사 공식 API 에 실재하는 장소이며,
LLM 이 지어낸 장소는 검증에서 폐기된다 (TTJ032, 058). 공공API 가 구색이 아니라
생성 파이프라인의 제약 조건으로 작동한다 — 심사기준 "데이터 활용 적절성"과 직결.

## 반드시 지킬 규칙

TTJ 완료 조건에 걸린 하드 룰. 어기면 심사 항목을 못 맞춘다.

- **근거 뱃지** — 모든 추천 장소·지표 옆에 `EvidenceBadge` (TTJ033, 058)
- **기준일 병기** — 모든 데이터 지표에 `asOf` (TTJ017)
- **확인 필요** — 운영시간·요금·예약·이동시간은 확정 표현 금지, `UnverifiedTag` (TTJ048)
- **확정 차단** — 미확인 경고가 남으면 확정 버튼 비활성 (TTJ047)
- **상태 4종** — 데이터 영역마다 로딩(스켈레톤)·빈값·에러(재시도)·정상 전부
- **임의 확정값 금지** — 못 뽑은 필드는 노란 테두리 + "확인 못 했어요" (TTJ035)
- **채널 동적 렌더링** — 홍보 채널 하드코딩 금지, 응답 `channels[]` 순서대로 (심사기준 발전성)
- **이동시간 문구 고정** — "직선거리 기준, 실제 이동시간 확인 필요" (TTJ040)
- **색만으로 구분 금지** — 아이콘이나 텍스트를 함께

## 코드에서 알아둘 것

### 디자인 토큰
- 실체 `apps/web/design-system/tokens.css` — 전부 `--tj-` 접두
- 규칙·이탈 로그 `apps/web/design-system/MASTER.md` **(디자인 건드리기 전 필독)**
- Tailwind 매핑은 `app/globals.css` 의 `@theme inline`
- **컴포넌트에 raw hex 금지** (현재 0개)
- 토큰이 `var()` 참조라 `bg-surface/95` 같은 알파 수식자는 안 먹는다

### React 19
`lib/useAsync.ts` 패턴을 따를 것. effect 본문 동기 setState, 렌더 중 ref 쓰기는
린트가 **에러**로 막는다. 상태 변경은 async 콜백이나 이벤트 핸들러 안에서.

### mock 구조 (백엔드 붙으면 삭제)
- `lib/mocks/store.ts` — localStorage. 목록·상세·확정이 같은 데이터를 본다
- `lib/mocks/proposalDetail.ts` — 조건에서 후보·코스·경고·문서를 만든다
- `lib/api/*.ts` — `USE_MOCK` 분기. 연결 시 `NEXT_PUBLIC_DATA_SOURCE=api`

### 지도
`lib/koreaProvinces.ts` — 통계청 행정구역경계(2018) 단순화, 43KB.
출처 `southkorea/southkorea-maps` kostat/2018 ("Free to share or remix").
**통계청 시도코드 ≠ 공사 areaCode** (전북 35↔37, 경북 37↔35). 변환해 저장돼 있다.

## 문서 위치

복사하지 말고 참조할 것. 복사본은 반드시 낡는다.

| 문서 | 경로 |
|---|---|
| 화면설계서 | `../../docs/spec/screen-design.md` |
| API 계약 | `../../docs/spec/api-contract.md` |
| 요구사항·역할분담 | `../../docs/requirements.md` |
| 외부 API | `../../docs/spec/external-api-spec.md` |
| 배포 | `../../docs/spec/deployment-spec.md` |
| **팀 공통 규약** | `../../docs/team-conventions.md` (계약 변경 절차·용어·데모 데이터) |
| 원본 기획서 | `../../../공고문/여기 뜰지도 서비스 기획서.pdf` (레포 밖) |

## 개발

```bash
cd apps/web
npm run dev          # http://localhost:3000
npx tsc --noEmit && npm run lint && npm run build   # 검증은 항상 셋 다
```

모노레포다. 백엔드는 `../api/`, 문서는 `../../docs/` 에 있다.

@AGENTS.md
