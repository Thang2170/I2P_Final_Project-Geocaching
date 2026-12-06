"""Pocket play, phase 3: your heart rate sets the challenge (heart_challenge.py, guide_api.py)."""

import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from app import create_app
from health_api import HealthReading
from heart_challenge import (EASE, PUSH, STEADY, STEADY_WORDS, bonus_words, effort, find_bonus, heart_now,
                             next_words, pick)
from models import CoinTransaction, HeartBonus, Treasure, User, db

HR_MAX = 194   # age 20, the default
NOW = datetime(2026, 12, 6, 9, 0)


def beat(hr, seconds, end=NOW):
    """A reading every 5 s for this many seconds, ending at end."""
    count = seconds // 5
    return [(end - timedelta(seconds=5 * (count - 1 - i)), hr) for i in range(count)]


class HeartRulesTest(unittest.TestCase):
    def test_effort_from_the_heart_rate(self):
        self.assertIsNone(effort([], HR_MAX, NOW))                                   # no band
        self.assertIsNone(effort(beat(100, 60, NOW - timedelta(minutes=4)), HR_MAX, NOW))   # band went quiet
        self.assertEqual(effort(beat(100, 60), HR_MAX, NOW), PUSH)                  # 52%: easy
        self.assertEqual(effort(beat(130, 60), HR_MAX, NOW), STEADY)                # 67%: the bonus zone
        self.assertEqual(effort(beat(160, 60), HR_MAX, NOW), STEADY)                # hard, but not for long yet
        self.assertEqual(effort(beat(180, 3 * 60), HR_MAX, NOW), EASE)              # 3 min at Maximum

    def test_what_the_guide_says_about_your_heart(self):
        self.assertIsNone(heart_now([], HR_MAX, NOW))
        steady = heart_now(beat(130, 60), HR_MAX, NOW)
        self.assertEqual((steady["bpm"], steady["in_bonus_zone"], steady["words"]), (130, True, STEADY_WORDS))
        self.assertIsNone(heart_now(beat(100, 60), HR_MAX, NOW)["words"])          # easy: nothing to say
        self.assertIn("Maximum for 3 min", heart_now(beat(180, 3 * 60), HR_MAX, NOW)["words"])

    def test_an_easy_heart_gets_a_longer_walk(self):
        options = [(SimpleNamespace(id=i), d) for i, d in enumerate((100, 300, 450, 700))]
        self.assertEqual(pick(options, PUSH)[1], 450)       # the farthest of the 3 nearest
        self.assertEqual(pick(options, STEADY)[1], 100)
        self.assertEqual(pick(options, EASE)[1], 100)
        self.assertEqual(pick(options, None)[1], 100)       # no band: the nearest, as before
        far = [(SimpleNamespace(id=1), 100), (SimpleNamespace(id=2), 600)]
        self.assertEqual(pick(far, PUSH)[1], 100)           # not more than 500 m
        self.assertIsNone(pick([], PUSH))
        self.assertIn("longer walk", next_words(PUSH))
        self.assertIn("take it easy", next_words(EASE))
        self.assertEqual(next_words(STEADY), "")

    def test_bonus_for_a_steady_heart(self):
        self.assertEqual(find_bonus(beat(130, 6 * 60), HR_MAX), (360, 2))
        self.assertEqual(find_bonus(beat(100, 6 * 60), HR_MAX), (0, 0))            # too easy: no bonus
        self.assertEqual(bonus_words(360, 2), "Plus 2 bonus coins for 6 minutes at a steady pace.")
        self.assertEqual(bonus_words(180, 1), "Plus 1 bonus coin for 3 minutes at a steady pace.")
        self.assertEqual(bonus_words(60, 0), "Keep a steady pace: 2 minutes more in the zone earns a bonus coin.")
        self.assertEqual(bonus_words(150, 0), "Keep a steady pace: 1 minute more in the zone earns a bonus coin.")
        self.assertIsNone(bonus_words(0, 0))


class HeartApiTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.session.query(Treasure).delete()
        db.session.commit()
        self.ann = self.app.test_client()
        self.assertEqual(self.ann.post("/api/register", json={"username": "ann", "password": "secret1"}).status_code, 201)
        self.me = db.session.execute(db.select(User.id).filter_by(username="ann")).scalar_one()
        hider = User(username="hider", password_hash="x")
        db.session.add(hider)
        db.session.flush()
        self.spots = {}
        for name, lat in (("Pond", 24.7950), ("Bell", 24.7960), ("Gate", 24.7970)):   # 110, 220, 330 m north
            self.spots[name] = Treasure(name=name, lat=lat, lon=120.9950, created_by=hider.id)
            db.session.add(self.spots[name])
        db.session.commit()
        self.device = self.ann.post("/api/health/devices", json={"name": "wrist"}).get_json()["id"]

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def wear(self, hr, seconds):
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        for at, bpm in beat(hr, seconds, now):
            db.session.add(HealthReading(user_id=self.me, device_id=self.device, at=at, hr=bpm, steps=9))
        db.session.commit()

    def next_one(self):
        r = self.ann.get("/api/guide/next?lat=24.7940&lon=120.9950")
        self.assertEqual(r.status_code, 200)
        return r.get_json()

    def claim(self, name):
        t = self.spots[name]
        with patch("walk_proof_api.check_find", return_value=(None, [])):   # (walk proof has its own tests)
            r = self.ann.post(f"/api/treasures/{t.id}/claim", json={"lat": t.lat, "lon": t.lon})
        self.assertEqual(r.status_code, 200, r.get_json())

    def test_without_a_band_nothing_changes(self):
        guided = self.ann.get(f"/api/guide/{self.spots['Pond'].id}?lat=24.7940&lon=120.9950&heading=0").get_json()
        self.assertIsNone(guided["heart"])
        nxt = self.next_one()
        self.assertEqual((nxt["name"], nxt["effort"], nxt["words"]), ("Pond", None, ""))

    def test_the_heart_rate_picks_how_far(self):
        self.wear(100, 2 * 60)                       # easy
        nxt = self.next_one()
        self.assertEqual((nxt["name"], nxt["effort"]), ("Gate", PUSH))
        self.assertIn("longer walk", nxt["words"])
        self.wear(130, 60)                           # now steady
        self.assertEqual(self.next_one()["name"], "Pond")
        guided = self.ann.get(f"/api/guide/{self.spots['Pond'].id}?lat=24.7940&lon=120.9950&heading=0").get_json()
        self.assertEqual((guided["heart"]["bpm"], guided["heart"]["words"]), (130, STEADY_WORDS))

    def test_bonus_coins_once_per_find(self):
        pond = self.spots["Pond"].id
        self.assertEqual(self.ann.post(f"/api/guide/heart-bonus/{pond}").status_code, 404)   # not found yet
        self.wear(130, 6 * 60)
        self.claim("Pond")
        paid = self.ann.post(f"/api/guide/heart-bonus/{pond}").get_json()
        self.assertEqual((paid["coins"], paid["seconds"], paid["already"]), (2, 360, False))
        self.assertIn("Plus 2 bonus coins", paid["words"])
        coins = db.session.execute(db.select(db.func.sum(CoinTransaction.amount)).where(
            CoinTransaction.user_id == self.me, CoinTransaction.reason == "heart_bonus")).scalar()
        self.assertEqual(coins, 2)
        self.assertTrue(self.ann.post(f"/api/guide/heart-bonus/{pond}").get_json()["already"])   # once
        # the next find counts from this bonus: the same minutes are never paid twice
        self.claim("Bell")
        again = self.ann.post(f"/api/guide/heart-bonus/{self.spots['Bell'].id}").get_json()
        self.assertEqual((again["coins"], again["words"]), (0, None))
        self.assertEqual(db.session.query(HeartBonus).count(), 2)
        self.assertEqual(self.app.test_client().post(f"/api/guide/heart-bonus/{pond}").status_code, 401)


if __name__ == "__main__":
    unittest.main()
