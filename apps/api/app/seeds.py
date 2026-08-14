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
# 지역코드는 한국관광공사 areaCode/sigunguCode 다 (행정표준코드 아님).
SEED_ORGS = [
    {
        "code": "GOKSEONG",
        "name": "곡성군청",
        "org_type": "gov",
        "area_code": "38",
        "sigungu_code": "7",
        "admin": {
            "login_id": "admin",
            "name": "곡성군청 관리자",
            "department": "관광진흥과",
            "title": "과장",
        },
    },
    {
        "code": "CHUNCHEON",
        "name": "춘천투어",
        "org_type": "agency",
        "area_code": "32",
        "sigungu_code": "1",
        "admin": {
            "login_id": "admin",
            "name": "춘천투어 관리자",
            "department": "상품기획팀",
            "title": "팀장",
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
                    area_code=spec["area_code"],
                    sigungu_code=spec["sigungu_code"],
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
