"""Eyes-free mode (owner: B). Rules: guide.py.

- GET /eyes-free                                          the page
- GET /api/guide/<treasure_id>?lat=..&lon=..&heading=..   how fast to beep, how to buzz, what to say
  (heading: the way the phone faces, 0 to 360; leave it out if the phone has no compass)
  Pocket play, all optional:
    tilt, roll          how the phone is tilted (the browser's beta and gamma): a phone standing up
                        is in a pocket, so its compass means nothing
    from_lat, from_lon  where you were when the walking direction was last worked out
    course              the walking direction the page got last time
  The answer also says heading_source, course, moved (true: the page should remember this spot
  as the next from_lat/from_lon), paused and crossing (a street crossing just ahead), and
  crossings_known (false: the page should ask /api/crossings for this area once).
  heart: your heart rate from the band (heart_challenge.py), or null without one.
- GET /api/guide/next?lat=..&lon=..&skip=1,2              the next treasure you can still find:
  the nearest, or a longer walk when the band says your heart rate is easy
- POST /api/guide/heart-bonus/<treasure_id>               after an eyes-free find: bonus coins for
  your time in the 60-80% heart-rate zone since your last one (paid once per treasure)
"""

from datetime import datetime, timedelta, timezone


from flask import Blueprint, jsonify, redirect, render_template, request
from sqlalchemy.exc import IntegrityError

from auth_api import current_user
from guide import BUZZ_HELP, bearing_deg, by_distance, choose_heading, crossing_pause, guide, held_in_hand, walking_heading
from heart_challenge import BONUS_WINDOW_S, bonus_words, effort, find_bonus, heart_now, next_words, pick
from location import haversine_m
from models import CoinTransaction, HeartBonus, TeamLock, Treasure, db
from play_input import parse_position
from treasure_input import parse_number

guide_api = Blueprint("guide_api", __name__)

HEART_BONUS_REASON = "heart_bonus"


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)   # naive UTC, like the readings


def _heart(user_id, since=None):
    """(band readings, max heart rate, now). Looks back far enough for the too-hard warnings."""
    from zone_api import WARN_LOOKBACK_S, hr_max_of, readings_between
    now = _now()
    return readings_between(user_id, since or now - timedelta(seconds=WARN_LOOKBACK_S), now), hr_max_of(user_id), now


@guide_api.route("/eyes-free")
def eyes_free_page():
    if current_user() is None:
        return redirect("/login?next=/eyes-free")
    return render_template("eyes_free.html", buzz_help=BUZZ_HELP)


def _optional(name, low, high):
    """A number from the query string, or None when it is left out. Raises ValueError."""
    raw = request.args.get(name, "")
    return parse_number(raw, name, low, high) if raw.strip() else None


def _known_crossings(here, there):
    """(crossings near the way from here to there, known). Only what StepQuest already has
    (hand-added, the saved areas, crossings kept from earlier walks), never a slow outside request:
    the page asks /api/crossings once for that, and this answer comes every 2 seconds."""
    from crossing_marks import all_manual
    from crossing_store import stored_for
    from crossings import bounding_box
    from route_api import saved_crossings_for
    box = bounding_box([here, there])
    found = saved_crossings_for(box)
    if found is None:
        kept = stored_for(box)
        found = kept[0] if kept is not None else None
    return all_manual() + (found or []), found is not None


@guide_api.route("/api/guide/<int:treasure_id>")
def guide_api_view(treasure_id):
    me = current_user()
    if me is None:
        return jsonify(error="Log in first"), 401
    treasure = db.session.get(Treasure, treasure_id)
    from condition_api import conditions_by_id, hidden_ids  # rain and night treasures stay hidden here too
    if treasure is None or treasure.id in hidden_ids([treasure], me.id, conditions_by_id()):
        return jsonify(error="No such treasure"), 404
    try:
        lat, lon = parse_position(request.args.to_dict())
        compass = _optional("heading", 0, 360)
        tilt, roll = _optional("tilt", -180, 180), _optional("roll", -180, 180)
        course = _optional("course", 0, 360)
        from_lat, from_lon = _optional("from_lat", -90, 90), _optional("from_lon", -180, 180)
    except ValueError as err:
        return jsonify(error=str(err)), 400
    here = (lat, lon)
    start = (from_lat, from_lon) if from_lat is not None and from_lon is not None else None
    walked = walking_heading(start, here)
    heading, source = choose_heading(compass, held_in_hand(tilt, roll), walked, course)

    distance = haversine_m(lat, lon, treasure.lat, treasure.lon)
    answer = guide(treasure.name, distance, bearing_deg(lat, lon, treasure.lat, treasure.lon), heading, source)
    from crossings import warning_for
    crossings, known = _known_crossings(here, (treasure.lat, treasure.lon))
    answer = crossing_pause(answer, warning_for(lat, lon, crossings))
    from band_api import remember_for_band   # the band on your wrist plays the same buzz
    band = remember_for_band(me.id, answer)
    heart = heart_now(*_heart(me.id))
    return jsonify(answer | {"band": band, "heart": heart, "treasure": treasure.name, "heading_source": source,
                             "course": walked if walked is not None else course,
                             "moved": walked is not None, "crossings_known": known})


@guide_api.route("/api/guide/next")
def guide_next():
    """The nearest treasure you can still find: not found by you yet, not your own, out now
    (rain and night treasures), not a team treasure (you walk this alone), and not in skip (ones the
    page gave up on, say a locked box)."""
    me = current_user()
    if me is None:
        return jsonify(error="Log in first"), 401
    try:
        lat, lon = parse_position(request.args.to_dict())
    except ValueError as err:
        return jsonify(error=str(err)), 400
    try:
        skip = [int(x) for x in request.args.get("skip", "").split(",") if x.strip()]
    except ValueError:
        return jsonify(error="skip must be treasure ids, like 3,7"), 400
    from coin_api import found_treasure_ids
    from condition_api import conditions_by_id, hidden_ids
    treasures = db.session.execute(db.select(Treasure).order_by(Treasure.id)).scalars().all()
    hidden = hidden_ids(treasures, me.id, conditions_by_id())
    found = set(found_treasure_ids(me.id))
    team = set(db.session.execute(db.select(TeamLock.treasure_id)).scalars())
    open_ones = [t for t in treasures
                 if t.id not in hidden and t.id not in found and t.id not in team and t.created_by != me.id]
    how = effort(*_heart(me.id))   # phase 3: your heart rate sets how far
    best = pick(by_distance(open_ones, (lat, lon), skip), how)
    if best is None:
        return jsonify(error="No treasures left to find nearby. You found them all!"), 404
    t, distance = best
    return jsonify(id=t.id, name=t.name, lat=t.lat, lon=t.lon, distance_m=round(distance),
                   effort=how, words=next_words(how))


@guide_api.route("/api/guide/heart-bonus/<int:treasure_id>", methods=["POST"])
def heart_bonus(treasure_id):
    """Bonus coins for a steady heart, after an eyes-free find. Only for a treasure you were paid
    for finding, once each; the time counted starts at your last heart bonus (at most 30 min back)."""
    me = current_user()
    if me is None:
        return jsonify(error="Log in first"), 401
    from coin_api import found_treasure_ids
    if treasure_id not in found_treasure_ids(me.id):
        return jsonify(error="Find this treasure first."), 404
    if db.session.get(HeartBonus, (me.id, treasure_id)):
        return jsonify(coins=0, seconds=0, words=None, already=True)
    last = db.session.execute(db.select(db.func.max(HeartBonus.created_at))
                              .where(HeartBonus.user_id == me.id)).scalar()
    since = _now() - timedelta(seconds=BONUS_WINDOW_S)
    if last is not None:
        since = max(since, last.astimezone(timezone.utc).replace(tzinfo=None) if last.tzinfo else last)
    readings, hr_max, now = _heart(me.id, since)
    seconds, coins = find_bonus(readings, hr_max)
    db.session.add(HeartBonus(user_id=me.id, treasure_id=treasure_id, seconds=seconds, coins=coins, created_at=now))
    if coins:
        db.session.add(CoinTransaction(user_id=me.id, amount=coins, reason=HEART_BONUS_REASON))
    try:
        db.session.commit()
    except IntegrityError:   # a double tap got there first
        db.session.rollback()
        return jsonify(coins=0, seconds=0, words=None, already=True)
    return jsonify(coins=coins, seconds=seconds, words=bonus_words(seconds, coins), already=False)
