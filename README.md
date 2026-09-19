# 뜰지도

2026 한국관광데이터랩 관광데이터 활용 공모전 · 웹앱 구현 부문
출품작. 지정과제 7 **관광상품 기획 자동화 서비스**에 대한 답입니다.

| | |
|---|---|
| **서비스명** | **뜰지도** ← 문서·코드·화면에서 항상 이 이름을 씁니다 |
| 팀명 | 여기 (`yeogi-tourism`) |
| 과제명 | 지정과제 7 "트립 빌더" — 주최측 용어이며, 공고문을 인용할 때만 씁니다 |

> 이름이 헷갈릴 때는 [`docs/team-conventions.md`](docs/team-conventions.md) 3-1장을 보세요.
> "트렌드 레이더"는 제품 이름이 아니라 S2 화면 이름입니다.

관광 데이터에서 상품 기회를 먼저 찾아내고, 조건을 입력하면 근거가 붙은
관광상품 기획안과 행정문서·홍보물까지 만드는 도구입니다.
지자체·여행사 담당자를 위한 서비스입니다.

**추천하는 모든 장소는 한국관광공사 공식 API 에 실재하는 장소입니다.**
LLM 이 만들어낸 장소는 검증 단계에서 폐기됩니다.

## 구조

```
apps/
├── api/    FastAPI — 데이터 수집·RAG·상품 생성
└── web/    Next.js — 화면
docs/       명세서 (여기가 원본, 복사본 만들지 말 것)
```

## 실행

### 처음 받았다면 (한 번만)

**필요한 것: Docker Desktop.** PostgreSQL 을 직접 설치할 필요는 없습니다 —
DB 는 컨테이너로 뜨고, 계정·스키마·초기 데이터까지 자동으로 만들어집니다.

`.env` 는 실제 키가 들어가므로 git 에 올라가지 않습니다. 직접 만들어야 합니다.

```bash
cp apps/api/.env.example apps/api/.env          # 백엔드
cp apps/web/.env.local.example apps/web/.env.local   # 프론트
```

그다음 `apps/api/.env` 에서 **아래 두 개는 반드시 채웁니다.**
로컬 전용이라 아무 값이나 넣어도 됩니다.

| 키 | 설명 |
|---|---|
| `POSTGRES_PASSWORD` | 로컬 DB 비밀번호. `DATABASE_URL` 안의 비밀번호와 같아야 합니다 |
| `SEED_ADMIN_PASSWORD` | 시드 관리자 계정의 초기 비밀번호 |

시드 계정 아이디는 `admin` 이 아니라 **`gs_ops`(곡성군청, 회사코드 `GOKSEONG`)** ·
**`cc_ops`(춘천투어, 회사코드 `CHUNCHEON`)** 입니다 — 회사코드와 `admin` 만 알면 남의 계정을
잠글 수 있던 문제 때문에 추측하기 쉬운 값을 피했습니다. 비밀번호는 `SEED_ADMIN_PASSWORD` 이고
첫 로그인 때 바꿔야 합니다. (이미 `admin` 계정이 만들어진 DB 에서 `python -m app.seeds` 를 다시 돌리면
새 아이디 계정이 추가로 생깁니다 — 기존 `admin` 은 그대로입니다.)

`TOUR_API_SERVICE_KEY` 와 `LLM_API_KEY` 는 비워둬도 기동됩니다
(해당 기능을 쓸 때만 필요).

### 띄우기

```bash
docker compose up          # DB(:5432) + API(:8000)
cd apps/web && npm install && npm run dev   # 프론트 :3000
```

`docker compose up` 한 줄이 알아서 합니다 — PostgreSQL 16 + pgvector 기동 →
`alembic upgrade head`(테이블 생성) → `python -m app.seeds`(초기 데이터) →
`uvicorn --reload`. 프론트만 호스트에서 직접 띄웁니다 (HMR 때문에).

| 하고 싶은 것 | 명령 |
|---|---|
| 로그 보기 | `docker compose logs -f api` |
| 끄기 | `docker compose down` |
| **DB 초기화** | `docker compose down -v` (볼륨까지 삭제 — 데이터 사라짐) |
| DB 접속 | `docker compose exec db psql -U tteuljido -d tteuljido` |

> **Docker 를 쓰는 이유는 팀원 전원이 똑같은 DB 버전·계정·스키마를 갖기 위해서입니다.**
> 각자의 컴퓨터에서 각자의 DB 가 도는 것이고, 하나의 DB 를 공유하는 게 아닙니다.
> 공유되는 것은 `docker-compose.yml` 이라는 **설정**입니다.
> RAG 검색에 pgvector 확장이 필요해 일반 postgres 이미지가 아닌 `pgvector/pgvector:pg16` 을 씁니다.

프론트는 백엔드가 없어도 mock 으로 전체 흐름이 동작합니다 (`apps/web/lib/mocks/`).
`apps/web/.env.local` 의 `NEXT_PUBLIC_DATA_SOURCE` 로 전환합니다 — `mock`(기본값,
미설정 시에도 mock) ↔ `api`. 인증은 이 스위치와 무관하게 항상 실제 API 를 씁니다.

## 문서

**[docs/README.md](docs/README.md) 부터 보세요** — 문서 지도, 기호(TTJ·A1·S1 …) 뜻, 목적별 읽는 순서가 있습니다.

| 문서 | 내용 |
|---|---|
| [docs/README.md](docs/README.md) | **문서 안내 — 기호 해설·읽는 순서** |
| [requirements.md](docs/requirements.md) | 요구사항(TTJ001~066)·역할 분담 |
| [screen-design.md](docs/spec/screen-design.md) | 화면설계서 |
| [functional-spec.md](docs/spec/functional-spec.md) | 기능 명세 — 계산식·판정 기준 |
| [api-contract.md](docs/spec/api-contract.md) | API 계약 |
| [data-model.md](docs/spec/data-model.md) | DB 스키마 |
| [external-api-spec.md](docs/spec/external-api-spec.md) | 공공API 연동(A1~A12)·심사 제출 매핑 |
| [prompt-spec.md](docs/spec/prompt-spec.md) | 프롬프트 명세·LLM 비용 |
| [backend-structure.md](docs/spec/backend-structure.md) · [frontend-structure.md](docs/spec/frontend-structure.md) | 폴더 구조 |
| [test-plan.md](docs/spec/test-plan.md) | 테스트 계획·데모 시나리오 |
| [deployment-spec.md](docs/spec/deployment-spec.md) | 배포 |
| [team-conventions.md](docs/team-conventions.md) | 팀 공통 규약 |
| [checklist-team1.md](docs/checklist-team1.md) · [checklist-team2.md](docs/checklist-team2.md) | 담당자별 할 일·순서 |
| [frontend-progress.md](docs/frontend-progress.md) | 프론트 진행 상황·다음 할 일 |

## 지도 데이터 출처

`apps/web/lib/koreaProvinces.ts` 는 통계청 센서스용 행정구역경계(2018)를
단순화한 것입니다. 출처 [southkorea/southkorea-maps](https://github.com/southkorea/southkorea-maps)
(kostat, "Free to share or remix").
