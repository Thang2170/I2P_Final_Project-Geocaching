"""What the map's info board says about the new ways to play at one treasure (owner: B).

Before this, a team treasure or a box treasure looked like any other pin: players only found
out when "Claim" was refused. Now the board says it up front, with a link to the right page.

Plain Python with no Flask and no database, so it is easy to test. The database part (one
query per kind for all treasures together) is play_notes_api.notes_by_treasure().
"""

MAX_TRAVELERS_NAMED = 2


def team_note(need, opened_by_me):
    if opened_by_me:
        return {"text": "Team treasure: open for you. Find it as usual.", "href": "/team"}
    return {"text": f"Team treasure: opens only when {need} players are here together.", "href": "/team"}


def box_note(proved_by_me):
    if proved_by_me:
        return {"text": "Has a box: you typed its code. Find it as usual.", "href": "/box"}
    return {"text": "Has a box: type the 6 numbers on its screen first.", "href": "/box"}


def travelers_note(names):
    """names: the travelers waiting at this treasure, in order."""
    if not names:
        return None
    shown = ", ".join(names[:MAX_TRAVELERS_NAMED])
    more = len(names) - MAX_TRAVELERS_NAMED
    if more > 0:
        shown += f" and {more} more"
    verb = "is" if len(names) == 1 else "are"
    return {"text": f"{shown} {verb} waiting here: carry it on.", "href": "/travelers"}


def notes_for(team=None, box=None, travelers=()):
    """All the lines for one treasure, in a fixed order.

    team: None, or (need, opened_by_me). box: None, or proved_by_me. travelers: names waiting here.
    """
    notes = []
    if team is not None:
        notes.append(team_note(*team))
    if box is not None:
        notes.append(box_note(box))
    waiting = travelers_note(list(travelers))
    if waiting:
        notes.append(waiting)
    return notes
