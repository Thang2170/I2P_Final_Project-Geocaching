"""Rewards around a find: the hider's share, player prizes, and the "why" lines (owner: B).

Plain Python with no Flask and no database, so it is easy to test. coin_api.py and prize_api.py
use these rules; the map only shows what Python decides.

- The hider's share: when someone finds your treasure, you get HIDER_SHARE coins too
  (HIDER_SHARE_LOVED if players rate it LOVED_FROM_STARS or more), up to HIDER_DAILY_CAP a day.
  So hiding good treasures in good places pays, not just finding them.
- Prizes: any player can put some of their own coins on a treasure as a prize. The next player
  who finds it (not the one who put it there) wins the whole pot. A way to spend coins that
  pulls other players to a spot: your own treasure, or a lonely one you like.
- reward_lines(): the lines of the "+18 coins!" card after a find, so the player sees why.
"""

HIDER_SHARE = 3
HIDER_SHARE_LOVED = 5
LOVED_FROM_STARS = 4.0
LOVED_MIN_RATINGS = 2
HIDER_DAILY_CAP = 15

PRIZE_AMOUNTS = (5, 10, 20)
PRIZE_POT_MAX = 100


def is_loved(average, count):
    """Rated well by enough players to earn the bigger share."""
    return average is not None and count >= LOVED_MIN_RATINGS and average >= LOVED_FROM_STARS


def hider_share(paid_today, average=None, count=0):
    """Coins the hider gets for this find. paid_today: hider shares they already got today."""
    share = HIDER_SHARE_LOVED if is_loved(average, count) else HIDER_SHARE
    return max(0, min(share, HIDER_DAILY_CAP - paid_today))


def parse_prize(value):
    """The prize a player asked for, as a whole number, or ValueError with the words to show."""
    amount = None
    if isinstance(value, (int, str)) and not isinstance(value, bool):
        try:
            amount = int(str(value).strip())
        except ValueError:
            amount = None
    if amount not in PRIZE_AMOUNTS:
        raise ValueError(f"Pick a prize of {', '.join(map(str, PRIZE_AMOUNTS[:-1]))} or {PRIZE_AMOUNTS[-1]} coins.")
    return amount


def prize_problem(amount, balance, pot_now):
    """Why this prize can't be added, or None. pot_now: the coins already waiting on this treasure."""
    if balance < amount:
        return f"You have {balance} coins: not enough for a {amount}-coin prize."
    if pot_now + amount > PRIZE_POT_MAX:
        room = PRIZE_POT_MAX - pot_now
        if room < PRIZE_AMOUNTS[0]:
            return f"This treasure's prize is already {pot_now} coins, the most it can hold."
        return f"This treasure's prize is already {pot_now} coins: you can add up to {room} more."
    return None


def prize_note(pot):
    """One line for the treasure's info board."""
    if pot <= 0:
        return ""
    return f"Prize waiting: +{pot} coins from other players for the next finder!"


def reward_lines(parts, prizes=()):
    """The lines of the reward card: [{"text", "coins"}], in order, adding up to the total.

    parts: treasure_value.breakdown(). prizes: [(sponsor name, coins)] won with this find.
    """
    lines = [{"text": "Treasure found", "coins": parts["base"]}]
    if parts["waiting"]:
        days = parts["idle_days"]
        lines.append({"text": f"Nobody found it for {days} day{'s' if days != 1 else ''}",
                      "coins": parts["waiting"]})
    if parts["crowd"]:
        lines.append({"text": "Lots of players found it this week", "coins": parts["crowd"]})
    if parts["limit"]:
        lines.append({"text": "Lowest value" if parts["limit"] > 0 else "Highest value",
                      "coins": parts["limit"]})
    for sponsor, coins in prizes:
        lines.append({"text": f"Prize from {sponsor}", "coins": coins})
    return lines


def reward_total(lines):
    return sum(line["coins"] for line in lines)


def hider_text(finder, treasure, coins):
    """The bell's words for the hider."""
    return f'{finder} found your treasure "{treasure}": +{coins} coins for you'
