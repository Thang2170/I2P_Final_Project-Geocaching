"""B: the map board says up front when a treasure is a team or box treasure, or has travelers waiting."""

import os
import unittest

from app import create_app
from demo_data import seed_demo_story
from models import Treasure, db
from play_notes import box_note, notes_for, team_note, travelers_note

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class PlayNotesRulesTest(unittest.TestCase):
    def test_team(self):
        self.assertIn("opens only when 3 players", team_note(3, False)["text"])
        self.assertIn("open for you", team_note(2, True)["text"])
        self.assertEqual(team_note(2, False)["href"], "/team")

    def test_box(self):
        self.assertIn("type the 6 numbers", box_note(False)["text"])
        self.assertIn("you typed its code", box_note(True)["text"])

    def test_travelers(self):
        self.assertIsNone(travelers_note([]))
        self.assertEqual(travelers_note(["Duck"])["text"], "Duck is waiting here: carry it on.")
        self.assertEqual(travelers_note(["A", "B", "C", "D"])["text"], "A, B and 2 more are waiting here: carry it on.")

    def test_order(self):
        notes = notes_for((2, False), False, ["Duck"])
        self.assertEqual([n["href"] for n in notes], ["/team", "/box", "/travelers"])
        self.assertEqual(notes_for(), [])


class PlayNotesApiTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.ctx = self.app.app_context()
        self.ctx.push()
        seed_demo_story()
        self.client = self.app.test_client()
        self.client.post("/api/login", json={"username": "demo_player", "password": "demo1234"})

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def play(self, name):
        return next(t["play"] for t in self.client.get("/api/treasures").get_json() if t["name"] == name)

    def test_demo_treasures_say_what_they_are(self):
        self.assertIn("Team treasure", self.play("Twin benches")[0]["text"])
        self.assertIn("Has a box", self.play("Gate box")[0]["text"])
        self.assertIn("The Golden Duck is waiting here", self.play("Cafe corner")[0]["text"])
        self.assertEqual(self.play("Library steps"), [])

    def test_lines_follow_the_game(self):
        team = db.session.execute(db.select(Treasure).filter_by(name="Twin benches")).scalar_one()
        lock = self.client.get("/api/team-locks").get_json()["locks"][0]
        spot = {"lat": team.lat, "lon": team.lon}
        self.client.post(f"/api/team-locks/{lock['id']}/here", json=spot)
        alice = self.app.test_client()
        alice.post("/api/login", json={"username": "alice", "password": "demo1234"})
        alice.post(f"/api/team-locks/{lock['id']}/here", json=spot)
        self.assertIn("open for you", self.play("Twin benches")[0]["text"])
        cafe = db.session.execute(db.select(Treasure).filter_by(name="Cafe corner")).scalar_one()
        duck = self.client.get("/api/travelers").get_json()["travelers"][0]
        self.client.post(f"/api/travelers/{duck['id']}/pick", json={"lat": cafe.lat, "lon": cafe.lon})
        self.assertEqual(self.play("Cafe corner"), [])  # in a bag now, not waiting there

    def test_the_board_shows_them_as_text(self):
        with open(os.path.join(ROOT, "templates", "map.html"), encoding="utf-8") as f:
            self.assertIn('id="boardPlay"', f.read())
        with open(os.path.join(ROOT, "templates", "map", "map_view.js"), encoding="utf-8") as f:
            script = f.read()
        self.assertIn("link.textContent = note.text", script)


if __name__ == "__main__":
    unittest.main()
