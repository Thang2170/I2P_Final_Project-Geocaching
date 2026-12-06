"""Pocket play, phase 2: the band buzzes the way (band_buzz.py, band_api.py, esp32/buzz_math.py)."""

import os
import sys
import unittest
from datetime import timedelta
from unittest.mock import patch

import band_api
from app import create_app
from band_buzz import (CROSSING, DIRECTION, FOUND, IDLE, POLL_GUIDING_MS, POLL_IDLE_MS, REPEAT_MS, STALE_S,
                       band_answer, band_is_on, kind_of, next_seq)
from guide import BUZZ, CROSSING_BUZZ, FOUND_BUZZ
from models import Treasure, User, db

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "esp32"))
from buzz_math import Buzzer, motor_on  # noqa: E402
from simulate_buzz import describe  # noqa: E402


class BandRulesTest(unittest.TestCase):
    def test_kind_of_an_answer(self):
        self.assertEqual(kind_of({"found": True, "paused": False}), FOUND)
        self.assertEqual(kind_of({"found": False, "paused": True}), CROSSING)
        self.assertEqual(kind_of({"found": False, "paused": False}), DIRECTION)

    def test_the_number_goes_up_only_when_the_buzz_changes(self):
        self.assertEqual(next_seq(None, [60], DIRECTION), 1)
        self.assertEqual(next_seq(([60], DIRECTION, 4), [60], DIRECTION), 4)          # same: the band keeps its pace
        self.assertEqual(next_seq(([60], DIRECTION, 4), [300], DIRECTION), 5)         # turn left now
        self.assertEqual(next_seq(([60], DIRECTION, 4), [60], FOUND), 5)

    def test_what_the_band_plays(self):
        playing = band_answer([60, 120, 60], DIRECTION, 3, age_s=1)
        self.assertEqual(playing, {"pattern": [60, 120, 60], "kind": DIRECTION, "seq": 3,
                                   "repeat_ms": REPEAT_MS[DIRECTION], "poll_ms": POLL_GUIDING_MS})
        self.assertEqual(band_answer(FOUND_BUZZ, FOUND, 4, age_s=1)["repeat_ms"], 0)   # found: once
        self.assertLess(REPEAT_MS[CROSSING], REPEAT_MS[DIRECTION])                    # a crossing nags more
        for quiet in (band_answer([60], DIRECTION, 3, age_s=STALE_S + 1),            # the phone stopped asking
                      band_answer([60], DIRECTION, 3, age_s=None),
                      band_answer([], IDLE, 3, age_s=1)):
            self.assertEqual((quiet["pattern"], quiet["kind"], quiet["poll_ms"]), ([], IDLE, POLL_IDLE_MS))

    def test_band_is_on(self):
        self.assertTrue(band_is_on(3))
        self.assertFalse(band_is_on(60))
        self.assertFalse(band_is_on(None))


class BuzzPlayerTest(unittest.TestCase):
    """esp32/buzz_math.py: the same file runs on the band."""

    def test_motor_on_follows_the_pattern(self):
        pattern = [60, 120, 60]
        self.assertEqual([motor_on(pattern, t) for t in (0, 59, 60, 179, 180, 239, 240, -1)],
                         [True, True, False, False, True, True, False, False])
        self.assertFalse(motor_on([], 0))

    def test_a_new_buzz_plays_at_once_and_repeats_at_its_pace(self):
        b = Buzzer()
        self.assertFalse(b.motor(0))                                      # nothing yet
        b.take({"pattern": [60], "seq": 1, "repeat_ms": 5000}, 1000)
        self.assertTrue(b.motor(1000))
        self.assertFalse(b.motor(1100))
        b.take({"pattern": [60], "seq": 1, "repeat_ms": 5000}, 2000)      # same number: no restart
        self.assertFalse(b.motor(2000))
        self.assertTrue(b.motor(6000))                                    # 5 s later: again
        b.take({"pattern": [300], "seq": 2, "repeat_ms": 5000}, 6500)     # new: at once
        self.assertTrue(b.motor(6700))
        b.take({"pattern": [], "seq": 3, "repeat_ms": 0}, 6800)           # quiet
        self.assertFalse(b.motor(6800))

    def test_found_plays_once(self):
        b = Buzzer()
        b.take({"pattern": FOUND_BUZZ, "seq": 9, "repeat_ms": 0}, 0)
        self.assertTrue(b.motor(0))
        self.assertFalse(b.motor(sum(FOUND_BUZZ)))
        self.assertFalse(b.motor(60000))

    def test_the_band_clock_can_wrap_around(self):
        wrap = 1 << 30   # MicroPython's ticks_ms wraps; main.py passes time.ticks_diff
        b = Buzzer(diff=lambda a, b: ((a - b + wrap // 2) % wrap) - wrap // 2)
        b.take({"pattern": [60], "seq": 1, "repeat_ms": 1000}, wrap - 10)
        self.assertTrue(b.motor(20))       # 30 ms in, after the clock went back to 0
        self.assertFalse(b.motor(200))

    def test_simulator_marks(self):
        self.assertEqual(describe(BUZZ["right"]), ". . .")
        self.assertEqual(describe(BUZZ["left"]), "- -")
        self.assertEqual(describe(CROSSING_BUZZ), "== ==")


class BandApiTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.session.query(Treasure).delete()
        db.session.commit()
        self.ann = self.app.test_client()
        self.assertEqual(self.ann.post("/api/register", json={"username": "ann", "password": "secret1"}).status_code, 201)
        other = User(username="hider", password_hash="x")
        db.session.add(other)
        db.session.flush()
        self.pond = Treasure(name="Pond", lat=24.7950, lon=120.9950, created_by=other.id)
        db.session.add(self.pond)
        db.session.commit()
        token = self.ann.post("/api/health/devices", json={"name": "wrist"}).get_json()["token"]
        self.band = {"Authorization": f"Bearer {token}"}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def buzz(self):
        r = self.app.test_client().get("/api/band/buzz", headers=self.band)
        self.assertEqual(r.status_code, 200)
        return r.get_json()

    def guide(self, heading):
        r = self.ann.get(f"/api/guide/{self.pond.id}?lat=24.7940&lon=120.9950&heading={heading}")
        self.assertEqual(r.status_code, 200)
        return r.get_json()

    def test_quiet_before_any_guiding(self):
        self.assertEqual(self.buzz()["kind"], IDLE)

    def test_only_a_paired_band(self):
        client = self.app.test_client()
        self.assertEqual(client.get("/api/band/buzz").status_code, 401)
        self.assertEqual(client.get("/api/band/buzz", headers={"Authorization": "Bearer nope"}).status_code, 401)

    def test_the_band_plays_what_the_phone_is_told(self):
        self.assertFalse(self.guide(0)["band"])                           # the band hasn't asked yet
        ahead = self.buzz()
        self.assertEqual((ahead["pattern"], ahead["kind"], ahead["poll_ms"]), (BUZZ["ahead"], DIRECTION, POLL_GUIDING_MS))
        again = self.guide(0)
        self.assertTrue(again["band"])                                    # the page says "your band is buzzing too"
        self.assertEqual(self.buzz()["seq"], ahead["seq"])                # same way: same number
        self.guide(90)                                                    # turned: the pond is now to the left
        left = self.buzz()
        self.assertEqual((left["pattern"], left["seq"]), (BUZZ["left"], ahead["seq"] + 1))

    def test_found_and_old_buzzes(self):
        self.ann.get(f"/api/guide/{self.pond.id}?lat=24.7950&lon=120.9950")
        self.assertEqual(self.buzz()["pattern"], FOUND_BUZZ)
        later = band_api._now() + timedelta(seconds=STALE_S + 1)
        with patch("band_api._now", return_value=later):                 # the phone stopped asking
            self.assertEqual(self.buzz()["kind"], IDLE)

    def test_stop_quiets_the_band_at_once(self):
        self.guide(0)
        seq = self.buzz()["seq"]
        self.assertEqual(self.ann.post("/api/guide/stop").status_code, 200)
        quiet = self.buzz()
        self.assertEqual((quiet["kind"], quiet["seq"]), (IDLE, seq + 1))
        self.assertEqual(self.ann.post("/api/guide/stop").status_code, 200)   # twice is fine
        self.assertEqual(self.app.test_client().post("/api/guide/stop").status_code, 401)

    def test_deleting_band_data_takes_the_buzz_too(self):
        self.guide(0)
        r = self.ann.post("/api/me/band-data/delete", json={"confirm": "DELETE"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["deleted"]["band_buzzes"], 1)
        self.assertIsNone(db.session.get(band_api.BandBuzz, db.session.execute(
            db.select(User.id).filter_by(username="ann")).scalar_one()))


if __name__ == "__main__":
    unittest.main()
