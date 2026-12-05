"""Daily streaks and weekly challenges (owner: B).

Plain Python with no Flask and no database, so it is easy to test.

An "active day" is a day you found a treasure or finished a hunt. Days and weeks use Taiwan
time (UTC+8), so a walk at 7 a.m. counts for the right day. Weeks run Monday to Sunday.

The streak is how many active days in a row lead up to today. If you haven't walked yet today,
yesterday's streak is still alive until midnight.

Each weekly challenge pays CHALLENGE_REWARD coins once per week, when you claim it.

B: the challenges change every week. "Find 3 treasures" is always there; the other two are
picked from CHALLENGE_POOL (one walking challenge, one special one), the same for every player
that week, so friends can talk about this week's challenges.
"""

import random
from datetime import timedelta, timezone

LOCAL = timezone(timedelta(hours=8))  # Taiwan
CHALLENGE_REWARD = 15

# id -> (what it says, goal, group). The numbers come from week_numbers() below.
CHALLENGE_POOL = {
    "finds": ("Find 3 treasures", 3, "always"),
    "distance": ("Walk 2 km in finished hunts", 2000, "walk"),
    "distance5": ("Walk 5 km in finished hunts", 5000, "walk"),
    "days": ("Be active on 4 different days", 4, "walk"),
    "bounty": ("Find a bounty treasure (20+ coins)", 1, "special"),
    "night": ("Find a treasure after dark (6 p.m. to 6 a.m.)", 1, "special"),
    "double": ("Find 2 treasures on the same day", 2, "special"),
    "weekend": ("Find a treasure on Saturday or Sunday", 1, "special"),
    "hide": ("Hide a treasure for other players", 1, "special"),
    "prize": ("Put a prize on a treasure", 1, "special"),
}
CHALLENGES = CHALLENGE_POOL  # the old name: every challenge that can come up
KM_CHALLENGES = {"distance", "distance5"}
NIGHT_FROM, NIGHT_UNTIL = 18, 6  # local hours


def week_challenges(monday):
    """This week's three challenge ids: "finds", one walking one and one special one.

    Picked from the date, so every player gets the same three, and they stay put all week.
    """
    rng = random.Random(monday.toordinal())
    picked = ["finds"]
    for group in ("walk", "special"):
        picked.append(rng.choice(sorted(cid for cid, c in CHALLENGE_POOL.items() if c[2] == group)))
    return picked


BOUNTY_FROM = 20


def local_day(when):
    """The Taiwan date of a UTC time. SQLite drops the zone; we always save UTC."""
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(LOCAL).date()


def week_start(day):
    """The Monday of the week that day is in."""
    return day - timedelta(days=day.weekday())


def streaks(active_days, today):
    """(current streak, best streak) from a set of dates you were active on."""
    days = set(active_days)
    # Not walked yet today? The streak from yesterday still counts until midnight.
    end = today if today in days else today - timedelta(days=1)
    current = 0
    while end - timedelta(days=current) in days:
        current += 1
    best, run, previous = 0, 0, None
    for day in sorted(days):
        run = run + 1 if previous is not None and day - previous == timedelta(days=1) else 1
        best = max(best, run)
        previous = day
    return current, max(best, current)


def week_numbers(finds, hunts, monday, hides=(), prizes=()):
    """This week's numbers for the challenges.

    finds: (when, coins) for each treasure you found. hunts: (when, metres) for each finished hunt.
    hides: when you hid each treasure. prizes: when you put each prize on a treasure.
    """
    end = monday + timedelta(days=7)
    in_week = lambda when: monday <= local_day(when) < end  # noqa: E731 (a tiny helper)
    week_finds = [(w, c) for w, c in finds if in_week(w)]
    week_hunts = [(w, m) for w, m in hunts if in_week(w)]
    days = {local_day(w) for w, _ in week_finds} | {local_day(w) for w, _ in week_hunts}
    per_day = {}
    for w, _ in week_finds:
        per_day[local_day(w)] = per_day.get(local_day(w), 0) + 1
    distance = round(sum(m for _, m in week_hunts))
    return {
        "finds": len(week_finds),
        "distance": distance,
        "distance5": distance,
        "days": len(days),
        "bounty": sum(1 for _, c in week_finds if c >= BOUNTY_FROM),
        "night": sum(1 for w, _ in week_finds if _local_hour(w) >= NIGHT_FROM or _local_hour(w) < NIGHT_UNTIL),
        "double": max(per_day.values(), default=0),
        "weekend": sum(1 for w, _ in week_finds if local_day(w).weekday() >= 5),
        "hide": sum(1 for w in hides if in_week(w)),
        "prize": sum(1 for w in prizes if in_week(w)),
    }


def _local_hour(when):
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(LOCAL).hour


def challenge_list(numbers, claimed_ids, ids=None):
    """Each of this week's challenges with its progress: what the welcome page shows.

    ids: this week's challenge ids (week_challenges()); None lists every challenge in the pool.
    """
    out = []
    for cid in (ids if ids is not None else CHALLENGE_POOL):
        title, goal, _ = CHALLENGE_POOL[cid]
        progress = numbers.get(cid, 0)
        shown = min(progress, goal)
        text = f"{shown / 1000:.1f} / {goal / 1000:.0f} km" if cid in KM_CHALLENGES else f"{shown} / {goal}"
        out.append({"id": cid, "title": title, "goal": goal, "progress": shown, "text": text,
                    "done": progress >= goal, "claimed": cid in claimed_ids, "reward": CHALLENGE_REWARD})
    return out


def claim_problem(challenge_id, numbers, claimed_ids, ids=None):
    """Why this claim can't be paid, or None if it can. ids: this week's challenges."""
    if challenge_id not in CHALLENGE_POOL:
        return "No such challenge"
    if ids is not None and challenge_id not in ids:
        return "That challenge isn't on this week's list"
    if challenge_id in claimed_ids:
        return "You already claimed this one this week"
    if numbers.get(challenge_id, 0) < CHALLENGE_POOL[challenge_id][1]:
        return "Not done yet: keep walking!"
    return None


def today_local(now):
    return local_day(now)

