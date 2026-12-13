import unittest

import pixel_art
from pixel_art import (OUTPUT, PALETTE, SPRITE_DIR, SPRITES, build_css, build_svgs, check_sprite,
                        read_colours, sprite_css, sprite_svg)
from tests import PROJECT_ROOT


class TestPictures(unittest.TestCase):
    def test_every_picture_is_well_drawn(self):
        # Same-width rows, same-size frames, only colours from PALETTE
        for name, frames in SPRITES.items():
            with self.subTest(sprite=name):
                width, height = check_sprite(name, frames)
                self.assertGreater(width, 0)
                self.assertGreater(height, 0)

    def test_every_colour_is_a_palette_variable(self):
        colours = read_colours((pixel_art.COLOURS_FROM).read_text(encoding="utf-8"))
        for letter, variable in PALETTE.items():
            with self.subTest(letter=letter):
                self.assertTrue(variable.startswith("--px-"))
                self.assertIn(variable, colours)   # pixel.css must define it, or the SVG has no colour

    def test_broken_pictures_are_caught(self):
        with self.assertRaises(ValueError):
            check_sprite("uneven", [["oo", "ooo"]])
        with self.assertRaises(ValueError):
            check_sprite("unknown colour", [["oZ"]])
        with self.assertRaises(ValueError):
            check_sprite("frames differ", [["oo"], ["oo", "oo"]])
        with self.assertRaises(ValueError):
            check_sprite("no frames", [])


class TestCss(unittest.TestCase):
    def test_colours_are_read_from_pixel_css(self):
        self.assertEqual(read_colours("  --px-ink: #14231f;  /* outline */\n  --px-gold:#f2a93b;"),
                         {"--px-ink": "#14231f", "--px-gold": "#f2a93b"})

    def test_same_colour_neighbours_become_one_rectangle(self):
        svg = sprite_svg([["oo.g"]], {"--px-ink": "#111111", "--px-gold": "#222222"})
        self.assertIn('<rect x="0" y="0" width="2" height="1" fill="#111111"/>', svg)
        self.assertIn('<rect x="3" y="0" width="1" height="1" fill="#222222"/>', svg)
        self.assertEqual(svg.count("<rect"), 2)          # "." stays see-through
        self.assertIn('shape-rendering="crispEdges"', svg)

    def test_frames_sit_side_by_side(self):
        svg = sprite_svg([["o"], ["g"]], {"--px-ink": "#111111", "--px-gold": "#222222"})
        self.assertIn('viewBox="0 0 2 1"', svg)
        self.assertIn('<rect x="1" y="0" width="1" height="1" fill="#222222"/>', svg)

    def test_no_more_box_shadow_pixels(self):
        # B: one shadow per pixel made sprites.css 171 KB on every page; now it only points at pictures
        css = build_css()
        self.assertNotIn("box-shadow", css)
        self.assertLess(len(css.encode()), 20_000)
        self.assertIn('url("../sprites/explorer.svg")', css)

    def test_size_comes_from_the_picture(self):
        css = sprite_css("tiny", [["ooo", "ooo"]])
        self.assertIn(f"width: {3 * pixel_art.PIXEL}px; height: {2 * pixel_art.PIXEL}px", css)

    def test_frames_become_an_animation_that_respects_less_motion(self):
        css = sprite_css("explorer", SPRITES["explorer"])
        self.assertIn("@keyframes sprite-explorer", css)
        self.assertIn("prefers-reduced-motion: reduce", css)
        self.assertNotIn("@keyframes", sprite_css("flag", SPRITES["flag"]))
        self.assertIn("steps(2)", sprite_css("explorer", SPRITES["explorer"]))   # one jump per frame

    def test_saved_css_matches_the_pictures(self):
        # If this fails, someone changed a picture but forgot:  python pixel_art.py
        self.assertEqual(OUTPUT.read_text(encoding="utf-8"), build_css())

    def test_saved_pictures_match_the_pictures(self):
        # Same here: a changed picture needs  python pixel_art.py
        svgs = build_svgs()
        self.assertEqual(sorted(p.name for p in SPRITE_DIR.glob("*.svg")), sorted(svgs))
        for file_name, text in svgs.items():
            with self.subTest(file_name):
                self.assertEqual((SPRITE_DIR / file_name).read_text(encoding="utf-8"), text)


class TestPagesUseTheSprites(unittest.TestCase):
    def read(self, name):
        with open(f"{PROJECT_ROOT}/templates/{name}", encoding="utf-8") as f:
            return f.read()

    def test_every_page_loads_sprites_css(self):
        self.assertIn("css/sprites.css", self.read("_head.html"))
        self.assertIn("css/sprites.css", self.read("index.html"))

    def test_admin_tiles_have_art(self):
        html = self.read("admin.html")
        for sprite in ("explorer", "signal", "chest-open", "map", "coin-spin", "flag"):
            self.assertIn(f"sprite--{sprite} tile__art", html)

    def test_shop_items_have_art(self):
        html = self.read("shop.html")
        for sprite in ("bubble-tea", "coffee", "badge", "gold-pin"):
            self.assertIn(f'"{sprite}"', html)


class TestIcons(unittest.TestCase):
    """A: the small interface icons that replace emoji."""

    def test_icons_are_small_and_sharp(self):
        self.assertIn("icon-flame", pixel_art.ICONS)
        for name in pixel_art.ICONS:
            with self.subTest(icon=name):
                width, height = check_sprite(name, SPRITES[name])
                self.assertLessEqual(max(width, height), 12)            # about 20 px on screen
                self.assertEqual(pixel_art.PIXEL_SIZE[name], pixel_art.SMALL_PIXEL)
                self.assertIn(f".sprite--{name} {{ width: {width * 2}px;", sprite_css(name, SPRITES[name]))

    def test_the_flame_flickers_but_not_for_less_motion(self):
        css = sprite_css("icon-flame", SPRITES["icon-flame"])
        self.assertIn("animation: sprite-icon-flame", css)
        self.assertIn("prefers-reduced-motion", css)

    def test_every_weather_icon_exists(self):
        from weather import WEATHER_ICONS
        for icon in WEATHER_ICONS.values():
            self.assertIn(f"icon-{icon}", SPRITES)


if __name__ == "__main__":
    unittest.main()
