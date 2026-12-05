"""B: the switch that runs the tests on a real PostgreSQL (pg_tests.py)."""

import os
import unittest

import pg_tests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class PgTestsTest(unittest.TestCase):
    def test_off_unless_asked(self):
        self.assertIsNone(pg_tests.test_database_url({}))
        self.assertIsNone(pg_tests.test_database_url({"TEST_DATABASE_URL": "  "}))

    def test_uses_the_same_driver_as_the_live_site(self):
        url = pg_tests.test_database_url({"TEST_DATABASE_URL": "postgresql://u:p@localhost:5432/db"})
        self.assertEqual(url, "postgresql+psycopg://u:p@localhost:5432/db")

    def test_each_app_gets_its_own_schema(self):
        a, b = pg_tests.new_schema_name(), pg_tests.new_schema_name()
        self.assertNotEqual(a, b)
        self.assertRegex(a, r"^test_[0-9a-f]{12}$")  # safe inside the SQL
        options = pg_tests.engine_options(a)
        self.assertEqual(options["connect_args"], {"options": f"-c search_path={a} -c timezone=UTC"})
        self.assertEqual(options["poolclass"].__name__, "NullPool")

    def test_github_runs_both(self):
        with open(os.path.join(ROOT, ".github", "workflows", "tests.yml"), encoding="utf-8") as f:
            workflow = f.read()
        self.assertIn("TEST_DATABASE_URL: postgresql://", workflow)
        self.assertIn("image: postgres:16", workflow)
        self.assertEqual(workflow.count("- run: python -m unittest discover -s tests"), 2)


if __name__ == "__main__":
    unittest.main()
