"""The database part of play_notes.py (owner: B): the map board's lines for every treasure at once.

Called by treasure_api.list_treasures(). A few queries for all treasures together, never one per
treasure (tests/test_query_counts.py checks that).
"""

from models import BoxProof, TeamLock, TeamOpen, Traveler, TravelerMove, TreasureBox, db
from play_notes import notes_for
from travelers import AT_TREASURE, where_is


def notes_by_treasure(user_id):
    """{treasure id: [{"text", "href"}, ...]} for the treasures that have something to say."""
    locks = db.session.execute(db.select(TeamLock.id, TeamLock.treasure_id, TeamLock.need)).all()
    opened = set(db.session.execute(db.select(TeamOpen.lock_id).filter_by(user_id=user_id)).scalars()) \
        if user_id else set()
    boxes = db.session.execute(db.select(TreasureBox.id, TreasureBox.treasure_id)).all()
    proved = set(db.session.execute(db.select(BoxProof.box_id).filter_by(user_id=user_id)).scalars()) \
        if user_id else set()

    names = dict(db.session.execute(db.select(Traveler.id, Traveler.name)).all())
    moves = {}
    if names:
        for traveler_id, action, mover, treasure_id in db.session.execute(
                db.select(TravelerMove.traveler_id, TravelerMove.action, TravelerMove.user_id,
                          TravelerMove.treasure_id).order_by(TravelerMove.at, TravelerMove.id)).all():
            moves.setdefault(traveler_id, []).append((action, mover, treasure_id))
    waiting = {}
    for traveler_id, history in moves.items():
        now = where_is(history)
        if now["where"] == AT_TREASURE:
            waiting.setdefault(now["treasure_id"], []).append(names[traveler_id])

    team = {treasure_id: (need, lock_id in opened) for lock_id, treasure_id, need in locks}
    box = {treasure_id: box_id in proved for box_id, treasure_id in boxes}
    notes = {}
    for treasure_id in set(team) | set(box) | set(waiting):
        found = notes_for(team.get(treasure_id), box.get(treasure_id), waiting.get(treasure_id, ()))
        if found:
            notes[treasure_id] = found
    return notes
