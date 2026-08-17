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
