"""이슈 #16 실제 PostgreSQL 저장·목록·이력·복원 종단 검사."""

import os
import uuid

import pytest
from sqlalchemy import delete, select

from app.auth.models import AppUser, Organization
from app.opportunities import models as _opportunity_models  # noqa: F401
from app.places.models import Place
from app.proposals import service
from app.proposals.models import (
    Proposal,
    ProposalCandidate,
    ProposalCourseItem,
    ProposalEvidence,
    ProposalVersion,
)
from app.proposals.schema import ProposalUpdateRequest
from app.regions.models import Region
from app.shared.db import SessionLocal
from app.shared.fetch_log import ApiFetchLog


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
    place_id = uuid.uuid4()
    fetch_log_id = uuid.uuid4()
    try:
        org = db.scalar(select(Organization).order_by(Organization.created_at))
        user = db.scalar(
            select(AppUser).where(AppUser.org_id == org.id).order_by(AppUser.created_at)
        ) if org else None
        region = db.scalar(select(Region).order_by(Region.ldong_code))
        assert org is not None and user is not None and region is not None
        fetch_log = ApiFetchLog(
            id=fetch_log_id,
            source_api="A1:issue16-test",
            raw_response={},
            status="success",
            retry_count=0,
        )
        db.add(fetch_log)
        db.flush()
        place = Place(
            id=place_id,
            region_id=region.id,
            fetch_log_id=fetch_log.id,
            content_id=f"TEST{proposal_id.hex[:12]}",
            content_type_id="12",
            category="관광지",
            name="이슈 16 테스트 장소",
            name_normalized="이슈16테스트장소",
        )
        db.add(place)
        db.commit()

        conditions = _conditions(region)
        evidence = {
            "evidenceId": "evidence-1",
            "sourceApi": "국문 관광정보",
            "fetchedAt": "2026-09-08T09:00:00+09:00",
        }
        course_item = {
            "id": "course-1",
            "day": 1,
            "slot": "오전",
            "contentId": place.content_id,
            "placeName": place.name,
            "category": place.category,
            "evidence": evidence,
            "evidenceIds": ["evidence-1"],
            "unverified": [],
        }
        candidate = {
            "id": "candidate-1",
            "type": "대표 관광지형",
            "label": "대표 후보",
            "concept": "실제 PostgreSQL 저장 검증 후보",
            "placeCount": 1,
            "staysIncluded": False,
            "dispersion": "중간",
            "dispersionScore": 50,
            "dataCoverage": 100,
            "recommended": True,
            "preview": [course_item],
        }
        row = Proposal(
            id=proposal_id,
            doc_no=f"TEST-{proposal_id.hex[:12]}",
            org_id=org.id,
            owner_user_id=user.id,
            region_id=region.id,
            title="이슈 16 PostgreSQL 종단 검사",
            status="draft",
            conditions=conditions,
            detail={
                "conditions": conditions,
                "candidates": [candidate],
                "selectedCandidateId": None,
                "course": [],
                "validation": {"themeOk": True, "warnings": []},
            },
        )
        db.add(row)
        db.commit()

        items, total = service.list_proposals(
            db, org.id, status="draft", limit=100, offset=0
        )
        assert total >= 1
        assert any(item.id == str(proposal_id) for item in items)

        updated, _ = service.update_proposal(
            db,
            str(proposal_id),
            org.id,
            user.id,
            ProposalUpdateRequest(
                selectedCandidateId="candidate-1",
                status="selected",
                course=[course_item],
                saveMode="edit",
                summary="후보와 일정 저장",
            ),
        )
        assert updated.status == "selected"
        assert service.get_history(db, str(proposal_id), org.id)[0].summary == "후보와 일정 저장"
        assert db.scalar(
            select(ProposalCandidate).where(ProposalCandidate.proposal_id == proposal_id)
        ) is not None
        assert db.scalar(select(ProposalCourseItem).where(ProposalCourseItem.place_id == place.id)) is not None
        assert db.scalar(
            select(ProposalEvidence).where(ProposalEvidence.evidence_key == "evidence-1")
        ) is not None
        assert db.scalar(select(ProposalCourseItem)) is not None
        assert db.scalar(select(ProposalEvidence)) is not None

        restored = service.restore_version(db, str(proposal_id), 1, org.id, user.id)
        assert restored.status == "selected"
        history = service.get_history(db, str(proposal_id), org.id)
        assert len(history) == 2
        assert history[0].restoredFrom == 1
    finally:
        db.rollback()
        candidate_ids = db.scalars(
            select(ProposalCandidate.id).where(ProposalCandidate.proposal_id == proposal_id)
        ).all()
        course_ids = db.scalars(
            select(ProposalCourseItem.id).where(ProposalCourseItem.candidate_id.in_(candidate_ids))
        ).all() if candidate_ids else []
        if course_ids:
            db.execute(
                delete(ProposalEvidence).where(
                    ProposalEvidence.owner_type == "course_item",
                    ProposalEvidence.owner_id.in_(course_ids),
                )
            )
        if candidate_ids:
            db.execute(
                delete(ProposalEvidence).where(
                    ProposalEvidence.owner_type == "proposal_candidate",
                    ProposalEvidence.owner_id.in_(candidate_ids),
                )
            )
        db.execute(delete(ProposalVersion).where(ProposalVersion.proposal_id == proposal_id))
        db.execute(delete(Proposal).where(Proposal.id == proposal_id))
        db.execute(delete(Place).where(Place.id == place_id))
        db.execute(delete(ApiFetchLog).where(ApiFetchLog.id == fetch_log_id))
        db.commit()
        db.close()
