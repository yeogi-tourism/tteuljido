"""이슈 #16 Alembic 그래프와 PostgreSQL DDL 정적 실행 검사."""

from io import StringIO

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory


def test_proposal_storage_is_single_head_and_renders_postgresql_ddl() -> None:
    config = Config("alembic.ini")
    scripts = ScriptDirectory.from_config(config)

    assert scripts.get_heads() == ["a16f0c93d120"]
    revision = scripts.get_revision("a16f0c93d120")
    assert revision is not None
    assert set(revision.down_revision) == {"d8c1f40a2b71", "d84387079ae1"}

    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql",
        opts={"as_sql": True, "output_buffer": output},
    )
    with Operations.context(context):
        revision.module.upgrade()

    ddl = output.getvalue()
    assert "CREATE TABLE proposal (" in ddl
    assert "CREATE TABLE proposal_version (" in ddl
    assert "FOREIGN KEY(org_id) REFERENCES organization (id) ON DELETE CASCADE" in ddl
    assert "CONSTRAINT ck_proposal_status CHECK" in ddl
    assert "CONSTRAINT uq_proposal_version_no UNIQUE (proposal_id, version_no)" in ddl
    assert "CREATE INDEX ix_proposal_org_status_updated" in ddl

