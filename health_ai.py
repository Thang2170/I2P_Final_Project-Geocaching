"""After a walk, a free LOCAL AI writes a short coach-style summary (owner: A).

It uses Ollama (https://ollama.com), which runs an open model on your own computer's GPU:
free, no account, and the health data never leaves the computer. If Ollama isn't running
(for example on PythonAnywhere, which has no GPU), we use health.rules_advice instead,
so the page always has an answer.

Settings (environment variables, both optional):
  OLLAMA_URL    default http://127.0.0.1:11434
  OLLAMA_MODEL  default qwen2.5:7b
"""

import os

import requests

from health import rules_advice

TIMEOUT_S = 120   # the first answer can take a while: the model has to load into the GPU
KEEP_LOADED = "2h"  # Ollama forgets the model after 5 minutes, then the next answer is slow again
# How hard each heart-rate zone feels. WHY here: the small model called light walks "moderate",
# so Python decides how hard the walk was and the model only says it.
EFFORT = {"Very light": "very easy", "Light": "easy", "Moderate": "moderate", "Hard": "hard", "Maximum": "very hard"}


class AIError(Exception):
    """The local AI couldn't answer."""


def ollama_url():
    return os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")


def ollama_model():
    return os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")


def measured_lines(summary):
    """Only the numbers the band really measured. WHY: when we sent empty ones too, the small
    model made up a story about them (such as a "very light zone" on a walk with no heart rate)."""
    s = summary
    lines = [f"duration {s['minutes']} min"]
    if s["steps"]:
        lines.append(f"steps {s['steps']}, cadence {s['cadence_spm']} steps/min")
    if s["hr_avg"]:
        zones = ", ".join(f"{z['name']} {z['minutes']} min" for z in s["zones"])
        lines.append(f"heart rate avg {s['hr_avg']} bpm, max {s['hr_max']}, age {s['age']}")
        lines.append(f"time in heart-rate zones: {zones}")
    if s["spo2_avg"] is not None:
        lines.append(f"blood oxygen avg {s['spo2_avg']} %, lowest {s['spo2_min']} %")
    return lines


def main_zone(summary):
    """The name of the heart-rate zone the walk spent the most time in."""
    return max(summary["zones"], key=lambda zone: zone["minutes"])["name"]


def next_goal(summary):
    """The goal for the next walk. Python picks it: the model once told a brisk walker to slow down."""
    if summary["hr_avg"] and main_zone(summary) in ("Hard", "Maximum"):
        return "walk a little slower, so the heart works less hard"
    if summary["cadence_spm"] < 100:
        return "aim for 100 steps a minute"
    return "keep this pace and walk 5 minutes longer"


def build_prompt(summary):
    """What we ask the AI. It gets our computed numbers and facts, and strict rules:
    stay friendly and short, never diagnose, say that the numbers are estimates."""
    has_heart = bool(summary["hr_avg"])
    numbers = "\n".join(f"- {line}" for line in measured_lines(summary))
    facts = "\n".join(f"- {tip}" for tip in rules_advice(summary))
    if has_heart:
        zone = main_zone(summary)
        third = f"say that most of the walk was in the {zone} heart-rate zone, so it was {EFFORT[zone]} for their heart;"
        missing = ""
    else:
        third = "what their step pace says about the walk;"
        missing = "The band has no heart-rate reading for this walk, so do not write about the heart or zones. "
    return (
        "You are a friendly walking coach in a student fitness game called StepQuest.\n"
        "Here is one walk measured by a cheap wrist sensor (all numbers are estimates):\n"
        f"{numbers}\n"
        "Facts already worked out:\n"
        f"{facts}\n\n"
        "Write 4 short sentences to the walker (say \"you\"):\n"
        "1. what they did well, quoting at least two of the numbers above;\n"
        f"2. their goal for the next walk: {next_goal(summary)};\n"
        f"3. {third}\n"
        "4. tell them to slow down if they feel dizzy or out of breath.\n"
        f"{missing}"
        "Use simple English. Do not diagnose any illness, do not invent numbers that are not above, "
        "and write nothing about the weather, water, stretching or shoes. "
        "No lists or headings in your answer."
    )


def ask_ollama(prompt):
    """The local model's answer, or raise AIError."""
    try:
        response = requests.post(f"{ollama_url()}/api/generate", timeout=TIMEOUT_S, json={
            "model": ollama_model(), "prompt": prompt, "stream": False,
            "keep_alive": KEEP_LOADED,
            "options": {"temperature": 0.4, "num_predict": 220},
        })
    except requests.RequestException as err:
        raise AIError(f"The local AI isn't running ({err.__class__.__name__})") from err
    if response.status_code != 200:
        raise AIError(f"The local AI answered with error {response.status_code}")
    try:
        text = response.json()["response"].strip()
    except (KeyError, ValueError, AttributeError) as err:
        raise AIError("The local AI sent an unexpected answer") from err
    if not text:
        raise AIError("The local AI sent an empty answer")
    return text


def analyse(summary):
    """{"text", "source"}: the AI's summary, or our rules when the AI isn't available."""
    if not summary["steps"] and not summary["hr_avg"]:  # nothing to coach: the AI would only guess
        return {"text": " ".join(rules_advice(summary)), "source": "StepQuest rules"}
    try:
        return {"text": ask_ollama(build_prompt(summary)), "source": f"local AI ({ollama_model()})"}
    except AIError as err:
        return {"text": " ".join(rules_advice(summary)), "source": "StepQuest rules", "note": str(err)}
