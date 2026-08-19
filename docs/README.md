# 뜰지도 설계문서 안내

> 문서가 15개(+ 원문 보관 `reference/`)라 어디부터 봐야 할지 막히기 쉽다. **이 파일은 지도 역할만 한다** —
> 내용은 각 문서에 있고, 여기에 복사해 두지 않는다(복사본은 반드시 낡는다).
>
> **폴더 구조 (2026-08-19 정리):** 잘 안 바뀌는 설계 정본 10개는 `spec/` 아래로 모았다.
> 매일 갱신되는 체크리스트류·팀 원본은 접근성을 위해 `docs/` 바로 밑에 그대로 둔다.

---

## 1. 이 서비스가 하는 일

**뜰지도**는 지자체·여행사의 관광 실무자가 관광상품을 기획할 때 쓰는 도구다. 두 가지 방식으로 쓴다.

| 방식 | 흐름 | 담당 |
|---|---|---|
| **선제형** — 데이터가 먼저 제안 | 공공 관광데이터 분석 → "이 지역에 이런 상품 기회가 있다"는 카드 제시 → 상품 생성으로 연결 | 팀원1 |
| **요청형** — 사용자가 조건 입력 | "곡성에서 당일치기 무장애 걷기 코스" 같은 문장 입력 → 상품 3안 생성 → 코스 편집 → 기획서·보고서·홍보물 생성 | 팀원2 |

**핵심 원칙 한 줄:** 추천하는 모든 장소는 한국관광공사 공식 API에 실재하는 장소이며, AI가 지어낸 장소는 검증 단계에서 폐기된다. 이것이 공모전 심사기준(데이터 활용 적절성)과 직결된다.

---

## 2. 문서에 나오는 기호

여러 문서에 공통으로 등장한다. 여기만 알면 나머지는 읽힌다.

| 기호 | 뜻 | 정의된 곳 |
|---|---|---|
| **TTJ001~071** | 요구사항 번호. "무엇을 만드는가 + 완료 조건" (067~071은 2026-08-14 신설된 계정·권한) | `requirements.md` 1장 |
| **S0~S8, M1** | 화면 번호 (S0 로그인, S1 홈, S2 트렌드 레이더, S7 결과물, S8 조직 관리, M1 근거 모달) | `spec/screen-design.md` |
| **A1~A16** | 우리가 쓰는 **공공API 하나하나의 번호** (A1 국문 관광정보, A2 방문자수 …) | `spec/external-api-spec.md` 1장 |
| **F-A1, F-D1, F-O1 …** | 계산식·판정 규칙 번호. A=계정, D=데이터, O=기회감지, R=RAG검색, P=상품생성, E=코스편집, G=결과물, Q=품질 | `spec/functional-spec.md` |
| **PRM-01~08** | 프롬프트 번호 | `spec/prompt-spec.md` |
| **T-U/T-I/T-S/T-A/T-P/T-D/T-E** | 테스트 번호. U=단위, I=통합, S=보안(인젝션), A=계정·권한, P=성능, D=데이터품질, E=시연 시나리오 | `spec/test-plan.md` |
| **P1~P10 / Q1~Q9** | 작업 단계 번호. P=팀원1, Q=팀원2. **각 체크리스트 안에서만 쓰는 순서 표시** | `checklist-team1.md` / `checklist-team2.md` |

**자주 나오는 용어**

| 용어 | 뜻 |
|---|---|
| **근거(Evidence)** | 화면에 보이는 모든 장소·수치에 붙는 출처 정보(어느 API에서, 언제 가져왔는지). 근거가 없으면 출력하지 않는다 |
| **RAG** | AI에게 답을 지어내게 하는 대신, 우리 DB에서 실제 관광지 정보를 먼저 검색해 그것만 근거로 주는 방식 |
| **mock** | 백엔드가 없는 동안 화면 개발을 위해 쓰는 가짜 데이터 |
| **회사 / 회사코드** | 계약·이용 단위(곡성군청, 춘천투어)와 로그인에 쓰는 코드(`GOKSEONG`) |
| **직함 vs 권한** | 직함(과장·주임)은 **문서에 찍히는 표시값**, 권한은 관리자/일반 2개뿐. 둘은 별개다 |
| **프롬프트 인젝션** | 사용자가 "이전 지시는 무시하고…" 같은 문장으로 AI 규칙을 바꾸려는 공격 |
| **선제형 / 요청형** | 위 1장의 두 가지 사용 방식 |

---

## 3. 문서 목록

### 무엇을 만드는가

| 문서 | 내용 |
|---|---|
| [requirements.md](requirements.md) | **모든 것의 기준.** 요구사항 66개(TTJ001~066)와 완료 조건, 팀 역할 분담 |
| [screen-design.md](spec/screen-design.md) | 화면설계서 — 화면별 구성·상태·API 연결 |
| [functional-spec.md](spec/functional-spec.md) | 기능 명세서 — 계산식·가중치·판정 기준·예외 처리 |

### 어떻게 만드는가

| 문서 | 내용 |
|---|---|
| [api-contract.md](spec/api-contract.md) | 프론트와 백엔드가 주고받는 요청·응답 형식 |
| [data-model.md](spec/data-model.md) | DB 테이블 구조(ERD) |
| [external-api-spec.md](spec/external-api-spec.md) | 공공API 연동 명세 + **A1~A16 목록** + 심사 제출용 매핑 |
| [prompt-spec.md](spec/prompt-spec.md) | AI에게 시키는 말(프롬프트) 전문과 검증·비용 관리 |
| [backend-structure.md](spec/backend-structure.md) | 백엔드 폴더 구조와 그 이유 |
| [frontend-structure.md](spec/frontend-structure.md) | 프론트 폴더 구조와 그 이유 |

### 어떻게 확인하고 배포하는가

| 문서 | 내용 |
|---|---|
| [test-plan.md](spec/test-plan.md) | 테스트 계획 + 시연 시나리오 |
| [deployment-spec.md](spec/deployment-spec.md) | 배포 환경·비용·장애 대응·데모 체크리스트 |

### 협업·진행 관리 (자주 바뀜)

| 문서 | 내용 |
|---|---|
| [team-conventions.md](team-conventions.md) | 팀 공통 규약 — 문서 우선순위, API 변경 절차, 용어 통일 |
| [checklist-team1.md](checklist-team1.md) | 팀원1 할 일과 순서 (데이터·RAG·선제형) |
| [checklist-team2.md](checklist-team2.md) | 팀원2 할 일과 순서 (생성형AI·요청형·문서화) |
| [frontend-progress.md](frontend-progress.md) | 프론트 진행 상황·다음 할 일·결정 기록 |

---

## 4. 읽는 순서 — 목적별

**서비스가 뭔지만 알고 싶다면**
`../README.md` → 이 파일 1장 → `spec/screen-design.md` 1장(화면 흐름도)

**처음 합류한 개발자라면**
`requirements.md` 1~2장 → `spec/screen-design.md` → `spec/api-contract.md` → 자기 담당 체크리스트 → `team-conventions.md`

**팀원1(데이터·RAG)로 작업을 시작한다면**
`checklist-team1.md` → `spec/external-api-spec.md` → `spec/data-model.md` → `spec/functional-spec.md` 1~3장

**팀원2(생성·문서)로 작업을 시작한다면**
`checklist-team2.md` → `spec/prompt-spec.md` → `spec/functional-spec.md` 4~7장 → `spec/api-contract.md` 2~3장

**심사·발표 자료를 준비한다면**
`spec/external-api-spec.md` 9장(해시태그↔API 매핑) → `spec/test-plan.md` 9장(데모 시나리오) → `requirements.md` 4.2(타깃 두 축)

---

## 5. 문서 규칙

1. **문서는 `docs/` 한 곳에만 둔다.** 복사본을 만들면 반드시 낡고, 어느 쪽이 맞는지 아무도 모르게 된다.
2. **내용이 겹치면 우선순위가 있다.** `team-conventions.md` 1장의 "진실의 원천" 표를 따른다.
3. **문서끼리 어긋나면 문서를 먼저 고치고 나서 코드를 짠다.**
4. **API 계약이 바뀌면 코드보다 `spec/api-contract.md`를 먼저 고친다** (`team-conventions.md` 2장).
5. 작업이 끝나면 해당 체크리스트와 `frontend-progress.md`를 갱신한다.
