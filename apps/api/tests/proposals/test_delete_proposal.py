from types import SimpleNamespace

import pytest

from app.proposals import service
from app.shared.exceptions import Forbidden


class FakeDb:
    def __init__(self):
        self.deleted, self.executed, self.committed = [], [], False

    def delete(self, row):
        self.deleted.append(row)

    def flush(self):
        pass

    def execute(self, statement):
        self.executed.append(str(statement))

    def commit(self):
        self.committed = True


def _row(owner):
    return SimpleNamespace(owner_user_id=owner)


def test_owner_can_delete_and_orphan_evidence_is_cleaned(monkeypatch):
    row = _row("u1")
    monkeypatch.setattr(service, "get_owned_proposal", lambda *a, **k: row)
    db = FakeDb()
    service.delete_proposal(db, "p", "org", "u1", is_admin=False)
    assert db.deleted == [row] and db.committed
    assert "delete from evidence" in db.executed[0]


def test_admin_can_delete_someone_elses_proposal(monkeypatch):
    monkeypatch.setattr(service, "get_owned_proposal", lambda *a, **k: _row("u1"))
    db = FakeDb()
    service.delete_proposal(db, "p", "org", "admin", is_admin=True)
    assert db.committed


def test_other_member_cannot_delete(monkeypatch):
    monkeypatch.setattr(service, "get_owned_proposal", lambda *a, **k: _row("u1"))
    db = FakeDb()
    with pytest.raises(Forbidden):
        service.delete_proposal(db, "p", "org", "u2", is_admin=False)
    assert not db.deleted and not db.committed
