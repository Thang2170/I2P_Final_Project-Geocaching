"""Pocket play, phase 3: your heart rate sets the challenge in eyes-free mode. Owner: B.

The band uploads a heart rate every 5 s (sent once a minute). While the phone guides you:
- it says when you reach the 60-80% bonus zone, and warns when you stay too hard too long;
- "Nearest treasure" picks a longer walk when your heart rate is easy, and the nearest one
  when it is steady or too hard;
- each find pays bonus coins for your time in the bonus zone since your last eyes-free bonus.

Plain Python, no Flask and no database. Readings are (time, heart rate) pairs, oldest first.
The zone rules themselves are zone_coach.py's, so the map, the Health page and this agree.
"""

from health import ZONE_NAMES, zone_of
from zone_coach import BONUS_EVERY_S, BONUS_LOW, bonus_coins, bonus_seconds, in_bonus_zone, warning

FRESH_S = 3 * 60          # the band sends once a minute: older than this, no live heart rate
BONUS_WINDOW_S = 30 * 60  # a find pays for at most the last 30 minutes

# How hard the next treasure should be
PUSH, STEADY, EASE = "push", "steady", "ease"
PUSH_CHOICES = 3          # when pushing: the farthest of the 3 nearest...
PUSH_MAX_M = 500          # ...that is no more than 500 m away

STEADY_WORDS = "Steady pace: you are earning bonus coins."


def _fresh(readings, now):
    return bool(readings) and (now - readings[-1][0]).total_seconds() <= FRESH_S


def effort(readings, hr_max, now):
    """PUSH (easy heart rate: you can do more), STEADY, EASE (too hard for too long), or None (no band)."""
    if not _fresh(readings, now):
        return None
    if warning(readings, hr_max):
        return EASE
    return PUSH if readings[-1][1] / hr_max < BONUS_LOW else STEADY


def heart_now(readings, hr_max, now):
    """What the guide says about your heart, or None without a band. words: say it when it
    changes (the warnings count minutes, so they come back each minute while they last)."""
    if not _fresh(readings, now):
        return None
    hr = readings[-1][1]
    bonus = in_bonus_zone(hr, hr_max)
    words = warning(readings, hr_max) or (STEADY_WORDS if bonus else None)
    return {"bpm": hr, "zone_name": ZONE_NAMES[zone_of(hr, hr_max)], "in_bonus_zone": bonus, "words": words}


def pick(options, how):
    """The next treasure from options [(treasure, metres)], nearest first, or None."""
    if not options:
        return None
    if how == PUSH:
        near = [o for o in options[:PUSH_CHOICES] if o[1] <= PUSH_MAX_M]
        if near:
            return near[-1]
    return options[0]


def next_words(how):
    """Said before the name of the next treasure, or "" ."""
    return {PUSH: "Your heart rate is easy, so here is a longer walk.",
            EASE: "You have been working hard. Here is the nearest one: take it easy."}.get(how, "")


def find_bonus(readings, hr_max):
    """(seconds in the bonus zone, coins) for the readings since the last eyes-free bonus."""
    seconds = bonus_seconds(readings, hr_max)
    return seconds, bonus_coins(seconds)


def _minutes(n):
    return f"{n} minute{'' if n == 1 else 's'}"


def bonus_words(seconds, coins):
    """What the page says after a find, or None (no heart rate in the zone at all)."""
    if coins:
        return f"Plus {coins} bonus {'coin' if coins == 1 else 'coins'} for {_minutes(seconds // 60)} at a steady pace."
    if seconds:
        left = BONUS_EVERY_S - seconds
        return f"Keep a steady pace: {_minutes(-(-left // 60))} more in the zone earns a bonus coin."
    return None
