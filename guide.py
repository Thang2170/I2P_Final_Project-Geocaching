"""Eyes-free mode: find a treasure with the phone in your pocket (owner: B).

The page beeps faster as you get closer and buzzes a pattern for which way to turn, and now
and then it says where the treasure is. It works for blind players, and it is safer for
everyone: no staring at a screen while crossing a road.

Pocket play: in a pocket the phone's compass points wherever the pocket points, so there the
way you face comes from the way you are walking (two GPS fixes a few metres apart). Near a
street crossing the guiding pauses and says to look up. It picks the nearest treasure you have
not found yet, and the next one after each find.

Python decides everything here (how fast to beep, which buzz, what to say); the page only
plays it. Plain Python with no Flask and no database, so it is easy to test.
"""

import math

from location import FOUND_RADIUS_M, haversine_m

FAST_GAP_MS = 150      # beeps this often when you are nearly there
SLOW_GAP_MS = 2000     # ...and this often when you are FAR_M or more away
FAR_M = 300

MIN_MOVE_M = 8   # walk this far before the walking direction counts (less is GPS wobble)
FLAT_DEG = 50    # phone tilted less than this both ways: it is in your hand, screen up

AHEAD, SLIGHT_RIGHT, RIGHT, BEHIND, LEFT, SLIGHT_LEFT = (
    "ahead", "slightly right", "right", "behind", "left", "slightly left")
# Vibration patterns (milliseconds on, off, on, ...): short taps mean right, long ones mean left.
BUZZ = {
    AHEAD: [60],
    SLIGHT_RIGHT: [60, 120, 60],
    RIGHT: [60, 120, 60, 120, 60],
    SLIGHT_LEFT: [300],
    LEFT: [300, 150, 300],
    BEHIND: [600],
}
CROSSING_BUZZ = [800, 200, 800]  # two very long buzzes: stop and look up
FOUND_BUZZ = [200, 100, 200, 100, 600]
BUZZ_HELP = ("One short tap: straight ahead. Short taps: turn right. "
             "Long buzzes: turn left. One very long buzz: it is behind you. "
             "Two very long buzzes: a street crossing, look up.")
COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")

# Where the way you face came from (guide_api.py sends it to the page)
FROM_COMPASS, FROM_WALKING, NOT_YET, NO_COMPASS = "compass", "walking", "walk to start", "none"


def bearing_deg(lat1, lon1, lat2, lon2):
    """The compass direction from point 1 to point 2: 0 is north, 90 is east."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlon = math.radians(lon2 - lon1)
    x = math.sin(dlon) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlon)
    return math.degrees(math.atan2(x, y)) % 360


def compass_word(bearing):
    return COMPASS[round(bearing / 45) % 8]


def turn(bearing, heading):
    """Which way to turn, if you face `heading` and the treasure is at `bearing`."""
    angle = (bearing - heading + 180) % 360 - 180  # -180..180, negative = to your left
    if abs(angle) <= 20:
        return AHEAD
    if abs(angle) >= 150:
        return BEHIND
    if angle > 0:
        return SLIGHT_RIGHT if angle <= 60 else RIGHT
    return SLIGHT_LEFT if angle >= -60 else LEFT


def held_in_hand(tilt, roll):
    """True when the phone lies roughly flat (in your hand, screen up), False when it stands up
    (in a pocket), None when the phone does not say how it is tilted.

    tilt and roll are the browser's beta and gamma, in degrees.
    """
    if tilt is None or roll is None:
        return None
    return abs(tilt) <= FLAT_DEG and abs(roll) <= FLAT_DEG


def walking_heading(from_point, here, min_move_m=MIN_MOVE_M):
    """The way you walked from from_point (lat, lon) to here, or None if you moved less than
    min_move_m (or there is no earlier point)."""
    if from_point is None:
        return None
    if haversine_m(from_point[0], from_point[1], here[0], here[1]) < min_move_m:
        return None
    return bearing_deg(from_point[0], from_point[1], here[0], here[1])


def choose_heading(compass, held, walked, course):
    """(heading, where it came from).

    compass: the phone's compass, or None. held: held_in_hand(). walked: walking_heading() for
    this step, or None. course: the walking direction the page got last time, or None.
    In the hand (or when the phone can't tell) the compass wins, as before pocket play. In a
    pocket the walking direction does; until you have walked a few metres there is none yet.
    """
    if compass is not None and held is not False:
        return compass, FROM_COMPASS
    if walked is not None:
        return walked, FROM_WALKING
    if course is not None:
        return course, FROM_WALKING
    return None, NOT_YET if held is False else NO_COMPASS


def beep_gap_ms(distance_m):
    """Time between beeps: the closer, the faster."""
    if distance_m <= FOUND_RADIUS_M:
        return FAST_GAP_MS
    share = min(1.0, (distance_m - FOUND_RADIUS_M) / (FAR_M - FOUND_RADIUS_M))
    return round(FAST_GAP_MS + (SLOW_GAP_MS - FAST_GAP_MS) * share)


def spoken_distance(distance_m):
    if distance_m < 50:
        return f"{round(distance_m)} metres"
    if distance_m < 1000:
        return f"{round(distance_m, -1):.0f} metres"
    return f"{distance_m / 1000:.1f} kilometres"


def guide(name, distance_m, bearing, heading=None, source=None):
    """What the page plays now. heading is None when there is no way to tell which way you face.

    source: where heading came from (choose_heading). NOT_YET means the phone is in a pocket
    and you have not walked far enough yet to know your direction.
    """
    if distance_m <= FOUND_RADIUS_M:
        return {"found": True, "gap_ms": FAST_GAP_MS, "buzz": FOUND_BUZZ,
                "direction": None, "distance_m": round(distance_m),
                "words": f"You are there! {name} is within {FOUND_RADIUS_M} metres. Feel around for it."}
    if heading is None and source == NOT_YET:
        direction = None
        words = f"{name}: {spoken_distance(distance_m)}. Walk a few steps so I can tell which way you are facing."
        buzz = BUZZ[AHEAD]
    elif heading is None:
        direction = compass_word(bearing)
        words = f"{name}: {spoken_distance(distance_m)} to the {direction}."
        buzz = BUZZ[AHEAD]
    else:
        direction = turn(bearing, heading)
        where = "straight ahead" if direction == AHEAD else ("behind you" if direction == BEHIND else f"to your {direction}")
        words = f"{name}: {spoken_distance(distance_m)}, {where}."
        buzz = BUZZ[direction]
    return {"found": False, "gap_ms": beep_gap_ms(distance_m), "buzz": buzz,
            "direction": direction, "words": words, "distance_m": round(distance_m)}


def crossing_pause(answer, warning):
    """The guide answer, paused for a street crossing (warning: crossings.warning_for()).

    No beeps and no directions until you are across: just look up. Finding the treasure wins
    over a crossing, so a found answer is left alone.
    """
    if warning is None or answer["found"]:
        return answer | {"paused": False, "crossing": None}
    return answer | {"paused": True, "crossing": warning["id"], "buzz": CROSSING_BUZZ,
                     "direction": "crossing",
                     "words": f"{warning['kind'].capitalize()} in {warning['distance_m']} metres. "
                              "Stop and look up. I will guide you again on the other side."}


def by_distance(treasures, here, skip=()):
    """[(treasure, metres)], nearest first, leaving out the ids in skip.

    treasures: anything with id, lat and lon.
    """
    skip = set(skip)
    found = [(t, haversine_m(here[0], here[1], t.lat, t.lon)) for t in treasures if t.id not in skip]
    return sorted(found, key=lambda pair: (pair[1], pair[0].id))


def nearest(treasures, here, skip=()):
    """The closest treasure to here (lat, lon) that is not in skip, as (treasure, metres), or None."""
    options = by_distance(treasures, here, skip)
    return options[0] if options else None
