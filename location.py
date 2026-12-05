from math import asin, cos, isfinite, radians, sin, sqrt

EARTH_RADIUS_M = 6_371_000
FOUND_RADIUS_M = 20
# B: phone GPS near tall buildings is often 20 to 40 m off, so a player standing on the spot could
# be told "too far". When the phone says its fix is poor, the circle grows with it, up to this much.
MAX_FOUND_RADIUS_M = 35


def haversine_m(lat1, lon1, lat2, lon2):
    """Return the distance in meters between two GPS points (inputs in degrees)."""
    # sin() and cos() want radians, but GPS gives degrees
    phi1, phi2 = radians(lat1), radians(lat2)
    d_phi = radians(lat2 - lat1)
    d_lambda = radians(lon2 - lon1)

    a = sin(d_phi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_M * asin(sqrt(a))


def is_near(lat1, lon1, lat2, lon2, threshold_m=FOUND_RADIUS_M):
    """Return True if the two GPS points are within threshold_m meters of each other."""
    return haversine_m(lat1, lon1, lat2, lon2) <= threshold_m


def find_radius_m(accuracy_m=None):
    """B: how close counts as "at the treasure", given how sure the phone is of its position.

    accuracy_m is the phone's own estimate (the browser's coords.accuracy, in metres). A good fix
    keeps the normal FOUND_RADIUS_M; a poor one grows the circle to match, but never past
    MAX_FOUND_RADIUS_M. No number, or a nonsense one, keeps the normal circle.
    """
    try:
        accuracy = float(accuracy_m)
    except (TypeError, ValueError):
        return FOUND_RADIUS_M
    if not isfinite(accuracy) or accuracy <= 0:
        return FOUND_RADIUS_M
    return round(min(MAX_FOUND_RADIUS_M, max(FOUND_RADIUS_M, accuracy)))
