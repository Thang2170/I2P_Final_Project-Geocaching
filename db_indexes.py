"""Indexes on the columns that link tables together (owner: B).

An index lets the database jump straight to the rows it needs (like a book's index) instead of
reading a whole table. PostgreSQL (Neon) does not add one by itself for a link to another table
(a foreign key), so "this player's coins" read every coin row of every player.

db.create_all() never changes a table that already exists, so writing index=True in models.py
would only help brand-new databases. This adds the missing ones to every database instead, with
CREATE INDEX IF NOT EXISTS: safe to run again, and nobody has to delete their database.

wanted_indexes() is plain Python on the table definitions (easy to test); add_missing_indexes()
does the database part once at start-up.
"""

from sqlalchemy import text

MAX_NAME = 63  # PostgreSQL's longest name


def index_name(table, column):
    """The same name SQLAlchemy gives `index=True` (ix_<table>_<column>), so they never clash."""
    return f"ix_{table}_{column}"[:MAX_NAME]


def _covered(table):
    """Columns already first in an index or a unique rule (the database can already jump to them)."""
    firsts = set()
    for index in table.indexes:
        firsts.add(list(index.columns)[0].name)
    for constraint in table.constraints:
        columns = list(getattr(constraint, "columns", []))
        if columns and constraint.__class__.__name__ in ("UniqueConstraint", "PrimaryKeyConstraint"):
            firsts.add(columns[0].name)
    for column in table.columns:
        if column.primary_key or column.unique or column.index:
            firsts.add(column.name)
    return firsts


def wanted_indexes(metadata):
    """[(index name, table, column)] for every link column that has no index yet, sorted."""
    wanted = []
    for table in metadata.sorted_tables:
        covered = _covered(table)
        for column in table.columns:
            if column.foreign_keys and column.name not in covered:
                wanted.append((index_name(table.name, column.name), table.name, column.name))
    return sorted(wanted)


def _existing(connection):
    """Names of the indexes the database already has (one question, not one per table)."""
    if connection.dialect.name == "postgresql":
        rows = connection.execute(text("SELECT indexname FROM pg_indexes WHERE schemaname = current_schema()"))
    else:
        rows = connection.execute(text("SELECT name FROM sqlite_master WHERE type = 'index'"))
    return {row[0] for row in rows}


def add_missing_indexes(db):
    """Create the indexes that are missing. Returns their names. Called from create_app()."""
    wanted = wanted_indexes(db.metadata)
    with db.engine.begin() as connection:
        have = _existing(connection)
        made = []
        for name, table, column in wanted:
            if name not in have:
                connection.execute(text(f'CREATE INDEX IF NOT EXISTS "{name}" ON "{table}" ("{column}")'))
                made.append(name)
    return made
