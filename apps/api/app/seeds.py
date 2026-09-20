"""회사·관리자 계정 시드 (TTJ067).

**회사는 운영자가 등록한다. 사용자가 스스로 만들 수 없다** —
그래서 생성 API 대신 이 스크립트가 있다 (`requirements.md` 5.2).

회사 수가 적어 화면을 만들지 않는다. 늘어나면 그때 만들어도 늦지 않다.

    docker compose exec api python -m app.seeds

여러 번 실행해도 안전하다. 이미 있는 회사·계정은 건드리지 않는다.
"""

from sqlalchemy import func, select

from app.auth import security
from app.auth.models import AppUser, Organization
from app.config import settings
from app.proposals.models import Proposal
from app.regions import models as _region_models  # noqa: F401 — Proposal 관계 매퍼가 Region 을 찾게 등록
from app.shared.db import SessionLocal

# 심사 시연용 조직 하나. 처음에는 곡성군청·춘천투어 2축을 예시로 시드했으나(2026-09-20 제거)
# 시연 시나리오가 단일 기관으로 바뀌어 뺐다. 이미 만들어진 DB 의 옛 계정은 시드가 지우지 않는다.
#
# **조직명·부서명에 주최측(공사)을 지칭하는 말을 쓰지 않는다.** 공모전 공지의
# "개발 서비스 내 공사 지칭 단어·로고 사용 금지" 조항에 걸린다. 화면 헤더에 조직명과
# 부서명이 그대로 노출되므로 실존 기관·부서명은 사칭으로도 읽힌다. 2026-09-20 에
# `KTO`/"한국관광공사"와 실제 팀명 5개를 아래 이름으로 바꿨다(`_LEGACY_ORG_CODES`).
# 금지 대상은 기관을 **식별**하는 말이다 — "관광"·"관광데이터" 같은 일반명사는 해당
# 없다(공모전 명칭과 지정과제 자체가 관광이다). 조직명은 특정 기관을 가리키지 않는
# 일반명사 조합으로 둔다.
#
# 지역코드는 **법정동 시군구 5자리**다. 값의 출처는 `ldongCode2`(A1) 실시간 호출이다
# (`app/regions/seed.py`) — xlsx 값은 신뢰하지 않는다. 구 TourAPI 코드(곡성 `38/7`,
# 춘천 `32/1`)는 더 이상 쓰지 않는다 — 공공API 16종 중 7종이 그 체계를 받지 않는다
# (`external-api-spec.md` 5장). xlsx 기준 5자리 코드도 안전하지 않다는 게 2026-08-18
# 곡성군 사례로 드러났다 — xlsx 발행 이후의 시도 통합은 실시간 호출로만 알 수 있다.

# 이 코드로 만들어져 있던 조직을 `SEED_ORGS[0]["code"]` 로 옮긴다. 기획·계정이 조직에
# FK(CASCADE)로 달려 있어 새로 만들고 옛 조직을 두면 기존 데이터가 화면에서 사라진다.
_LEGACY_ORG_CODES = ("KTO",)

# 조직을 이관하면 거기 달려 있던 계정도 함께 따라온다. 이 계정들은 부서명이 실존
# 조직의 팀명이라 **조직 관리 화면(`/org`)에 그대로 노출된다** — 위 금지 조항에 걸린다.
# 같은 역할의 `demo_*` 계정을 새로 만들므로 옛 쪽은 지운다.
_LEGACY_LOGIN_IDS = ("kto_ops", "kto_exec", "kto_dep", "kto_mgr", "kto_asst", "kto_staff")

# 심사위원용 공개 계정. **공모전 공지가 지정한 형식이라 값을 바꿀 수 없다.**
#   일반계정 ID: openapi / PW: 2026openapi!
# `SEED_ADMIN_PASSWORD` 와 달리 이 값은 제출 서류에 그대로 적혀 공개되는 자격증명이라
# 코드에 두는 것이 맞다 — 숨겨서 얻을 보안이 없다. 대신 **이 계정만** 별도 비밀번호를
# 쓴다. 직원 계정과 같은 값을 주면 이 하나를 공개하는 순간 전부 열린다.
DEMO_LOGIN_ID = "openapi"
DEMO_PASSWORD = "2026openapi!"

SEED_ORGS = [
    {
        # `ldong_code`는 접근 제한이 아니라 처음 열 때의 기본 지역일 뿐이다(지역 선택기로
        # 어디든 볼 수 있다). 수영구는 기회 카드가 실제로 만들어져 있는 지역이라 로그인
        # 직후 홈이 비지 않는다 — 카드가 0건인 지역(춘천·곡성 등)을 기본값으로 두면
        # 첫 화면이 빈 상태가 된다(2026-09-20 `opportunity_card` 실측).
        "code": "DEMO",
        "name": "관광기획센터",
        "org_type": "dmo",
        "ldong_code": "26500",  # 부산광역시 수영구 (`region` 테이블 실측)
        "admin": {
            "login_id": DEMO_LOGIN_ID,
            "name": "김담당",
            "department": "관광기획팀",
            "title": "팀장",
        },
        # 직위는 사원 → 대리 → 과장 → 차장 → 부장 → 임원(본부장) 6단계를 모두 둔다.
        # 부서명·인명 모두 가상이다(위 주석 참고) — 권한은 admin/member 두 개뿐이라
        # 직함은 표시값일 뿐이다.
        "staff": [
            {"login_id": "demo_exec", "name": "최수현", "department": "기획본부", "title": "본부장"},
            {"login_id": "demo_dep", "name": "박서윤", "department": "데이터운영팀", "title": "차장"},
            {"login_id": "demo_mgr", "name": "정민서", "department": "관광기획팀", "title": "과장"},
            {"login_id": "demo_asst", "name": "강예린", "department": "서비스기획팀", "title": "대리"},
            {"login_id": "demo_staff", "name": "윤도현", "department": "전략기획팀", "title": "사원"},
        ],
    },
]


def _ensure_user(db, org: Organization, code: str, spec: dict, *, role: str) -> None:
    """이미 있는 계정은 건드리지 않는다(비밀번호를 바꿨어도 그대로)."""
    login_id = spec["login_id"]
    existing = db.scalar(
        select(AppUser).where(AppUser.org_id == org.id, AppUser.login_id == login_id)
    )
    label = "관리자" if role == "admin" else "직원"
    if existing is not None:
        print(f"[seed] {label} 존재: {code}/{login_id} — 건너뜀")
        return

    # 심사위원용 공개 계정만 예외다. 임시 비밀번호 상태로 두면 첫 로그인이 비밀번호
    # 변경 화면에서 막히고(`auth/deps.py::get_active_user`), 심사위원이 비밀번호를
    # 바꾸는 순간 제출 서류에 적힌 값이 무효가 된다(변경 시 세션도 전부 끊긴다 —
    # `auth/service.py::change_password`). 되돌릴 경로가 없다(비밀번호 찾기 없음).
    is_demo = login_id == DEMO_LOGIN_ID
    password = DEMO_PASSWORD if is_demo else settings.SEED_ADMIN_PASSWORD

    db.add(
        AppUser(
            org_id=org.id,
            login_id=login_id,
            password_hash=security.hash_password(password),
            name=spec["name"],
            department=spec["department"],
            title=spec["title"],
            role=role,
            status="active",
            # 시드 계정도 예외가 아니다 — 첫 로그인 때 비밀번호를 바꿔야 한다
            must_change_password=not is_demo,
        )
    )
    note = (
        "공개 심사 계정, 비밀번호 변경 불필요"
        if is_demo
        else "초기 비밀번호는 SEED_ADMIN_PASSWORD, 첫 로그인 시 변경 필요"
    )
    print(f"[seed] {label} 생성: {code}/{login_id} ({note})")


def _drop_legacy_users(db, org: Organization) -> None:
    """옛 계정을 지운다 (위 `_LEGACY_LOGIN_IDS` 주석 참고).

    기획을 가진 계정은 남긴다 — `PROPOSAL.owner_user_id` 가 RESTRICT 라 지울 수
    없고, 억지로 지우면 그 기획까지 잃는다. 그런 계정이 남으면 부서명만 손으로
    고치면 된다(경고를 띄운다). 세션·읽음기록은 CASCADE 로 함께 지워진다.
    """
    users = db.scalars(
        select(AppUser).where(
            AppUser.org_id == org.id, AppUser.login_id.in_(_LEGACY_LOGIN_IDS)
        )
    ).all()
    for user in users:
        owned = db.scalar(
            select(func.count()).select_from(Proposal).where(Proposal.owner_user_id == user.id)
        )
        if owned:
            print(f"[seed] 옛 계정 유지: {user.login_id} — 기획 {owned}건 보유(부서명 수동 확인 필요)")
            continue
        db.delete(user)
        print(f"[seed] 옛 계정 삭제: {user.login_id}")


def _migrate_legacy_org(db, code: str, spec: dict) -> Organization | None:
    """옛 코드로 만들어진 조직을 새 코드·이름으로 옮긴다.

    새로 만들고 옛 조직을 두면 거기 달린 기획(`Proposal.org_id`, CASCADE)이
    화면에서 사라진다. 코드는 유니크지만 FK 참조 대상이 아니라 갱신이 안전하다.
    """
    for legacy in _LEGACY_ORG_CODES:
        org = db.scalar(select(Organization).where(Organization.code == legacy))
        if org is None:
            continue
        org.code = code
        org.name = spec["name"]
        org.org_type = spec["org_type"]
        print(f"[seed] 회사 이관: {legacy} → {code} ({spec['name']})")
        return org
    return None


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
                org = _migrate_legacy_org(db, code, spec)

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

            _drop_legacy_users(db, org)

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    run()
