"""Download the street crossings of an area once and save them in crossings_data.py (owner: B).

    python save_crossings.py                       NTHU and the streets around it
    python save_crossings.py 24.78 120.98 24.80 121.01    any area: south west north east

The free Overpass servers are often busy, so this keeps trying (up to TRIES times, WAIT_S apart)
until one answers. Then commit crossings_data.py: the live site uses it with no outside request.
Run it again now and then to pick up new crossings.
"""

import os
import sys
import time

import crossings_data
from crossings import CrossingError, fetch_box
from saved_crossings import NTHU_AREA, check_area, merge, render

TRIES = 6
WAIT_S = 20
AREA_WAIT_S = 30  # how long a server may work on a whole area (a route gets 10 s)
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "crossings_data.py")


def download(area, tries=TRIES, wait_s=WAIT_S, sleep=time.sleep, say=print):
    """The crossings in area, from the first Overpass server that answers. Raises CrossingError."""
    for attempt in range(1, tries + 1):
        try:
            return fetch_box(area, AREA_WAIT_S)
        except CrossingError as err:
            say(f"Try {attempt} of {tries}: no server answered ({err}).")
            if attempt < tries:
                say(f"Waiting {wait_s} s, then trying again...")
                sleep(wait_s)
    raise CrossingError(f"no Overpass server answered after {tries} tries: try again later")


def main(args, say=print):
    try:
        area = check_area(args) if args else NTHU_AREA
    except ValueError as err:
        say(f"Stopped: {err}")
        return 2
    say(f"Downloading the crossings in {area} from OpenStreetMap...")
    try:
        found = download(area, say=say)
    except CrossingError as err:
        say(f"Stopped: {err}")
        return 1
    areas, crossings = merge(crossings_data.AREAS, crossings_data.CROSSINGS, area, found)
    with open(DATA_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(render(areas, crossings))
    say(f"Saved {len(found)} crossings in this area ({len(crossings)} in all) to crossings_data.py.")
    say("Now commit crossings_data.py so the live site uses them.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
