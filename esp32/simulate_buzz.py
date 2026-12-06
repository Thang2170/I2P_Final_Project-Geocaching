"""Pretend to be the band's vibration motor: print each buzz StepQuest sends (owner: A).

Start Eyes-free mode on the phone (or /eyes-free?drag on the PC), then:

    python esp32/simulate_buzz.py --server http://127.0.0.1:5000 --token YOUR_DEVICE_TOKEN

It asks /api/band/buzz the way the band does (once a second while guiding, every 3 s when not)
and plays the answer through buzz_math.Buzzer, the same code the ESP32 runs. Each time the motor
starts a pattern it prints it: "." a short tap, "-" a long buzz, "==" a very long one.
Runs on the PC with normal Python. Ctrl+C stops it.
"""

import argparse
import os
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buzz_math import Buzzer  # noqa: E402

TICK_MS = 20


def describe(pattern):
    """The on parts of a pattern as marks: [60, 120, 60] -> ". ."."""
    marks = []
    for i, part in enumerate(pattern):
        if i % 2 == 0:
            marks.append("." if part <= 100 else ("-" if part <= 400 else "=="))
    return " ".join(marks)


def main():
    parser = argparse.ArgumentParser(description="Print the buzzes the StepQuest band would play.")
    parser.add_argument("--server", default="http://127.0.0.1:5000")
    parser.add_argument("--token", required=True, help="from the Health page: Pair a new band")
    args = parser.parse_args()
    url = args.server.rstrip("/") + "/api/band/buzz"

    buzzer = Buzzer()
    poll_ms, last_ask, was_on, kind = 0, -10 ** 9, False, "idle"
    print("Listening like the band. Start Eyes-free mode on the phone. Ctrl+C stops.")
    while True:
        now = int(time.monotonic() * 1000)
        if now - last_ask >= poll_ms:
            last_ask = now
            try:
                r = requests.get(url, headers={"Authorization": f"Bearer {args.token}"}, timeout=5, verify=False)
            except requests.RequestException as err:
                print(f"(no connection: {err.__class__.__name__}, trying again)")
                poll_ms = 3000
                continue
            if r.status_code != 200:
                raise SystemExit(f"The server said {r.status_code}: {r.text[:200]}")
            answer = r.json()
            if answer["kind"] != kind:
                kind = answer["kind"]
                if kind == "idle":
                    print("(quiet: nothing is being guided)")
            buzzer.take(answer, now)
            poll_ms = answer["poll_ms"]
        on = buzzer.motor(now)
        if on and not was_on and buzzer.diff(now, buzzer.started) < TICK_MS * 2:
            print(f"[{kind.upper()}] {describe(buzzer.pattern)}", flush=True)
        was_on = on
        time.sleep(TICK_MS / 1000)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
