"""B: no address crashes on text that is too long or numbers that are too big.

PostgreSQL (Neon) refuses what SQLite took quietly. The test database is made as strict
(strict_db.py), and here every route gets huge values: each must answer politely, never 500.
"""

import re
import unittest
from unittest.mock import patch

from app import create_app
from demo_data import seed_demo_story
from models import db

HUGE_ID = 99_999_999_999          # too big for a PostgreSQL integer
LONG = "x" * 5000
FIELDS = ("name", "description", "text", "title", "clue", "username", "password", "code", "reason", "team", "goal",
          "mode", "shape", "device_name", "deviceName", "label", "voucher", "item_id", "kind", "only", "query", "q",
          "condition", "access", "how", "message", "comment", "reply", "nickname", "challenge_id", "milestone_id")
NUMBERS = ("treasure_id", "goal_treasure_id", "hunt_id", "post_id", "user_id", "capacity", "need", "chain_id",
           "lat", "lon", "elapsed_s", "steps", "age", "weight_kg", "height_cm", "offset", "stars", "seconds")


def _url(rule):
    return re.sub(r"<(?:int:|path:|string:)?[^>]+>", lambda m: str(HUGE_ID) if "int:" in m.group(0) else LONG[:300],
                  rule)


class TooBigValuesTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.app.config["PROPAGATE_EXCEPTIONS"] = False  # a crash becomes a 500 we can count
        self.ctx = self.app.app_context()
        self.ctx.push()
        seed_demo_story()
        self.client = self.app.test_client()
        r = self.client.post("/api/login", json={"username": "demo_player", "password": "demo1234"})
        self.assertEqual(r.status_code, 200)

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def test_a_very_long_login_name(self):
        anon = self.app.test_client()
        for _ in range(3):
            r = anon.post("/api/login", json={"username": LONG, "password": "wrong-password"})
            self.assertIn(r.status_code, (401, 429), r.get_json())
        r = anon.post("/api/register", json={"username": LONG, "password": "a-good-password"})
        self.assertEqual(r.status_code, 400)

    def test_no_route_crashes(self):
        crashed, netted = [], []
        body_long = {f: LONG for f in FIELDS}
        body_big = {f: HUGE_ID for f in NUMBERS}
        with patch("socket.socket.connect", side_effect=OSError("no network in tests")):
            for rule in self.app.url_map.iter_rules():
                if rule.rule.startswith("/static") or "logout" in rule.rule or "delete-account" in rule.rule:
                    continue
                url = _url(rule.rule)
                for method in sorted(rule.methods & {"GET", "POST", "PUT", "PATCH", "DELETE"}):
                    for body in ((body_long, body_big) if method != "GET" else (None,)):
                        query = {"offset": HUGE_ID, "treasure_id": HUGE_ID, "lat": 1, "lon": 1} if method == "GET" else None
                        r = self.client.open(url, method=method, json=body, query_string=query)
                        if r.status_code >= 500:
                            crashed.append(f"{method} {rule.rule} -> {r.status_code}")
                        elif "That value is too long or too big." in r.get_data(as_text=True):
                            netted.append(f"{method} {rule.rule}")
                        db.session.rollback()
        self.assertEqual(crashed, [])
        # The polite safety net (app.py) caught these: give them their own check and message instead.
        self.assertEqual(sorted(set(netted)), [])

    def test_huge_ids_in_addresses_are_not_found(self):
        self.assertEqual(self.client.get(f"/api/posts/{HUGE_ID}").status_code, 404)
        self.assertEqual(self.client.get(f"/api/distance?lat=1&lon=1&treasure_id={HUGE_ID}").status_code, 404)
        self.assertEqual(self.client.get(f"/api/feed?offset={HUGE_ID}").status_code, 400)


class SafetyNetTest(unittest.TestCase):
    """If a too-big value ever slips through, players get a polite answer, not a crash."""

    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.app.config["PROPAGATE_EXCEPTIONS"] = False

        @self.app.route("/api/boom")
        def boom():
            from models import User
            db.session.add(User(username=LONG, password_hash="x"))
            db.session.commit()

        @self.app.route("/boom")
        def boom_page():
            return boom()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()

    def test_api_and_page(self):
        client = self.app.test_client()
        r = client.get("/api/boom")
        self.assertEqual((r.status_code, r.get_json()), (400, {"error": "That value is too long or too big."}))
        page = client.get("/boom")
        self.assertEqual(page.status_code, 400)
        self.assertIn("too long or too big", page.get_data(as_text=True))


class StrictDbTest(unittest.TestCase):
    def test_problems(self):
        import strict_db
        from models import Traveler, User
        self.assertEqual(strict_db.problems(User(username="ann")), [])
        self.assertIn("users.username: 51 letters, room for 50", strict_db.problems(User(username="a" * 51)))
        self.assertIn("too big", strict_db.problems(Traveler(name="Duck", created_by=HUGE_ID))[0])


if __name__ == "__main__":
    unittest.main()
