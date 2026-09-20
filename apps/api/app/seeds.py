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
        # 전국 단위 기관이라 관할이 하나로 정해지지 않는다. `ldong_code`는 접근 제한이 아니라
        # 처음 열 때의 기본 지역일 뿐이라(지역 선택기로 어디든 볼 수 있다) 시연 지역인
        # 수영구를 둔다. 조직 유형은 관광재단·DMO(`dmo`)가 공공 관광기관에 가장 가깝다.
        "code": "KTO",
        "name": "한국관광공사",
        "org_type": "dmo",
        "ldong_code": "26500",  # 부산광역시 수영구 (`region` 테이블 실측)
        "admin": {
            "login_id": "kto_ops",
            "name": "이준호",
            "department": "지역균형관광팀",
            "title": "부장",
        },
        # 직위는 사원 → 대리 → 과장 → 차장 → 부장 → 임원(본부장) 6단계를 모두 둔다.
        # 부서명은 2025~2026년 공개 인사 발령 기사에 나온 실제 팀·본부 이름이고, 이름은 가상이다.
        # 팀의 상위 실 소속은 확인하지 못해 "실" 단위는 적지 않았다. 3~5급 등 급수 호칭도 확인하지
        # 못해 직함(표시값)만 쓴다 — 권한은 admin/member 두 개뿐이다.
        "staff": [
            {"login_id": "kto_exec", "name": "최수현", "department": "국민관광본부", "title": "본부장"},
            {"login_id": "kto_dep", "name": "박서윤", "department": "관광데이터허브팀", "title": "차장"},
            {"login_id": "kto_mgr", "name": "정민서", "department": "지역균형관광팀", "title": "과장"},
            {"login_id": "kto_asst", "name": "강예린", "department": "관광데이터서비스팀", "title": "대리"},
            {"login_id": "kto_staff", "name": "윤도현", "department": "국민관광전략팀", "title": "사원"},
        ],
    },
]


def _ensure_user(db, org: Organization, code: str, spec: dict, *, role: str) -> None:
    """이미 있는 계정은 건드리지 않는다(비밀번호를 바꿨어도 그대로)."""
    existing = db.scalar(
        select(AppUser).where(AppUser.org_id == org.id, AppUser.login_id == spec["login_id"])
    )
    label = "관리자" if role == "admin" else "직원"
    if existing is not None:
        print(f"[seed] {label} 존재: {code}/{spec['login_id']} — 건너뜀")
        return

    db.add(
        AppUser(
            org_id=org.id,
            login_id=spec["login_id"],
            password_hash=security.hash_password(settings.SEED_ADMIN_PASSWORD),
            name=spec["name"],
            department=spec["department"],
            title=spec["title"],
            role=role,
            status="active",
            # 시드 계정도 예외가 아니다 — 첫 로그인 때 비밀번호를 바꿔야 한다
            must_change_password=True,
        )
    )
    print(
        f"[seed] {label} 생성: {code}/{spec['login_id']} "
        f"(초기 비밀번호는 SEED_ADMIN_PASSWORD, 첫 로그인 시 변경 필요)"
    )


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

            _ensure_user(db, org, code, spec["admin"], role="admin")
            for staff_spec in spec.get("staff", []):
                _ensure_user(db, org, code, staff_spec, role="member")

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    run()
