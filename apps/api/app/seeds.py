"""회사·관리자 계정 시드 (TTJ067).

**회사는 운영자가 등록한다. 사용자가 스스로 만들 수 없다** —
그래서 생성 API 대신 이 스크립트가 있다 (`requirements.md` 5.2).

회사 수가 적어 화면을 만들지 않는다. 늘어나면 그때 만들어도 늦지 않다.

    docker compose exec api python -m app.seeds

여러 번 실행해도 안전하다. 이미 있는 회사·계정은 건드리지 않는다.
"""

from sqlalchemy import select

from app.auth import security
from app.auth.models import AppUser, Organization
from app.config import settings
from app.shared.db import SessionLocal

# 심사 시연용 두 축 — `team-conventions.md` 4장 데모 고정 데이터.
#
# 지역코드는 **법정동 시군구 5자리**다. 값의 출처는 `ldongCode2`(A1) 실시간 호출이다
# (`app/regions/seed.py`) — xlsx 값은 신뢰하지 않는다. 구 TourAPI 코드(곡성 `38/7`,
# 춘천 `32/1`)는 더 이상 쓰지 않는다 — 공공API 16종 중 7종이 그 체계를 받지 않는다
# (`external-api-spec.md` 5장). xlsx 기준 5자리 코드도 안전하지 않다는 게 2026-08-18
# 곡성군 사례로 드러났다 — xlsx 발행 이후의 시도 통합은 실시간 호출로만 알 수 있다.
SEED_ORGS = [
    {
        "code": "GOKSEONG",
        "name": "곡성군청",
        "org_type": "gov",
        # 2026-08-18 실측: 광주·전남이 `전남광주통합특별시`(코드 12)로 합쳐져
        # 곡성군 코드가 `46720` -> `12720`으로 바뀌었다. 곡성군 자체는 그대로,
        # 소속 광역명·앞 2자리만 바뀐 것 (`team-conventions.md` 4장).
        "ldong_code": "12720",  # 전남광주통합특별시 곡성군
        "admin": {
            "login_id": "gs_ops",
            "name": "곡성군청 관리자",
            "department": "관광진흥과",
            "title": "과장",
        },
    },
    {
        "code": "CHUNCHEON",
        "name": "춘천투어",
        "org_type": "agency",
        "ldong_code": "51110",  # 강원특별자치도 춘천시
        "admin": {
            "login_id": "cc_ops",
            "name": "춘천투어 관리자",
            "department": "상품기획팀",
            "title": "팀장",
        },
    },
    {
        "code": "SUYEONG",
        "name": "수영구청",
        "org_type": "gov",
        "ldong_code": "26500",  # 부산광역시 수영구 (`region` 테이블 실측)
        "admin": {
            "login_id": "sy_ops",
            "name": "수영구청 관리자",
            "department": "관광진흥과",
            "title": "과장",
        },
    },
]


def run() -> None:
    if not settings.SEED_ADMIN_PASSWORD:
        raise SystemExit(
            "SEED_ADMIN_PASSWORD 가 비어 있습니다. .env 에 값을 넣고 다시 실행하세요.\n"
            "코드에 기본값을 두지 않는 이유: 그대로 배포되면 알려진 비밀번호로 "
            "관리자 계정이 만들어집니다."
        )

    if len(settings.SEED_ADMIN_PASSWORD) < settings.PASSWORD_MIN_LENGTH:
        raise SystemExit(
            f"SEED_ADMIN_PASSWORD 는 {settings.PASSWORD_MIN_LENGTH}자 이상이어야 합니다."
        )

    db = SessionLocal()
    try:
        for spec in SEED_ORGS:
            code = security.normalize_org_code(spec["code"])
            org = db.scalar(select(Organization).where(Organization.code == code))

            if org is None:
                org = Organization(
                    code=code,
                    name=spec["name"],
                    org_type=spec["org_type"],
                    ldong_code=spec["ldong_code"],
                    status="active",
                )
                db.add(org)
                db.flush()
                print(f"[seed] 회사 생성: {code} ({spec['name']})")
            else:
                print(f"[seed] 회사 존재: {code} — 건너뜀")

            admin_spec = spec["admin"]
            existing = db.scalar(
                select(AppUser).where(
                    AppUser.org_id == org.id,
                    AppUser.login_id == admin_spec["login_id"],
                )
            )
            if existing is not None:
                print(f"[seed] 관리자 존재: {code}/{admin_spec['login_id']} — 건너뜀")
                continue

            db.add(
                AppUser(
                    org_id=org.id,
                    login_id=admin_spec["login_id"],
                    password_hash=security.hash_password(settings.SEED_ADMIN_PASSWORD),
                    name=admin_spec["name"],
                    department=admin_spec["department"],
                    title=admin_spec["title"],
                    role="admin",
                    status="active",
                    # 시드 계정도 예외가 아니다 — 첫 로그인 때 비밀번호를 바꿔야 한다
                    must_change_password=True,
                )
            )
            print(
                f"[seed] 관리자 생성: {code}/{admin_spec['login_id']} "
                f"(초기 비밀번호는 SEED_ADMIN_PASSWORD, 첫 로그인 시 변경 필요)"
            )

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    run()
