## 통과

- 브랜치: 작업 브랜치가 `feat/t2-p2-natural-language-parse`이며 `develop`에서 분기했다.
- 라우팅: `proposals_router`가 `/api/proposals`에 등록되고 `/parse` POST가 선언되어 최종 경로가 `POST /api/proposals/parse`다 (`apps/api/app/main.py:14`, `apps/api/app/main.py:46`, `apps/api/app/proposals/router.py:12`).
- 정적 인증 경계: parse 라우터가 `CurrentUser`와 `DbSession`을 의존성으로 받는다 (`apps/api/app/proposals/router.py:5`, `apps/api/app/proposals/router.py:14`).
- API shape ↔ TS 타입: 백엔드 parse 전용 nullable 모델과 프론트 `ParsedConditions`가 null 가능성을 동일하게 표현한다 (`apps/api/app/proposals/schema.py:190`, `apps/web/types/proposalDetail.ts:37`).
- 미확인 값 처리: 가짜 지역 코드를 만들지 않고 null과 `unresolvedFields`를 반환하며 프론트도 센티넬 없이 확정 조건 변환을 차단한다 (`apps/api/app/proposals/service.py:105`, `apps/web/components/proposals/ConditionForm.tsx:12`).
- REGION 검증: LLM의 지역 코드를 받지 않고 `regionText`를 `REGION`·`REGION_ALIAS` 조회로 해석한다 (`apps/api/app/proposals/service.py:71`).
- LLM 추상화: proposals 도메인은 `get_llm_client()`만 사용하며 구체 provider나 공공API 직접 호출 누출이 없다 (`apps/api/app/proposals/service.py:41`, `apps/api/app/proposals/service.py:149`).
- LLM 오류 계약: 재시도 소진은 `500 LLM_GENERATION_FAILED`로 변환된다. Gemini 무료 한도 429는 즉시 재호출하지 않고 `LLM_RATE_LIMITED`와 1분 후 재시도 안내를 반환한다.
- 프롬프트 버전: 모델, 유일성 제약, 활성 1건 인덱스, 초기 시드, 전환/롤백 함수가 있다 (`apps/api/app/proposals/models.py:13`, `apps/api/migrations/versions/20260902_0100_prompt_template.py:50`, `apps/api/app/proposals/prompt_service.py:22`). 정본 프롬프트 파일도 분리됐다 (`apps/api/app/prompts/parse_conditions_v1.txt:1`).
- 실제 API/mock 경계: `parseRequest()`만 mock 설정과 무관하게 실제 API를 호출하며 나머지 후속 기능의 mock 분기는 유지된다 (`apps/web/lib/api/proposals.ts:57`).
- 쿠키 전달: 공통 `fetchJson()`이 모든 실제 API 요청에 `credentials: "include"`를 적용한다.
- 환경변수: parse 전용 실제 API 정책이 예제 파일에 기록됐고 신규 미기재 키가 없다 (`apps/web/.env.local.example:8`).
- 상세 조건 편집: 실제 REGION 기반 광역/기초 선택, 테마 추가·제거, 필수·제외 장소 검색·삭제가 구현됐다 (`apps/web/components/proposals/ConditionForm.tsx:55`, `apps/web/components/proposals/ConditionForm.tsx:122`, `apps/web/components/proposals/ConditionForm.tsx:206`, `apps/web/components/proposals/ConditionForm.tsx:294`).
- REGION 실제 API 계약: 조건 폼은 전역 mock과 분리된 `getActualRegions()`로 기존 구현 `GET /api/regions`를 호출하고 쿠키를 포함한다 (`apps/web/lib/api/regions.ts:28`). 응답 타입은 백엔드 계약의 `ldongCode/areaName/sigunguName`과 일치한다 (`apps/web/types/regions.ts:2`).
- #19 선사용 방지: 조건 폼의 장소 검색은 공용 `PlacePickerModal`을 재사용하지만 `NEXT_PUBLIC_DATA_SOURCE=mock`인 현재는 `searchPlaces()`의 fixture 분기만 사용한다 (`apps/web/lib/api/places.ts:41`). 따라서 아직 구현되지 않은 #19 실제 `/api/places`를 강제로 호출하지 않는다.
- 인증·입력 테스트: 신규 라우터 테스트가 401, 임시 비밀번호 403, 빈 값·공백·501자 공통 400 shape와 정상 서비스 전달을 정의한다 (`apps/api/tests/proposals/test_parse_router.py:38`).
- 보안 회귀: 직접 인젝션·경계 탈출·키 노출 요구·민감 출력 폐기 케이스가 고정 provider 기반으로 추가됐다 (`apps/api/tests/proposals/test_parse_service.py:94`).
- 정적 검증: `git diff --check`, Python `compileall`, ESLint, TypeScript `--noEmit`, Next production build가 통과했다.

## 실패

- 정적 교차 검사에서 확인된 실패는 모두 수정됐다.

## 종단 검증

- PostgreSQL 컨테이너에 Alembic 단일 head(`d8c1f40a2b71`)를 적용하고 REGION 269건과 별칭을 시드했다.
- 로그인 200, 미로그인 401, 임시 비밀번호 403과 세션 쿠키 전달을 HTTP로 확인했다.
- 실제 Gemini 응답이 춘천 `51110`, 2박 3일, 가족, 웰니스·음식 플래그로 변환되는 것을 확인했다.
- `춘천`, `춘천시`, `강원도 춘천`, `강원특별자치도 춘천`을 실제 DB로 검증했다. `고성`처럼 여러 지역이 가능한 이름은 임의 선택하지 않는다.
- Gemini 분당 무료 한도 429를 재현하고 정확한 안내와 즉시 재시도 방지를 추가했다.
- proposals 테스트 37건, ESLint, TypeScript `--noEmit`, Next production build가 통과했다. Starlette 경고 1건은 의존성의 폐기 예정 별칭 경고이며 실패가 아니다.

## 후속 범위

- 전체 T-S-01~13 중 RAG 문서 인젝션·LLM 실행 로그 마스킹 등은 후속 생성 이슈에서 종단 검증한다 (`docs/spec/test-plan.md:138`).
