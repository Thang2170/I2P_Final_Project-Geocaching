"""B: the navigation has five places: Explore, Hunts, Community, My Quest and More (_topbar.html).

Every page of the app is in exactly one of them (DESIGN.md has the table), the open section shows
its pages as tabs, and phones get the same five at the bottom.
"""

import re
import unittest

from app import create_app

# every page, and the place it lives in
PLACES = {
    "Explore": ["/", "/welcome", "/heatmap"],
    "Hunts": ["/hunts", "/riddles", "/wanderer"],
    "Community": ["/community", "/travelers", "/leaderboard"],
    "My Quest": ["/trails", "/territory", "/health", "/report", "/collection"],
    "More": ["/upload", "/ghost", "/team", "/box", "/shop", "/eyes-free", "/login"],
}


class NavigationTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite:///:memory:")
        self.client = self.app.test_client()
        self.client.post("/api/register", json={"username": "ann", "password": "secret1"})

    def page(self, path):
        return self.client.get(path).get_data(as_text=True)

    def top(self, html):
        return html.split('<header class="topbar">', 1)[1].split("</header>", 1)[0]

    def test_five_places_top_and_bottom(self):
        html = self.page("/hunts")
        top = self.top(html)
        main = top.split('<nav class="nav"', 1)[1].split('<div class="more"', 1)[0]
        self.assertEqual(re.findall(r'href="([^"]+)"', main), ["/", "/hunts", "/community", "/trails"])
        self.assertIn('id="moreButton"', top)
        bottom = html.split('<nav class="bottom-nav"', 1)[1].split("</nav>", 1)[0]
        self.assertEqual(re.findall(r'href="([^"]+)"', bottom), ["/", "/hunts", "/community", "/trails"])
        self.assertIn(">\n    <span class=\"px-icon px-icon--grid\" aria-hidden=\"true\"></span>More", bottom)

    def test_every_page_is_reachable_and_lights_up_its_place(self):
        html = self.page("/")
        panel = html.split('id="morePanel"', 1)[1].split("</nav>", 1)[0]
        for href in PLACES["More"]:
            self.assertIn(f'href="{href}"', panel)
        labels = {"Explore": "Explore", "Hunts": "Hunts", "Community": "Community", "My Quest": "My Quest"}
        for place, pages in PLACES.items():
            for path in pages:
                html = self.page(path)
                with self.subTest(path=path):
                    if place == "More":
                        self.assertIn('more__button is-active', html)
                        self.assertIn(f'href="{path}" role="menuitem"', html)
                    else:
                        current = re.findall(r'class="nav__item" aria-current="page">\s*<span[^>]*></span>([^<]+)</a>', self.top(html))
                        self.assertEqual(current, [labels[place]])
                        # its section's tabs, with this page chosen
                        tabs = html.split('<nav class="subnav"', 1)[1].split("</nav>", 1)[0]
                        self.assertIn(f'<a href="{path}" aria-current="page">', tabs)

    def test_more_starts_closed_and_says_so(self):
        top = self.top(self.page("/"))
        self.assertIn('aria-controls="morePanel"', top)
        self.assertIn('aria-expanded="false"', top)
        self.assertIn('id="morePanel" role="menu" aria-label="More" hidden', top)

    def test_hide_a_treasure_is_always_one_tap_away(self):
        html = self.page("/hunts")
        self.assertIn('class="hide-btn" aria-label="Hide a treasure"', html)
        self.assertIn('<a href="/upload" class="fab">', html)
        for path in ("/upload", "/eyes-free", "/"):  # its own page, Eyes-free mode, and the map (its own button)
            self.assertNotIn('class="fab"', self.page(path))

    def test_phone_layout(self):
        # (Windows checkouts may have \r\n line ends: compare the text, not the line ends)
        css = self.client.get("/static/css/design.css").get_data(as_text=True).replace("\r\n", "\n")
        self.assertIn("@media (max-width: 1023px)", css)
        self.assertIn(".bottom-nav {\n    position: fixed;", css)
        self.assertIn("env(safe-area-inset-bottom)", css)

    def test_phones_get_one_hide_button_not_two(self):
        # B: below 1024px the floating button (or the map's own control) is the Hide button,
        # so the top bar's "+" goes; both shown made two gold buttons doing the same thing
        css = self.client.get("/static/css/design.css").get_data(as_text=True).replace("\r\n", "\n")
        phone = css.split("@media (max-width: 1023px) {", 1)[1].split("\n}", 1)[0]
        self.assertIn(".topbar .hide-btn { display: none; }", phone)

    def test_bottom_bar_labels_stay_on_one_line(self):
        # B: "My Quest" wrapped to two lines while the other four took one
        css = self.client.get("/static/css/design.css").get_data(as_text=True).replace("\r\n", "\n")
        item = css.split(".bottom-nav .nav__item {", 1)[1].split("}", 1)[0]
        self.assertIn("white-space: nowrap;", item)
        self.assertIn("@media (max-width: 1023px) {\n  .fab { display: inline-flex; }", css)

    def test_bottom_more_opens_the_panel_outside_the_top_bar(self):
        # B: on phones the top bar's nav is display: none (and under the scrim), so a panel left
        # inside it never shows: the bottom More moves it to <body>, the top More moves it back
        css = self.client.get("/static/css/design.css").get_data(as_text=True)
        self.assertIn(".topbar .nav, .topbar .hide-btn__label { display: none; }", css)
        html = self.page("/hunts")
        self.assertIn('const home = panel.parentElement;', html)
        self.assertIn('if (open) (button && button.id === "moreButtonBottom" ? document.body : home).append(panel);', html)


if __name__ == "__main__":
    unittest.main()
