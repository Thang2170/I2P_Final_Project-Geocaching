import os

from flask import Flask, jsonify, redirect, render_template, request, url_for

from location import find_radius_m, haversine_m
from models import Treasure, db, seed_demo_data, seed_demo_hunt

from admin_api import admin_api
from auth_api import auth_api, current_user
from chat_api import chat_api
from coin_api import coin_api, found_treasure_ids
from coins import first_to_find
from feed_api import feed_api
from hunt_api import hunt_api
from hunt_game_api import hunt_game_api  # A: hunt races
from journey_resume_api import journey_resume_api  # A: carry on after losing signal
from scenery import random_scene
from collectible_api import collectible_api  # A: QR collectibles and 3D trophies
from health_api import health_api  # A: the ESP32 wearable and its health summary
from journey_api import journey_api
from leaderboard_api import leaderboard_api
from notify_api import notify_api
from onboarding_api import onboarding_api
from photo_api import photo_api
from profile_api import profile_api
from rate_limit import MIN_GAP_S
from friends_api import friends_api
from rating_api import rating_api
from route_api import route_api
from secret_key import KEY_FILE, choose_secret_key, new_key
from deploy_config import database_uri as configured_database, engine_options, missing_secret_key
from shop_api import shop_api
from challenge_api import challenge_api
from pwa_api import pwa_api
from riddle_api import riddle_api
from territory_api import territory_api
from zone_api import zone_api
from goal_api import goal_api
from weather_api import weather_api
from mode_api import mode_api
from safety_api import safety_api
from habit_api import habit_api
from journey_live_api import journey_live_api
from privacy_api import privacy_api
from report_api import report_api
from dnf_api import dnf_api
from replay_api import replay_api
from route_access_api import route_access_api
from heatmap_api import heatmap_api
from presenter_api import presenter_api
from prize_api import prize_api
from world_api import world_api
from trail_api import trail_api
from treasure_api import treasure_api
from walk_api import walk_api
from walk_proof import parse_mode
from walk_proof_api import walk_proof_api
from box_api import box_api  # B: six new ways to play (box_code, wanderer, ghost, team_lock, travelers, guide)
from ghost_api import ghost_api
from guide_api import guide_api
from band_api import band_api  # B: the band buzzes the way (pocket play, phase 2)
from team_api import team_api
from traveler_api import traveler_api
from wanderer_api import wanderer_api


def get_current_treasure(user=None):
    """Return the treasure the map aims at first.

    B: for a logged-in player, the oldest treasure they haven't found yet (see coins.first_to_find);
    otherwise the first one in the database.
    """
    user_id = getattr(user, "id", None)  # some page tests log in with a stand-in object that has no id
    treasures = db.session.execute(db.select(Treasure).order_by(Treasure.id)).scalars().all()
    from condition_api import hidden_ids  # B: skip rain / night treasures that are not out now
    hidden = hidden_ids(treasures, user_id)
    ids = [t.id for t in treasures if t.id not in hidden]
    found = found_treasure_ids(user_id) if user_id is not None else []
    target = first_to_find(ids, found)
    return db.session.get(Treasure, target) if target is not None else None


def _secret_key(app, database_uri):
    """SECRET_KEY from the environment, or a random one kept in instance/secret_key."""
    if database_uri.startswith("sqlite:///:memory:"):
        return new_key()  # tests: a throwaway key, and no file written
    path = os.path.join(app.instance_path, KEY_FILE)
    try:
        with open(path, encoding="utf-8") as f:
            saved = f.read()
    except FileNotFoundError:
        saved = None
    key, must_save = choose_secret_key(os.environ.get("SECRET_KEY"), saved)
    problem = missing_secret_key()  # A: on Vercel a made-up key logs everyone out (deploy_config.py)
    if problem:
        raise RuntimeError(problem)
    if must_save:
        try:
            os.makedirs(app.instance_path, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(key)
        except OSError:
            # A: a read-only host (Vercel) can't keep the file. The app still starts, but logins
            # end whenever the host restarts: set the SECRET_KEY environment variable there.
            app.logger.warning("SECRET_KEY is not set and %s can't be written; logins won't last", path)
    return key


def _add_error_pages(app):
    """B: a StepQuest page instead of Flask's plain one. Addresses under /api/ get JSON,
    because programs (the pages' own scripts) read those, not people."""
    from flask import jsonify, render_template, request

    def wants_json():
        return request.path.startswith("/api/")

    @app.errorhandler(404)
    def not_found(_error):
        if wants_json():
            return jsonify(error="Not found"), 404
        return render_template("error.html", code=404, title="Nothing here",
                               text="This page doesn't exist. Maybe the link is old, or a letter is off."), 404

    @app.errorhandler(405)
    def wrong_method(_error):
        if wants_json():
            return jsonify(error="That method is not allowed here"), 405
        return render_template("error.html", code=405, title="Not like that",
                               text="This page can't be opened that way."), 405

    from sqlalchemy.exc import DataError

    @app.errorhandler(DataError)
    def too_big(_error):
        # PostgreSQL (Neon) refuses text longer than its column and numbers too big for an
        # integer, where SQLite quietly took them. Say so politely instead of crashing.
        from models import db
        db.session.rollback()
        if wants_json():
            return jsonify(error="That value is too long or too big."), 400
        return render_template("error.html", code=400, title="That's too much",
                               text="Something you sent was too long or too big. Try something shorter."), 400

    @app.errorhandler(500)
    def broken(_error):
        if wants_json():
            return jsonify(error="Something went wrong on the server. Try again in a moment."), 500
        return render_template("error.html", code=500, title="Something went wrong",
                               text="That's on us, not you. Try again in a moment."), 500


def create_app(database_uri="sqlite:///geohunt.db"):
    """Build the Flask app.

    The default database is a file in the "instance" folder. Tests pass
    "sqlite:///:memory:" so they get a fresh, throwaway database and never touch
    a real one.
    """
    app = Flask(__name__)
    # B: an id bigger than a PostgreSQL integer can't exist, so /api/treasures/99999999999 is a
    # plain "not found" instead of a database error (set before any route is added)
    from werkzeug.routing import IntegerConverter

    class DatabaseId(IntegerConverter):
        def __init__(self, url_map, *args, **kwargs):
            kwargs.setdefault("max", 2 ** 31 - 1)
            super().__init__(url_map, *args, **kwargs)

    app.url_map.converters["int"] = DatabaseId
    app.register_blueprint(route_api)
    app.register_blueprint(treasure_api)
    app.register_blueprint(auth_api)
    app.register_blueprint(walk_api)
    app.register_blueprint(coin_api)
    app.register_blueprint(shop_api)
    app.register_blueprint(hunt_api)
    app.register_blueprint(hunt_game_api)
    app.register_blueprint(journey_resume_api)
    app.register_blueprint(collectible_api)
    app.jinja_env.globals["random_scene"] = random_scene  # A: random landscapes (scenery.py)
    app.register_blueprint(health_api)
    app.register_blueprint(chat_api)
    app.register_blueprint(notify_api)
    app.register_blueprint(rating_api)
    app.register_blueprint(friends_api)
    app.register_blueprint(profile_api)
    app.register_blueprint(journey_api)
    app.register_blueprint(feed_api)
    app.register_blueprint(photo_api)
    app.register_blueprint(leaderboard_api)
    app.register_blueprint(admin_api)
    app.register_blueprint(onboarding_api)
    app.register_blueprint(trail_api)  # B: Treasure Trail loops (trail_planner.py)
    app.register_blueprint(walk_proof_api)  # B: prove you walked (walk_proof.py)
    for blueprint in (band_api, box_api, ghost_api, guide_api, team_api, traveler_api, wanderer_api):
        app.register_blueprint(blueprint)  # B: six new ways to play
    app.register_blueprint(riddle_api)  # B: riddle chains (riddles.py)
    app.register_blueprint(challenge_api)  # B: streaks and weekly challenges (streaks.py)
    app.register_blueprint(pwa_api)  # B: install as an app (manifest, service worker)
    app.register_blueprint(territory_api)  # B: claim the campus (territory.py)
    app.register_blueprint(zone_api)  # B: heart-rate zone coach (zone_coach.py)
    app.register_blueprint(goal_api)  # B: health goals and milestones (goals.py)
    app.register_blueprint(weather_api)  # B: weather-aware routes (weather.py)
    app.register_blueprint(mode_api)  # B: try-hard and calm walks (modes.py)
    app.register_blueprint(safety_api)  # B: safety alerts from the band (safety.py)
    app.register_blueprint(habit_api)  # B: daily ring, streak freezes, sharing (habits.py)
    app.register_blueprint(journey_live_api)  # B: one live update while you walk
    app.register_blueprint(privacy_api)  # B: download my data, delete my band data (privacy.py)
    app.register_blueprint(report_api)  # B: the weekly health report (weekly_report.py)
    app.register_blueprint(dnf_api)  # B: "I couldn't find it" reports (dnf.py)
    app.register_blueprint(replay_api)  # B: hunt race replays (replay.py)
    app.register_blueprint(route_access_api)  # B: step-free routes (route_access.py)
    app.register_blueprint(heatmap_api)  # B: the campus heat map (heatmap.py)
    app.register_blueprint(presenter_api)  # B: presenter mode for the demo (presenter.py)
    app.register_blueprint(prize_api)  # B: prizes on treasures and the hider's share (rewards.py)
    app.register_blueprint(world_api)  # B: live numbers for the title screen (world.py)
    # B: login cookies are signed with this key. It is never a fixed text in the code any more
    # (anyone could read that in the repo); see secret_key.py.
    app.config["SECRET_KEY"] = _secret_key(app, database_uri)
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SQLALCHEMY_DATABASE_URI"] = database_uri
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = engine_options(database_uri)  # A: Neon wakes up cleanly (deploy_config.py)
    # B: the anti-spam waits (rate_limit.py). Tests use a throwaway in-memory database and post
    # many things quickly, so there the waits are off; tests of the waits switch them back on.
    testing = database_uri.startswith("sqlite:///:memory:")
    app.config["SPAM_GAPS"] = {kind: 0 for kind in MIN_GAP_S} if testing else dict(MIN_GAP_S)
    # B: prove you walked. "flag" (default): suspicious finds are paid and listed for an admin.
    # "block": they are refused. Set with the STEPQUEST_WALK_PROOF environment variable.
    app.config["WALK_PROOF"] = parse_mode(os.environ.get("STEPQUEST_WALK_PROOF"))
    # B: weather-aware routes (weather.py) ask Open-Meteo. Off in tests (they never call it),
    # and off if STEPQUEST_WEATHER=off.
    app.config["WEATHER"] = not testing and os.environ.get("STEPQUEST_WEATHER", "on").lower() != "off"
    app.config["ON_VERCEL"] = bool(os.environ.get("VERCEL"))  # A: Vercel sets VERCEL=1; turns on Speed Insights
    # B: the login cookie only travels over HTTPS ("python app.py" and hosting both use HTTPS).
    # Off in tests (their client talks plain http), and off if STEPQUEST_HTTP=1, for anyone who
    # really has to run without HTTPS (browsers still accept it on http://localhost).
    app.config["SESSION_COOKIE_SECURE"] = not testing and os.environ.get("STEPQUEST_HTTP") != "1"
    # B: TEST_DATABASE_URL runs the tests on a real PostgreSQL (pg_tests.py): each test app gets its
    # own empty schema there instead of an SQLite database in memory, deleted when the app goes.
    import pg_tests
    test_postgres = pg_tests.test_database_url() if testing else None
    if test_postgres:
        schema = pg_tests.new_schema_name()
        pg_tests.make_schema(test_postgres, schema)
        app.config["SQLALCHEMY_DATABASE_URI"] = test_postgres
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = pg_tests.engine_options(schema)
    db.init_app(app)

    # Create the tables (if missing) and save the demo treasure on the first run.
    with app.app_context():
        db.create_all()
        if testing:  # B: make the test database as strict as PostgreSQL (strict_db.py)
            import strict_db
            strict_db.watch(db.session)
            strict_db.watch_queries(db.engine)
        # B: close this app's database connections when the app is thrown away (or Python stops).
        # Without this, each of the ~1300 test apps left one open: an "unclosed database" warning each.
        import weakref
        weakref.finalize(app, db.engine.dispose)
        if test_postgres:
            weakref.finalize(app, pg_tests.drop_schema, test_postgres, schema)  # (runs after the dispose)
        try:  # B: indexes for the link columns, also on databases made before (db_indexes.py)
            from db_indexes import add_missing_indexes
            add_missing_indexes(db)
        except Exception as err:  # never stop the app over a missing speed-up
            app.logger.warning("Could not add the database indexes: %s", err)
        seed_demo_data()
        seed_demo_hunt()

    @app.route("/")
    def home():
        # A: the map is for logged-in players, so send everyone else to the login page first.
        # "next" remembers the full address (e.g. /?drag) so login can bring them back to it.
        user = current_user()
        if user is None:
            return redirect(url_for("auth_api.login_page", next=request.full_path.rstrip("?")))

        treasure = get_current_treasure(user)
        if treasure is None:
            return "No treasures in the database yet.", 404
        return render_template("map.html", treasure=treasure.to_dict())

    @app.route("/welcome")
    def welcome():
        """C's landing page that introduces the app. Anyone can see it."""
        return render_template("index.html")

    @app.route("/api/distance")
    def distance():
        try:
            lat = float(request.args["lat"])
            lon = float(request.args["lon"])
        except (KeyError, ValueError):
            return jsonify(error="Need numeric lat and lon"), 400

        # Optional treasure_id: measure to the treasure the player tapped on the map.
        # Without it we keep the old behaviour (the first treasure).
        treasure_id = request.args.get("treasure_id")
        if treasure_id is None:
            treasure = get_current_treasure()
        else:
            try:
                wanted = int(treasure_id)
            except ValueError:
                return jsonify(error="treasure_id must be a whole number"), 400
            # (an id too big for the database can't exist: Neon would refuse to even look)
            treasure = db.session.get(Treasure, wanted) if 0 < wanted < 2 ** 31 else None

        if treasure is None:
            return jsonify(error="No such treasure"), 404

        meters = haversine_m(lat, lon, treasure.lat, treasure.lon)
        # B: a poor GPS fix gets a slightly bigger circle (location.find_radius_m), and the map's
        # hot-and-cold line compares with the distance it saw last time (warmth.py)
        radius = find_radius_m(request.args.get("accuracy"))
        previous = None
        try:
            previous = float(request.args["prev"])
        except (KeyError, ValueError):
            pass
        if previous is not None and not 0 <= previous < 40_000_000:
            previous = None  # not a distance on Earth (also catches nan and inf)
        from warmth import feel
        return jsonify(treasure=treasure.name, meters=round(meters, 1), found=meters <= radius,
                       radius_m=radius, feel=feel(previous, meters, radius))

    _add_error_pages(app)  # B: StepQuest pages for "not found" and "something went wrong"
    from gzip_responses import add_compression
    add_compression(app)  # B: gzip styles, scripts, pages and JSON (gzip_responses.py)
    return app


# The app that "python app.py" runs, and that the page tests import.
app = create_app(configured_database())  # A: DATABASE_URL (Neon on Vercel) or the local SQLite file


if __name__ == "__main__":
    # Debug mode lets anyone who can reach the page run code on this computer, and
    # host 0.0.0.0 lets the whole Wi-Fi reach it. So debug is OFF unless you ask:
    #   $env:FLASK_DEBUG = "1"; python app.py
    debug = os.environ.get("FLASK_DEBUG") == "1"
    app.run(host="0.0.0.0", port=5000, debug=debug, ssl_context="adhoc")
