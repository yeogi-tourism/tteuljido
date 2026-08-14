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
