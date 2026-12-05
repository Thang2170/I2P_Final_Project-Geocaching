"""Earn and check coins (Feature 9, owner: B). Rules live in coins.py.

Like route_api.py, this lives in its own Blueprint.
The phone only sends where the player is: Python measures the distance and decides.
"""

from flask import Blueprint, jsonify, request
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from auth_api import current_user
from coins import ALREADY_FOUND, COINS_PER_FIND, OWN_TREASURE, TOO_FAR, claim_problem
from location import find_radius_m, haversine_m
from models import CoinTransaction, Treasure, db
from treasure_input import parse_number
from rewards import prize_note, reward_lines, reward_total
from treasure_value import breakdown, coins_for, explain, label

coin_api = Blueprint("coin_api", __name__)

FOUND_REASON = "found_treasure"

# claim problem -> (HTTP status, message)
PROBLEMS = {
    OWN_TREASURE: (403, "You hid this treasure yourself, so it earns you no coins."),
    ALREADY_FOUND: (409, "You already found this treasure."),
}


def get_balance(user_id):
    """Total coins a player has: the sum of their ledger."""
    query = db.select(func.coalesce(func.sum(CoinTransaction.amount), 0)).where(
        CoinTransaction.user_id == user_id)
    return db.session.execute(query).scalar_one()


def found_treasure_ids(user_id):
    """The ids of the treasures this player has been paid for."""
    query = db.select(CoinTransaction.treasure_id).where(
        CoinTransaction.user_id == user_id, CoinTransaction.reason == FOUND_REASON,
        CoinTransaction.treasure_id.is_not(None))  # a find always names its treasure
    return sorted(db.session.execute(query).scalars().all())


def find_times():
    """{treasure id: [when each find was paid]}, for every treasure that was ever found."""
    rows = db.session.execute(db.select(CoinTransaction.treasure_id, CoinTransaction.created_at).where(
        CoinTransaction.reason == FOUND_REASON, CoinTransaction.treasure_id.is_not(None))).all()
    times = {}
    for treasure_id, when in rows:
        times.setdefault(treasure_id, []).append(when)
    return times


def current_values(treasures, now=None):
    """B: {treasure id: {"coins", "label", "note", "prize", "prize_note"}}: what each treasure pays
    right now (treasure_value.py), and any prize players put on it (rewards.py)."""
    from datetime import datetime, timezone
    from prize_api import open_pots  # here, not at the top: prize_api imports this file
    now = now or datetime.now(timezone.utc)
    times = find_times()
    pots = open_pots()
    out = {}
    for t in treasures:
        coins = coins_for(t.created_at, times.get(t.id, []), now)
        pot = pots.get(t.id, 0)
        out[t.id] = {"coins": coins, "label": label(coins), "note": explain(coins),
                     "prize": pot, "prize_note": prize_note(pot)}
    return out


@coin_api.route("/api/coins")
def coins():
    """The logged-in player's coin balance and the treasures they have found."""
    user = current_user()
    if user is None:
        return jsonify(error="Log in first"), 401
    return jsonify(balance=get_balance(user.id), found_treasure_ids=found_treasure_ids(user.id),
                   coins_per_find=COINS_PER_FIND)


@coin_api.route("/api/treasures/<int:treasure_id>/claim", methods=["POST"])
def claim_treasure(treasure_id):
    """Claim the coins for a treasure. Send JSON or form fields: lat, lon (where you are).

    B: and accuracy, the phone's own guess of how far off its GPS is: a poor fix gets a slightly
    bigger circle (location.find_radius_m).
    """
    user = current_user()
    if user is None:
        return jsonify(error="Log in first"), 401

    treasure = db.session.get(Treasure, treasure_id)
    if treasure is None:
        return jsonify(error="No such treasure"), 404

    data = request.get_json(silent=True)
    if data is None:
        data = request.form.to_dict()
    if not isinstance(data, dict):
        return jsonify(error="Send your lat and lon"), 400
    try:
        lat = parse_number(data.get("lat"), "lat", -90, 90)
        lon = parse_number(data.get("lon"), "lon", -180, 180)
    except ValueError as err:
        return jsonify(error=str(err)), 400

    distance_m = haversine_m(lat, lon, treasure.lat, treasure.lon)
    already_found = treasure_id in found_treasure_ids(user.id)
    radius = find_radius_m(data.get("accuracy"))
    problem = claim_problem(distance_m, user.id, treasure.created_by, already_found, radius)

    if problem == TOO_FAR:
        return jsonify(error=f"You are {round(distance_m)} m away. "
                             f"Get within {radius} m to find it.",
                       distance_m=round(distance_m, 1)), 400
    if problem is not None:
        status, message = PROBLEMS[problem]
        return jsonify(error=message), status

    # B: a rain or night treasure can only be found while it is out (conditions.py)
    from condition_api import claim_refusal
    hidden = claim_refusal(treasure, user.id)
    if hidden:
        return jsonify(error=hidden), 409

    # B: a team treasure opens only for players who came together (team_lock.py), and a treasure
    # with a box only for players who typed its code (box_code.py)
    from box_api import claim_refusal as box_refusal
    from team_api import claim_refusal as team_refusal
    locked = team_refusal(treasure, user.id) or box_refusal(treasure, user.id)
    if locked:
        return jsonify(error=locked), 409

    # B: prove you walked (walk_proof.py). Does your GPS trail look like a real walk here?
    from walk_proof_api import check_find, flag_find  # here: walk_proof_api imports this file
    refusal, reasons = check_find(user, treasure, lat, lon)
    if refusal:
        return jsonify(error=refusal, reasons=reasons), 403

    # B: the treasure's value right now (treasure_value.py): more if nobody found it lately
    from datetime import datetime, timezone
    parts = breakdown(treasure.created_at, find_times().get(treasure.id, []), datetime.now(timezone.utc))
    earned = parts["total"]
    db.session.add(CoinTransaction(user_id=user.id, amount=earned,
                                   reason=FOUND_REASON, treasure_id=treasure_id))
    if reasons:
        flag_find(user.id, treasure_id, reasons)  # paid, but an admin will look at it
    try:
        db.session.flush()  # the "one payment per treasure" rule is checked here
    except IntegrityError:  # a double tap: the other request was paid a moment ago
        db.session.rollback()
        return jsonify(error=PROBLEMS[ALREADY_FOUND][1]), 409
    # B: prizes other players put on it, and the hider's share (rewards.py), in the same save
    from prize_api import award_prizes, pay_hider  # here: prize_api imports this file
    prizes = award_prizes(user.id, treasure_id)
    hider_coins = pay_hider(treasure, user.id)
    try:
        db.session.commit()
    except IntegrityError:  # a double tap: the other request was paid a moment ago
        db.session.rollback()
        return jsonify(error=PROBLEMS[ALREADY_FOUND][1]), 409

    lines = reward_lines(parts, prizes)
    # B: riddle chains (riddles.py): this find may finish a chain, which pays a bonus
    from riddle_api import pay_finished_chains  # here: riddle_api imports this file
    chains = pay_finished_chains(user.id, treasure_id)
    hider = treasure.creator.username if treasure.creator is not None else None
    return jsonify(treasure=treasure.name, coins_earned=reward_total(lines), balance=get_balance(user.id),
                   chains_completed=chains,
                   reward={"total": reward_total(lines), "lines": lines,
                           "hider": hider, "hider_coins": hider_coins})
