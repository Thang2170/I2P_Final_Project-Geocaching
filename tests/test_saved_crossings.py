"""B: crossings saved inside StepQuest (saved_crossings.py, save_crossings.py, crossings_data.py).

A route inside a saved area uses them with no outside request, so the warnings work even when the
free Overpass servers are busy or refuse the live site. Nothing here calls a real server.
"""

import os
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from flask import Flask

import crossings_data
import route_api
import save_crossings
from crossings import CrossingError
from route_api import route_api as route_blueprint
from saved_crossings import NTHU_AREA, area_for, check_area, covers, merge, render

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AREA = (24.790, 120.990, 24.800, 121.000)
PATH = [[24.7950, 120.9950], [24.7960, 120.9950]]          # a short walk north, inside AREA
ON = {"id": 11, "lat": 24.79550, "lon": 120.99500, "kind": "zebra crossing"}    # on the route
OFF = {"id": 12, "lat": 24.79550, "lon": 120.99800, "kind": "street crossing"}  # 300 m east


class RulesTest(unittest.TestCase):
    def test_covers(self):
        self.assertTrue(covers(AREA, (24.791, 120.991, 24.799, 120.999)))
        self.assertFalse(covers(AREA, (24.789, 120.991, 24.799, 120.999)))  # sticks out south
        self.assertEqual(area_for([AREA], (24.791, 120.991, 24.792, 120.992)), AREA)
        self.assertIsNone(area_for([], (24.791, 120.991, 24.792, 120.992)))

    def test_the_default_area_is_nthu(self):
        self.assertTrue(covers(NTHU_AREA, (24.7925, 120.9935, 24.7975, 120.9975)))  # the campus middle

    def test_check_area(self):
        self.assertEqual(check_area(["24.79", "120.99", "24.80", "121.00"]), (24.79, 120.99, 24.80, 121.0))
        for bad in (["1", "2", "3"], ["a", "b", "c", "d"], ["24.80", "120.99", "24.79", "121.00"],
                    ["24.0", "120.0", "25.0", "121.0"]):  # too few, words, upside down, too big
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_area(bad)

    def test_merge_replaces_the_area_and_keeps_the_rest(self):
        far = {"id": 99, "lat": 25.0, "lon": 121.5, "kind": "street crossing"}  # saved earlier, elsewhere
        old_here = {"id": 50, "lat": 24.795, "lon": 120.996, "kind": "street crossing"}  # gone from OSM now
        areas, saved = merge([(25.0, 121.4, 25.1, 121.6)], [far, old_here], AREA, [OFF, ON])
        self.assertEqual([c["id"] for c in saved], [11, 12, 99])
        self.assertEqual(areas, [list(AREA), [25.0, 121.4, 25.1, 121.6]])
        again = merge(areas, saved, AREA, [ON, OFF])  # same download twice: nothing changes
        self.assertEqual(again, (areas, saved))

    def test_render_is_python_that_reads_back(self):
        text = render([list(AREA)], [ON, OFF], datetime(2026, 12, 6, 1, 2, tzinfo=timezone.utc))
        space = {}
        exec(compile(text, "crossings_data.py", "exec"), space)  # the file the app imports
        self.assertEqual(space["AREAS"], [AREA])
        self.assertEqual(space["CROSSINGS"], [ON, OFF])
        self.assertEqual(space["SAVED_AT"], "2026-12-06 01:02 UTC")
        self.assertIn("OpenStreetMap contributors", text)  # the data's licence

    def test_the_shipped_file_is_valid(self):
        for area in crossings_data.AREAS:
            self.assertEqual(len(area), 4)
        for c in crossings_data.CROSSINGS:
            self.assertEqual(set(c), {"id", "lat", "lon", "kind"})


class ApiTest(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__, root_path=PROJECT_ROOT)
        app.register_blueprint(route_blueprint)
        self.client = app.test_client()
        route_api._crossing_cache.clear()
        route_api._overpass_down_until = 0.0
        self.addCleanup(route_api._crossing_cache.clear)

    def test_a_route_in_a_saved_area_never_asks_overpass(self):
        with patch.object(crossings_data, "AREAS", [AREA]), patch.object(crossings_data, "CROSSINGS", [ON, OFF]), \
                patch("crossings.requests.post") as post:
            data = self.client.post("/api/crossings", json={"path": PATH}).get_json()
        post.assert_not_called()
        self.assertEqual((data["source"], [c["id"] for c in data["crossings"]]), ("saved", [11]))
        self.assertNotIn("warning", data)

    def test_a_route_outside_still_asks_overpass(self):
        with patch.object(crossings_data, "AREAS", [(25.0, 121.4, 25.1, 121.6)]), \
                patch("crossings.requests.post", side_effect=__import__("requests").ConnectionError()) as post:
            data = self.client.post("/api/crossings", json={"path": PATH}).get_json()
        self.assertTrue(post.called)
        self.assertEqual(data["source"], "unavailable")
        self.assertEqual(data["retry_in_s"], route_api.OVERPASS_PAUSE_S)


class ScriptTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.mkdtemp()
        self.file = os.path.join(folder, "crossings_data.py")
        patcher = patch.object(save_crossings, "DATA_FILE", self.file)
        patcher.start()
        self.addCleanup(patcher.stop)
        for name, value in (("AREAS", []), ("CROSSINGS", [])):
            p = patch.object(crossings_data, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.said = []

    def test_keeps_trying_until_a_server_answers(self):
        answers = [CrossingError("busy"), CrossingError("busy"), [ON, OFF]]
        waits = []
        with patch("save_crossings.fetch_box", side_effect=answers):
            found = save_crossings.download(AREA, tries=5, wait_s=7, sleep=waits.append, say=self.said.append)
        self.assertEqual(found, [ON, OFF])
        self.assertEqual(waits, [7, 7])

    def test_gives_up_after_the_last_try(self):
        with patch("save_crossings.fetch_box", side_effect=CrossingError("busy")), \
                self.assertRaises(CrossingError):
            save_crossings.download(AREA, tries=3, wait_s=0, sleep=lambda s: None, say=self.said.append)

    def test_main_writes_the_file(self):
        with patch("save_crossings.download", return_value=[ON, OFF]):
            code = save_crossings.main(["24.79", "120.99", "24.80", "121.00"], say=self.said.append)
        self.assertEqual(code, 0)
        space = {}
        with open(self.file, encoding="utf-8") as f:
            exec(f.read(), space)
        self.assertEqual(space["CROSSINGS"], [ON, OFF])
        self.assertIn("Saved 2 crossings", self.said[-2])

    def test_main_stops_on_a_bad_area_or_no_server(self):
        self.assertEqual(save_crossings.main(["1", "2"], say=self.said.append), 2)
        with patch("save_crossings.download", side_effect=CrossingError("no Overpass server answered")):
            self.assertEqual(save_crossings.main([], say=self.said.append), 1)
        self.assertFalse(os.path.exists(self.file))  # nothing half-written


if __name__ == "__main__":
    unittest.main()


class AutoKeepTest(unittest.TestCase):
    """B: a route outside the saved areas keeps what Overpass found, for the next walk nearby."""

    def setUp(self):
        from app import create_app
        from models import db
        self.db = db
        self.app = create_app("sqlite:///:memory:")
        self.context = self.app.app_context()
        self.context.push()
        self.client = self.app.test_client()
        route_api._crossing_cache.clear()
        route_api._overpass_down_until = 0.0
        for name, value in (("AREAS", []), ("CROSSINGS", [])):  # no shipped data: outside everywhere
            p = patch.object(crossings_data, name, value)
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        route_api._crossing_cache.clear()
        route_api._overpass_down_until = 0.0
        self.db.session.remove()
        self.db.drop_all()
        self.db.engine.dispose()
        self.context.pop()

    def ask(self, path, answer):
        route_api._crossing_cache.clear()  # like a new server instance on Vercel
        route_api._overpass_down_until = 0.0
        with patch("crossings.requests.post", **answer) as post:
            data = self.client.post("/api/crossings", json={"path": path}).get_json()
        return data, post.call_count

    def overpass(self, *elements):
        import json as _json
        from unittest.mock import MagicMock
        response = MagicMock(status_code=200)
        response.json.return_value = {"elements": [{"type": "node", "id": e["id"], "lat": e["lat"],
                                                     "lon": e["lon"], "tags": {"crossing": "zebra"}}
                                                    for e in elements]}
        response.text = _json.dumps(response.json.return_value)
        return {"return_value": response}

    def test_the_second_walk_nearby_needs_no_outside_request(self):
        big = {**ON, "id": 12_345_678_901}  # OpenStreetMap ids are bigger than a database integer
        data, calls = self.ask(PATH, self.overpass(big, OFF))
        self.assertEqual((data["source"], calls), ("openstreetmap", 1))
        self.assertEqual([c["id"] for c in data["crossings"]], [12_345_678_901])
        # another route over the same crossing, starting further north: a different box, inside
        # the bigger area that was kept around the first one
        nearby = [[24.7952, 120.9950], [24.7990, 120.9950]]
        data, calls = self.ask(nearby, {"side_effect": AssertionError("must not ask Overpass")})
        self.assertEqual((data["source"], calls), ("saved", 0))
        self.assertEqual([c["id"] for c in data["crossings"]], [12_345_678_901])

    def test_far_away_still_asks(self):
        self.ask(PATH, self.overpass(ON))
        far = [[24.8300, 120.9950], [24.8310, 120.9950]]  # about 4 km north
        _, calls = self.ask(far, self.overpass())
        self.assertEqual(calls, 1)

    def test_an_old_area_is_asked_again_but_still_helps_when_overpass_fails(self):
        from datetime import timedelta
        from models import CrossingArea
        import requests as _requests
        self.ask(PATH, self.overpass(ON))
        for area in self.db.session.execute(self.db.select(CrossingArea)).scalars():
            area.saved_at = datetime.now(timezone.utc) - timedelta(days=40)
        self.db.session.commit()
        data, calls = self.ask(PATH, {"side_effect": _requests.ConnectionError()})
        self.assertGreaterEqual(calls, 1)                      # it tried to refresh
        self.assertEqual((data["source"], [c["id"] for c in data["crossings"]]), ("saved", [11]))
        self.assertNotIn("warning", data)                      # old crossings, no scary message

    def test_a_new_download_replaces_the_old_crossings(self):
        from models import CrossingArea, StoredCrossing
        self.ask(PATH, self.overpass(ON, OFF))
        self.assertEqual(self.db.session.query(StoredCrossing).count(), 2)
        # later the zebra crossing is removed from OpenStreetMap; a refresh of the area forgets it
        from crossing_store import remember
        from saved_crossings import grow
        from crossings import bounding_box
        remember(grow(bounding_box(PATH)), [OFF])
        self.assertEqual([r.osm_id for r in self.db.session.query(StoredCrossing)], ["12"])
        self.assertEqual(self.db.session.query(CrossingArea).count(), 1)  # the old area was replaced
