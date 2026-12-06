"""Pocket play, phase 2: the band on your wrist buzzes the way to go. Owner: B (rules), A (band).

The phone already works out the guidance every 2 seconds (guide.py). The server keeps the latest
buzz for each player, and the band asks for it about once a second with its device token (the
same token it uploads health readings with). No Bluetooth: Safari on iPhone can't use Web
Bluetooth, but every phone can share a hotspot.

Plain Python, no Flask, so the tests can check every rule. band_api.py stores and serves it;
esp32/buzz_math.py plays it on the motor.
"""

# What a buzz is about. The band repeats each kind at its own pace.
DIRECTION, CROSSING, FOUND, IDLE = "direction", "crossing", "found", "idle"

STALE_S = 8              # the page asks every 2 s: older than this, the phone has stopped guiding
BAND_SEEN_S = 10         # the band asked this recently: the page says it is buzzing too
POLL_GUIDING_MS = 1000   # how often the band asks while you are being guided
POLL_IDLE_MS = 3000      # ... and while not: saves some battery, and Start still buzzes within 3 s
REPEAT_MS = {DIRECTION: 5000, CROSSING: 3000, FOUND: 0}   # 0: play once


def kind_of(answer):
    """Which kind of buzz a guide answer (guide.py) is."""
    if answer.get("found"):
        return FOUND
    if answer.get("paused"):
        return CROSSING
    return DIRECTION


def next_seq(saved, pattern, kind):
    """The buzz number. It goes up only when the buzz changes, so the band plays a new one at
    once and keeps the same one on its own repeat pace. saved: (pattern, kind, seq) or None."""
    if saved is None:
        return 1
    old_pattern, old_kind, old_seq = saved
    return old_seq if (list(old_pattern), old_kind) == (list(pattern), kind) else old_seq + 1


def band_answer(pattern, kind, seq, age_s):
    """What the band plays. age_s: seconds since the phone last asked (None: never)."""
    if not pattern or kind == IDLE or age_s is None or age_s > STALE_S:
        return {"pattern": [], "kind": IDLE, "seq": seq or 0, "repeat_ms": 0, "poll_ms": POLL_IDLE_MS}
    return {"pattern": list(pattern), "kind": kind, "seq": seq,
            "repeat_ms": REPEAT_MS[kind], "poll_ms": POLL_GUIDING_MS}


def band_is_on(asked_age_s):
    """Has the band asked recently enough to say "your band is buzzing too"?"""
    return asked_age_s is not None and asked_age_s <= BAND_SEEN_S
