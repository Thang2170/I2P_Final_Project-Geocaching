"""B: indexes on the link columns (db_indexes.py), added to new and old databases alike."""

import os
import tempfile
import unittest
from unittest.mock import patch

from sqlalchemy import text

from app import create_app
from db_indexes import MAX_NAME, add_missing_indexes, index_name, wanted_indexes
from models import db


def index_names():
    from db_indexes import _existing  # SQLite or PostgreSQL, whichever the tests run on
    return _existing(db.session.connection())


class WantedIndexesTest(unittest.TestCase):
    def test_link_columns_without_an_index(self):
        wanted = {(table, column) for _, table, column in wanted_indexes(db.metadata)}
        self.assertIn(("treasures", "created_by"), wanted)
        self.assertIn(("hunt_members", "user_id"), wanted)
        self.assertIn(("post_comments", "post_id"), wanted)
        self.assertNotIn(("hunt_members", "hunt_id"), wanted)       # first in "join a hunt once" already
        self.assertNotIn(("coin_transactions", "user_id"), wanted)   # first in a unique rule already
        self.assertNotIn(("race_points", "hunt_id"), wanted)         # has index=True already
        self.assertNotIn(("users", "id"), wanted)                    # not a link
        for name, _, _ in wanted_indexes(db.metadata):
            self.assertLessEqual(len(name), MAX_NAME)

    def test_names_match_sqlalchemy(self):
        self.assertEqual(index_name("posts", "user_id"), "ix_posts_user_id")


class AddIndexesTest(unittest.TestCase):
    def test_a_new_database_gets_every_index(self):
        app = create_app("sqlite:///:memory:")
        with app.app_context():
            names = index_names()
            for name, _, _ in wanted_indexes(db.metadata):
                self.assertIn(name, names)
            self.assertEqual(add_missing_indexes(db), [])  # safe to run again
            if db.engine.dialect.name == "sqlite":  # (PostgreSQL skips indexes on tiny tables)
                plan = db.session.execute(text("EXPLAIN QUERY PLAN SELECT * FROM post_comments WHERE post_id = 1")).all()
                self.assertIn("ix_post_comments_post_id", str(plan))  # the database really uses it
            db.session.remove()
            db.engine.dispose()

    def test_an_old_database_gets_them_without_losing_anything(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            uri = "sqlite:///" + os.path.join(folder, "old.db")
            with patch("db_indexes.add_missing_indexes", return_value=[]):
                old = create_app(uri)  # like a teammate's database from before this change
            with old.app_context():
                users = db.session.execute(text("SELECT count(*) FROM users")).scalar()
                self.assertNotIn("ix_post_comments_post_id", index_names())
                db.session.remove()
                db.engine.dispose()
            new = create_app(uri)
            with new.app_context():
                self.assertIn("ix_post_comments_post_id", index_names())
                self.assertEqual(db.session.execute(text("SELECT count(*) FROM users")).scalar(), users)
                db.session.remove()
                db.engine.dispose()

    def test_a_failure_does_not_stop_the_app(self):
        with patch("db_indexes.add_missing_indexes", side_effect=RuntimeError("no rights")), \
                self.assertLogs(level="WARNING") as logs:
            app = create_app("sqlite:///:memory:")
        self.assertIn("no rights", " ".join(logs.output))
        with app.app_context():
            db.session.remove()
            db.engine.dispose()


if __name__ == "__main__":
    unittest.main()
