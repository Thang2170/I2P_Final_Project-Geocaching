"""B: the design system (static/css/design.css): colours that pass WCAG AA, every page uses it,
and the map's new pieces (control stack, legend, pin kinds, sheet heights, photo placeholder)."""

import os
import re
import unittest

from app import create_app

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def luminance(hex_colour):
    channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class ColourTest(unittest.TestCase):
    def setUp(self):
        css = _read("static", "css", "design.css")
        self.tokens = dict(re.findall(r"--(color-[\w-]+):\s*(#[0-9A-Fa-f]{6})", css))

    def c(self, name):
        return self.tokens[f"color-{name}"]

    def test_text_pairs_pass_aa(self):
        pairs = [  # (text, background): every pairing the pages use for words
            ("forest", "lime"), ("forest", "lime-hover"), ("ink", "orange"), ("ink", "warm-white"),
            ("ink-muted", "surface"), ("ink-muted", "warm-white"), ("forest", "forest-10"),
            ("orange-ink", "surface"), ("orange-ink", "orange-10"), ("purple-ink", "surface"),
            ("purple-ink", "purple-10"), ("sky-ink", "surface"), ("sky-ink", "sky-10"),
            ("success-ink", "surface"), ("error-ink", "surface"), ("surface", "forest"),
            ("surface", "purple-ink"), ("surface", "error-ink"), ("lime", "forest"),
        ]
        for text, background in pairs:
            with self.subTest(text=text, background=background):
                self.assertGreaterEqual(contrast(self.c(text), self.c(background)), 4.5)

    def test_lime_never_carries_white_text(self):
        self.assertLess(contrast("#FFFFFF", self.c("lime")), 3)  # why the rule exists
        css = _read("static", "css", "design.css")
        for block in re.findall(r"\{([^{}]*background: var\(--color-lime\)[^{}]*)\}", css):
            self.assertNotIn("color: #fff", block)


class EveryPageTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.client = self.app.test_client()
        self.client.post("/api/register", json={"username": "ann", "password": "secret1"})

    def test_the_design_system_is_on_every_page(self):
        for path in ("/", "/welcome", "/hunts", "/community", "/shop", "/upload", "/login", "/collection"):
            with self.subTest(path=path):
                html = self.client.get(path).get_data(as_text=True)
                self.assertIn("/static/css/design.css", html)
                self.assertIn('class="bottom-nav"', html)
        r = self.client.get("/static/vendor/fonts/InterVariable.woff2")
        self.assertEqual(r.status_code, 200)
        r.close()

    def test_map_pieces(self):
        html = self.client.get("/").get_data(as_text=True)
        for piece in ('id="ctlRecenter"', 'id="ctlLayers"', 'id="ctlLegend"', 'class="map-ctl map-ctl--hide"',
                      'id="legendPop"', 'data-style="adventure"', 'id="sheetHandle"', 'data-snap="half"',
                      'id="boardPhotoNone"', "function markPinKind", "map.zoomControl.setPosition"):
            self.assertIn(piece, html)
        # the browser's raw location message is never shown
        self.assertNotIn('"Location problem: " + err.message', html)
        self.assertIn("Location is off for StepQuest", html)


if __name__ == "__main__":
    unittest.main()
