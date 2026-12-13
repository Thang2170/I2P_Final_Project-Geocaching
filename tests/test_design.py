"""B: the 8-bit look (pixel.css, app.css, design.css): text colours pass WCAG AA, every page uses
the pixel fonts and the design file, nothing points to the old modern look, and the map's pieces
(control stack, legend, pin badges, the route card's heights, the photo placeholder) are there."""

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
        css = _read("static", "css", "pixel.css") + _read("static", "css", "design.css")
        self.c = {name: value for name, value in re.findall(r"--(px-[\w-]+):\s*(#[0-9A-Fa-f]{6})", css)}

    def test_text_pairs_pass_aa(self):
        pairs = [  # (text, background): the pairings the pages use for words
            ("px-ink", "px-paper"), ("px-ink", "px-bg"), ("px-ink", "px-gold"), ("px-ink", "px-gold-light"),
            ("px-paper", "px-green"), ("px-muted", "px-paper"), ("px-gold-dark", "px-paper"),
            ("px-paper", "px-purple"), ("px-paper", "px-blue"),
            ("px-good", "px-paper"), ("px-bad", "px-paper"),
        ]
        for text, background in pairs:
            with self.subTest(text=text, background=background):
                self.assertGreaterEqual(contrast(self.c[text], self.c[background]), 4.5)

    def test_icons_on_their_tiles_pass_3_to_1(self):
        # icons are not text: WCAG asks 3:1 (the More menu's reward icon is dark gold on light gold)
        self.assertGreaterEqual(contrast(self.c["px-gold-dark"], self.c["px-gold-light"]), 3)


class EveryPageTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.client = self.app.test_client()
        self.client.post("/api/register", json={"username": "ann", "password": "secret1"})

    def test_every_page_is_8_bit(self):
        for path in ("/", "/welcome", "/hunts", "/community", "/shop", "/upload", "/login", "/collection"):
            with self.subTest(path=path):
                html = self.client.get(path).get_data(as_text=True)
                self.assertIn("/static/css/pixel.css", html)
                self.assertIn("/static/css/design.css", html)
                self.assertIn('class="bottom-nav"', html)
                self.assertNotIn("InterVariable", html)
        design = _read("static", "css", "design.css")
        self.assertNotIn("lucide", design)
        self.assertEqual(re.findall(r"border-radius:(?!\s*0\b)[^;]+", design), [])  # square, like the game
        for name in re.findall(r'url\("\.\./vendor/pixelarticons/([\w-]+\.svg)"\)', design):
            with self.subTest(icon=name):
                self.assertTrue(os.path.exists(os.path.join(ROOT, "static", "vendor", "pixelarticons", name)))

    def test_map_pieces(self):
        html = self.client.get("/").get_data(as_text=True)
        for piece in ('id="ctlRecenter"', 'id="ctlLayers"', 'id="ctlLegend"', 'class="map-ctl map-ctl--hide"',
                      'id="legendPop"', 'data-style="adventure"', 'id="sheetHandle"', 'data-snap="half"',
                      'id="boardPhotoNone"', "function markPinKind", "map.zoomControl.setPosition"):
            self.assertIn(piece, html)
        self.assertNotIn('"Location problem: " + err.message', html)
        self.assertIn("Location is off for StepQuest", html)



class TapTargetTest(unittest.TestCase):
    """B: things you tap are at least 44 px tall (the audit found "Create a hunt" at 18 px)."""

    def test_open_and_close_toggles_are_big_enough(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "static", "css", "app.css"), encoding="utf-8") as f:
            rule = re.search(r"^summary \{([^}]*)\}", f.read(), re.M).group(1)
        size = float(re.search(r"font-size:\s*([\d.]+)px", rule).group(1))
        line = float(re.search(r"line-height:\s*([\d.]+);", rule).group(1))
        pad = float(re.search(r"padding:\s*([\d.]+)px", rule).group(1))
        self.assertGreaterEqual(size * line + 2 * pad, 44)

if __name__ == "__main__":
    unittest.main()
