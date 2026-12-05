"""Street crossings kept inside StepQuest, so the warnings work when Overpass doesn't (owner: B).

The free Overpass servers (crossings.py) are often overloaded, and they refuse some cloud
providers, so the live site could not get crossing warnings at all. Now the crossings of the
areas where people play are downloaded once (python save_crossings.py) and saved in
crossings_data.py, which ships with the app. A route inside a saved area uses them straight away,
with no outside request; a route elsewhere still asks Overpass.

B: routes outside the saved areas fill in by themselves: when Overpass answers for one, the
crossings of a slightly bigger area around it are kept in the database (crossing_store.py), so
the next walk nearby needs no outside request either. Kept areas are refreshed after FRESH_DAYS.

Plain Python with no Flask and no database, so it is easy to test.
"""

from datetime import datetime, timezone

# The area save_crossings.py downloads when you give it none: NTHU's campus and the streets
# around it (Guangfu Road, Jianxin Road, the Tsing Hua night market side). (south, west, north, east)
NTHU_AREA = (24.7820, 120.9800, 24.8040, 121.0080)


GROW_DEG = 0.003   # about 330 m: download a little more than the route, for the walks nearby
FRESH_DAYS = 30    # after this, a kept area is asked for again (old crossings still help meanwhile)


def grow(box, margin=GROW_DEG):
    """The box with margin added on every side (still on the map)."""
    south, west, north, east = box
    return (max(-90.0, south - margin), max(-180.0, west - margin),
            min(90.0, north + margin), min(180.0, east + margin))


def is_fresh(saved_at, now, days=FRESH_DAYS):
    """True while a kept area is younger than days. Times without a zone are UTC."""
    if saved_at.tzinfo is None:
        saved_at = saved_at.replace(tzinfo=timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return (now - saved_at).total_seconds() < days * 86400


def inside(area, lat, lon):
    south, west, north, east = area
    return south <= lat <= north and west <= lon <= east


def covers(area, box):
    """True when box (a route's south, west, north, east) is completely inside area."""
    south, west, north, east = area
    b_south, b_west, b_north, b_east = box
    return south <= b_south and west <= b_west and b_north <= north and b_east <= east


def area_for(areas, box):
    """The first saved area that holds the whole box, or None."""
    return next((tuple(a) for a in areas if covers(tuple(a), box)), None)


def check_area(values):
    """Four numbers (south west north east) from the command line, as a box. Raises ValueError."""
    if len(values) != 4:
        raise ValueError("give the area as four numbers: south west north east")
    try:
        south, west, north, east = (float(v) for v in values)
    except ValueError:
        raise ValueError("the area must be four numbers: south west north east") from None
    if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
        raise ValueError("south must be below north and west left of east, on the map")
    if (north - south) * (east - west) > 0.01:  # about 10 km x 10 km
        raise ValueError("that area is too big for the free servers: keep it under about 10 km x 10 km")
    return (south, west, north, east)


def merge(areas, crossings, area, found):
    """Add a newly downloaded area to what is saved.

    The new area replaces any saved crossings inside it (so removed crossings go too); crossings
    outside it are kept. Returns (areas, crossings), sorted so the file only changes when the
    data does.
    """
    kept = [c for c in crossings if not covers(area, (c["lat"], c["lon"], c["lat"], c["lon"]))]
    by_id = {c["id"]: c for c in kept}
    for c in found:
        by_id[c["id"]] = {"id": int(c["id"]), "lat": round(float(c["lat"]), 7),
                          "lon": round(float(c["lon"]), 7), "kind": str(c["kind"])}
    new_areas = sorted({tuple(round(x, 6) for x in a) for a in [*map(tuple, areas), area]})
    return [list(a) for a in new_areas], sorted(by_id.values(), key=lambda c: c["id"])


def render(areas, crossings, saved_at=None):
    """The text of crossings_data.py: plain Python lists, one crossing per line."""
    saved_at = saved_at or datetime.now(timezone.utc)
    lines = [
        '"""Street crossings saved from OpenStreetMap (made by: python save_crossings.py).',
        "",
        "Do not edit by hand: run save_crossings.py again to refresh it. The data is",
        "(c) OpenStreetMap contributors, under the Open Database License (openstreetmap.org/copyright).",
        '"""',
        "",
        f'SAVED_AT = "{saved_at.strftime("%Y-%m-%d %H:%M UTC")}"',
        "",
        "# The areas that were downloaded: (south, west, north, east)",
        "AREAS = [",
        *[f"    ({a[0]}, {a[1]}, {a[2]}, {a[3]})," for a in areas],
        "]",
        "",
        "CROSSINGS = [",
        *[f'    {{"id": {c["id"]}, "lat": {c["lat"]}, "lon": {c["lon"]}, "kind": "{c["kind"]}"}},'
          for c in crossings],
        "]",
        "",
    ]
    return "\n".join(lines)
