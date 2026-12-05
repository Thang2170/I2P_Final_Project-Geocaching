"""GET /api/world: the live numbers on the title screen (owner: B). Words come from world.py.

Anyone can see it (it is shown before you log in), and it only gives totals: no names.
"""

from flask import Blueprint, jsonify
from sqlalchemy import func

from models import CoinTransaction, Treasure, User, db
from world import stat_items

world_api = Blueprint("world_api", __name__)


@world_api.route("/api/world")
def world():
    from coin_api import FOUND_REASON  # here, not at the top: coin_api imports many files
    from prize_api import open_pots
    treasures = db.session.execute(db.select(func.count()).select_from(Treasure)).scalar_one()
    explorers = db.session.execute(db.select(func.count()).select_from(User)).scalar_one()
    coins_found = db.session.execute(db.select(func.coalesce(func.sum(CoinTransaction.amount), 0)).where(
        CoinTransaction.reason == FOUND_REASON)).scalar_one()
    pot = sum(open_pots().values())
    return jsonify(items=stat_items(treasures, explorers, int(coins_found), pot))
