"""기동 워밍업은 DB 가 없어도 예외를 던지지 않는다."""

from sqlalchemy import create_engine

from app.shared.db import warm_up_db


def test_warm_up_returns_false_when_db_is_unreachable() -> None:
    bad = create_engine("postgresql+psycopg://x:x@127.0.0.1:1/none", connect_args={"connect_timeout": 1})
    assert warm_up_db(bad) is False

