# StepQuest design system (owner: B)

How StepQuest looks, and where every page lives. The rules come from
`StepQuest_UI_Design_Instructions.md`; the team chose the **blend**: a modern interface with the
game's pixel art kept as its illustrations.

- **Modern interface**: the Inter font, rounded cards (16px) and pill buttons, soft shadows, Lucide
  line icons, forest-green brand with lime for the main action. All in `static/css/design.css`.
- **Pixel art stays**: the coin logo, chests, the explorer, the landscape, trophies and the title
  screen's logo. They are the game's illustrations.

## Colours and what they mean

| Token | Hex | Means |
|---|---|---|
| `--color-forest` | #173F35 | brand, navigation, headings |
| `--color-lime` | #C9EF65 | the main action (always with forest text, never white) |
| `--color-orange` | #FF9B54 | rewards, treasure, Hide a treasure |
| `--color-purple` | #8875EF | game modes, rare things (`--color-purple-ink` #5B47C9 for text) |
| `--color-sky` | #62B9EA | map, location (`--color-sky-ink` #1C6E9C for text) |
| `--color-yellow` | #F5C84B | medium difficulty, highlights |
| `--color-warm-white` | #F6F7F2 | page background (not the map) |

Never colour alone: every pin, badge and state also has a word or its own icon.
`tests/test_design.py` checks every text colour pair against WCAG AA (4.5:1).

The older styles still use the pixel tokens (`--px-edge`, `--font-pixel`...). design.css gives them
new values, so every page follows without being rewritten. New styles should use the `--color-*`,
`--space-*`, `--radius-*` and `--shadow-*` tokens.

## Navigation: five places

Laptop: the five in the forest top bar, the open section's pages as tabs under it, "Hide a treasure"
(orange) and the bell on the right. Phone: the five at the bottom, always labelled; More opens as a
sheet; an orange "Hide treasure" button floats above the bar (not on the map, where it is in the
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
| Hide a treasure | More → Create (also the orange button) | `/upload` |
| Ghost race | More → Play | `/ghost` |
| Team treasures | More → Play | `/team` |
| Treasure boxes | More → Play | `/box` |
| Shop | More → Inventory & shop | `/shop` |
| Eyes-free mode | More → Accessibility | `/eyes-free` |
| Account | More → Account (also the round "you" button) | `/login` |
| Notifications | the bell, top right | (panel) |

`tests/test_topbar_menu.py` checks that every page is in its place and lights it up.

## The map

- The map fills the screen. Top right, a stack of round buttons: where am I, map style
  (Satellite, Standard, Adventure), what the pins mean (the legend), Hide a treasure, then zoom.
- Pins: the pixel chest plus a round badge with its own icon: orange coins = to find, purple gem with
  a glow = rare (a bounty or a player prize), green tick = found by you. You: a blue pulsing dot
  under the explorer (a still ring when motion is reduced).
- The route card is a bottom sheet with three heights: drag or tap its handle. Small shows the
  distance and the hot-and-cold line; half adds the actions; full is the old "More".
- Fixed: a treasure with no photo shows a designed "No photo yet" card; a failed crossing lookup
  says so in plain words with "Try again" (the reason goes to the server log); the browser's raw
  location error is replaced by plain words.

## Done, and what is next

Done (phase 1 and the map): tokens, Inter, buttons, cards, forms, the five-place navigation, the
map. Next, in order: the Hunts page as a mission select (featured hunt, filters, difficulty badges),
Profile and Collection with levels and rarity, then the other pages one by one. Skeleton loading
cards, dark mode and marker clustering are proposals, not built yet.
