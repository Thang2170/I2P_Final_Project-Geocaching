"""Street crossings kept in the database as players walk new places (owner: B).

When a route is outside the saved areas (crossings_data.py) and Overpass answers, route_api.py
calls remember(): the crossings of a slightly bigger area are kept (tables crossing_areas and
stored_crossings), so the next walk nearby needs no outside request. Works on the live site too,
where the app cannot write files. The rules are in saved_crossings.py.
"""

from datetime import datetime, timezone

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from models import CrossingArea, StoredCrossing, db
from saved_crossings import covers, inside, is_fresh


def _has_db():
    return "sqlalchemy" in current_app.extensions  # some route tests run without a database


def stored_for(box, now=None):
    """(crossings, fresh) from the newest kept area that holds the whole box, or None."""
    if not _has_db():
        return None
    now = now or datetime.now(timezone.utc)
    areas = db.session.execute(db.select(CrossingArea).order_by(CrossingArea.saved_at.desc())).scalars().all()
    area = next((a for a in areas if covers((a.south, a.west, a.north, a.east), box)), None)
    if area is None:
        return None
    rows = db.session.execute(db.select(StoredCrossing).where(
        StoredCrossing.lat.between(area.south, area.north),
        StoredCrossing.lon.between(area.west, area.east))).scalars().all()
    found = [{"id": int(r.osm_id), "lat": r.lat, "lon": r.lon, "kind": r.kind} for r in rows]
    return found, is_fresh(area.saved_at, now)


def remember(area, found):
    """Keep the crossings Overpass found in area. Old crossings inside it are replaced (so removed
    ones go too), and older kept areas inside it are dropped. Best effort: if the database says no
    (two players saving the same spot at once), nothing is kept and the walk goes on."""
    if not _has_db():
        return False
    south, west, north, east = area
    ids = [str(c["id"]) for c in found]
    try:
        db.session.execute(db.delete(StoredCrossing).where(
            StoredCrossing.lat.between(south, north), StoredCrossing.lon.between(west, east)))
        if ids:
            db.session.execute(db.delete(StoredCrossing).where(StoredCrossing.osm_id.in_(ids)))
        db.session.execute(db.delete(CrossingArea).where(
            CrossingArea.south >= south, CrossingArea.west >= west,
            CrossingArea.north <= north, CrossingArea.east <= east))
        db.session.add(CrossingArea(south=south, west=west, north=north, east=east))
        db.session.add_all(StoredCrossing(osm_id=str(c["id"]), lat=c["lat"], lon=c["lon"], kind=c["kind"][:40])
                           for c in found if inside(area, c["lat"], c["lon"]))
        db.session.commit()
        return True
    except SQLAlchemyError as err:
        db.session.rollback()
        current_app.logger.warning("Could not keep crossings: %s", err)
        return False
