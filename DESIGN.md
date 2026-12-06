# StepQuest design system (owner: B)

How StepQuest looks, and where every page lives.

StepQuest is **8-bit** all the way through. The team tried a modern "blend" (Inter, rounded cards,
Lucide icons) and went back to the pixel look; the new layout from that redesign stayed, redrawn
in pixel style: the five-place navigation, the map's controls, legend and pin badges, and the
route card you can pull up.

- **Fonts**: Press Start 2P for headings, buttons and labels; VT323 for reading text
  (`static/vendor/fonts`).
- **Shapes**: square corners, a 4px ink outline (`--px-edge`), hard shadows with no blur
  (`--px-drop`). Buttons have a light top-left and a dark bottom-right edge, like a game button.
- **Icons**: pixelarticons (`static/vendor/pixelarticons`), one family everywhere.
- **Art**: the coin, chests, the explorer, the landscape and trophies are pixel sprites.
- **Where**: `pixel.css` (tokens, sprites), `app.css` (pages), `design.css` (the navigation and
  map pieces). New styles use the `--px-*` tokens only.

## Colours and what they mean

| Token | Hex | Means |
|---|---|---|
| `--px-green` | #17332d | brand, navigation bars, headings |
| `--px-gold` | #f2a93b | the main action, rewards, the place you are in, Hide a treasure |
| `--px-paper` | #fffcf2 | dialogue boxes and cards |
| `--px-bg` | #f1ede0 | page background |
| `--px-purple` | #6b4fc8 | rare (a bounty or a player prize) |
| `--px-blue` | #2f6f9f | you, map information |
| `--px-good` / `--px-bad` | #2d7756 / #b3412e | done / a problem |

Never colour alone: every pin, badge and state also has a word or its own icon.
`tests/test_design.py` checks the text colours against WCAG AA (4.5:1).

## Navigation: five places

Laptop: the five in the green top bar (the one you are in is a gold block), the open section's
pages as tabs under it, "Hide a treasure" (gold) and the bell on the right. Phone: the five at the bottom, always labelled; More opens as a
box; a gold "Hide treasure" button floats above the bar (not on the map, where it is in the
map's own controls, and not in Eyes-free mode).

| Feature | Place | Path |
|---|---|---|
| Map | Explore | `/` |
| Home (welcome dashboard) | Explore | `/welcome` |
| Heat map | Explore | `/heatmap` |
| Hunts | Hunts | `/hunts` |
| Riddles | Hunts | `/riddles` |
| Wandering treasure | Hunts | `/wanderer` |
| Community | Community | `/community` |
| Travelers | Community | `/travelers` |
| Leaderboard | Community | `/leaderboard` |
| My trails | My Quest | `/trails` |
| Territory | My Quest | `/territory` |
| Health | My Quest | `/health` |
| Weekly report | My Quest | `/report` |
| Collection | My Quest | `/collection` |
| Hide a treasure | More → Create (also the gold button) | `/upload` |
| Ghost race | More → Play | `/ghost` |
| Team treasures | More → Play | `/team` |
| Treasure boxes | More → Play | `/box` |
| Shop | More → Inventory & shop | `/shop` |
| Eyes-free mode | More → Accessibility | `/eyes-free` |
| Account | More → Account (also the square "you" button) | `/login` |
| Notifications | the bell, top right | (panel) |

`tests/test_topbar_menu.py` checks that every page is in its place and lights it up.

## The map

- The map fills the screen. Top right, a stack of pixel buttons: where am I, map style
  (Satellite, Standard, Adventure), what the pins mean (the legend), Hide a treasure, then zoom.
- Pins: the pixel chest plus a small square badge with its own icon: gold coin = to find, purple
  gift with a blinking sparkle = rare (a bounty or a player prize), green tick = found by you.
  You: a blue pixel square under the explorer.
- The route card is a bottom sheet with three heights: drag or tap its handle. Small shows the
  distance and the hot-and-cold line; half adds the actions; full is the old "More".
- Fixed: a treasure with no photo shows a designed "No photo yet" card; a failed crossing lookup
  says so in plain words with "Try again" (the reason goes to the server log); the browser's raw
  location error is replaced by plain words.

## What is next

The Hunts page as a mission select (featured hunt, filters, difficulty badges), then Profile and
Collection with levels and rarity, all in the same 8-bit style.
