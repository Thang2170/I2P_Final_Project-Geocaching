"""Make SQLite as strict as PostgreSQL while testing (owner: B).

SQLite quietly stores a 60-letter name in a 50-letter column, and a number too big for a
PostgreSQL integer. Neon refuses both, so a page that worked in every test can crash on the
live site. With this switched on (create_app does that for the in-memory test database), saving
such a value raises the same kind of error PostgreSQL gives, so the ~1300 tests catch it.

problems() is plain Python (easy to test); watch() hooks it into the session.
"""

from sqlalchemy import BigInteger, Integer, String, event
from sqlalchemy.exc import DataError

INT_MIN, INT_MAX = -2 ** 31, 2 ** 31 - 1  # a PostgreSQL "integer"


def problems(obj):
    """What PostgreSQL would refuse in this row, as a list of messages."""
    found = []
    for column in obj.__table__.columns:
        value = getattr(obj, column.key, None)
        if value is None:
            continue
        if isinstance(column.type, String) and column.type.length and isinstance(value, str) \
                and len(value) > column.type.length:
            found.append(f"{obj.__tablename__}.{column.name}: {len(value)} letters, room for {column.type.length}")
        elif isinstance(column.type, Integer) and not isinstance(column.type, BigInteger) \
                and isinstance(value, int) and not INT_MIN <= value <= INT_MAX:
            found.append(f"{obj.__tablename__}.{column.name}: {value} is too big for an integer")
    return found


def _check(session, flush_context, instances):
    for obj in list(session.new) + list(session.dirty):
        if hasattr(obj, "__table__"):
            found = problems(obj)
            if found:
                raise DataError("; ".join(found), None, Exception("value too long or too big (as PostgreSQL)"))


def watch(session):
    """Check every row before it is saved. `session` is db.session (or a Session class)."""
    if not event.contains(session, "before_flush", _check):
        event.listen(session, "before_flush", _check)


def _bad_numbers(parameters):
    values = parameters.values() if isinstance(parameters, dict) else (parameters or ())
    for value in values:
        if isinstance(value, (list, tuple, dict)):
            yield from _bad_numbers(value)
        elif isinstance(value, int) and not isinstance(value, bool) and not INT_MIN <= value <= INT_MAX:
            yield value


def _check_query(conn, cursor, statement, parameters, context, executemany):
    for value in _bad_numbers(parameters):
        # (a few columns hold bigger numbers on purpose: none do in this app, so any is a mistake)
        raise DataError(statement, parameters, Exception(f"{value} is out of range for an integer (as PostgreSQL)"))


def watch_queries(engine):
    """Refuse numbers too big for a PostgreSQL integer in any query, like Neon would."""
    if not event.contains(engine, "before_cursor_execute", _check_query):
        event.listen(engine, "before_cursor_execute", _check_query)
