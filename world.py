"""The live numbers on the title screen (owner: B).

Plain Python with no Flask and no database, so it is easy to test. world_api.py counts; this
file decides what the title screen says, so a brand-new game with no finds yet still reads well.
"""


def plural(n, one, many):
    return f"{n:,} {one if n == 1 else many}"


def stat_items(treasures, explorers, coins_found, prize_pot):
    """[{"value", "label"}] for the title screen's live strip: at most three, the best ones first."""
    items = [{"value": f"{treasures:,}", "label": "treasure hidden" if treasures == 1 else "treasures hidden"}]
    if prize_pot > 0:
        items.append({"value": f"+{prize_pot:,}", "label": "coins in player prizes"})
    if coins_found > 0:
        items.append({"value": f"{coins_found:,}", "label": "coins found so far"})
    items.append({"value": f"{explorers:,}", "label": "explorer" if explorers == 1 else "explorers"})
    return items[:3]
