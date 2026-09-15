# 진행 상황 · 다음 할 일

> 자주 바뀌는 것만 여기 둔다. 잘 안 바뀌는 규칙·구조는 `../apps/web/CLAUDE.md`.
> 작업이 끝나면 이 파일을 갱신할 것.
>
> 최종 갱신: 2026-09-07

## 지금 상태

**팀원1 도메인(인증·조직·지역·트렌드·기회카드)은 실제 API에 붙었다.** 2026-09-07,
브랜치 `feat/web-real-api-integration`. 팀원2 도메인(요청형 기획·문서·홍보)은 백엔드
`app/proposals/`·`app/documents/`가 아직 비어 있어 mock 유지가 맞다 — 다만
`POST /api/proposals/parse` 하나는 이미 서버에 떠 있다.

| 경로 | 화면 | 담당 | 상태 |
|---|---|---|---|
| `/` | 랜딩 (심사위원·첫 방문자) | 공통 | 완료 |
| `/login` | S0 로그인 | 팀원1 | 완료 — **실 API 연결됨** (회사코드+아이디+비번, 서버 세션 쿠키) |
| `/password` | S0-1 비밀번호 변경 | 팀원1 | 완료 — 실 API 연결됨 |
| `/org` | S8 조직 관리 (관리자 전용) | 팀원1 | 완료 — 실 API 연결됨 |
| `/home` | S1 앱 홈 — 지도·기회 알림·최근 기획 | 공통 | 완료 (**실 API**) |
| `/dashboard` | S2 트렌드 레이더 + S3 지역 비교 | 팀원1 | 완료 — **실 API 연결됨** |
| `/proposals/new` | S4 조건 입력 | 팀원2 | 완료 (**실 API**) |
| `/proposals` | 내 기획 목록 | 팀원2 | 완료 (**실 API**) |
| `/proposals/[id]` | S5 후보 비교 + S6 코스 편집 | 팀원2 | 완료 (**실 API**) |
| `/promo` | 문서·홍보물 목록 | 팀원2 | 완료 (mock) |
| `/promo/[proposalId]` | S7 기획서·1p요약·개조식보고서·일정표·홍보 | 팀원2 | 완료 (mock) |

전체 흐름이 클릭으로 끝까지 돈다:
로그인 → 지도 → 트렌드 레이더 → 기회 카드 → 조건 입력 → 3안 생성 → 후보 선택 → 코스 편집 → 확정 → 문서

### 실제 API 연결 상태 (2026-09-07 실측)

`NEXT_PUBLIC_DATA_SOURCE=api` 로 켰을 때 실제 왕복이 확인된 엔드포인트.

| 엔드포인트 | 화면 | 실측 |
|---|---|---|
| `POST /api/auth/login` · `GET /me` · `POST /logout` · `POST /password` | `/login`, `/password` | 로그인→쿠키 유지→로그아웃 후 401 |
| `GET /api/org/members` 외 3종 | `/org` | 관리자 전용, 서버가 403 |
| `GET /api/regions` | 전 화면 지역 셀렉터 | 269개 지역 |
| `GET /api/trends?regionCode=` | `/dashboard` S2 | 춘천 4지표 `ok`, 곡성 `concentrationRisk` `no_data` |
| `GET /api/trends/compare?regionCodes=` | `/dashboard` S3 | `normalized` + 표본<2면 `null` |
| `GET /api/opportunities` (+ 5개 필터) | `/dashboard`, `/home` | 춘천 4장 / 곡성 0장(F-O1 게이트 미달) |
| `POST /api/opportunities/{id}/read` | `/home` 알림 | 204, 미읽음 목록에서 제거 |
| `POST /api/opportunities/{id}/to-proposal` | `/proposals/new?from=` | 서버 `conditions` → S4 폼 모델 변환 |
| `GET /api/health` | 헤더 뱃지 | `{status,env}` → `HealthState` 매핑 |

> **시드 계정 비밀번호가 바뀌었다** — `CHUNCHEON/admin` 은 검증 중 임시 비밀번호 상태를
> 풀어야 해서 `tteuljido-demo-2026` 으로 변경했다(`GOKSEONG/admin` 은 이전 세션이 이미 변경).

## 백엔드와 합의 필요 ⚠️

프론트가 필요해서 만들었지만 **`api-contract.md` 에 없는 항목**. 늦게 발견하면 양쪽 다 고쳐야 한다.

- [x] ~~`concentration30d[].forecast`~~ — **항목 소멸 (09-07).** 백엔드는 30일 시계열을 아예
      내보내지 않는다(A3 관광지별 원본을 TTJ008이 지역 평균으로 축약 → `concentrationRisk`
      스칼라 하나). 30일 막대 차트(`ConcentrationChart.tsx`)를 삭제하고 그 자리를
      `concentrationRisk` 지표 카드로 바꿨다. **시계열을 화면에 되살리려면 백엔드가 먼저
      지역×일자 단위 응답을 만들어야 한다 — 프론트에서 해결할 수 없다.**
- [ ] `docNo` — 관리번호(TTJ-2026-0811-01). 행정 실무에서 문서번호로 부름. **서버 발번 필요**
- [ ] 근거 완전성 % — 지금 프론트 계산(`apps/web/lib/evidenceCoverage.ts`). 문서 생성 시점 값이 고정돼야 하므로 서버로 옮길 것
- [x] ~~`evidence.reason / role`~~ — **기회 카드는 해결됨 (09-07).** 응답에 Evidence 객체는
      없지만 `reason`(규칙 기반)·`evidencePlaces[].role`·`sourceApi`·`computedAt` 이 있어
      `lib/opportunityCard.ts` 에서 Evidence 로 감쌌다. `themeFit` 은 여전히 없다
- [ ] `GET /api/health` — 공공API 연결 상태 (정상 / 캐시 표시 중 / 끊김). 지금 응답은
      `{status,env}` 뿐이라 **degraded(캐시 표시 중)를 구분할 근거가 없다** — 프론트는
      ok/down 둘로만 매핑하고 있다 (P9 몫)
- [ ] `GET /api/proposals/{id}/itinerary` → `{ days: ItineraryDay[] }` — 관광객용 일정표(S7 일정표 탭). `document` 응답은 `sections[]` 뿐이라 담을 자리가 없고, 일정표는 관광객에게 그대로 나가는 산출물이라 문서 본문과 형태가 다르다. 프론트는 `lib/api/documents.getItinerary` 에 "계약 미반영" 주석 + mock 으로 진행 중
- [x] ~~S1 경로 변경~~ — 랜딩을 `/`, 앱 홈을 `/home` 으로 분리. **`screen-design.md` 0장에 반영 완료 (08-14)**

## 다음 할 일

### 프론트 (백엔드 진행하며 틈틈이)
- [ ] 코스 편집 드래그 순서변경 (지금은 위/아래 버튼)
- [x] 음식·숙박을 포함한 동일 유형 실제 후보 교체
- [ ] 후보 4종 — 기획서는 테마 특화형 포함 4종, 현재 3종
- [ ] 필수 관광지 고정, 당일형↔체류형 전환
- [ ] 다국어 뱃지를 장소 단위로 (지금은 홍보 탭에만)
- [ ] `useSession().owner` 를 기획 생성·저장에 연결 — 지금은 세션만 있고 `owner` 가 안 실린다 (TTJ003)
- [ ] `useSession().docPreset` 을 문서 탭 기본값에 연결 — 지자체는 보고서, 여행사는 운영기획서·홍보 (팀원2)

### API 연결 (엔드포인트별 점진 전환)

- [x] ~~**팀원1 도메인**~~ — auth·org·regions·trends·opportunities 실 API 연결 완료 (09-07)
- [x] ~~**이슈 #18 기회카드 전체**~~ — 목록·필터·정렬·읽음·상품 전환 모두 실 API 고정 (09-11)
- [ ] **이슈 #15:** `POST /api/proposals/parse` — **서버에는 이미 떠 있다.** Gemini 수동 검증만 남음
- [x] **이슈 #16:** 목록·상세·자동/수동저장·실제값 diff·상태 전이·이력·복원 API를 실제 PostgreSQL에 연결하고 실제 DB 종단 테스트 추가 — **백엔드 완료, develop 머지됨 (09-09)**. 프론트 연결은 이 PR 범위 밖(팀원2 도메인)
- [x] **이슈 #17:** `POST /api/proposals` 실제 연결. `sourceCardId`를 요청 바디에 포함해
      기회 카드 근거를 유지하며 실제 TourAPI·RAG·Gemini 후보 비교 화면까지 연결 완료
- [x] **이슈 #18** — `POST /api/proposals`가 운영 경로에서 실제 `build_evidence_package()`를 호출하고 `sourceCardId`를 저장. 기획·기회카드 프론트의 운영 mock 분기 제거 (09-11)
- [ ] `apps/web/lib/api/documents.ts` 의 `USE_MOCK` 분기 제거 — 문서 백엔드 API 구현 이슈에서 처리
- [x] `apps/web/lib/api/places.ts` 운영 mock 제거, 실제 `/api/places`와 기획별 RAG 대체 후보 API 연결 (이슈 #19)
- [x] `apps/web/lib/mocks/{proposals,store,opportunities}.ts` 삭제. `proposalDetail.ts`는 아직 API가 없는 문서·장소 편집 fixture만 남김
- [x] `apps/web/lib/api/proposals.ts` 의 데모 전용 블록 + `components/proposals/ResetDemoData.tsx` 삭제
- [ ] 로컬 `.env.local` 에 `NEXT_PUBLIC_DATA_SOURCE=api` — **데모 전 반드시.** 예제 파일은 api가 기본이며 기획·기회카드는 값과 무관하게 실 API 고정
      경고가 없어서, 로그인은 되는데 대시보드 숫자만 가짜인 상태가 조용히 성립한다
- [ ] 생성 직후 목록 재조회 정책 결정
- [x] `GET /api/places` 실제 `PLACE`·`PLACE_CHUNK` 검색 구현 및 S6 추가 화면 연결 (TTJ046)

> **08-15 정리 완료** — `lib/mocks/` 를 `lib/api/` 밖에서 부르던 4곳을 없앴다.
> 이제 `app/`·`components/` 어디에도 mock import 가 없으므로, 위 작업은 `lib/` 안에서만 끝난다.
> (`grep -rn "mocks/" app components` 가 비어 있어야 한다 — 회귀 확인용)

## 결정 기록

왜 그렇게 했는지 남긴다. 다시 논의하지 않기 위해.

| 날짜 | 결정 | 이유 |
|---|---|---|
| 08-10 | 팔레트 아쿠아/틸 `#0E7490` + 모래 포인트 | 1차 네이비는 관공서 대시보드로 읽혔음. 여행 제품 성격과 안 맞음 |
| 08-10 | 다크모드 OS 자동추종 안 함 (라이트 고정) | 첫인상이 어두우면 제품 성격과 어긋남. `data-theme="dark"` opt-in |
| 08-10 | 디자인 토큰 `--tj-` 접두 | Tailwind v4 테마가 `--color-*` 라 같은 이름 쓰면 `var()` 자기참조로 깨짐 |
| 08-11 | 랜딩 `/`, 앱 홈 `/home` 분리 | 첫 방문자(심사위원)와 반복 사용자(실무자)의 요구가 반대. 한 화면에 넣으면 둘 다 손해 |
| 08-11 | 사이드바를 앱 전 화면에 (랜딩 제외) | 화면 8개 중 절반이 URL 직접 진입 불가였음. 주 1회 쓰는 도구라 재진입 비용이 중요 |
| 08-11 | 지도 = 통계청 실제 경계 | 손으로 그린 실루엣은 한국으로 안 읽혔음. 원본 218KB → 43KB 로 단순화 |
| 08-11 | S1 지도 진입 추가 (화면설계서엔 없음) | 서비스명·핵심 동작과 일치하는 유일한 시각 자산 |
| 08-11 | 메뉴명 `결과물` → `문서·홍보물` | "결과물"은 과제 산출물 느낌. 문서(공무원)와 홍보물(여행사)이 섞여 있어 둘 다 적음 |
| 08-11 | 문서·홍보물을 카드 아님, **표**로 | 두 화면이 같아 보인 원인은 형태가 아니라 동작. 마지막 열(문서 바로가기)로 역할이 갈림 |
| 08-15 | mock 접근을 `lib/api/*.ts` 로만 제한 | 화면이 mock 인지 실 API 인지 알면 연결 시점에 화면까지 고쳐야 한다. 확정은 `confirmProposal`(`PATCH /{id}`), 일정표는 `getItinerary` 로 감쌌다. 확정은 서버가 경고를 재검증하므로(TTJ047) await 후 성공에만 이동하게 바꿈 — 던지고 바로 넘어가면 확정 안 된 기획을 확정처럼 보여준다 |
| 08-11 | mock 저장을 localStorage 로 | 시연 중 탭 닫히면 데이터 소실. 다시 만드는 데 1~2분. 대신 초기화 버튼 제공 |
| 08-14 | 로그인은 화면만, 실 인증 안 함 | 인증은 **모든 폴더를 가로지르는 유일한 횡단 관심사**라 팀원2 전 엔드포인트 계약이 함께 바뀐다. 백엔드가 0줄인 시점에 31개 항목과 경쟁시킬 이유가 없음 |
| 08-14 | 소셜 로그인(네이버·카카오·구글) 안 넣음 | 공공 업무 시스템은 감사 추적이 조직 계정에 묶여야 함. 심사 가점 0인데 "지자체 도구인데 왜 개인 SNS 계정?" 의문만 생김 |
| 08-14 | 로그인 폼에서 이메일을 안 받음 | `owner` 에 필요한 건 이름+기관명뿐. 쓰지 않을 개인 식별자를 데모에서 받는 건 순수 리스크 |
| 08-14 | 소속 유형을 로그인에서 받음 | `requirements.md` 4.2 "두 축 균형"이 문서 목록에만 있고 제품 동작에는 없었음. 한 번 물어보면 산출물 기본값이 실제로 갈림 |
| 08-14 | 세션을 Context 아닌 `useSyncExternalStore` 로 | localStorage 는 React 밖 저장소. effect 동기 setState 가 React 19 린트에 막힘. 덤으로 탭 간 동기화가 공짜 |
| **08-14** | **위 로그인 결정 5개를 전부 뒤집고 실제 계정 체계 도입** | 자유 입력이라 담당자를 특정할 수 없어 TTJ003·TTJ049 가 동작 안 함. 한 기관에 사람이 여럿인데 계정이 하나. 지역명은 `REGION_ALIAS` 로 정규화해 놓고 사람만 자유 입력으로 둔 건 내부 일관성도 깨짐. 백엔드 0줄인 지금이 가장 쌈 — `requirements.md` 5장 |
| 08-14 | 회사코드 + 아이디 방식 (이메일 아님) | 곡성군청은 기관 도메인이 있지만 **작은 여행사는 회사 이메일이 없다.** 이메일 도메인으로 소속을 판별하면 타깃 절반이 안 맞음. 아이디 방식이면 개인정보도 안 받음 |
| 08-14 | 결재·승인 워크플로 안 넣음 | 지자체는 온나라에서 이미 결재(이중 결재). 우리 승인은 법적 효력 없음. **승인 전에도 PDF 인쇄로 우회됨** — 막으면 초안 공유라는 정상 사용까지 막힘 |
| 08-14 | 관리자 화면을 별도 사이트 아닌 앱 안 메뉴로 | 관리자도 평소엔 기획 만드는 실무자다. 사이트가 갈리면 로그인을 두 번 함. 사이드바 메뉴 한 줄로 끝 |
| **09-07** | **`types/*.ts` 는 백엔드 스키마를 옮긴 것만 담는다. 화면 편의 필드를 섞지 않는다** | 옛 `types/trends.ts` 는 프론트가 "이랬으면 좋겠다"를 적어 둔 파일이었고 실제 응답과 필드가 하나도 안 맞았다. 타입이 계약이 아니면 `USE_MOCK=false` 로 켜는 순간 `undefined` 가 화면에 그럴듯하게 그려진다(에러가 안 난다). 화면용 파생값은 `lib/{trendMetrics,opportunityCard}.ts` 로 분리 |
| 09-07 | 지표는 `value` 가 아니라 `status` 를 먼저 본다 | 백엔드가 결측을 0·평균으로 안 채우는데(F-D3-2 R4) 화면이 채우면 그 원칙이 무의미해진다. 곡성 `concentrationRisk` 가 실제로 `no_data` 라 바로 드러나는 자리 |
| 09-07 | 30일 집중률 차트 삭제 | 백엔드에 시계열이 없다(스칼라 `concentrationRisk` 뿐). 남겨두면 다른 지표는 실데이터인데 차트만 가짜인 화면이 된다 |
| 09-07 | 기회 카드 근거에 LLM `pitch` 를 인용하지 않음 | TTJ022 가 `reason`(규칙 기반)과 `pitch`(LLM)를 분리해 둔 이유가 F-Q1 문장 검증 부재다. 근거 뱃지·모달은 `reason` 만 쓰고 `pitch` 는 "AI 참고 설명"으로 시각적으로 분리 |
| 09-07 | 목록 필터를 전부 서버 쿼리로 | 지역 셀렉터를 바꿔도 기회 카드가 전국 그대로였다. 서버가 `regionCode`/`theme`/`minScore`/`sortBy` 를 이미 지원하는데 프론트가 안 쓰고 전량을 받아 화면에서 걸렀다 |
| 09-07 | 응답→폼 이름 변환을 `lib/api/` 한 곳에서 | `to-proposal` 서버 `conditions`(`regionCode`/`target`/`mustInclude`)와 S4 폼(`ldongCode`/`audience`/`mustPlaces`)은 이름이 전부 다르다. 변환을 화면에 두면 화면마다 규칙이 갈린다 — `unresolvedFields` 의 `target`→`audience` 도 같이 변환해야 경고가 붙는다 |

## 시연 메모

- 데모 시나리오 두 축이 문서 요구사항: **지자체(곡성)** / **여행사(춘천)** — `requirements.md` 445줄
- 곡성 데모: `/proposals/new` → 예시 문구 클릭 → 조건 분석 → 3안 생성 → 확정 → 문서
- 리허설 데이터가 쌓이면 `/proposals` 우측 하단 **데모 데이터 초기화**
- 기본 예시 3건(prop-001~003)은 코드에 있어 초기화해도 남는다

---

## ✅ 해결됨 — 지도·mock 이 광주·전남 통합을 반영 못 함 (08-18 발견 → 09-07 해결)

`lib/koreaProvinces.ts` 의 광주(`29`)·전남(`46`) 두 항목을 `d` 문자열을 이어붙여
`12`(전남·광주) 한 항목으로 합쳤다. mock 지역코드도 DB 실측값으로 정정
(곡성 `46720`→`12720`, 여수 `46130`→`12130`, `areaName` → `전남광주통합특별시`).

**회귀 확인 방법** — 지도 시도코드 집합과 `GET /api/regions` 시도코드 집합이
양방향으로 일치해야 한다(2026-09-07 실측: 양쪽 16개, 차집합 0).

<details>
<summary>당시 증상 기록 (참고용)</summary>

### ⚠️ 미해결 — 지도·mock 이 광주·전남 통합을 반영 못 함 (2026-08-18 발견)

**증상 둘.** 데모 두 축 중 하나인 곡성군이 걸린다.

1. **곡성·여수 등 27개 시군구의 기회 카드가 지도에 안 뜬다.** 카드 지역코드 `12720` →
   앞 2자리 `12` → `koreaProvinces.ts` 에 `12` 인 시도가 없어 매칭 실패
2. **지도에서 광주·전남을 눌러도 아무 반응이 없다.** `29`·`46` 은 이제 존재하지 않는 코드라
   `setArea()` 가 해당 지역을 못 찾고 조용히 끝난다

**원인.** 2026-07-01 전남광주통합특별시 출범(광주+전남 → 코드 `12`). 백엔드는
`ldongCode2` 실시간 호출로 반영됐는데(`REGION` 16개 시도 269개 시군구), 프론트는
2026-08-17 에 xlsx v1.0(통합 이전 스냅샷) 기준으로 만들어져 그대로 남았다.

**DB 실측값** — `docker compose exec db psql -U tteuljido -d tteuljido` 로 확인 가능:

```
12  전남광주통합특별시  27개   12110 목포 · 12130 여수 · 12210 동구
                              12240 서구 · 12270 남구 · 12720 곡성 …
```

시도 16개(지도는 17개). `29`(광주)·`46`(전남)은 DB에 없다.

### 고칠 것

| 파일 | 내용 |
|---|---|
| `lib/koreaProvinces.ts` | 광주(`29`)·전남(`46`) 두 항목을 `areaCode: "12"` 하나로 합친다. **SVG `d` 문자열은 이어붙이면 두 도형이 함께 그려진다** — 광주가 전남 안에 들어앉은 모양이라 자연스럽게 한 덩어리가 된다 |
| `lib/api/regions.ts` | mock: 곡성 `46720`→`12720`, 여수 `46130`→`12130`, `areaName` `전라남도`→`전남광주통합특별시` |
| `lib/mocks/trends.ts` | `REGION_NAME` 키 |
| `lib/mocks/proposalDetail.ts` | `REGION_HINTS`·`COURSE_BY_AREA` 키·`ldongCode` |

> **mock 값을 손으로 짐작하지 말 것.** 위 psql 로 실제 코드를 뽑아서 쓴다.
> xlsx 를 근거로 삼았다가 이 사달이 났다 (`CLAUDE.md` 2026-08-18 항목).

</details>
