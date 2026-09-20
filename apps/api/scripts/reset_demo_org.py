"""시연 계정 초기화 — 시연 전 리허설로 쌓인 회사 단위 데이터를 지운다.

    docker compose exec api python scripts/reset_demo_org.py SUYEONG          # 지울 건수만 보여 준다(dry-run)
    docker compose exec api python scripts/reset_demo_org.py SUYEONG --yes    # 실제로 지운다

지우는 것 (해당 회사 것만):
- 기획(`proposal`) — 후보·버전(`proposal_candidate`·`proposal_version`)은 FK CASCADE 로 함께 지워진다
- 기회 카드 읽음 기록(`opportunity_card_read`) — 홈의 "신규 기회 알림"이 다시 안읽음으로 돌아온다

지우지 않는 것:
- 회사·계정·비밀번호(첫 로그인 때 바꾼 비밀번호도 그대로다)
- 수집 데이터(장소·청크·임베딩·지표)와 기회 카드 자체 — 다른 회사와 공유하고, 임베딩은 일일 한도 때문에
  다시 만들기 어렵다
- `llm_run_log` — 일일 호출 예산(`LLM_DAILY_CALL_BUDGET`) 집계가 이 테이블을 읽으므로 지우면 예산이 거짓으로
  0 이 된다. 기획을 지우면 `proposal_id` 만 NULL 이 된다(FK SET NULL)

전체 DB 를 되돌리는 게 아니다. 그럴 때는 시연 전에 `pg_dump` 로 백업해 두었다가 복원한다.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import delete, func, select

from app.auth import models as _auth_models  # noqa: F401 — 매퍼 등록
from app.auth import security
from app.auth.models import Organization
from app.opportunities.models import OpportunityCardRead
from app.proposals.models import Proposal
from app.regions import models as _region_models  # noqa: F401 — Proposal 관계 매퍼가 Region 을 찾을 수 있게 등록
from app.shared.db import SessionLocal


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("org_code", help="회사코드. 예: SUYEONG")
    parser.add_argument("--yes", action="store_true", help="확인 없이 실제로 지운다. 없으면 건수만 출력")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        code = security.normalize_org_code(args.org_code)
        org = db.scalar(select(Organization).where(Organization.code == code))
        if org is None:
            raise SystemExit(f"회사 {code} 가 없다. 시드를 먼저 돌렸는지 확인해라 (python -m app.seeds).")

        n_proposals = db.scalar(select(func.count()).select_from(Proposal).where(Proposal.org_id == org.id))
        n_reads = db.scalar(
            select(func.count()).select_from(OpportunityCardRead).where(OpportunityCardRead.org_id == org.id)
        )
        print(f"[대상] {org.code} ({org.name}) — 기획 {n_proposals}건, 읽음 기록 {n_reads}건")

        if not args.yes:
            print("[dry-run] 지우지 않았다. 실제로 지우려면 --yes 를 붙여라.")
            return

        db.execute(delete(Proposal).where(Proposal.org_id == org.id))
        db.execute(delete(OpportunityCardRead).where(OpportunityCardRead.org_id == org.id))
        db.commit()
        print("[완료] 기획과 읽음 기록을 지웠다. 계정·수집 데이터·기회 카드는 그대로다.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
