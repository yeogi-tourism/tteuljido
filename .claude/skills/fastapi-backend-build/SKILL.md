---
name: fastapi-backend-build
description: "FastAPI(Python) 백엔드 구조, 한국관광공사 공공API(TourAPI/데이터랩) 연동, LLM 프로바이더 추상화 클라이언트 패턴을 제공. apps/api/ 개발, 공공API 연동, LLM 호출 레이어, 기획서/홍보카피 생성 엔드포인트 작업 시 반드시 사용."
---

# FastAPI Backend Build

뜰지도 백엔드(`apps/api/`)를 만들 때 따르는 구조와 패턴. backend-developer 에이전트가 사용한다.

## 프로젝트 구조

팀원1(선제형/데이터·RAG축)·팀원2(요청형/생성형AI·문서화축) 병행 개발을 전제로, **도메인별 최상위 폴더 분리**를 쓴다 — 담당자별 폴더 소유가 명확해야 동시 수정 충돌이 줄어든다. 상세 근거는 `docs/spec/backend-structure.md` 참고.

```
apps/api/
├── app/
│   ├── main.py                    # FastAPI 앱, 라우터 include, CORS
│   ├── config.py                  # pydantic-settings 환경변수
│   ├── seeds.py                   # 회사·관리자 계정 시드 (TTJ067)
│   │
│   ├── auth/                      # 팀원1 — 계정·권한 (TTJ067~071)
│   │   ├── models.py              # ORGANIZATION, APP_USER, APP_SESSION, LOGIN_ATTEMPT
│   │   ├── deps.py                # CurrentUser / CurrentAdmin — 팀원2가 쓰는 유일한 접점
│   │   ├── router.py              # /api/auth/*, /api/org/*
│   │   └── service.py / security.py / schema.py
│   │
│   ├── regions/                   # 팀원1 — 지역 마스터 (TTJ002,012, 완료)
│   │   ├── models.py              # REGION, REGION_ALIAS
│   │   ├── seed.py                # ldongCode2 실시간 호출 시드 (xlsx 파싱 아님)
│   │   └── router.py / service.py / schema.py  # GET /api/regions
│   │
│   ├── metrics/                   # 팀원1 — 지표 수집·파생 배치 (TTJ006~008, 015, 완료)
│   │   ├── models.py              # METRIC_SNAPSHOT
│   │   ├── collect_visitor.py     # A2 — 지역별 방문자 수
│   │   ├── collect_demand.py      # A13·A14·A15 — 수요·강도·다양성
│   │   ├── collect_concentration.py  # A3 — 30일 집중률 예측
│   │   ├── derive.py              # F-D4 계산식 5종 — 순수 함수. 값과 함께 formula 문자열을 만든다
│   │   └── derive_metrics.py      # 파생지표 배치 (TTJ015 진입점)
│   │
│   ├── places/                    # 팀원1 — 장소 수집·전처리 배치 (TTJ009~011,013, 완료)
│   │   ├── models.py              # PLACE, PLACE_HUB, PLACE_RELATION, PLACE_THEME, PLACE_MEDIA, PLACE_MATCH_LOG
│   │   ├── naming.py              # 명칭 정규화 — A1 과 ID 가 조인되지 않는 API 가 절반이다
│   │   ├── matching.py            # 이름으로 PLACE 를 찾는 4단계 판정기 — 좌표는 기록·거부만
│   │   ├── collect_places.py      # A1·A4·A5
│   │   ├── collect_themes.py      # A6·A7·A8·A11·A16
│   │   ├── collect_media.py       # A9·A12·A10 — 사진·수상작·다국어
│   │   └── dedupe.py              # PLACE 병합 + 미매칭 FK 재매칭 (TTJ013 배치 진입점)
│   │
│   ├── jobs/                      # 팀원1 — 수집 작업 스케줄링 (TTJ016, 완료)
│   │   ├── models.py              # JOB_RUN — job(=collect_*.run() 1회) 단위 실행 이력
│   │   └── collect.py             # `python -m app.jobs.collect` — 6개 수집기+derive_metrics를
│   │                               # 갱신 주기별(일간/주간/월간)로 묶는 진입점. cron 03:00 목표
│   │
│   ├── trends/                    # 팀원1 — 대시보드/비교지역 (TTJ017 완료 2026-08-24, TTJ018 미착수)
│   │   ├── router.py
│   │   ├── service.py
│   │   └── schema.py
│   │
│   ├── opportunities/             # 팀원1 — 기회시그널/기회카드/알림 (TTJ019~025)
│   │   ├── router.py
│   │   ├── service.py
│   │   └── schema.py
│   │
│   ├── proposals/                 # 팀원2 — 자연어파싱/조건구조화/3안생성/코스편집 (TTJ034~049)
│   │   ├── router.py
│   │   ├── service.py
│   │   └── schema.py
│   │
│   ├── documents/                 # 팀원2 — 기획서/보고서/홍보카피/PDF (TTJ050~057)
│   │   ├── router.py
│   │   ├── service.py
│   │   └── schema.py
│   │
│   ├── rag/                       # 팀원1 구축 / 팀원2 소비 — 별도 엔드포인트 없음, 내부 모듈
│   │   ├── chunking.py            # TTJ026
│   │   ├── embedding.py           # TTJ027
│   │   ├── search.py              # 메타필터+하이브리드검색 (TTJ028,029)
│   │   ├── rerank.py              # TTJ030
│   │   ├── evidence.py            # F-R6 근거패키지 조립 + F-E1 교체후보 (TTJ031) — 생성 **전**
│   │   ├── verification.py        # F-R7 생성 장소 존재 검증 (TTJ032) — 생성 **후**. 의존이 evidence.py 한쪽으로만 흘러 파일을 나눴다
│   │   ├── attribution.py         # 장소별 출처 표시 (TTJ033) — 검증 **후**. 순수 함수(DB 모름), 화면 M1 근거 모달과 1:1
│   │   └── schema.py              # 팀원2가 아는 타입 전부 (F-R6·F-R7·TTJ033) — 추가만 하고 기존 정의는 안 바꾼다
│   │
│   └── shared/                    # 진짜 여러 도메인이 같이 쓰는 것만 — 도메인 로직 금지
│       ├── db.py                  # SQLAlchemy 세션·엔진 (PostgreSQL + pgvector, 확정 2026-08-14)
│       ├── tour_api.py            # 공공API 클라이언트 (전 도메인 공용) — API_REGISTRY 포함
│       ├── fetch_log.py           # API_FETCH_LOG 기록 어댑터 (수집 배치 공용)
│       ├── llm/                   # 2026-08-18 확정: Google Gemini (무료 티어)
│       │   ├── base.py            # LLMClient 계약 (`docs/spec/prompt-spec.md` 0-1장)
│       │   ├── preamble.py        # SP-CORE 공통 시스템 프리앰블
│       │   ├── factory.py         # 환경변수(LLM_PROVIDER) 기반 프로바이더 선택
│       │   ├── mock_provider.py   # LLM_PROVIDER=mock(기본값) — 실키 없이 개발
│       │   └── gemini_provider.py
│       ├── evidence_schema.py     # 공통 Evidence 객체 (docs/spec/api-contract.md 0장)
│       └── exceptions.py
│
├── .env.example
├── .python-version
└── requirements.txt
```

왜 도메인별로 나누는가: 각 도메인 폴더(`router.py`/`service.py`/`schema.py` 3분할)는 얇게 유지하고, 외부 API 호출(`shared/tour_api.py`, `shared/llm/`)과 근거 검증(`rag/evidence.py`)을 공용 모듈로 분리해야 공공API 스펙이 바뀌거나 LLM 프로바이더를 교체할 때 도메인 코드를 건드리지 않아도 된다. **`repository.py` 없음** — 도메인별 `models.py`에 SQLAlchemy 모델을 두고 `service.py`가 직접 조회한다(저장소 계층을 한 겹 더 두면 이 규모에선 코드만 늘어난다는 판단, 2026-08-14 확정). `regions/`·`metrics/`·`places/`처럼 라우터가 없는 수집 배치도 도메인 폴더로 둔다 — `collect_*.py`는 `python -m app.{도메인}.collect_*`로 도는 배치 진입점이고, 도메인 지식(지표 해석·명칭 매칭)이 들어 있어 `shared/`엔 못 둔다. 상세 근거는 `docs/spec/backend-structure.md` "설계 이유" 절 참고.

## 공공API(TourAPI/데이터랩) 연동 원칙

- `shared/tour_api.py`에 얇은 클라이언트 클래스 하나로 모든 공공API 호출을 모은다. 라우터·서비스에서 직접 `httpx.get(...)` 호출 금지
- 사용할 3개 데이터: 지역별 방문자수, 관광지 집중률 예측(30일), 국문 관광정보(관광지·축제·음식점·숙박)
- 공공API 응답은 XML/JSON 혼재, 필드명이 한글 로마자 표기(`areaCd`, `signguCd` 등)로 일관성이 낮다 — 반드시 도메인 `service.py`에서 프론트 친화적 camelCase 스키마로 정규화한 뒤 라우터가 반환
- **지역코드는 법정동 시군구 5자리(`ldongCode`) 하나다.** 구 한국관광공사 코드(`areaCode=32`/`sigunguCode=1`)를 다시 들이지 말 것 — 16종 중 7종이 그 체계를 받지 않는다. API별 변환은 슬라이싱뿐이다: `[:2]`+`[2:]`(A1 계열) / `[:2]`+그대로(지표 계열). `docs/spec/external-api-spec.md` 5장
- **서비스 경로·오퍼레이션명을 추측하지 말 것.** `shared/tour_api.py`의 `API_REGISTRY`가 매뉴얼 실측값이고, 원문은 `docs/reference/tourapi-guides/`에 있다. 레지스트리에 없는 오퍼레이션은 `UnknownOperationError`로 막힌다 — 매뉴얼에서 이름을 확인하고 레지스트리에 먼저 추가한다
- 공공API 키가 아직 발급 전이면, `shared/tour_api.py`에 실제 호출 함수와 동일한 시그니처의 mock 함수를 만들어 두고 `TOUR_API_MOCK=true` 환경변수로 스위치. 실제 키 연동 시 스위치만 끄면 되게 한다
- 타임아웃(예: 5초)과 재시도(1회)를 반드시 설정 — 외부 API 장애가 전체 요청을 막지 않게 한다

## LLM 프로바이더 추상화 패턴

**2026-08-18 확정: Google Gemini**(무료 티어, `CLAUDE.md` 확정 사항). 도메인 코드는
`app/shared/llm/factory.py::get_llm_client()`만 쓰고 `GeminiProvider`를 직접 import하지
않는다 — 구현 완료 상태이므로 새로 만들지 말고 아래 계약대로 재사용한다.

```python
# app/shared/llm/base.py — 실제 계약 (docs/spec/prompt-spec.md 0-1장 그대로)
class LLMClient(Protocol):
    def generate(
        self, system: str, user: str, schema: dict | None,
        profile: Literal["strict", "balanced", "creative"], max_output_tokens: int,
    ) -> LLMResult: ...

@dataclass
class LLMResult:
    text: str
    parsed: dict | None       # schema 를 줬으면 파싱 결과
    input_tokens: int
    output_tokens: int
    stop_reason: Literal["complete", "max_tokens", "refusal", "error"]
    model: str
    latency_ms: int
```

```python
# 도메인 service.py 에서 쓰는 법
from app.shared.llm.factory import get_llm_client
from app.shared.llm.preamble import SP_CORE

result = get_llm_client().generate(
    system=SP_CORE + "\n\n" + task_specific_instructions,
    user=data_block,
    schema=my_json_schema,   # None 이면 자유 텍스트
    profile="balanced",
    max_output_tokens=2000,
)
if result.stop_reason != "complete":
    ...  # F-Q2 재시도 정책
```

- `LLM_PROVIDER=mock`(기본값, `.env` 미설정 시)이면 `MockProvider`가 스키마 모양대로
  더미값을 채워 반환 — 실키 없이 호출부 로직 개발·테스트 가능
- 실키를 쓰려면 `.env`에 `LLM_PROVIDER=gemini`, `LLM_API_KEY=<aistudio.google.com/apikey 에서 발급>`
- 모든 프롬프트의 `system` 블록엔 `preamble.SP_CORE`(장소·수치 창작 금지 등 공통 불변 규칙)를
  포함한다 — 프롬프트 문자열에 규칙을 직접 하드코딩하지 않는다
- `apps/api/scripts/llm_smoke.py`로 연결 확인 가능 (`tour_api_smoke.py`와 같은 패턴)
- 프로바이더 SDK 세부사항이 필요하면 `gemini_provider.py` 상단 주석에 실측 근거(공식 문서
  URL·확인된 필드명)가 있다 — 추측으로 코드를 고치지 말 것

## 코드 주석 문체

**주석은 실무 스타일로 짧게 — 이 함수/모듈이 무엇을 하는지 1~3줄, 왜 이렇게 골랐는지
핵심 한 줄.** 의사결정 근거·실측 서술은 코드에 쓰지 말고 `docs/spec/*.md`에만 쓰고,
코드에서는 그 절을 가리키기만 한다.

```python
def apply_hard_filters(db: Session, request: EvidenceRequest) -> Select:
    """F-R3 필수 필터(지역·반려동물·무장애·언어)가 걸린 PLACE_CHUNK 쿼리를 반환한다.

    실행은 안 함 — hybrid_search()가 이 위에 정렬 조건을 이어 붙인다.
    """
```

- 코드에 쓰지 않는 것: `## 판단 1`·`🚨`·`실측(로컬 DB, …)으로 확인했다`·세션 날짜·
  TTJ 번호 나열 같은 **세션 로그체**. 그건 정본 문서의 문체다
- 모듈 docstring 끝에 `판단 근거와 실측은 docs/spec/functional-spec.md F-R5 절` 한 줄로
  넘긴다. 반대 방향(정본이 «상세는 저 파일 docstring 참고»)으로 걸지 않는다 —
  그렇게 걸면 나중에 주석을 줄일 때 정본의 참조가 끊긴다
- 짧고 실제로 도움되는 인라인 주석은 그대로 둔다. 줄이는 대상은 **서술형 장문**이다
- 주석 정리 시 **반환 문자열·로그 문구는 주석이 아니다** — 건드리면 동작 변경이다
  (AST 비교로 확인할 것)

## RAG / 근거 패키지 (`app/rag/`)

- `rag/`는 팀원1이 구축하고 팀원2(`proposals/service.py`, `documents/service.py`)가 소비하는 내부 모듈이다 — 별도 공개 엔드포인트를 만들지 않는다 (외부 노출 시 프롬프트 인젝션 표면이 늘어남, TTJ060)
- 팀원2는 `rag/evidence.py`가 제공하는 함수 시그니처만 알면 되고, `chunking.py`/`embedding.py`/`search.py`/`rerank.py` 내부 구현을 몰라도 되게 경계를 지킨다
- 모든 도메인(`opportunities/`, `proposals/`, `documents/`)이 반환하는 추천 결과는 `shared/evidence_schema.py`의 공통 Evidence 구조를 그대로 써서, LLM 단독 생성 장소가 섞이지 않게 한다 (TTJ032, TTJ058)

## 엔드포인트 설계 원칙 (기획안 UX Flow 기준)

| 도메인 폴더 | 담당 | 대표 엔드포인트 | 역할 |
|-----------|------|-----------------|------|
| `trends/` | 팀원1 | `GET /api/trends` | 지역 현황 대시보드, 비교 지역 |
| `opportunities/` | 팀원1 | `GET /api/opportunities` | 기회 카드 목록/필터, 읽음 처리 |
| `proposals/` | 팀원2 | `POST /api/proposals` | 조건(타깃/지역/기간/콘셉트) 입력 → 데이터 근거 붙은 상품 후보 3개 |
| `documents/` | 팀원2 | `GET /api/proposals/{id}/document` | 기획서/보고서 반환, `POST /api/proposals/{id}/promo` 홍보 카피 생성 |

전체 엔드포인트 목록·요청/응답 shape은 `docs/spec/api-contract.md`에 정의되어 있다 — 새 엔드포인트 추가 시 반드시 그 문서와 동일한 도메인 폴더에 넣는다.

- `POST /api/proposals`처럼 LLM 생성이 걸리는 엔드포인트는 응답이 수 초 걸릴 수 있음을 프론트에 명시적으로 알린다 (계약 문서에 "동기 응답이지만 3~10초 소요" 같이 기재)
- 모든 응답에 데이터 출처(공공API 필드 기반 근거)를 함께 포함시켜, 프론트가 "왜 이 지역을 추천했는지" 보여줄 수 있게 한다

## API 계약 문서화

엔드포인트를 완성할 때마다 `_workspace/{phase}_backend_api-contract.md`에 아래 형식으로 추가한다:

```markdown
### POST /api/proposals
요청:
{ "conditions": { "regionCode": "51110", "period": { "nights": 2, "days": 3 }, "theme": ["웰니스"] } }

응답:
{
  "proposalId": "prop-001",
  "candidates": [
    { "id": "c1", "title": "...", "evidenceCompleteness": 0.9, "course": [...] }
  ]
}
```

frontend-developer가 이 문서를 그대로 TypeScript 타입(`types/{도메인}.ts`)으로 옮길 수 있어야 한다. `docs/spec/api-contract.md`(개발 착수 전 합의안)와 어긋나면 이 실물 문서가 우선.
