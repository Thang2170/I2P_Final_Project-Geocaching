"""B: the map, icons, fonts and QR and 3D libraries come from StepQuest itself (static/vendor/).

They used to load from unpkg, jsDelivr and Google Fonts. When one of those was slow or blocked,
the map did not load, icons vanished and the pixel fonts fell back to plain ones.
"""

import glob
import os
import re
import unittest

from app import create_app

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(ROOT, "static", "vendor")
OUTSIDE = re.compile(r"https://(unpkg\.com|cdn\.jsdelivr\.net|fonts\.googleapis\.com|fonts\.gstatic\.com|cdnjs\.)")


def _files(*patterns):
    for pattern in patterns:
        yield from glob.glob(os.path.join(ROOT, pattern), recursive=True)


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class NothingFromOutsideTest(unittest.TestCase):
    def test_no_page_style_or_script_loads_a_library_from_another_site(self):
        found = []
        for path in _files("templates/**/*.html", "templates/**/*.js", "static/css/*.css", "static/js/*.js"):
            for match in OUTSIDE.finditer(_read(path)):
                found.append(f"{os.path.relpath(path, ROOT)}: {match.group(0)}")
        self.assertEqual(found, [])

    def test_every_vendor_file_a_page_asks_for_is_here(self):
        wanted = set()
        for path in _files("templates/**/*.html", "templates/**/*.js"):
            text = _read(path)
            wanted |= set(re.findall(r"/static/(vendor/[\w./-]+)", text))
            wanted |= set(re.findall(r"filename='(vendor/[\w./-]+)'", text))
        for path in _files("static/css/*.css"):
            wanted |= {"vendor/" + p for p in re.findall(r"\.\./vendor/([\w./-]+)", _read(path))}
        self.assertGreater(len(wanted), 30)
        missing = sorted(w for w in wanted if not os.path.isfile(os.path.join(ROOT, "static", w)))
        self.assertEqual(missing, [], "download the missing files (see static/vendor/README.md)")

    def test_pages_really_get_them(self):
        app = create_app("sqlite:///:memory:")
        client = app.test_client()
        client.post("/api/register", json={"username": "ann", "password": "secret1"})
        page = client.get("/").get_data(as_text=True)
        self.assertIn('/static/vendor/leaflet/leaflet.js', page)
        self.assertIn('/static/vendor/fonts/fonts.css', page)
        for url in ("/static/vendor/leaflet/leaflet.js", "/static/vendor/fonts/PressStart2P-Regular.ttf",
                    "/static/vendor/pixelarticons/map.svg", "/static/vendor/jsqr/jsQR.js"):
            r = client.get(url)
            self.assertEqual(r.status_code, 200, url)
            r.close()
        font = client.get("/static/vendor/fonts/VT323-Regular.ttf", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(font.headers.get("Content-Encoding"), "gzip")  # half the size
        font.close()


class VendorFilesTest(unittest.TestCase):
    def test_versions_and_licences(self):
        self.assertIn("Leaflet 1.9.4", _read(os.path.join(VENDOR, "leaflet", "leaflet.js"))[:200])
        for licence in ("leaflet/LICENSE", "pixelarticons/LICENSE", "jsqr/LICENSE",
                        "fonts/OFL-PressStart2P.txt", "fonts/OFL-VT323.txt"):
            self.assertTrue(os.path.isfile(os.path.join(VENDOR, licence)), licence)
        self.assertIn("| `leaflet/` | the map | 1.9.4 |", _read(os.path.join(VENDOR, "README.md")))

    def test_the_font_stylesheet_points_at_real_files(self):
        css = _read(os.path.join(VENDOR, "fonts", "fonts.css"))
        for name in re.findall(r'url\("([^"]+)"\)', css):
            self.assertTrue(os.path.isfile(os.path.join(VENDOR, "fonts", name)), name)
        self.assertIn('font-family: "Press Start 2P"', css)
        self.assertIn('font-family: "VT323"', css)

    def test_the_3d_viewer_is_the_real_library(self):
        path = os.path.join(VENDOR, "model-viewer", "model-viewer.min.js")
        self.assertTrue(os.path.isfile(path), "download it: see static/vendor/README.md")
        self.assertGreater(os.path.getsize(path), 100_000)
        self.assertIn("model-viewer", _read(path)[:5000] + _read(path)[-5000:])


if __name__ == "__main__":
    unittest.main()
