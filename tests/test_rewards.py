"""Gameplay rewards (owner: B): the GPS-aware find circle, the hider's share, player prizes,
the reward card's lines, hot and cold, and the title screen's live numbers.

Rules: location.find_radius_m, rewards.py, warmth.py, world.py, treasure_value.breakdown.
Endpoints: coin_api (claim), prize_api, world_api, app.py (/api/distance).
"""

import unittest
from datetime import datetime, timedelta, timezone

from app import create_app
from location import FOUND_RADIUS_M, MAX_FOUND_RADIUS_M, find_radius_m
from models import CoinTransaction, HiderReward, Notification, Prize, Treasure, TreasureRating, User, db
from rewards import (HIDER_DAILY_CAP, HIDER_SHARE, HIDER_SHARE_LOVED, PRIZE_POT_MAX, hider_share,
                     parse_prize, prize_note, prize_problem, reward_lines, reward_total)
from treasure_value import breakdown, coins_for
from warmth import feel, heat, trend
from world import stat_items

LAT, LON = 24.7960, 120.9950
NOW = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)


def metres_north(m):
    return LAT + m / 111_195  # about one metre of latitude


class TestFindCircle(unittest.TestCase):
    def test_a_good_fix_keeps_the_normal_circle(self):
        for accuracy in (None, "", "abc", 0, -5, 5, 20, float("nan"), float("inf")):
            with self.subTest(accuracy=accuracy):
                self.assertEqual(find_radius_m(accuracy), FOUND_RADIUS_M)

    def test_a_poor_fix_grows_the_circle_but_not_forever(self):
        self.assertEqual(find_radius_m(28), 28)
        self.assertEqual(find_radius_m("31.6"), 32)
        self.assertEqual(find_radius_m(500), MAX_FOUND_RADIUS_M)
        self.assertEqual(MAX_FOUND_RADIUS_M, 35)


class TestBreakdown(unittest.TestCase):
    def test_parts_add_up_to_what_coins_for_pays(self):
        cases = [
            (NOW - timedelta(days=1), []),                              # new: 10 + 0
            (NOW - timedelta(days=30), [NOW - timedelta(days=4)]),      # lonely: 10 + 8
            (NOW - timedelta(days=60), []),                             # very lonely: capped at 30
            (NOW - timedelta(days=9), [NOW - timedelta(hours=h) for h in range(1, 12)]),  # busy: floor 5
        ]
        for hidden, finds in cases:
            parts = breakdown(hidden, finds, NOW)
            self.assertEqual(parts["total"], coins_for(hidden, finds, NOW))
            self.assertEqual(parts["base"] + parts["waiting"] + parts["crowd"] + parts["limit"], parts["total"])
        lonely = breakdown(NOW - timedelta(days=30), [NOW - timedelta(days=4)], NOW)
        self.assertEqual((lonely["idle_days"], lonely["waiting"], lonely["total"]), (4, 8, 18))

    def test_reward_lines(self):
        parts = breakdown(NOW - timedelta(days=30), [NOW - timedelta(days=4)], NOW)
        lines = reward_lines(parts, [("alice", 20)])
        self.assertEqual([line["text"] for line in lines],
                         ["Treasure found", "Nobody found it for 4 days", "Prize from alice"])
        self.assertEqual(reward_total(lines), 38)
        one_day = reward_lines({**parts, "idle_days": 1, "waiting": 2, "total": 12})
        self.assertEqual(one_day[1]["text"], "Nobody found it for 1 day")
        busy = reward_lines(breakdown(NOW - timedelta(days=9), [NOW - timedelta(hours=h) for h in range(1, 12)], NOW))
        self.assertEqual([line["text"] for line in busy],
                         ["Treasure found", "Lots of players found it this week", "Lowest value"])
        self.assertEqual(reward_total(busy), 5)


class TestRewardRules(unittest.TestCase):
    def test_hider_share(self):
        self.assertEqual(hider_share(0), HIDER_SHARE)
        self.assertEqual(hider_share(0, 4.5, 2), HIDER_SHARE_LOVED)    # loved by enough players
        self.assertEqual(hider_share(0, 5.0, 1), HIDER_SHARE)          # one rating is not enough
        self.assertEqual(hider_share(0, 3.9, 9), HIDER_SHARE)
        self.assertEqual(hider_share(HIDER_DAILY_CAP - 1), 1)          # only up to the daily cap
        self.assertEqual(hider_share(HIDER_DAILY_CAP), 0)

    def test_prizes(self):
        self.assertEqual(parse_prize("10"), 10)
        for bad in (7, 0, -5, True, 10.0, "ten", None, [10]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_prize(bad)
        self.assertIsNone(prize_problem(10, 10, 0))
        self.assertIn("not enough", prize_problem(20, 19, 0))
        self.assertIn("up to 10 more", prize_problem(20, 99, PRIZE_POT_MAX - 10))
        self.assertIn("the most", prize_problem(5, 99, PRIZE_POT_MAX))
        self.assertEqual(prize_note(0), "")
        self.assertIn("+25", prize_note(25))


class TestWarmth(unittest.TestCase):
    def test_heat_words(self):
        self.assertEqual(heat(900)[0], "freezing")
        self.assertEqual(heat(250)[0], "cold")
        self.assertEqual(heat(120)[0], "warm")
        self.assertEqual(heat(30)[0], "hot")
        self.assertEqual(heat(19)[0], "there")
        self.assertEqual(heat(30, radius_m=32)[0], "there")  # a poor fix: the bigger circle counts

    def test_trend(self):
        self.assertIsNone(trend(None, 50))
        self.assertEqual(trend(60, 50), "warmer")
        self.assertEqual(trend(50, 60), "colder")
        self.assertEqual(trend(50, 48.5), "same")  # GPS wobble

    def test_words(self):
        self.assertEqual(feel(130, 118)["text"], "Warm, and warmer! 12 m closer.")
        self.assertEqual(feel(110, 118)["text"], "Warm, and colder... 8 m further away.")
        self.assertIn("Start walking", feel(None, 300)["text"])
        self.assertEqual(feel(40, 10)["heat"], "there")


class TestWorld(unittest.TestCase):
    def test_a_new_game_still_reads_well(self):
        self.assertEqual(stat_items(1, 1, 0, 0), [{"value": "1", "label": "treasure hidden"},
                                                  {"value": "1", "label": "explorer"}])

    def test_the_best_three(self):
        items = stat_items(12, 1200, 4321, 40)
        self.assertEqual([i["label"] for i in items],
                         ["treasures hidden", "coins in player prizes", "coins found so far"])
        self.assertEqual(items[2]["value"], "4,321")


class ApiCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.context = self.app.app_context()
        self.context.push()
        self.hider = self.client("hana")
        self.finder = self.client("finn")
        self.other = self.client("olga")
        r = self.hider.post("/api/treasures", json={"name": "Pond bench", "lat": LAT, "lon": LON})
        self.tid = r.get_json()["id"]

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def client(self, name):
        c = self.app.test_client()
        c.post("/api/register", json={"username": name, "password": "secret1"})
        return c

    def user(self, name):
        return db.session.execute(db.select(User).filter_by(username=name)).scalar_one()

    def give(self, name, coins):
        db.session.add(CoinTransaction(user_id=self.user(name).id, amount=coins, reason="test"))
        db.session.commit()

    def balance(self, client):
        return client.get("/api/coins").get_json()["balance"]

    def find(self, client, metres=0, accuracy=None, tid=None):
        body = {"lat": metres_north(metres), "lon": LON}
        if accuracy is not None:
            body["accuracy"] = accuracy
        return client.post(f"/api/treasures/{tid or self.tid}/claim", json=body)


class TestClaimApi(ApiCase):
    def test_a_poor_gps_fix_gets_a_bigger_circle(self):
        r = self.find(self.finder, metres=28)
        self.assertEqual(r.status_code, 400)
        self.assertIn("within 20 m", r.get_json()["error"])
        self.assertEqual(self.find(self.finder, metres=28, accuracy=30).status_code, 200)

    def test_never_more_than_35_m(self):
        r = self.find(self.finder, metres=40, accuracy=300)
        self.assertEqual(r.status_code, 400)
        self.assertIn("within 35 m", r.get_json()["error"])

    def test_the_reward_card_and_the_hiders_share(self):
        r = self.find(self.finder)
        self.assertEqual(r.status_code, 200)
        reward = r.get_json()["reward"]
        self.assertEqual(reward["lines"], [{"text": "Treasure found", "coins": 10}])
        self.assertEqual((reward["total"], reward["hider"], reward["hider_coins"]), (10, "hana", HIDER_SHARE))
        self.assertEqual(r.get_json()["coins_earned"], 10)
        self.assertEqual(self.balance(self.hider), HIDER_SHARE)
        # the hider's bell says who found it, and links to the treasure
        bell = self.hider.get("/api/notifications").get_json()
        self.assertEqual(bell["unseen"], 1)
        self.assertEqual(bell["items"][0]["text"], f'finn found your treasure "Pond bench": +{HIDER_SHARE} coins for you')
        self.assertEqual(bell["items"][0]["link"], f"/?treasure={self.tid}")

    def test_a_loved_treasure_pays_its_hider_more(self):
        for name in ("rae", "sol"):
            self.client(name)
            db.session.add(TreasureRating(treasure_id=self.tid, user_id=self.user(name).id, stars=5))
        db.session.commit()
        self.assertEqual(self.find(self.finder).get_json()["reward"]["hider_coins"], HIDER_SHARE_LOVED)

    def test_the_hiders_share_has_a_daily_cap(self):
        hana, olga = self.user("hana"), self.user("olga")
        for i in range(HIDER_DAILY_CAP // HIDER_SHARE):  # earlier finds today used up the cap
            db.session.add(HiderReward(hider_id=hana.id, finder_id=olga.id,
                                       treasure_id=self.make_treasure(f"x{i}"), coins=HIDER_SHARE))
        db.session.commit()
        r = self.find(self.finder)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["reward"]["hider_coins"], 0)
        self.assertEqual(db.session.query(Notification).count(), 0)  # nothing paid: no bell either

    def make_treasure(self, name):
        t = Treasure(name=name, lat=LAT + 0.01, lon=LON, created_by=self.user("hana").id)
        db.session.add(t)
        db.session.flush()
        return t.id

    def test_the_demo_treasure_has_no_hider(self):
        demo = Treasure(name="Built in", lat=LAT + 0.02, lon=LON)
        db.session.add(demo)
        db.session.commit()
        r = self.finder.post(f"/api/treasures/{demo.id}/claim", json={"lat": demo.lat, "lon": demo.lon})
        self.assertEqual(r.get_json()["reward"]["hider"], None)
        self.assertEqual(db.session.query(HiderReward).count(), 0)


class TestPrizeApi(ApiCase):
    def add(self, client, coins, tid=None):
        return client.post(f"/api/treasures/{tid or self.tid}/prize", json={"coins": coins})

    def test_logged_out_and_unknown(self):
        self.assertEqual(self.app.test_client().post(f"/api/treasures/{self.tid}/prize", json={"coins": 5}).status_code, 401)
        self.assertEqual(self.add(self.other, 5, tid=999).status_code, 404)
        self.assertEqual(self.other.get("/api/treasures/999/prize").status_code, 404)
        self.assertEqual(self.other.post(f"/api/treasures/{self.tid}/prize", data="x").status_code, 400)

    def test_you_need_the_coins(self):
        r = self.add(self.other, 10)
        self.assertEqual(r.status_code, 400)
        self.assertIn("not enough", r.get_json()["error"])
        self.assertEqual(self.add(self.other, 7).status_code, 400)

    def test_the_next_finder_wins_the_pot(self):
        self.give("olga", 40)
        r = self.add(self.other, 20)
        self.assertEqual(r.status_code, 201)
        self.assertEqual((r.get_json()["pot"], r.get_json()["balance"]), (20, 20))
        self.add(self.other, 10)
        # everyone sees the prize on the map
        t = next(t for t in self.app.test_client().get("/api/treasures").get_json() if t["id"] == self.tid)
        self.assertEqual(t["value"]["prize"], 30)
        self.assertIn("+30", t["value"]["prize_note"])
        r = self.find(self.finder)
        lines = r.get_json()["reward"]["lines"]
        self.assertEqual([l["text"] for l in lines], ["Treasure found", "Prize from olga", "Prize from olga"])
        self.assertEqual(r.get_json()["reward"]["total"], 40)
        self.assertEqual(self.balance(self.finder), 40)
        self.assertEqual(self.balance(self.other), 10)
        self.assertEqual(self.other.get(f"/api/treasures/{self.tid}/prize").get_json()["pot"], 0)
        # the second finder gets no prize: it was won
        self.give("olga", 0)
        self.assertEqual(self.find(self.client("pia")).get_json()["reward"]["total"], 10)

    def test_your_own_prize_waits_for_someone_else(self):
        self.give("finn", 10)
        self.add(self.finder, 10)
        r = self.find(self.finder)
        self.assertEqual(r.get_json()["reward"]["total"], 10)  # no prize from yourself
        self.assertEqual(db.session.execute(db.select(Prize)).scalar_one().won_by, None)

    def test_the_pot_has_a_limit(self):
        self.give("olga", 200)
        for _ in range(PRIZE_POT_MAX // 20):
            self.assertEqual(self.add(self.other, 20).status_code, 201)
        r = self.add(self.other, 5)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.other.get(f"/api/treasures/{self.tid}/prize").get_json()["choices"], [])


class TestDistanceAndWorld(ApiCase):
    def distance(self, metres, **extra):
        query = {"lat": metres_north(metres), "lon": LON, "treasure_id": self.tid, **extra}
        return self.finder.get("/api/distance", query_string=query).get_json()

    def test_hot_and_cold(self):
        data = self.distance(120, prev=135)
        self.assertEqual((data["feel"]["heat"], data["feel"]["trend"]), ("warm", "warmer"))
        self.assertFalse(data["found"])
        for prev in ("nan", "inf", "-5", "abc"):
            self.assertIsNone(self.distance(120, prev=prev)["feel"]["trend"])

    def test_the_circle_follows_the_gps(self):
        self.assertFalse(self.distance(28)["found"])
        data = self.distance(28, accuracy=30)
        self.assertTrue(data["found"])
        self.assertEqual(data["radius_m"], 30)

    def test_world_numbers(self):
        self.find(self.finder)
        items = self.app.test_client().get("/api/world").get_json()["items"]
        count = db.session.query(Treasure).count()  # ours, and the app's built-in demo treasure
        self.assertEqual(items[0], {"value": str(count), "label": "treasures hidden"})
        self.assertIn({"value": "10", "label": "coins found so far"}, items)


if __name__ == "__main__":
    unittest.main()
