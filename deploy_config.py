"""Settings that differ between your laptop and an online host (owner: A).

On your laptop nothing needs to be set: the database is the SQLite file instance/geohunt.db.
On Vercel (see DEPLOY_VERCEL.md) the database is Postgres on Neon, given in the DATABASE_URL
environment variable. Plain Python, no Flask, so it is easy to test.
"""

import os

LOCAL_DATABASE = "sqlite:///geohunt.db"


def database_uri(env_value=None):
    """The database to use: DATABASE_URL if it is set, else the local SQLite file.

    Neon gives "postgresql://..." (some hosts write "postgres://..."). SQLAlchemy needs to be told
    which Postgres library to use: we use psycopg (version 3), so both become "postgresql+psycopg://".
    """
    value = (env_value if env_value is not None else os.environ.get("DATABASE_URL", "")).strip()
    if not value:
        return LOCAL_DATABASE
    for plain in ("postgres://", "postgresql://"):
        if value.startswith(plain):
            return "postgresql+psycopg://" + value[len(plain):]
    return value


def engine_options(uri):
    """Extra database settings. Neon puts an idle database to sleep, which closes old
    connections; pool_pre_ping checks a connection before using it and opens a new one
    if needed, instead of failing with "connection closed". SQLite needs nothing."""
    if uri.startswith("sqlite"):
        return {}
    # Neon's pooled address goes through a pooler that can't keep psycopg's prepared
    # statements between requests, so psycopg must not prepare them (prepare_threshold=None).
    # connect_timeout: give up after 15 s with a clear error instead of hanging forever
    # (e.g. a Wi-Fi that blocks the database port 5432).
    return {"pool_pre_ping": True, "pool_recycle": 280,
            "connect_args": {"prepare_threshold": None, "connect_timeout": 15}}
