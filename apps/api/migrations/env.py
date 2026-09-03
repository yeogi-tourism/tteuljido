"""Alembic 환경.

접속 문자열을 alembic.ini 에 두지 않고 `app.config` 에서 읽는다 —
설정이 두 곳에 있으면 반드시 어긋난다.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.config import settings
from app.shared.db import Base

# 모델을 import 해야 Base.metadata 에 테이블이 등록된다.
# 새 도메인 모델을 추가하면 여기에도 넣어야 autogenerate 가 인식한다
from app.auth import models as _auth_models  # noqa: F401
from app.regions import models as _regions_models  # noqa: F401
from app.shared import fetch_log as _fetch_log_models  # noqa: F401
from app.metrics import models as _metrics_models  # noqa: F401
from app.places import models as _places_models  # noqa: F401
from app.jobs import models as _jobs_models  # noqa: F401
from app.rag import models as _rag_models  # noqa: F401

# 2026-08-29(TTJ025) 추가 — TTJ022 가 `opportunity_card`/`opportunity_place` 를 만들면서
# 이 줄을 빠뜨렸다. 마이그레이션을 손으로 썼기 때문에 적용은 정상이었지만,
# `alembic revision --autogenerate` 를 돌리면 metadata 에 없는 테이블로 보여
# **DROP TABLE 을 제안한다** — 조용히 데이터를 날릴 수 있는 종류의 누락이다.
from app.opportunities import models as _opportunities_models  # noqa: F401
from app.proposals import models as _proposal_models  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
