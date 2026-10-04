"""환경 설정 (TTJ005).

값을 코드에 박지 않는다 — `functional-spec.md` 9장 원칙.
실제 값은 `.env` 에 두고 커밋하지 않는다. `.env.example` 에는 **키 이름만** 넣는다.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

# 실행 위치가 프로젝트 루트이거나 PyCharm이어도 API의 .env를 동일하게 읽는다.
API_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=API_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---- 앱 ----
    APP_ENV: Literal["local", "demo"] = "local"

    # local 은 프론트(3000)와 API(8000) 오리진이 달라 CORS 가 필요하다.
    # demo 는 Caddy 뒤에서 같은 오리진이라 빈 값이어도 된다 (deployment-spec.md 1장).
    CORS_ORIGINS: str = "http://localhost:3000"

    # ---- DB ----
    DATABASE_URL: str = (
        "postgresql+psycopg://tteuljido:localdev@localhost:5432/tteuljido"
    )

    # ---- 인증 (TTJ068, F-A1~A3) ----
    SESSION_COOKIE_NAME: str = "tj_session"
    SESSION_TTL_HOURS: int = 12
    LOGIN_LOCK_THRESHOLD: int = 10
    LOGIN_LOCK_MINUTES: int = 10
    # 한 IP 가 서로 다른 계정으로 실패를 이만큼 쌓으면(윈도 안) 그 IP 의 로그인을 잠시 막는다(계정 대입 방지)
    LOGIN_IP_MAX_ACCOUNTS: int = 20
    LOGIN_IP_WINDOW_MINUTES: int = 10
    PASSWORD_MIN_LENGTH: int = 8

    # 시드로 만드는 관리자 계정의 초기 비밀번호.
    # **기본값을 두지 않는다.** 동작하는 값이 코드에 있으면 그대로 배포됐을 때
    # 알려진 비밀번호로 관리자 계정이 만들어진다. 비어 있으면 시드가 거부한다.
    SEED_ADMIN_PASSWORD: str = ""

    # ---- 공공API (TTJ005, external-api-spec.md) ----
    # **Decoding 키를 넣는다.** Encoding 키를 쓰면 httpx 의 자동 인코딩과 겹쳐
    # 이중 인코딩이 되고 30(미등록 키)으로 떨어진다 (2장).
    TOUR_API_SERVICE_KEY: str = ""
    TOUR_API_BASE_URL: str = "https://apis.data.go.kr/B551011"

    # **API 1종당** 일일 한도다. 계정 전체 총량이 아니다 (external-api-spec.md 3장).
    # 16종 신청 시 총 가용량은 16,000 건.
    DAILY_API_CALL_BUDGET: int = 1000

    # 한도의 몇 %에서 그 API 의 수집을 멈출지. 한도를 다 쓰면 코드 22 가 나고
    # **다음 날까지 복구가 안 되므로** 사후 대응이 불가능하다 — 미리 멈춘다.
    API_BUDGET_STOP_RATIO: float = 0.8
    # 일일 호출 카운터의 자정 기준 시간대. 공공데이터포털이 KST 00:00 에 리셋한다면
    # "Asia/Seoul" 로 바꾼다(미확인 — 확인 전까지 기존 동작인 UTC 유지).
    QUOTA_RESET_TZ: str = "UTC"

    # 서버 호출이므로 ETC. MobileApp 은 활용 통계 산출용이라 반드시 보낸다 (2장).
    TOUR_API_MOBILE_OS: str = "ETC"
    TOUR_API_MOBILE_APP: str = "TteuljidoApi"

    TOUR_API_TIMEOUT_SEC: float = 5.0
    TOUR_API_MAX_RETRIES: int = 3  # F-D1 지수 백오프 2s→4s→8s

    # 데모 대상 시군구 (법정동 5자리, `deployment-spec.md` 참고).
    # A3(집중률 예측)가 일일 한도 절반을 먹는 유일한 API라 전국이 아니라 이 목록만 수집한다.
    # 곡성군은 2026-08-18 실측으로 46720(전라남도)에서 12720(전남광주통합특별시)으로 옮겼다.
    # 2026-09-16 세션에서 3곳→19곳으로 확대(change-log 2026-09-16~17 참고). 일반구가
    # 있는 시는 상위 "시" 코드가 A1 0건이라 구 단위 코드로 써야 한다(수원→팔달구 41115,
    # 청주→상당구 43111, 천안→동남구 44131, 전주→완산구 52111). 세종(36110)은 구 단위가
    # 없고 A1 자체가 0건이라 제외. 부산은 두 세션이 각각 해운대구(26350)·수영구(26500)를
    # 골라 둘 다 이미 수집됐다 — 중복 제거 안 하고 둘 다 유지. 2026-09-17 develop 병합 시
    # 팀원의 강원도 18개 시군 전체 확장안 대신 이 목록(전국 다양성 우선)을 채택 — 사용자 확정.
    COLLECT_TARGET_REGIONS: str = (
        "51110,12720,11680,26350,26500,11110,27110,"
        "28125,12210,30200,31170,41115,43111,44131,52111,12130,47130,48310,50130"
    )

    @property
    def collect_target_region_list(self) -> list[str]:
        return [r.strip() for r in self.COLLECT_TARGET_REGIONS.split(",") if r.strip()]

    # ---- 결측·최신성 (TTJ014, F-D3-2) ----
    # `asOf`(지표의 대상일)로부터 오늘까지 며칠 지났는지로 신선도를 매긴다.
    # FRESH 이하는 "fresh", STALE 이하는 "aging", 그보다 오래되면 "stale".
    # A2(방문자수)의 실측 발행 지연이 한 달 안팎이라(`collect_visitor.py` 설계결정 4),
    # 그보다 타이트하게 잡으면 정상 데이터도 상시 "stale"로 보인다 — 그 지연을 반영했다.
    METRIC_FRESHNESS_FRESH_DAYS: int = 14
    METRIC_FRESHNESS_STALE_DAYS: int = 45
    # 월간 지표(방문자 변화·수요강도·다양성 보완도)는 며칠 지났는지가 아니라 "다음 달 치가 나올 때가 됐는데 못
    # 받았나"로 본다. 기준일은 그 달 1일이고 공사는 월말 2~3주 뒤에 그 달 치를 공개한다(2026-09-20 실측: 8월
    # 치가 9/12에는 0건, 9/20에는 조회됨). 그래서 기준월 M 의 값은 **M+1월 말일 + 이 값(일)** 까지 최신이다
    # (7월 → 9/25, 8월 → 10/25, 9월 → 11/25). 그 뒤에도 최신값이면 한 달 치가 실제로 누락된 것이다.
    # 실측이 두 번뿐이라 25일은 추정치다 — 다음 달 치가 실제로 나오는 시점을 보고 조정한다.
    METRIC_MONTHLY_PUBLISH_GRACE_DAYS: int = 25

    # ---- LLM (TTJ031, `prompt-spec.md`) ----
    # 2026-08-18 확정: Google Gemini (무료 티어, 카드 등록 불필요 — 공모전 학생팀 적합).
    # `mock`이 기본값이라 실키 없이도 전 구간 개발 가능 (`shared/llm/mock_provider.py`).
    LLM_PROVIDER: Literal["mock", "gemini"] = "mock"
    LLM_API_KEY: str = ""

    # 프로필 3종(`prompt-spec.md` 5-2) — 코드에 모델명을 하드코딩하지 않는다.
    # Flash-Lite로 전환(2026-09-14) — `gemini-3.7-flash`는 무료 티어 RPD가 낮아
    # 하루 한도 소진 후 복구가 안 됐다. 판단 근거·실측은 `docs/change-log.md`
    # 2026-09-14 항목, 모델 ID 확정 근거는 `prompt-spec.md` 5-2절 참고.
    LLM_MODEL_STRICT: str = "gemini-3.5-flash-lite"
    LLM_MODEL_BALANCED: str = "gemini-3.5-flash-lite"
    LLM_MODEL_CREATIVE: str = "gemini-3.5-flash-lite"

    LLM_DAILY_CALL_BUDGET: int = 300  # deployment-spec.md 374행
    LLM_DAILY_COST_ALERT_USD: float = 5.0
    LLM_INPUT_COST_PER_MILLION_USD: float = 0.0
    LLM_OUTPUT_COST_PER_MILLION_USD: float = 0.0
    # 무료 티어 요청 한도를 보호하기 위해 애플리케이션 계층 재시도를 사용하지 않는다.
    LLM_RETRY_MAX: int = 0

    # ---- 홍보물 채널 (F-G2-a) ----
    # JSON 배열 [{key,label,charLimit}]. 채널 추가는 이 값만 바꾼다(코드 변경 없음).
    PROMO_CHANNELS: str = (
        '[{"key":"instagram","label":"인스타그램","charLimit":1200},'
        '{"key":"blog","label":"블로그","charLimit":3000},'
        '{"key":"message","label":"문자·알림톡","charLimit":45}]'
    )
    @property
    def promo_channel_list(self) -> list[dict]:
        import json

        return json.loads(self.PROMO_CHANNELS)

    CANDIDATE_HINT_REPRESENTATIVE: str = (
        "지역을 대표하는 중심 관광지 위주로 구성한다. 장소 수 7~9곳."
    )
    CANDIDATE_HINT_STAY_EXTENSION: str = (
        "한 권역에 머무는 시간을 늘린다. 체험·숙박 비중을 높이고 장소 수는 4~6곳으로 줄인다."
    )
    CANDIDATE_HINT_DISPERSION: str = (
        "방문이 집중되지 않은 장소 위주로 구성한다. 집중률이 높은 장소는 1곳 이하로 제한한다."
    )

    @property
    def candidate_type_hints(self) -> dict[str, str]:
        return {
            "대표 관광지형": self.CANDIDATE_HINT_REPRESENTATIVE,
            "체류시간 연장형": self.CANDIDATE_HINT_STAY_EXTENSION,
            "방문 분산형": self.CANDIDATE_HINT_DISPERSION,
        }

    # ---- 응답시간 기준 (TTJ066, F-Q4) ----
    # `genai.Client(http_options=HttpOptions(timeout=...))`에 매 호출마다 적용된다.
    # 이전엔 타임아웃이 없어 네트워크 장애 시 요청이 무한 대기했다(`gemini_provider.py`
    # 모듈 docstring 실측 근거). 값 자체는 F-Q4·deployment-spec.md에 이미 "예정"으로
    # 문서화돼 있던 30초를 그대로 코드로 옮긴 것 — 상품 3안 생성의 F-Q4 타임아웃과 값을 맞춘다.
    TIMEOUT_GENERATION_SEC: float = 30.0
    # RAG 검색(F-Q4 목표 3초)의 쿼리 임베딩 1건은 생성형 호출보다 훨씬 짧게 끝나야 하므로
    # 별도로 더 짧게 잡는다 — 30초를 그대로 쓰면 임베딩 하나가 RAG 검색 예산을 10배
    # 넘겨서까지 붙들 수 있다. `collect_embeddings.py`의 최대 80건 배치도 같은 클라이언트를
    # 공유하지만, 그쪽은 실패해도 idempotent 재실행으로 복구되는 배치라 짧은 타임아웃이
    # 문제되지 않는다(모듈 docstring 참고).
    EMBEDDING_TIMEOUT_SEC: float = 10.0

    # ---- 기회 시그널 (TTJ019, F-O1) ----
    # score = Σ weight_i × percentile(metric_i) → 0~100 (`app/opportunities/scoring.py`).
    # 4개 가중치 합은 1.0 이어야 정상 범위(0~100)가 나온다 — F-O1 초기값 그대로.
    # `concentration_risk` 는 계산 불가(전국 표본 2곳 미만)일 때만 제외되고 나머지
    # 셋으로 자동 재정규화된다(`scoring.py` 모듈 docstring "결정 1") — 즉 이 넷의 합이
    # 항상 1.0 일 필요는 없지만, 초기값은 F-O1 원문(0.30/0.30/0.25/0.15)을 그대로 쓴다.
    OPPORTUNITY_WEIGHT_VISITOR: float = 0.30
    OPPORTUNITY_WEIGHT_DEMAND: float = 0.30
    OPPORTUNITY_WEIGHT_DIVERSITY: float = 0.25
    OPPORTUNITY_WEIGHT_CONCENTRATION: float = 0.15

    # F-O1 카드 생성 임계치. TTJ019 는 점수만 산출하고(카드 생성은 TTJ022), 여기서는
    # 산출 결과에 `aboveThreshold` 로만 반영한다.
    # 점수는 4개 지표 백분위의 가중평균이라 중앙값이 50 근처다(2026-09-20 실측 248곳, 중앙값 50.1).
    # 처음엔 60(전국 상위 약 20%)이었는데, 카드 재료(장소 데이터)가 있는 19곳 중 통과 지역이
    # 3곳뿐이라 사용자가 비교해 고를 폭이 없었다. 55는 전국 상위 약 3분의 1(83곳)이고 그 19곳 중
    # 10곳이 통과한다. 근거·분포는 docs/change-log.md 2026-09-20 참고.
    OPPORTUNITY_SCORE_THRESHOLD: float = 55.0
    # 방문자 증감률 기준월 최소 겹침 일수 — metrics/derive_metrics.py::pick_visitor_base_month
    VISITOR_CHANGE_MIN_SHARED_DAYS: int = 7

    @property
    def opportunity_weights(self) -> dict[str, float]:
        """`metric_type`(`MetricSnapshot.metric_type` 문자열 그대로) → 가중치.

        `app.metrics.derive` 의 `MT_*` 상수를 import 하지 않고 리터럴 문자열을 쓴다 —
        `config.py` 는 앱에서 가장 먼저·가장 널리 import 되는 모듈이라 도메인 모듈에
        의존을 걸지 않는 게 원칙이다(순환 import 방지). 이 문자열은 `data-model.md`
        `METRIC_SNAPSHOT.metric_type` 값과 `derive.py` 의 `MT_*` 상수 값 그 자체라
        임의로 바뀌지 않는다.
        """
        return {
            "visitor_change_rate": self.OPPORTUNITY_WEIGHT_VISITOR,
            "demand_score": self.OPPORTUNITY_WEIGHT_DEMAND,
            "diversity_gap": self.OPPORTUNITY_WEIGHT_DIVERSITY,
            "concentration_risk": self.OPPORTUNITY_WEIGHT_CONCENTRATION,
        }

    # ---- 테마 후보 추론 (TTJ020, F-O2) ----
    # F-O2 2단계 — 근거 장소가 이 수 미만인 테마는 애초에 후보에서 뺀다("근거 1곳짜리
    # 테마로 상품 못 만듦"). `functional-spec.md` 9장 설정값 표에 이미 `3`으로 문서화돼
    # 있었다(TTJ015 이전 세션이 먼저 적어 둠) — 이 커밋에서 실제 코드값으로 옮긴다.
    THEME_MIN_PLACES: int = 3

    # F-O2 3단계 — `theme_fit` 내림차순 상위 몇 개를 후보로 낼지. 원문이 "상위 3개"라고
    # 수치를 명시해서 설정값으로 뺐다(9장 원칙 — 코드에 매직넘버 금지).
    THEME_CANDIDATE_LIMIT: int = 3

    # 후보 테마 1개당 LLM 프롬프트에 넣을 근거 장소 수 상한. 테마당 검증 장소가
    # 수십~수백 건(A7 캠핑 등)까지 있어 전량을 넣으면 프롬프트가 불필요하게 커진다 —
    # `EVIDENCE_TOKEN_BUDGET`(prompt-spec.md PRM-02, 8000토큰) 과 같은 취지의 상한이다.
    THEME_EVIDENCE_LIMIT: int = 15

    # ---- 방문 분산 기회 (TTJ021, F-O3) ----
    # F-O3 1단계 임계치. `functional-spec.md` 9장에 이미 `1.3`으로 문서화돼 있었으나
    # (F-D4·F-O3 공용) 코드로 옮긴 건 TTJ021이 처음이다 — F-O1은 이 지표를 백분위로
    # 재정규화해서 쓰지 절대값 임계치로 쓰지 않는다(`opportunities/scoring.py`).
    CONCENTRATION_RISK_THRESHOLD: float = 1.3

    # F-O3 2~3단계 — 중심 관광지 1곳당 분산 후보로 노출할 연관 장소 수 상한. 중심 하나당
    # 관계가 최대 35개(춘천 실측 평균)까지 있어 전부 노출하면 카드가 장황해진다.
    # `THEME_EVIDENCE_LIMIT`과 달리 LLM 프롬프트가 아니라 화면 노출 상한이라 더 작게 잡았다.
    DISPERSION_CANDIDATES_PER_HUB: int = 5

    # ---- 기회 카드 생성 (TTJ022, F-O4) ----
    # `review_by` = 계산 기준일 + 이 값. F-O4 원문 "집중률 예측 지평과 일치"라 30 —
    # A3(집중률)가 실제로 앞으로 27~30일만 예측하는 것(`external-api-spec.md` A3 절,
    # F-D4 "정정 1")과 맞춘 것이지 임의로 고른 숫자가 아니다.
    OPPORTUNITY_REVIEW_WINDOW_DAYS: int = 30

    # 매일 수집 배치(`app.jobs.collect`) 끝에서 기회 카드를 자동으로 다시 계산할지 여부.
    # 카드는 매일 최신 지표 기준으로 갱신되고 기준(임계치) 미달 카드는 지워진다. 시연 중에 카드가 바뀌면
    # 곤란할 때는 서버 `.env`에 `OPPORTUNITY_JOB_ENABLED=false`를 넣고 api 를 재시작해 끈다.
    OPPORTUNITY_JOB_ENABLED: bool = True

    # 재계산 배치(`app.jobs.opportunity`)가 F-O2 pitch 를 LLM 으로 만들지 여부.
    # 무료 티어 호출을 아끼려면 false — reason 은 어느 쪽이든 규칙 기반으로 채워진다.
    OPPORTUNITY_JOB_CALL_LLM: bool = True

    # F-O4 "동일 키 카드 존재 시 score 변동 ±10 미만이면 갱신만, ±10 이상이면 갱신 + 신규
    # 알림". `functional-spec.md` 9장에 이미 `10`으로 문서화돼 있었다 — `NOTIFICATION`
    # 테이블 자체는 TTJ025 몫이라 아직 없지만, delta 판정과 "재알림 대상" 플래그는
    # `cards.py::CardUpsertResult.renotify`로 이번에 먼저 만들어 둔다(TTJ025가 그 필드만
    # 읽어 NOTIFICATION 행을 만들면 되게).
    OPPORTUNITY_RENOTIFY_DELTA: float = 10.0

    # F-O3 분산 카드 1장에 몇 개의 "중심 관광지" 그룹까지 담을지 상한. 춘천처럼 게이팅을
    # 통과한 지역은 중심이 25곳까지 나올 수 있는데(TTJ021 실측), 카드 1장(dedup_key에
    # 중심 구분이 없다 — F-O4 "hash(region_id+theme+product_format)")에 전부 욱여넣으면
    # `reason` 문장도 `OPPORTUNITY_PLACE` 행수도 통제 불능으로 커진다. `hub_rank`가 있는
    # 것부터(=PLACE_HUB로 실제 순위가 매겨진 중심부터) 상위 N개만 카드에 반영하고, 카드에
    # 못 담은 나머지 수는 `reason`에 총량으로만 언급한다(개별 근거는 없이 — 근거 범위
    # 밖 서술 금지 원칙상 "총 25곳 중 상위 10곳" 같은 집계 사실만 허용).
    OPPORTUNITY_DISPERSION_HUBS_PER_CARD: int = 10

    # ---- 수집 작업 스케줄링 (TTJ016, `app/jobs/collect.py`) ----
    # HTTP 호출 1건의 재시도는 이미 `TOUR_API_MAX_RETRIES`(2s→4s→8s)가 처리한다.
    # 이건 그 위층 — job(=`collect_*.run()` 호출 1건) 전체가 **예기치 못한 예외**로
    # 실패했을 때만 적용된다. `QuotaExceededError`·`AuthConfigError`는 재시도해도
    # 같은 결과라 이 값과 무관하게 즉시 실패 처리한다(`shared/tour_api.py` 참고).
    JOB_RETRY_MAX: int = 2
    JOB_RETRY_BACKOFF_SEC: float = 30.0

    # ---- RAG 청킹 (TTJ026, F-R1) ----
    # `functional-spec.md` 9장에 이미 "300~600 / 800자"로 문서화돼 있었다 — 이 세션에서
    # 처음 코드값으로 옮긴다. `app/rag/chunking.py`는 이 설정을 import하지 않는다
    # (derive.py·scoring.py와 같은 원칙 — 순수 함수는 설정도 몰라야 단위 테스트가 쉽다)
    # 대신 같은 기본값을 함수 시그니처 기본 인자로 갖고, 배치(`collect_chunks.py`)가
    # 필요하면 이 설정값을 그 인자로 넘긴다.
    CHUNK_TARGET_MIN_CHARS: int = 300
    CHUNK_TARGET_MAX_CHARS: int = 600
    CHUNK_HARD_MAX_CHARS: int = 800

    # ---- RAG 임베딩 (TTJ027, F-R2) ----
    # 프로바이더 선택은 별도 스위치 없이 LLM_PROVIDER 를 재사용한다
    # (`shared/llm/factory.py::get_embedding_client()` 참고).
    #
    # 모델·차원은 2026-09-01 실측 확정: `text-embedding-004`는 2026-01-14 종료됐고
    # (Google 공식 릴리스노트), 현재 임베딩 모델은 `gemini-embedding-2`다. 기본
    # 차원은 3072지만 MRL로 축소 가능(128~3072, 권장값 768/1536/3072) — 저장
    # 비용·HNSW 인덱스 성능을 감안해 768로 확정(실측: `output_dimensionality=768`
    # 정상 동작 확인, `gemini_provider.py` 모듈 docstring).
    EMBEDDING_MODEL: str = "gemini-embedding-2"
    EMBEDDING_DIMENSIONS: int = 768

    # 무료 티어 쿼터 실측(2026-09-01): `embed_content_free_tier_requests` 가 분당
    # **항목 수** 100건 기준으로 소진된다(HTTP 호출 수가 아니다 — 100개 항목을 한
    # 배치로 보내면 그 자체로 429). 80으로 여유를 둔다 — `PLACE_CHUNK` 594건 기준
    # 배치 8개, 배치 사이 분당 쿼터가 자연 리셋되도록 재실행(idempotent)으로 처리한다
    # (`app/rag/collect_embeddings.py` 모듈 docstring).
    EMBEDDING_BATCH_SIZE: int = 80
    # 매일 수집 배치가 새로 생기거나 바뀐 청크를 임베딩하는 하루 상한(건). 무료 티어 일일 한도(1,000건)에서
    # 기획 생성 때 조건을 검색용으로 임베딩하는 호출 몫과 사람이 손으로 돌리는 임베딩 몫을 남기려고 300으로 잡았다
    # (2026-09-20 기준 대기분이 약 5,300건이라 100건이면 두 달 가까이 걸린다). 0 이면 이 자동 임베딩을 끈다.
    # 분당 한도(100건) 때문에 배치 사이에 `EMBEDDING_JOB_BATCH_GAP_SEC`초를 쉰다.
    EMBEDDING_JOB_DAILY_CAP: int = 300
    EMBEDDING_JOB_BATCH_GAP_SEC: float = 62.0

    # ---- RAG 하이브리드 검색 (TTJ029, F-R4) ----
    # 키워드(FTS)·벡터(pgvector) 각 채널에서 몇 개씩 뽑아 RRF 로 합칠지. F-R4 원문은
    # "상위 K개"라고만 적고 값을 안 줬다 — 원래 594청크 규모(데모 지역 2곳)에서 30을
    # 골랐는데, 지역이 늘고(2026-09-15, 강남구 추가로 3곳·약 1,080청크) 테마처럼 구조적
    # 필터가 걸리면 후보 풀이 급격히 좁아져 근거 최소치(7곳)를 못 채우는 사례가 나와
    # 60으로 넓혔다(`EvidenceRequest.limit` 기본값과 맞춤). Gemini 호출 횟수엔 영향 없음
    # — 검색어 임베딩은 여전히 요청당 1회, 여기서 늘어나는 건 이미 저장된 벡터에서
    # DB로 더 많이 꺼내 오는 것뿐이다.
    HYBRID_SEARCH_TOP_K: int = 60
    # RRF 완충 상수. F-R4 원문이 "k=60(관례값)"으로 이미 값을 명시했다 — 원 논문
    # (Cormack et al. 2009)의 관례값 그대로, 설정값으로만 뺀다(재실험 여지를 위해).
    RRF_K: int = 60
    # F-R4 원문 그대로 — 중심 관광지 고정 가산점.
    HYBRID_SEARCH_CENTRAL_BONUS: float = 0.10
    # F-R4 원문 그대로 — 연관 관광지 가산점 계수(× 1/rank).
    HYBRID_SEARCH_RELATED_BONUS: float = 0.05

    # ---- RAG 리랭킹 (TTJ030, F-R5) ----
    # F-R5 원문의 4항목 가중합을 **개별 설정값 4개**로 뺀다. 원문 자체가 "가중치는
    # 설정값(코드 하드코딩 금지) — TTJ061~063 평가로 보정"이라고 명시했다. 딕셔너리
    # 하나(`RERANK_WEIGHTS`)로 두지 않은 이유: pydantic-settings 는 `.env` 한 줄에
    # JSON 을 넣어야 딕셔너리를 덮어쓸 수 있어, 가중치 하나만 바꿔 재실험하는 게
    # 어려워진다. 개별 스칼라면 `RERANK_WEIGHT_THEME=0.30` 한 줄로 끝난다.
    #
    # **합이 1.0 이 아니어도 동작한다** — 계산 불가한 성분(연결성·데이터충족도)이
    # 빠지면 어차피 남은 가중치를 1.0 으로 재정규화하기 때문이다
    # (`app/rag/rerank.py::rerank_score`, TTJ019 의 조건부 제외와 같은 패턴).
    RERANK_WEIGHT_CONDITION: float = 0.40
    RERANK_WEIGHT_THEME: float = 0.25
    RERANK_WEIGHT_CONNECTIVITY: float = 0.20
    RERANK_WEIGHT_COMPLETENESS: float = 0.15

    # 리랭킹 1회의 순서·항목별 점수를 `RERANK_LOG` 에 남길지 (F-R5 완료 조건,
    # TTJ061 입력). 끄는 건 검증 스크립트가 로그를 오염시키지 않고 반복 호출할 때뿐이다.
    RERANK_LOG_ENABLED: bool = True
    # 로그 jsonb 에 담을 후보 수 상한. 순서 평가가 목적이라 상위권만 있으면 되고,
    # 한 행의 jsonb 가 무한정 커지는 걸 막는다.
    RERANK_LOG_MAX_RESULTS: int = 100

    # ---- RAG 근거 패키지 (TTJ031, F-R6) ----
    # 토큰 예산 자체(8,000)는 여기 두지 않는다 — 이미 계약
    # (`app/rag/schema.py::EvidenceRequest.tokenBudget`)에 요청 단위 값으로 들어 있고,
    # 환경변수로 또 두면 «어느 쪽이 이겼는지»를 매번 따져야 하는 두 개의 정본이 된다
    # (`functional-spec.md` 9장 `EVIDENCE_TOKEN_BUDGET` 항목에 이 결정을 적어 뒀다).
    #
    # 대신 «문자 수 → 토큰 수» 환산 계수만 설정으로 뺀다. 정확한 토큰 수는 프로바이더
    # 토크나이저(`count_tokens`)를 불러야 알 수 있는데, 그러면 **읽기 전용이어야 할
    # 근거 조립이 LLM 네트워크 호출에 의존**하게 되고(쿼터 소진 시 패키지 자체가 못
    # 만들어진다) 장소마다 왕복이 생긴다 — 채택하지 않았다. 2.0 은 «한글 1자 ≈ 0.5
    # 토큰보다 나쁘지 않다»는 보수적(=과대추정) 가정이다. 과대추정이라 예산을 넘길
    # 위험이 없는 방향으로 틀린다.
    EVIDENCE_CHARS_PER_TOKEN: float = 2.0

    # ---- 좌표 유효 범위 (TTJ030) ----
    # **실측(2026-09-02)**: `PLACE` 435행 중 1행(춘천 의암수력발전소, contentId
    # 2465230)이 A1 원본에서 lat 19.694 / lng 117.993 으로 온다 — 남중국해 한복판,
    # 주소는 정상적으로 "강원특별자치도 춘천시 신동면"이다. 공공API 원본의 오류라
    # 우리가 고칠 수 없고, 그대로 두면 F-R5 연결성(후보 간 평균 직선거리)에서 이 한
    # 행이 1,800 km 짜리 거리 쌍을 만들어 같은 집합의 다른 후보 점수까지 끌어내린다.
    # 그래서 이 범위 밖 좌표는 "좌표 없음"으로 취급한다(값을 고치지 않는다 — 원본은
    # 그대로 두고 사용 시점에만 배제, TTJ013 이 좌표를 매칭 근거로 안 쓰기로 한 것과
    # 같은 태도). 범위는 대한민국 실효 영역(마라도 33.06N · 백령도 124.6E ·
    # 독도 131.87E)을 여유 있게 감싼다.
    GEO_LAT_MIN: float = 33.0
    GEO_LAT_MAX: float = 39.0
    GEO_LNG_MIN: float = 124.0
    GEO_LNG_MAX: float = 132.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def cookie_secure(self) -> bool:
        """Secure 쿠키는 HTTPS 에서만 전송된다.

        local 은 http://localhost 라 이걸 켜면 **로그인이 아예 안 된다.**
        demo 는 Caddy 가 HTTPS 를 처리하므로 켠다 (deployment-spec.md 8-3).
        """
        return self.APP_ENV != "local"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
