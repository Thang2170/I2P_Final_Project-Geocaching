"""Every HTML page loads, uses the shared look, and links to the other pages."""

import unittest
from unittest.mock import patch

from app import create_app


class TestPages(unittest.TestCase):
    def setUp(self):
        # B: a throwaway test app, not the real one (that used your real database and the live weather)
        self.client = create_app("sqlite:///:memory:").test_client()

    def get_page(self, path):
        r = self.client.get(path)
        self.assertEqual(r.status_code, 200, path)
        return r.get_data(as_text=True)

    def test_pages_use_shared_style_and_top_bar(self):
        with patch("app.current_user", return_value=object()):  # "/" needs a login
            for path in ["/", "/upload"]:  # (B: logged out, /login is the title screen: logo only)
                html = self.get_page(path)
                self.assertIn("css/app.css", html, path)
                self.assertIn('href="/upload"', html, path)  # top bar links
                self.assertIn('href="/login"', html, path)

    def test_current_page_is_highlighted(self):
        html = self.get_page("/upload")
        # B: Hide a treasure lives in More: More lights up, and the page is marked current there
        self.assertIn('more__button is-active', html)
        self.assertIn('href="/upload" role="menuitem" class="more__link more__link--reward" aria-current="page"', html)
        self.assertIn('href="/login" role="menuitem" class="more__link" >', html)

    def test_map_has_info_board_and_satellite_first(self):
        with patch("app.current_user", return_value=object()):
            html = self.get_page("/")
        self.assertIn('id="board"', html)            # slide-in info board
        self.assertIn("World_Imagery", html)          # satellite is the base map
        self.assertIn("World_Transportation", html)   # street names on top
        # B: the design system's map-style button: Satellite (the default), Standard, Adventure
        self.assertIn('data-style="standard"', html)
        self.assertIn("tile.openstreetmap.org", html)

    def test_welcome_page_loads_without_login(self):
        html = self.get_page("/welcome")
        self.assertIn("css/styles.css", html)

    def test_stylesheets_are_served(self):
        for path in ["/static/css/app.css", "/static/css/styles.css"]:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            r.close()  # free the open file (Windows warns otherwise)


if __name__ == "__main__":
    unittest.main()
