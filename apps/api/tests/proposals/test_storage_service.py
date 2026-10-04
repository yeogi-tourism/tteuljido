"""이슈 #16 기획 저장·회사 격리·수정 이력 회귀 테스트.

실제 운영 쿼리를 그대로 만들되, CI에서 PostgreSQL 없이도 서비스 경계를 검증할 수
있도록 Session의 최소 동작만 구현한다. 마이그레이션 자체는 별도 Alembic 검사 대상이다.
"""

from datetime import datetime, timezone
from types import SimpleNamespace
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

# 문자열 relationship 대상들을 mapper 구성 전에 registry에 등록한다. 운영 앱과
# migrations/env.py도 같은 순서로 도메인 모델을 import한다.
from app.auth import models as _auth_models  # noqa: F401
from app.opportunities import models as _opportunity_models  # noqa: F401
from app.regions import models as _region_models  # noqa: F401
from app.proposals import service
from app.proposals.models import Proposal, ProposalVersion
from app.proposals.router import proposals_router
from app.proposals.schema import ProposalUpdateRequest
from app.auth.deps import get_active_user
from app.shared.db import get_db
from app.shared.exceptions import NotFound, ValidationFailed, register_error_handlers


NOW = datetime(2026, 9, 3, tzinfo=timezone.utc)


def _conditions() -> dict:
    return {
        "ldongCode": "51110",
        "regionLabel": "강원특별자치도 춘천시",
        "nights": 0,
        "days": 1,
        "themes": ["웰니스"],
        "audience": "가족",
        "mustPlaces": [],
        "excludePlaces": [],
        "flags": {},
    }


def _detail(*, status: str = "draft", warnings: list[dict] | None = None) -> dict:
    return {
        "conditions": _conditions(),
        "candidates": [],
        "selectedCandidateId": None if status == "draft" else "candidate-1",
        "course": [],
        "validation": {"themeOk": True, "warnings": warnings or []},
    }


def _proposal(org_id: uuid.UUID, *, status: str = "draft") -> Proposal:
    row = Proposal(
        id=uuid.uuid4(),
        doc_no="TTJ-2026-0903-01",
        org_id=org_id,
        owner_user_id=uuid.uuid4(),
        region_id=uuid.uuid4(),
        title="춘천 웰니스 여행",
        status=status,
        visibility="private",
        conditions=_conditions(),
        detail=_detail(status=status),
        created_at=NOW,
        updated_at=NOW,
    )
    return row


def _where_value(statement, column_name: str):
    for criterion in statement._where_criteria:
        if getattr(getattr(criterion, "left", None), "key", None) == column_name:
            return getattr(getattr(criterion, "right", None), "value", None)
    return None


class _Rows:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class StorageSession:
    """Proposal 서비스가 사용하는 Session 표면만 제공하는 기록용 fake."""

    def __init__(
        self,
        row: Proposal,
        *,
        restore_version: ProposalVersion | None = None,
        versions: list[ProposalVersion] | None = None,
        max_version: int = 0,
    ) -> None:
        self.row = row
        self.restore_target = restore_version
        self.versions = versions or []
        self.max_version = max_version
        self.added: list[object] = []
        self.statements: list[object] = []
        self.commits = 0
        self.rollbacks = 0

    def scalar(self, statement):
        self.statements.append(statement)
        sql = str(statement)
        if "max(proposal_version.version_no)" in sql:
            return self.max_version
        if "FROM proposal_version" in sql:
            requested = _where_value(statement, "version_no")
            if self.restore_target and self.restore_target.version_no == requested:
                return self.restore_target
            return None
        if "FROM proposal" in sql:
            requested_id = _where_value(statement, "id")
            requested_org = _where_value(statement, "org_id")
            if requested_id == self.row.id and requested_org == self.row.org_id:
                return self.row
            return None
        raise AssertionError(f"예상하지 못한 scalar 쿼리: {sql}")

    def scalars(self, statement):
        self.statements.append(statement)
        sql = str(statement)
        if "FROM proposal_version" in sql:
            return _Rows(self.versions)
        if "FROM proposal_candidate" in sql:
            return _Rows([])
        raise AssertionError(f"예상하지 못한 scalars 쿼리: {sql}")

    def add(self, value):
        self.added.append(value)

    def flush(self):
        return None

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def refresh(self, _value):
        return None


def test_invalid_and_other_org_ids_are_indistinguishable_not_found() -> None:
    owner_org = uuid.uuid4()
    db = StorageSession(_proposal(owner_org))

    with pytest.raises(NotFound):
        service.get_proposal(db, "not-a-uuid", owner_org)
    assert db.statements == []

    with pytest.raises(NotFound):
        service.get_proposal(db, str(db.row.id), uuid.uuid4())


@pytest.mark.parametrize(
    ("method", "path_suffix", "body"),
    [
        ("GET", "", None),
        ("PATCH", "", {"status": "editing"}),
        ("PATCH", "/course", {"operation": "remove", "itemId": "item-1"}),
        ("GET", "/course/item-1/alternatives", None),
        ("GET", "/history", None),
        ("POST", "/history/1/restore", None),
    ],
)
def test_all_resource_routes_hide_other_org_as_http_404(
    method: str, path_suffix: str, body: dict | None
) -> None:
    owner_org = uuid.uuid4()
    requester_org = uuid.uuid4()
    db = StorageSession(_proposal(owner_org))
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(proposals_router, prefix="/api/proposals")
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_active_user] = lambda: SimpleNamespace(
        org_id=requester_org, user=SimpleNamespace(id=uuid.uuid4())
    )

    response = TestClient(app).request(
        method,
        f"/api/proposals/{db.row.id}{path_suffix}",
        json=body,
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_malformed_uuid_returns_http_404_not_framework_422() -> None:
    org_id = uuid.uuid4()
    db = StorageSession(_proposal(org_id))
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(proposals_router, prefix="/api/proposals")
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_active_user] = lambda: SimpleNamespace(
        org_id=org_id, user=SimpleNamespace(id=uuid.uuid4())
    )

    response = TestClient(app).get("/api/proposals/not-a-uuid")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_get_returns_last_saved_detail_and_owned_query_contains_org_filter() -> None:
    org_id = uuid.uuid4()
    db = StorageSession(_proposal(org_id))

    result = service.get_proposal(db, str(db.row.id), org_id)

    assert result.id == str(db.row.id)
    assert result.conditions.ldongCode == "51110"
    assert _where_value(db.statements[0], "org_id") == org_id


def test_patch_persists_snapshot_and_appends_version() -> None:
    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    db = StorageSession(_proposal(org_id, status="selected"), max_version=2)

    result, diff = service.update_proposal(
        db,
        str(db.row.id),
        org_id,
        user_id,
        ProposalUpdateRequest(status="editing", summary="코스 편집"),
    )

    assert result.status == "editing"
    assert diff == {
        "added": [],
        "removed": [],
        "changed": [{"field": "status", "before": "selected", "after": "editing"}],
    }
    assert db.commits == 1
    assert len(db.added) == 1
    saved = db.added[0]
    assert isinstance(saved, ProposalVersion)
    assert saved.version_no == 3
    assert saved.snapshot["status"] == "editing"
    assert saved.changed_by_user_id == user_id


def test_noop_patch_does_not_create_history() -> None:
    org_id = uuid.uuid4()
    db = StorageSession(_proposal(org_id))

    result, diff = service.update_proposal(
        db, str(db.row.id), org_id, uuid.uuid4(), ProposalUpdateRequest()
    )

    assert result.status == "draft"
    assert diff == {"added": [], "removed": [], "changed": []}
    assert db.added == []
    assert db.commits == 0
    assert db.rollbacks == 1


@pytest.mark.xfail(
    strict=True,
    reason="확정 차단(F-E3)이 service.py update_proposal 에서 `if False and`로 꺼져 있다 — 이슈 #124",
)
def test_confirm_rejects_theme_failure_and_unacknowledged_warnings() -> None:
    org_id = uuid.uuid4()
    row = _proposal(org_id, status="editing")
    row.detail["validation"] = {
        "themeOk": True,
        "warnings": [{"id": "warn-1", "message": "요금 확인 필요"}],
    }
    db = StorageSession(row)

    with pytest.raises(ValidationFailed) as exc_info:
        service.update_proposal(
            db,
            str(row.id),
            org_id,
            uuid.uuid4(),
            ProposalUpdateRequest(status="confirmed"),
        )
    assert exc_info.value.field == "status"
    assert exc_info.value.details["unacknowledgedWarnings"] == ["warn-1"]
    assert db.commits == 0

    row.detail["validation"] = {"themeOk": False, "warnings": []}
    with pytest.raises(ValidationFailed):
        service.update_proposal(
            db,
            str(row.id),
            org_id,
            uuid.uuid4(),
            ProposalUpdateRequest(status="confirmed"),
        )


def test_confirm_accepts_all_warning_ids_and_creates_version() -> None:
    org_id = uuid.uuid4()
    row = _proposal(org_id, status="editing")
    row.detail["validation"] = {
        "themeOk": True,
        "warnings": [{"id": "warn-1", "message": "요금 확인 필요"}],
    }
    db = StorageSession(row)

    result, _ = service.update_proposal(
        db,
        str(row.id),
        org_id,
        uuid.uuid4(),
        ProposalUpdateRequest(
            status="confirmed", acknowledgedWarningIds=["warn-1"]
        ),
    )

    assert result.status == "confirmed"
    assert len(db.added) == 1
    assert db.commits == 1


def test_autosave_updates_last_copy_without_creating_version() -> None:
    org_id = uuid.uuid4()
    db = StorageSession(_proposal(org_id, status="selected"), max_version=2)

    result, diff = service.update_proposal(
        db,
        str(db.row.id),
        org_id,
        uuid.uuid4(),
        ProposalUpdateRequest(status="editing", saveMode="autosave"),
    )

    assert result.status == "editing"
    assert diff["changed"][0]["field"] == "status"
    assert db.added == []
    assert db.commits == 1


def test_manual_save_creates_checkpoint_even_without_content_change() -> None:
    org_id = uuid.uuid4()
    db = StorageSession(_proposal(org_id, status="editing"), max_version=4)

    result, diff = service.update_proposal(
        db,
        str(db.row.id),
        org_id,
        uuid.uuid4(),
        ProposalUpdateRequest(saveMode="manual", summary="사용자 체크포인트"),
    )

    assert result.status == "editing"
    assert diff == {"added": [], "removed": [], "changed": []}
    assert db.commits == 1
    assert len(db.added) == 1
    assert db.added[0].version_no == 5
    assert db.added[0].summary == "사용자 체크포인트"


@pytest.mark.parametrize(
    ("current", "target"),
    [("draft", "editing"), ("draft", "confirmed"), ("confirmed", "draft")],
)
def test_invalid_status_transitions_are_rejected(current: str, target: str) -> None:
    org_id = uuid.uuid4()
    db = StorageSession(_proposal(org_id, status=current))

    with pytest.raises(ValidationFailed) as exc_info:
        service.update_proposal(
            db,
            str(db.row.id),
            org_id,
            uuid.uuid4(),
            ProposalUpdateRequest(status=target),
        )

    assert exc_info.value.field == "status"
    assert db.commits == 0


def test_restore_appends_new_version_instead_of_overwriting_history() -> None:
    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    row = _proposal(org_id, status="confirmed")
    old_snapshot = service.to_detail(_proposal(org_id, status="draft")).model_dump(mode="json")
    # 스냅샷의 식별자는 현재 기획과 달라도 복원 시 서버 정본 id/docNo를 유지한다.
    old_version = ProposalVersion(
        id=uuid.uuid4(),
        proposal_id=row.id,
        version_no=1,
        snapshot=old_snapshot,
        diff={"added": ["status"], "removed": []},
        summary="초기 저장",
        changed_by_user_id=user_id,
        changed_at=NOW,
    )
    db = StorageSession(row, restore_version=old_version, max_version=3)

    result = service.restore_version(db, str(row.id), 1, org_id, user_id)

    assert result.id == str(row.id)
    assert result.docNo == row.doc_no
    assert result.status == "draft"
    assert len(db.added) == 1
    restored = db.added[0]
    assert isinstance(restored, ProposalVersion)
    assert restored.version_no == 4
    assert restored.restored_from == 1
    assert restored.snapshot["status"] == "draft"
    # 동시 PATCH/복원에서 version_no가 충돌하지 않도록 기획 행을 잠근다.
    assert db.statements[0]._for_update_arg is not None


def test_missing_version_is_not_found_and_history_read_does_not_lock() -> None:
    org_id = uuid.uuid4()
    row = _proposal(org_id)
    db = StorageSession(row)

    with pytest.raises(NotFound):
        service.restore_version(db, str(row.id), 999, org_id, uuid.uuid4())

    service.get_history(db, str(row.id), org_id)
    history_owned_query = db.statements[2]
    assert history_owned_query._for_update_arg is None
