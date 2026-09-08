"""이슈 #16 실제 PostgreSQL 저장·목록·이력·복원 종단 검사."""

import os
import uuid

import pytest
from sqlalchemy import delete, select

from app.auth.models import AppUser, Organization
from app.opportunities import models as _opportunity_models  # noqa: F401
from app.proposals import service
from app.proposals.models import Proposal, ProposalVersion
from app.proposals.schema import ProposalUpdateRequest
from app.regions.models import Region
from app.shared.db import SessionLocal


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_INTEGRATION") != "1",
    reason="RUN_POSTGRES_INTEGRATION=1일 때 실제 PostgreSQL에서 실행",
)


def _conditions(region: Region) -> dict:
    return {
        "ldongCode": region.ldong_code,
        "regionLabel": f"{region.area_name} {region.sigungu_name}",
        "nights": 0,
        "days": 1,
        "themes": ["웰니스"],
        "audience": "가족",
        "mustPlaces": [],
        "excludePlaces": [],
        "flags": {},
    }


def test_postgres_list_save_history_and_restore_round_trip() -> None:
    db = SessionLocal()
    proposal_id = uuid.uuid4()
    try:
        org = db.scalar(select(Organization).order_by(Organization.created_at))
        user = db.scalar(
            select(AppUser).where(AppUser.org_id == org.id).order_by(AppUser.created_at)
        ) if org else None
        region = db.scalar(select(Region).order_by(Region.ldong_code))
        assert org is not None and user is not None and region is not None

        conditions = _conditions(region)
        row = Proposal(
            id=proposal_id,
            doc_no=f"TEST-{proposal_id.hex[:12]}",
            org_id=org.id,
            owner_user_id=user.id,
            region_id=region.id,
            title="이슈 16 PostgreSQL 종단 검사",
            status="selected",
            conditions=conditions,
            detail={
                "conditions": conditions,
                "candidates": [],
                "selectedCandidateId": "candidate-1",
                "course": [],
                "validation": {"themeOk": True, "warnings": []},
            },
        )
        db.add(row)
        db.commit()

        items, total = service.list_proposals(
            db, org.id, status="selected", limit=100, offset=0
        )
        assert total >= 1
        assert any(item.id == str(proposal_id) for item in items)

        updated, _ = service.update_proposal(
            db,
            str(proposal_id),
            org.id,
            user.id,
            ProposalUpdateRequest(
                status="editing", saveMode="manual", summary="종단 검사 저장"
            ),
        )
        assert updated.status == "editing"
        assert service.get_history(db, str(proposal_id), org.id)[0].summary == "종단 검사 저장"

        restored = service.restore_version(db, str(proposal_id), 1, org.id, user.id)
        assert restored.status == "editing"
        history = service.get_history(db, str(proposal_id), org.id)
        assert len(history) == 2
        assert history[0].restoredFrom == 1
    finally:
        db.rollback()
        db.execute(delete(ProposalVersion).where(ProposalVersion.proposal_id == proposal_id))
        db.execute(delete(Proposal).where(Proposal.id == proposal_id))
        db.commit()
        db.close()
