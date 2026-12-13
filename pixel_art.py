"""StepQuest's pixel art, drawn as text and turned into CSS by Python (owner: A).

Every sprite is a small picture made of letters: one letter = one pixel,
"." = see-through. PALETTE says which colour each letter is. Python turns each
picture into a small SVG file in static/sprites/ (all its frames side by side) and
writes static/css/sprites.css, which only says how big each sprite is and where its
picture is. B: this used to be one CSS box-shadow per pixel (171 KB that every page
downloaded and phones had to paint); now a page downloads only the pictures it shows.

To change a picture: edit it below, then run

    python pixel_art.py

A sprite with more than one frame (the walking explorer, the spinning coin) gets a
CSS animation that jumps from frame to frame, like an old game.

Use a sprite in HTML like this:  <span class="sprite sprite--explorer"></span>
(pixel.css has the .sprite base rule.)
"""

import re
from pathlib import Path

PIXEL = 3  # each picture pixel is a 3 x 3 screen pixel box
SMALL_PIXEL = 2  # the little marks on map pins use 2 x 2 boxes (see PIXEL_SIZE)
OUTPUT = Path(__file__).parent / "static" / "css" / "sprites.css"
SPRITE_DIR = Path(__file__).parent / "static" / "sprites"   # one .svg per sprite
COLOURS_FROM = Path(__file__).parent / "static" / "css" / "pixel.css"

# One letter per colour. The colours themselves live in pixel.css (--px-...).
PALETTE = {
    "o": "--px-ink",          # outline
    "g": "--px-gold",
    "G": "--px-gold-light",
    "d": "--px-gold-dark",
    "l": "--px-leaf",
    "h": "--px-green",
    "R": "--px-grass-light",
    "w": "--px-wood",
    "W": "--px-wood-light",
    "b": "--px-wood-dark",
    "s": "--px-skin",
    "c": "--px-orange",
    "t": "--px-stone",
    "K": "--px-cloud-shade",
    "e": "--px-dirt",
    "a": "--px-water",
    "p": "--px-paper",
    "n": "--px-bad",
    "k": "--px-pink",         # A: sakura blossom
    "P": "--px-pink-dark",
}

# ------------------------------------------------------------------ the pictures

EXPLORER_TOP = [
    "......oooo......",
    ".....ollllo.....",
    "....ollllllo....",
    "..oooooooooooo..",
    "....osssssso....",
    "....osossoso....",
    "....osssssso....",
    ".....oooooo.....",
    "..wwoccccccoo...",
    "..wbocccccccos..",
    "..wbocccccco....",
    "..wwoggggggo....",
    "....ohhhhhho....",
]
EXPLORER_LEGS_APART = [
    "...ohho..ohho...",
    "...obbo..obbo...",
    "...oooo..oooo...",
]
EXPLORER_LEGS_TOGETHER = [
    ".....ohhhho.....",
    ".....obbbbo.....",
    ".....oooooo.....",
]

COIN_FULL = [
    "....oooo....",
    "..ooGGGGoo..",
    ".oGGggggddo.",
    ".oGgGggggdo.",
    "oGgGggggggdo",
    "oGgGggggggdo",
    "oGgggggggddo",
    "oGgggggggddo",
    ".oggggggddo.",
    ".odggggdddo.",
    "..ooddddoo..",
    "....oooo....",
]
COIN_TURNING = [
    "....oooo....",
    "...oGGdo....",
    "..oGgggddo..",
    "..oGgggddo..",
    "..oGgggddo..",
    "..oGgggddo..",
    "..oGgggddo..",
    "..oGgggddo..",
    "..oGgggddo..",
    "..oggggddo..",
    "...oddddo...",
    "....oooo....",
]
COIN_EDGE = [
    ".....oo.....",
    "....oGdo....",
    "....oGdo....",
    "....oGdo....",
    "....oGdo....",
    "....oGdo....",
    "....oGdo....",
    "....oGdo....",
    "....oGdo....",
    "....oGdo....",
    "....oGdo....",
    ".....oo.....",
]

def waterfall_frame(step, height=16, width=8):
    """A: one frame of the waterfall: rock on both sides, water in the middle with light
    streaks that sit one row lower in each frame, then a foamy pool. step = 0, 1, 2."""
    rows = []
    for y in range(height):
        water = "".join("p" if (x * 2 + y - step) % 5 == 0 else "a" for x in range(width))
        rows.append("ot" + water + "to")
    foam = "papa" if step % 2 == 0 else "apap"  # the splash at the bottom flickers
    rows.append("ot" + foam * 2 + "to")
    rows.append("pp" + foam[::-1] * 2 + "pp")
    return rows


SPRITES = {
    # name: list of frames (each frame is a list of rows)
    "explorer": [EXPLORER_TOP + EXPLORER_LEGS_APART, EXPLORER_TOP + EXPLORER_LEGS_TOGETHER],
    "coin-spin": [COIN_FULL, COIN_TURNING, COIN_EDGE, COIN_TURNING],
    "chest-open": [[
        "..oooooooooooo..",
        ".obbbbbbbbbbbbo.",
        ".owwwwwwwwwwwwo.",
        ".oGGGGGGGGGGGGo.",
        "oGgGgGGgGgGGgGgo",
        "oooooooooooooooo",
        "owwwwwwddwwwwwwo",
        "oWWWWWodGoWWWWWo",
        "owwwwwoddowwwwwo",
        "owwwwwwoowwwwwwo",
        "obbbbbbbbbbbbbbo",
        "oooooooooooooooo",
    ]],
    "flag": [[
        "oo..........",
        "obooooooooo.",
        "obocccccccco",
        "obocccGcccco",
        "obocccccccco",
        "obooooooooo.",
        "ob..........",
        "ob..........",
        "ob..........",
        "ob..........",
        "ob..........",
        "ob..........",
        "ob..........",
        "otto........",
        "oooo........",
    ]],
    "trophy": [[
        "..ooooooooo..",
        "..oGGgggddo..",
        "oooGgggggdooo",
        "o.oGgggggdo.o",
        "o.oGgggggdo.o",
        ".ooGgggggdoo.",
        "...oGgggdo...",
        "....oggdo....",
        ".....ogo.....",
        ".....odo.....",
        "...ooooooo...",
        "...owwwwwo...",
        "..ooooooooo..",
    ]],
    "badge": [[
        ".oo......oo.",
        ".oao....oao.",
        "..oao..oao..",
        "...oaooao...",
        "....oooo....",
        "..ooGGGgoo..",
        ".oGGggggddo.",
        ".oGggpgggdo.",
        ".oGgpppggdo.",
        ".oGggpgggdo.",
        ".oggggggddo.",
        "..ooddddoo..",
        "....oooo....",
    ]],
    "gold-pin": [[
        "...oooo...",
        ".ooGGGgoo.",
        ".oGGgggdo.",
        "oGGgooggdo",
        "oGgoppogdo",
        "oGgoppogdo",
        "oGgoooogdo",
        ".oggggddo.",
        ".oggggddo.",
        "..ogggdo..",
        "..oggddo..",
        "...oggo...",
        "....oo....",
    ]],
    "bubble-tea": [[
        "......o...",
        ".....o....",
        ".oooooooo.",
        "oppppppppo",
        ".oooooooo.",
        ".oeeeeeeo.",
        ".oeeeeeeo.",
        ".oeeeeeeo.",
        ".oebebbeo.",
        ".obebebbo.",
        "..obbbbo..",
        "..oooooo..",
    ]],
    "coffee": [[
        "...K..K.....",
        "....K..K....",
        ".oooooooo...",
        ".oppppppooo.",
        ".oppppppo.o.",
        ".owwwwwwo.o.",
        ".owwwwwwooo.",
        ".oppppppo...",
        "..oppppo....",
        "..oooooo....",
        "oooooooooo..",
    ]],
    "map": [[
        "oooooooooooooo",
        "oeneeoeeeeoeeo",
        "oeeeeoeeleoeeo",
        "oeeeeoelleoeeo",
        "oeeeeoeeeeoaao",
        "oeeaaoaaeeoaeo",
        "oeaaeoeeeeoeeo",
        "oeeeeoeeeeoeno",
        "oeeeeoeeeeoeeo",
        "oooooooooooooo",
    ]],
    "signal": [[
        ".........RR",
        ".........RR",
        ".........RR",
        "......RR.RR",
        "......RR.RR",
        "......RR.RR",
        "...RR.RR.RR",
        "...RR.RR.RR",
        "...RR.RR.RR",
        "RR.RR.RR.RR",
        "RR.RR.RR.RR",
        "RR.RR.RR.RR",
    ]],
    # Street-crossing warning sign (Feature 7), drawn on the map at each crossing
    "warning": [[
        ".....oo.....",
        "....oGGo....",
        "....oGGo....",
        "...oGGGGo...",
        "...oGooGo...",
        "..oGGooGGo..",
        "..oGGooGGo..",
        ".oGGGooGGGo.",
        ".oGGGGGGGGo.",
        "oGGGGooGGGGo",
        "oGGGGGGGGGGo",
        "oooooooooooo",
    ]],
    # Little marks that sit on a map pin (2 x 2 pixels each, see PIXEL_SIZE)
    "mark-verified": [[
        ".oooooo.",
        "ollllllo",
        "olllllpo",
        "ollllplo",
        "olplpllo",
        "ollplllo",
        "ollllllo",
        ".oooooo.",
    ]],
    "mark-collectible": [[
        "...oo...",
        "..oGgo..",
        ".oGggdo.",
        "oGgggddo",
        "oggggddo",
        ".oggddo.",
        "..oddo..",
        "...oo...",
    ]],

    # A: small interface icons (2 x 2 pixels each), in place of emoji like 🔥 ❄ 📊 🧭 ↻.
    # One style for all of them: dark outline, palette colours, about 10 pixels big.
    "icon-flame": [[            # a lit streak: two frames, so it flickers
        "....o.....",
        "...oco....",
        "...occo...",
        "..occgo.o.",
        ".occggooco",
        ".ocgGgcco.",
        "ocgGGGgcco",
        "ocgGGGGgco",
        ".ocgGGgco.",
        "..oooooo..",
    ], [
        ".....o....",
        "....oco...",
        "...occo...",
        ".o.ogcco..",
        "ocooggcco.",
        ".occgGgco.",
        "occgGGGgco",
        "ocgGGGGgco",
        ".ocgGGgco.",
        "..oooooo..",
    ]],
    "icon-campfire": [[         # no streak yet: cold crossed logs on a ring of stones, a wisp of smoke
        ".....K......",
        "......K.....",
        ".....K......",
        "............",
        "............",
        "..bW....Wb..",
        "....bWWb....",
        "....WbbW....",
        "..eWb..bWe..",
        ".eeeeeeeeee.",
    ]],
    "icon-snow": [[             # a streak freeze
        "....a....",
        ".a..a..a.",
        "..a.a.a..",
        "...aKa...",
        "aaaaKaaaa",
        "...aKa...",
        "..a.a.a..",
        ".a..a..a.",
        "....a....",
    ]],
    "icon-chart": [[            # the weekly report
        "......ooo",
        "......ogo",
        "...oooogo",
        "...oloogo",
        "ooooloogo",
        "oaooloogo",
        "oaooloogo",
        "oaooloogo",
        "ooooooooo",
    ]],
    "icon-compass": [[          # plan a trail
        "..oooooo..",
        ".oppnnppo.",
        "opppnnpppo",
        "opppnnpppo",
        "oppoGGoppo",
        "opppoopppo",
        "opppoopppo",
        ".oppooppo.",
        "..oooooo..",
    ]],
    "icon-refresh": [[          # a new route
        "...ooo...",
        ".oo...o.o",
        ".o.....oo",
        "o....oooo",
        "o........",
        "o.......o",
        ".o.....o.",
        "..ooooo..",
    ]],
    "icon-chevron": [[          # "More" (turned upside down for "Less")
        "...o...",
        "..ooo..",
        ".oo.oo.",
        "oo...oo",
    ]],
    "icon-coin": [[             # a reward
        "..oooo..",
        ".oGggdo.",
        "oGgGgddo",
        "oGgGggdo",
        "oGgGggdo",
        "oggggddo",
        ".oddddo.",
        "..oooo..",
    ]],
    "icon-leaf": [[             # a calm walk
        "......ooo",
        "....ooRRo",
        "...oRRRlo",
        "..oRRRllo",
        ".oRRRlllo",
        ".oRllllo.",
        ".olllloo.",
        "o.oooo...",
        "o........",
    ]],
    "icon-star": [[             # top rated
        "....o....",
        "...ogo...",
        "...ogo...",
        "oooGggooo",
        "oGGggggdo",
        ".oGgggdo.",
        "..oggdo..",
        ".odo.odo.",
        ".oo...oo.",
    ]],
    # Weather (weather.py says which one: "icon" in its choice)
    "icon-sun": [[
        "....g....",
        ".g.....g.",
        "...ooo...",
        "..oGGgo..",
        "g.oGggo.g",
        "..oggdo..",
        "...ooo...",
        ".g.....g.",
        "....g....",
    ]],
    "icon-sun-cloud": [[
        ".g..g......",
        "..ooo......",
        "goGGgo.....",
        ".oGgoooo...",
        ".ogoppppo..",
        "..oppppppo.",
        ".oppppppppo",
        ".oKKKKKKKKo",
        "..oooooooo.",
    ]],
    "icon-cloud": [[
        "...oooo...",
        "..oppppoo.",
        ".opppppppo",
        "oppppppppo",
        "opppppKKpo",
        "oKKKKKKKKo",
        ".oooooooo.",
    ]],
    "icon-rain": [[
        "...oooo...",
        "..oppppoo.",
        ".opppppppo",
        "oppppppppo",
        "oKKKKKKKKo",
        ".oooooooo.",
        "..........",
        ".a..a..a..",
        "a..a..a...",
    ]],
    "icon-storm": [[
        "...oooo...",
        "..oKKKKoo.",
        ".oKKKKKKKo",
        "oKKKKKKKKo",
        "otttttttto",
        ".oooooooo.",
        "....gg....",
        "...gg.....",
        "....g.....",
    ]],
    "icon-wind": [[
        "......oo..",
        "oooooo..o.",
        ".......o..",
        "ooooooo...",
        "..........",
        "oooooooo..",
        "........o.",
    ]],

    # ---- A: creatures and scenery for the random backgrounds (scenery.py places them)
    "butterfly": [[             # wings open, then closed: it flutters
        "cc.....cc",
        "cgc...cgc",
        "cccoooccc",
        ".cc.o.cc.",
        "..c.o.c..",
    ], [
        "..c...c..",
        "..cc.cc..",
        "...coc...",
        "...coc...",
        "....o....",
    ]],
    "bird": [[                  # wings up, then down
        "o......o",
        ".o....o.",
        "..oooo..",
        "...oooc.",
    ], [
        "........",
        "...oooc.",
        "..oooo..",
        ".o....o.",
    ]],
    "cat": [[                   # a cat asleep: its back rises and falls
        "..............",
        "o.o...........",
        "ooo..oooooo...",
        "otoooottttoo..",
        "ottttttttttto.",
        "ottttttttttbbo",
        "oooooooooooooo",
    ], [
        "..............",
        "o.o..oooooo...",
        "ooo.ottttttoo.",
        "otoottttttttto",
        "ottttttttttto.",
        "ottttttttttbbo",
        "oooooooooooooo",
    ]],
    "dog": [[                   # wagging its tail
        ".oo.......o.",
        "obwo......wo",
        "owowooooooo.",
        "owwwwwwwwwo.",
        ".oowwwwwwwo.",
        "..owwwwwwwo.",
        "..owo..owo..",
        "..ooo..ooo..",
    ], [
        ".oo.........",
        "obwo........",
        "owowooooooo.",
        "owwwwwwwwwoo",
        ".oowwwwwwwow",
        "..owwwwwwwo.",
        "..owo..owo..",
        "..ooo..ooo..",
    ]],
    "pine": [[                  # the top sways in the wind
        ".....o.....",
        "....olo....",
        "...ollho...",
        "..ollllho..",
        "...olllo...",
        "..ollllho..",
        ".olllllllo.",
        "...ollho...",
        "..olllllo..",
        ".ollllllho.",
        "olllllllllo",
        "ooooobooooo",
        "....obo....",
        "....obo....",
        "...ooooo...",
    ], [
        "......o....",
        ".....olo...",
        "....ollho..",
        "...ollllho.",
        "...olllo...",
        "..ollllho..",
        ".olllllllo.",
        "...ollho...",
        "..olllllo..",
        ".ollllllho.",
        "olllllllllo",
        "ooooobooooo",
        "....obo....",
        "....obo....",
        "...ooooo...",
    ]],
    "sakura": [[                # cherry blossom: the crown sways
        "...oooooo.....",
        ".ookkkPkkoo...",
        "okkPkkkkkkPo..",
        "okkkkkkPkkkko.",
        ".okkPkkkkPkko.",
        "..ookkkkkkoo..",
        "....oobbo.....",
        ".....obo......",
        ".....obbo.....",
        ".....obo......",
        "....obbbo.....",
        "...ooooooo....",
    ], [
        "....oooooo....",
        "..ookkkPkkoo..",
        ".okkPkkkkkkPo.",
        ".okkkkkkPkkkko",
        "..okkPkkkkPkko",
        "...ookkkkkkoo.",
        "....oobbo.....",
        ".....obo......",
        ".....obbo.....",
        ".....obo......",
        "....obbbo.....",
        "...ooooooo....",
    ]],
    "waterfall": [waterfall_frame(0), waterfall_frame(1), waterfall_frame(2)],
    "rock": [[
        "..oooo..",
        ".otttto.",
        "otKtttto",
        "otttttto",
        "oooooooo",
    ]],
    "flowers": [[
        ".n....g.",
        "nGn..gGg",
        ".n....g.",
        ".l..l.l.",
        ".l.l..l.",
    ]],
    "petal": [[                 # falls from the sakura trees
        ".k.",
        "kPk",
        ".k.",
    ]],
    "leaf": [[                  # falls in the meadow and the pine forest
        ".R.",
        "RlR",
        ".l.",
    ]],
}

# A: every "icon-" sprite above is small (2 x 2 pixels), like the pin marks
ICONS = [name for name in SPRITES if name.startswith("icon-")]

FRAME_TIME_S = {"explorer": 0.6, "coin-spin": 0.8, "icon-flame": 0.5,
                # A: the scenery moves slowly, the creatures a bit faster
                "butterfly": 0.4, "bird": 0.5, "cat": 2.4, "dog": 0.5, "pine": 2.0,
                "sakura": 2.4, "waterfall": 0.45}  # one whole animation loop
PIXEL_SIZE = {"mark-verified": SMALL_PIXEL, "mark-collectible": SMALL_PIXEL, "warning": SMALL_PIXEL}  # the rest use PIXEL
PIXEL_SIZE.update({name: SMALL_PIXEL for name in ICONS})


# ------------------------------------------------------------------ picture -> CSS


def check_sprite(name, frames):
    """Raise ValueError if a picture is broken: uneven rows, frames of different
    sizes, or a letter that is not in PALETTE."""
    if not frames:
        raise ValueError(f"{name}: no frames")
    width, height = len(frames[0][0]), len(frames[0])
    for number, rows in enumerate(frames, start=1):
        if len(rows) != height:
            raise ValueError(f"{name} frame {number}: {len(rows)} rows, expected {height}")
        for y, row in enumerate(rows):
            if len(row) != width:
                raise ValueError(f"{name} frame {number} row {y}: {len(row)} wide, expected {width}")
            for letter in row:
                if letter != "." and letter not in PALETTE:
                    raise ValueError(f"{name} frame {number} row {y}: unknown colour letter {letter!r}")
    return width, height


def read_colours(css_text):
    """The hex value of every --px-... colour in pixel.css, e.g. {"--px-ink": "#14231f"}.
    pixel.css stays the one place the colours are written down."""
    return dict(re.findall(r"(--px-[a-z-]+):\s*(#[0-9a-fA-F]{3,8})\s*;", css_text))


def sprite_svg(frames, colours):
    """One SVG picture with every frame side by side, left to right. Neighbouring
    pixels of the same colour in a row become one rectangle, so the file stays small."""
    width, height = len(frames[0][0]), len(frames[0])
    rects = []
    for number, rows in enumerate(frames):
        for y, row in enumerate(rows):
            x = 0
            while x < width:
                letter = row[x]
                run = 1
                while x + run < width and row[x + run] == letter:
                    run += 1
                if letter != ".":
                    rects.append(f'<rect x="{number * width + x}" y="{y}" width="{run}" height="1" '
                                 f'fill="{colours[PALETTE[letter]]}"/>')
                x += run
    total = width * len(frames)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {height}" '
            f'width="{total}" height="{height}" shape-rendering="crispEdges">'
            + "".join(rects) + "</svg>\n")


def sprite_css(name, frames):
    """The CSS for one sprite: its size, its picture, and (if it has more frames)
    an animation that slides the picture one frame at a time, like an old game."""
    width, height = check_sprite(name, frames)
    size = PIXEL_SIZE.get(name, PIXEL)  # most sprites use PIXEL; the little pin marks are smaller
    w, h = width * size, height * size
    css = [f".sprite--{name} {{ width: {w}px; height: {h}px; }}",
           f".sprite--{name}::before {{ left: 0; top: 0; width: {w}px; height: {h}px; "
           f'background: url("../sprites/{name}.svg") 0 0 / {w * len(frames)}px {h}px no-repeat;']
    if len(frames) == 1:
        css[-1] += " }"
        return "\n".join(css)

    seconds = FRAME_TIME_S.get(name, 0.6)
    css[-1] += f"\n  animation: sprite-{name} {seconds}s steps({len(frames)}) infinite; }}"
    css.append(f"@keyframes sprite-{name} {{ to {{ background-position: -{w * len(frames)}px 0; }} }}")
    # People who asked their computer for less motion get the first frame only
    css.append("@media (prefers-reduced-motion: reduce) {\n"
               f"  .sprite--{name}::before {{ animation: none; }}\n}}")
    return "\n".join(css)


def build_css():
    """The whole sprites.css file, as text."""
    parts = ["/* sprites.css: MADE BY pixel_art.py. Don't edit this file by hand:\n"
             "   change the picture in pixel_art.py and run  python pixel_art.py\n"
             "   The pictures themselves are in static/sprites/. */"]
    for name, frames in SPRITES.items():
        parts.append(sprite_css(name, frames))
    return "\n\n".join(parts) + "\n"


def build_svgs():
    """{file name: SVG text} for every sprite."""
    colours = read_colours(COLOURS_FROM.read_text(encoding="utf-8"))
    return {f"{name}.svg": sprite_svg(frames, colours) for name, frames in SPRITES.items()}


def main():
    OUTPUT.write_text(build_css(), encoding="utf-8")
    SPRITE_DIR.mkdir(exist_ok=True)
    svgs = build_svgs()
    for old in SPRITE_DIR.glob("*.svg"):   # a sprite that was removed loses its picture too
        if old.name not in svgs:
            old.unlink()
    for file_name, text in svgs.items():
        (SPRITE_DIR / file_name).write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {len(SPRITES)} sprites to {OUTPUT} and {SPRITE_DIR}")


if __name__ == "__main__":
    main()
