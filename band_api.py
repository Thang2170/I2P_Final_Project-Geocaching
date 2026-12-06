"""Pocket play, phase 2: the band buzzes the way (rules in band_buzz.py). Owner: B.

    GET  /api/band/buzz    the band asks; header "Authorization: Bearer <device token>"
    POST /api/guide/stop   the eyes-free page stopped: the band goes quiet at once

/api/guide/<id> (guide_api.py) calls remember_for_band() with every answer, so the band plays
the same buzz the phone does. Kept in the database, not in memory: on Vercel each request may
run in a different copy of the app.
"""

import json
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from auth_api import current_user
from band_buzz import IDLE, band_answer, band_is_on, kind_of, next_seq
from health_api import HealthDevice, hash_token
from models import db

band_api = Blueprint("band_api", __name__)


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)   # naive UTC: SQLite and PostgreSQL agree


def _age_s(at, now):
    if at is None:
        return None
    return (now - (at.astimezone(timezone.utc).replace(tzinfo=None) if at.tzinfo else at)).total_seconds()


class BandBuzz(db.Model):
    """The latest buzz for one player: what the phone was told last, and when the band last asked."""

    __tablename__ = "band_buzzes"
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    pattern = db.Column(db.String(200), nullable=False, default="[]")   # JSON: ms on, off, on, ...
    kind = db.Column(db.String(20), nullable=False, default=IDLE)
    seq = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=True)
    band_asked_at = db.Column(db.DateTime, nullable=True)


def _row(user_id):
    return db.session.get(BandBuzz, user_id)


def remember_for_band(user_id, answer):
    """Keep the buzz of a guide answer for the band. Returns True if the band is listening."""
    row = _row(user_id)
    pattern, kind = answer.get("buzz") or [], kind_of(answer)
    saved = (json.loads(row.pattern), row.kind, row.seq) if row else None
    if row is None:
        row = BandBuzz(user_id=user_id)
        db.session.add(row)
    row.seq = next_seq(saved, pattern, kind)
    row.pattern, row.kind, row.updated_at = json.dumps(pattern), kind, _now()
    db.session.commit()
    return band_is_on(_age_s(row.band_asked_at, _now()))


@band_api.route("/api/band/buzz")
def band_buzz():
    """The band asks what to play (no login cookie: it proves itself with its token)."""
    header = request.headers.get("Authorization", "")
    token = header[7:].strip() if header.startswith("Bearer ") else ""
    device = db.session.execute(db.select(HealthDevice).where(
        HealthDevice.token_hash == hash_token(token))).scalar_one_or_none() if token else None
    if device is None:
        return jsonify(error="Unknown device: pair it on the Health page and copy its token"), 401
    now = _now()
    row = _row(device.user_id)
    if row is None:
        row = BandBuzz(user_id=device.user_id)
        db.session.add(row)
    row.band_asked_at = now
    db.session.commit()
    return jsonify(band_answer(json.loads(row.pattern or "[]"), row.kind, row.seq, _age_s(row.updated_at, now)))


@band_api.route("/api/guide/stop", methods=["POST"])
def guide_stop():
    """The page stopped guiding (Stop, or the page was closed): the band goes quiet now,
    instead of buzzing an old direction until it goes stale."""
    me = current_user()
    if me is None:
        return jsonify(error="Log in first"), 401
    row = _row(me.id)
    if row is not None and row.kind != IDLE:
        row.pattern, row.kind, row.seq = "[]", IDLE, row.seq + 1
        db.session.commit()
    return jsonify(stopped=True)
