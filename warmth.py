"""Warmer or colder: a hot-and-cold game for the last stretch to a treasure (owner: B).

Plain Python with no Flask and no database, so it is easy to test. The map sends the distance
it saw last time; Python says how hot you are and whether you got warmer, and writes the words.
"""

from location import FOUND_RADIUS_M

STEP_M = 3  # smaller changes are GPS wobble, not walking

# (from this many metres, heat key, word). Checked from the top.
HEAT = (
    (500, "freezing", "Freezing"),
    (200, "cold", "Cold"),
    (80, "warm", "Warm"),
    (0, "hot", "Hot"),
)


def heat(distance_m, radius_m=FOUND_RADIUS_M):
    """(key, word) for how close you are. Within the find circle: ("there", "You're there")."""
    if distance_m <= radius_m:
        return "there", "You're there"
    for from_m, key, word in HEAT:
        if distance_m >= from_m:
            return key, word
    return HEAT[-1][1], HEAT[-1][2]


def trend(previous_m, now_m):
    """"warmer", "colder", "same", or None when there is nothing to compare with yet."""
    if previous_m is None:
        return None
    change = previous_m - now_m
    if change >= STEP_M:
        return "warmer"
    if change <= -STEP_M:
        return "colder"
    return "same"


def feel(previous_m, now_m, radius_m=FOUND_RADIUS_M):
    """{"heat", "trend", "text"}: what the map's hot-and-cold line shows."""
    key, word = heat(now_m, radius_m)
    way = trend(previous_m, now_m)
    if key == "there":
        text = "You're there! Look around for it."
    elif way == "warmer":
        text = f"{word}, and warmer! {round(previous_m - now_m)} m closer."
    elif way == "colder":
        text = f"{word}, and colder... {round(now_m - previous_m)} m further away."
    elif way == "same":
        text = f"{word}. Keep walking."
    else:
        text = f"{word}. Start walking to see if you get warmer."
    return {"heat": key, "trend": way, "text": text}
