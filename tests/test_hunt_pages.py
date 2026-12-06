"""The Hunts page uses the shared look, and the real app has the demo hunt."""

import unittest

from app import create_app
from models import db


class TestHuntPages(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def test_hunts_page_uses_shared_style_and_is_highlighted(self):
        self.client.post("/api/register", json={"username": "pagecheck", "password": "secret1"})  # B: login needed
        html = self.client.get("/hunts").get_data(as_text=True)
        self.assertIn("css/app.css", html)
        self.assertIn('<a href="/hunts" aria-current="page">', html)  # B: its tab in the section's tabs

    def test_the_list_rises_in_once_not_at_every_refresh(self):
        # B: the list is rebuilt every 15 s; replaying the rise made every hunt blink out and back
        self.client.post("/api/register", json={"username": "pagecheck", "password": "secret1"})
        html = self.client.get("/hunts").get_data(as_text=True)
        self.assertIn('if (box.childElementCount) box.classList.add("is-refresh");', html)
        self.assertIn("#hunts.is-refresh .hunt { animation: none; }", html)

    def test_other_pages_link_to_hunts(self):
        for path in ["/upload", "/shop"]:  # (B: logged out, /login is the title screen: logo only)
            with self.subTest(path=path):
                self.assertIn('href="/hunts"', self.client.get(path).get_data(as_text=True))

    def test_the_real_app_starts_with_a_demo_hunt(self):
        hunts = self.client.get("/api/hunts").get_json()
        self.assertEqual(len(hunts), 1)
        self.assertEqual((hunts[0]["name"], hunts[0]["capacity"], hunts[0]["playing"]), ("NTHU campus walk", 5, 0))


if __name__ == "__main__":
    unittest.main()
