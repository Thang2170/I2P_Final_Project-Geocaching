"""B: every id is used once per page.

The top bar is on every page, so a page that reuses one of its ids takes over the wrong element:
Community's "Load more" button was id="more", the same as the top bar's More menu, so the feed
script hid the menu instead of its button.
"""

import re
import unittest
from collections import Counter

from app import create_app
from tests.test_topbar_menu import PLACES

PAGES = [path for paths in PLACES.values() for path in paths] + ["/posts/1"]


class UniqueIdsTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.client = self.app.test_client()
        self.client.post("/api/register", json={"username": "ann", "password": "secret1"})

    def test_no_page_uses_an_id_twice(self):
        for path in PAGES:
            response = self.client.get(path)
            if response.status_code != 200:
                continue
            html = response.get_data(as_text=True)
            # ids written in the HTML (not ones a script builds, and not Jinja/JS template text)
            ids = Counter(re.findall(r'<[a-zA-Z][^<>]*?\sid="([^"{}$]+)"', html))
            with self.subTest(path=path):
                self.assertEqual([name for name, n in ids.items() if n > 1], [])

    def test_load_more_is_not_the_more_menu(self):
        html = self.client.get("/community").get_data(as_text=True)
        self.assertIn('<button id="loadMore"', html)
        self.assertIn('document.getElementById("loadMore")', html)


if __name__ == "__main__":
    unittest.main()
