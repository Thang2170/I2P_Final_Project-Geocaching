"""Prizes and the hider's share (owner: B). Rules live in rewards.py.

- GET  /api/treasures/<id>/prize    the prize waiting on a treasure, and what you could add
- POST /api/treasures/<id>/prize    put some of your coins on it: {"coins": 5, 10 or 20}
coin_api.py calls award_prizes() and pay_hider() when a player finds a treasure.
"""

from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from sqlalchemy import func, update

from auth_api import current_user
from models import CoinTransaction, HiderReward, Notification, Prize, Treasure, User, db
from notify_rules import TREASURE_FOUND
from rewards import PRIZE_AMOUNTS, PRIZE_POT_MAX, hider_share, parse_prize, prize_note, prize_problem
from streaks import LOCAL

prize_api = Blueprint("prize_api", __name__)

PRIZE_POSTED = "prize_posted"  # coin_transactions reasons
PRIZE_WON = "prize_won"
HIDER_REWARD = "hider_reward"


def open_pots():
    """{treasure id: coins waiting} for every treasure with a prize on it."""
    rows = db.session.execute(db.select(Prize.treasure_id, func.sum(Prize.coins))
                              .where(Prize.won_by.is_(None)).group_by(Prize.treasure_id)).all()
    return {treasure_id: int(total) for treasure_id, total in rows}


def award_prizes(winner_id, treasure_id):
    """Give the finder every prize waiting on this treasure (except ones they put up themselves).

    Each prize is claimed with one UPDATE that only works while it is still waiting, so two
    players finding it at the same moment can't both win it. Not committed here: the find's
    own commit saves it. Returns [(sponsor name, coins)].
    """
    now = datetime.now(timezone.utc)
    rows = db.session.execute(db.select(Prize.id, Prize.coins, User.username)
                              .join(User, User.id == Prize.sponsor_id)
                              .where(Prize.treasure_id == treasure_id, Prize.won_by.is_(None),
                                     Prize.sponsor_id != winner_id).order_by(Prize.id)).all()
    won = []
    for prize_id, coins, sponsor in rows:
        taken = db.session.execute(update(Prize).where(Prize.id == prize_id, Prize.won_by.is_(None))
                                   .values(won_by=winner_id, won_at=now)).rowcount
        if taken:
            db.session.add(CoinTransaction(user_id=winner_id, amount=coins, reason=PRIZE_WON))
            won.append((sponsor, coins))
    return won


def _paid_today(hider_id):
    """Hider shares this player already got today (Taiwan time)."""
    now = datetime.now(timezone.utc)
    local_midnight = now.astimezone(LOCAL).replace(hour=0, minute=0, second=0, microsecond=0)
    since = local_midnight.astimezone(timezone.utc).replace(tzinfo=None)  # saved as plain UTC
    return db.session.execute(db.select(func.coalesce(func.sum(HiderReward.coins), 0)).where(
        HiderReward.hider_id == hider_id, HiderReward.created_at >= since)).scalar_one()


def pay_hider(treasure, finder_id):
    """Pay the treasure's hider their share for this find, and ring their bell. Not committed here.

    Returns the coins paid (0: no hider, the daily cap is reached, or they found their own).
    """
    hider_id = treasure.created_by
    if hider_id is None or hider_id == finder_id:
        return 0
    from rating_api import rating_summaries  # here, not at the top: rating_api imports coin_api
    rating = rating_summaries().get(treasure.id, {"average": None, "count": 0})
    coins = hider_share(_paid_today(hider_id), rating["average"], rating["count"])
    if coins <= 0:
        return 0
    note = Notification(user_id=hider_id, kind=TREASURE_FOUND, actor_id=finder_id)
    db.session.add(note)
    db.session.flush()
    db.session.add(HiderReward(hider_id=hider_id, finder_id=finder_id, treasure_id=treasure.id,
                               coins=coins, notification_id=note.id))
    db.session.add(CoinTransaction(user_id=hider_id, amount=coins, reason=HIDER_REWARD))
    return coins


def _state(treasure, user):
    pot = open_pots().get(treasure.id, 0)
    from coin_api import get_balance  # here, not at the top: coin_api imports this file
    return {"treasure_id": treasure.id, "pot": pot, "note": prize_note(pot), "max": PRIZE_POT_MAX,
            "choices": [c for c in PRIZE_AMOUNTS if pot + c <= PRIZE_POT_MAX],
            "balance": get_balance(user.id) if user else None}


@prize_api.route("/api/treasures/<int:treasure_id>/prize")
def show_prize(treasure_id):
    treasure = db.session.get(Treasure, treasure_id)
    if treasure is None:
        return jsonify(error="No such treasure"), 404
    return jsonify(_state(treasure, current_user()))


@prize_api.route("/api/treasures/<int:treasure_id>/prize", methods=["POST"])
def add_prize(treasure_id):
    """Put some of your coins on this treasure as a prize for the next finder."""
    user = current_user()
    if user is None:
        return jsonify(error="Log in first"), 401
    treasure = db.session.get(Treasure, treasure_id)
    if treasure is None:
        return jsonify(error="No such treasure"), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Send the prize as JSON: {\"coins\": 10}"), 400
    try:
        coins = parse_prize(data.get("coins"))
    except ValueError as err:
        return jsonify(error=str(err)), 400
    from coin_api import get_balance
    problem = prize_problem(coins, get_balance(user.id), open_pots().get(treasure.id, 0))
    if problem:
        return jsonify(error=problem), 400
    db.session.add(Prize(treasure_id=treasure.id, sponsor_id=user.id, coins=coins))
    db.session.add(CoinTransaction(user_id=user.id, amount=-coins, reason=PRIZE_POSTED))
    db.session.commit()
    return jsonify(added=coins, **_state(treasure, user)), 201

