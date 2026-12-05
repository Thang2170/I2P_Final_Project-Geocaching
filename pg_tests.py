"""Run the whole test suite on a real PostgreSQL, the database Neon runs (owner: B).

Normally every test gets a fresh SQLite database in memory (create_app("sqlite:///:memory:")).
SQLite is forgiving where PostgreSQL is strict, so a few problems only showed on the live site.
With the environment variable TEST_DATABASE_URL set to a PostgreSQL address, each test app gets
its own empty schema (its own set of tables) in that database instead, deleted afterwards.

    TEST_DATABASE_URL=postgresql://postgres@localhost:5432/postgres python -m unittest discover -s tests

GitHub runs it for every pull request (.github/workflows/tests.yml). Never point it at Neon's live
database: the tests only ever touch their own throwaway schemas, but there is no reason to risk it.
"""

import os
import secrets

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from deploy_config import database_uri


def test_database_url(env=None):
    """The PostgreSQL address to test on, or None for the usual SQLite in memory."""
    env = os.environ if env is None else env
    value = (env.get("TEST_DATABASE_URL") or "").strip()
    return database_uri(value) if value else None


def new_schema_name():
    return "test_" + secrets.token_hex(6)


def make_schema(url, schema):
    """Create an empty schema for one test app."""
    engine = create_engine(url, poolclass=NullPool)
    with engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine.dispose()


def drop_schema(url, schema):
    """Delete a test app's schema and everything in it."""
    engine = create_engine(url, poolclass=NullPool)
    try:
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
    finally:
        engine.dispose()


def engine_options(schema):
    """Every connection of this app looks in its own schema first. No pool: nothing is left open.

    The clock is UTC, like Neon's: the app saves times in UTC without a zone, and PostgreSQL would
    otherwise shift them by its own time zone (a PostgreSQL set to Taiwan time moved them 8 hours).
    """
    return {"poolclass": NullPool, "connect_args": {"options": f"-c search_path={schema} -c timezone=UTC"}}
