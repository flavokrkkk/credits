from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app import config

SCHEMA = Path(__file__).with_name("schema.sql")


def create_pool() -> ConnectionPool:
    return ConnectionPool(
        config.database_url(),
        min_size=config.pool_min_size(),
        max_size=config.pool_max_size(),
        kwargs={"row_factory": dict_row},
        open=False,
    )


def init_schema(pool: ConnectionPool) -> None:
    with pool.connection() as conn:
        conn.execute(SCHEMA.read_text(encoding="utf-8"))
