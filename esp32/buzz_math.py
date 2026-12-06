"""Plays the server's buzz on the band's vibration motor (owner: A). Pocket play, phase 2.

Runs on the ESP32 (MicroPython) AND on the PC: tests/test_band.py checks it, and
simulate_buzz.py uses it to print the buzzes. No time calls in here: the caller passes "now" in
milliseconds and a diff function (time.ticks_diff on the ESP32, where the clock wraps around).

The server sends {"pattern": [ms on, off, on, ...], "seq": n, "repeat_ms": ms}. A new seq plays at
once; the same seq plays again every repeat_ms (0: once only).
"""


def _minus(a, b):
    return a - b


def motor_on(pattern, elapsed_ms):
    """Is the motor on this many milliseconds into the pattern? Even places are on, odd are off."""
    if elapsed_ms < 0:
        return False
    t = 0
    for i, part in enumerate(pattern):
        t += part
        if elapsed_ms < t:
            return i % 2 == 0
    return False


class Buzzer:
    def __init__(self, diff=_minus):
        self.diff = diff
        self.seq = None
        self.pattern = []
        self.repeat_ms = 0
        self.started = None    # when the pattern last started playing (ms), None: not playing

    def take(self, answer, now):
        """A new answer from the server."""
        pattern = answer.get("pattern") or []
        self.repeat_ms = answer.get("repeat_ms") or 0
        if not pattern:
            self.pattern, self.started, self.seq = [], None, answer.get("seq")
            return
        if answer.get("seq") != self.seq:
            self.seq, self.pattern, self.started = answer.get("seq"), list(pattern), now

    def motor(self, now):
        """Should the motor be on right now? Call it every loop (20 ms is fine: the shortest tap is 60)."""
        if self.started is None:
            return False
        elapsed = self.diff(now, self.started)
        if self.repeat_ms and elapsed >= max(self.repeat_ms, sum(self.pattern)):
            self.started, elapsed = now, 0
        return motor_on(self.pattern, elapsed)
