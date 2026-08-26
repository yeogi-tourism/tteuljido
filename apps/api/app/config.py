"""환경 설정 (TTJ005).

값을 코드에 박지 않는다 — `functional-spec.md` 9장 원칙.
실제 값은 `.env` 에 두고 커밋하지 않는다. `.env.example` 에는 **키 이름만** 넣는다.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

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

    # 서버 호출이므로 ETC. MobileApp 은 활용 통계 산출용이라 반드시 보낸다 (2장).
    TOUR_API_MOBILE_OS: str = "ETC"
    TOUR_API_MOBILE_APP: str = "TteuljidoApi"

    TOUR_API_TIMEOUT_SEC: float = 5.0
    TOUR_API_MAX_RETRIES: int = 3  # F-D1 지수 백오프 2s→4s→8s

    # 데모 대상 시군구 (법정동 5자리, `deployment-spec.md` 참고).
    # A3(집중률 예측)가 일일 한도 절반을 먹는 유일한 API라 전국이 아니라 이 목록만 수집한다.
    # 곡성군은 2026-08-18 실측으로 46720(전라남도)에서 12720(전남광주통합특별시)으로 옮겼다.
    COLLECT_TARGET_REGIONS: str = "51110,12720"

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

    # ---- LLM (TTJ031, `prompt-spec.md`) ----
    # 2026-08-18 확정: Google Gemini (무료 티어, 카드 등록 불필요 — 공모전 학생팀 적합).
    # `mock`이 기본값이라 실키 없이도 전 구간 개발 가능 (`shared/llm/mock_provider.py`).
    LLM_PROVIDER: Literal["mock", "gemini"] = "mock"
    LLM_API_KEY: str = ""

    # 프로필 3종(`prompt-spec.md` 5-2, 875행) — 코드에 모델명을 하드코딩하지 않는다.
    # Gemini 무료 티어는 사실상 Flash 계열 하나뿐이라 지금은 셋 다 같은 값이지만,
    # 나중에 프로필별로 갈라져도 코드 수정이 필요 없게 환경변수를 분리해 둔다.
    # 모델 ID는 2026-08-18 Google 공식 문서(quickstart/api reference) 실측값이다 —
    # 학습 시점 지식(`gemini-2.0-flash` 등)과 달라 그대로 썼다간 조용히 틀렸을 것.
    LLM_MODEL_STRICT: str = "gemini-3.7-flash"
    LLM_MODEL_BALANCED: str = "gemini-3.7-flash"
    LLM_MODEL_CREATIVE: str = "gemini-3.7-flash"

    LLM_DAILY_CALL_BUDGET: int = 300  # deployment-spec.md 374행
    LLM_RETRY_MAX: int = 2

    # ---- 수집 작업 스케줄링 (TTJ016, `app/jobs/collect.py`) ----
    # HTTP 호출 1건의 재시도는 이미 `TOUR_API_MAX_RETRIES`(2s→4s→8s)가 처리한다.
    # 이건 그 위층 — job(=`collect_*.run()` 호출 1건) 전체가 **예기치 못한 예외**로
    # 실패했을 때만 적용된다. `QuotaExceededError`·`AuthConfigError`는 재시도해도
    # 같은 결과라 이 값과 무관하게 즉시 실패 처리한다(`shared/tour_api.py` 참고).
    JOB_RETRY_MAX: int = 2
    JOB_RETRY_BACKOFF_SEC: float = 30.0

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
