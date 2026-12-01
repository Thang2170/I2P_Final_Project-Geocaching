"""A 3D-printable case (a "pod") for the StepQuest wristband (owner: A).

Run it from the project folder:   python esp32/case/make_case.py
It writes three STL files next to this script, ready for Bambu Studio:
  pod_base.stl   the tray: skin window for the heart sensor, two USB-C openings, two strap slots
  pod_lid.stl    a push-on lid
  fit_test.stl   only the bottom 5 mm of the base (about 15 minutes) to check the fit first

Plain Python, no extra library. Every size is a number at the top (in millimetres): change one
and run the script again. The shape is built only from boxes: solid boxes minus hole boxes.

Directions (looking at the band on your wrist):
  x = around the wrist (the way the strap runs), y = along the arm, z = up from the skin.
"""

import os
import struct

# ---- your parts (measured, in mm) ---------------------------------------------------------
SPARE = 0.5                      # extra room on each side of a part, so it slides in
MAX30102 = (19, 14)              # green heart-rate board (x, y); its pins point up
MPU6050 = (21, 16)               # motion board (x, y); its pins point up
BATTERY = (40, 30, 4)            # 403040 LiPo: 40 x 30, 4 mm thick
TP4056 = (17, 26)                # USB-C charger board (x, y)
C3_MINI = (18, 22.5)             # ESP32-C3 SuperMini (x, y)
STRAP_WIDTH = 38                 # the velcro
STRAP_SLOT = 4.5                 # slot thickness: room for velcro up to about 4 mm thick
SLOT_LENGTH = STRAP_WIDTH + 2    # 1 mm spare at each edge of the strap

# ---- the case -----------------------------------------------------------------------------
WALL = 3
FLOOR = 2
POCKET_DEPTH = 0.8               # the sensor boards sit in shallow pockets in the floor
INNER = (44, 58, 17)             # room inside (x, y, height). 17 high: pins + wire bends
LUG_HEIGHT = 5                   # the bars the strap goes through
LUG_BAR = 3
LID_PLATE = 2
LID_LIP = 2                      # how far the lid's rim reaches into the base
LID_RIM = 1.2
LID_GAP = 0.2                    # between the rim and the base wall (a push fit)
USB_HOLE = (13, 8)               # a USB-C plug's plastic end is about 12.4 x 6.5
FIT_TEST_HEIGHT = 5

OUTER_X = INNER[0] + 2 * WALL    # 50
OUTER_Y = INNER[1] + 2 * WALL    # 64
BASE_HEIGHT = FLOOR + INNER[2]   # 19


def pocket(part):
    """A board's size plus SPARE on every side."""
    return (part[0] + 2 * SPARE, part[1] + 2 * SPARE)


# Where things go inside (x, y of the lower-left corner). The two sensor boards lie on the floor
# at the arm end, the battery lies flat at the hand end, and the charger and the ESP32 lie on top
# of the battery with their USB-C ports against the end wall.
MAX_AT = (WALL + 1, WALL + 1)
MPU_AT = (MAX_AT[0] + pocket(MAX30102)[0] + 1, WALL + 1)
BATTERY_AT = (WALL + 1, OUTER_Y - WALL - pocket(BATTERY)[1])
TP4056_AT = (WALL + 1, OUTER_Y - WALL - TP4056[1])
C3_AT = (OUTER_X - WALL - 1 - C3_MINI[0], OUTER_Y - WALL - C3_MINI[1])
BOARDS_BOTTOM = FLOOR + BATTERY[2] + 0.3     # the battery plus a layer of tape under the boards
PORT_MIDDLE = BOARDS_BOTTOM + 1.6 + 1.6      # board 1.6 thick, USB-C socket centre 1.6 above it

# The skin window: the sensor chip sits in the middle of the green board.
WINDOW = (13, 10)


def box(x0, y0, z0, x1, y1, z1):
    return (x0, y0, z0, x1, y1, z1)


def base_shape():
    """(solid boxes, hole boxes) for the base."""
    solids = [box(0, 0, 0, OUTER_X, OUTER_Y, BASE_HEIGHT)]
    holes = [box(WALL, WALL, FLOOR, OUTER_X - WALL, OUTER_Y - WALL, BASE_HEIGHT)]

    # Strap lugs at both x ends: a bar held by two posts, with a slot between bar and wall.
    slot_y0 = (OUTER_Y - SLOT_LENGTH) / 2
    bar_y0 = slot_y0 - LUG_BAR           # the posts are as wide as the bar is thick
    bar_y1 = OUTER_Y - bar_y0
    for side in (-1, 1):
        wall_x = 0 if side < 0 else OUTER_X
        gap_x = wall_x + side * STRAP_SLOT
        bar_x = gap_x + side * LUG_BAR
        x0, x1 = sorted((wall_x, bar_x))
        solids.append(box(x0, bar_y0, 0, x1, bar_y1, LUG_HEIGHT))
        g0, g1 = sorted((wall_x, gap_x))
        holes.append(box(g0, bar_y0 + LUG_BAR, 0, g1, bar_y1 - LUG_BAR, LUG_HEIGHT))

    # Pockets for the two sensor boards, and the skin window under the heart sensor.
    for part, (x, y) in ((MAX30102, MAX_AT), (MPU6050, MPU_AT)):
        w, d = pocket(part)
        holes.append(box(x, y, FLOOR - POCKET_DEPTH, x + w, y + d, FLOOR))
    w, d = pocket(MAX30102)
    wx = MAX_AT[0] + (w - WINDOW[0]) / 2
    wy = MAX_AT[1] + (d - WINDOW[1]) / 2
    holes.append(box(wx, wy, 0, wx + WINDOW[0], wy + WINDOW[1], FLOOR))

    # USB-C openings in the hand-end wall, in front of the charger and the ESP32.
    for part, (x, _) in ((TP4056, TP4056_AT), (C3_MINI, C3_AT)):
        middle = x + part[0] / 2
        holes.append(box(middle - USB_HOLE[0] / 2, OUTER_Y - WALL, PORT_MIDDLE - USB_HOLE[1] / 2,
                         middle + USB_HOLE[0] / 2, OUTER_Y, PORT_MIDDLE + USB_HOLE[1] / 2))
    return solids, holes


def lid_shape():
    """A flat plate with a rim underneath that pushes into the base. Printed plate-down."""
    rim0 = WALL + LID_GAP
    solids = [box(0, 0, 0, OUTER_X, OUTER_Y, LID_PLATE),
              box(rim0, rim0, LID_PLATE, OUTER_X - rim0, OUTER_Y - rim0, LID_PLATE + LID_LIP)]
    inside = rim0 + LID_RIM
    holes = [box(inside, inside, LID_PLATE, OUTER_X - inside, OUTER_Y - inside, LID_PLATE + LID_LIP)]
    return solids, holes


def fit_test_shape():
    """The base cut off at FIT_TEST_HEIGHT: floor, pockets, window and strap slots."""
    solids, holes = base_shape()
    cut = [box(*b[:5], min(b[5], FIT_TEST_HEIGHT)) for b in solids]
    return cut, holes


def triangles(solids, holes):
    """Turn boxes into a closed surface of triangles.

    WHY a grid: every box edge becomes a grid line, so the space splits into small cells that are
    either fully solid or fully empty. A cell is solid if it is in a solid box and in no hole.
    Wherever a solid cell touches an empty one we add a square (two triangles), facing outwards.
    That gives a watertight shape without any 3D library.
    """
    xs, ys, zs = (sorted({b[i] for b in solids + holes} | {b[i + 3] for b in solids + holes})
                  for i in range(3))

    def inside(b, x, y, z):
        return b[0] <= x < b[3] and b[1] <= y < b[4] and b[2] <= z < b[5]

    def solid(i, j, k):
        if not (0 <= i < len(xs) - 1 and 0 <= j < len(ys) - 1 and 0 <= k < len(zs) - 1):
            return False
        x, y, z = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2, (zs[k] + zs[k + 1]) / 2
        return any(inside(b, x, y, z) for b in solids) and not any(inside(b, x, y, z) for b in holes)

    filled = {(i, j, k) for i in range(len(xs) - 1) for j in range(len(ys) - 1)
              for k in range(len(zs) - 1) if solid(i, j, k)}
    result = []
    for i, j, k in filled:
        x0, x1, y0, y1, z0, z1 = xs[i], xs[i + 1], ys[j], ys[j + 1], zs[k], zs[k + 1]
        # (neighbour, normal, corners counter-clockwise seen from outside)
        faces = [((i - 1, j, k), (-1, 0, 0), [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)]),
                 ((i + 1, j, k), (1, 0, 0), [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]),
                 ((i, j - 1, k), (0, -1, 0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]),
                 ((i, j + 1, k), (0, 1, 0), [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)]),
                 ((i, j, k - 1), (0, 0, -1), [(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)]),
                 ((i, j, k + 1), (0, 0, 1), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)])]
        for neighbour, normal, (a, b, c, d) in faces:
            if neighbour not in filled:
                result.append((normal, a, b, c))
                result.append((normal, a, c, d))
    return result


def stl_bytes(tris, name="stepquest"):
    """Binary STL: an 80-byte header, the triangle count, then 50 bytes per triangle."""
    out = [name.encode("ascii")[:80].ljust(80, b" "), struct.pack("<I", len(tris))]
    for normal, a, b, c in tris:
        out.append(struct.pack("<12fH", *normal, *a, *b, *c, 0))
    return b"".join(out)


PIECES = {"pod_base.stl": base_shape, "pod_lid.stl": lid_shape, "fit_test.stl": fit_test_shape}


def main(folder=os.path.dirname(os.path.abspath(__file__))):
    for filename, shape in PIECES.items():
        tris = triangles(*shape())
        with open(os.path.join(folder, filename), "wb") as f:
            f.write(stl_bytes(tris, filename))
        print(f"{filename}: {len(tris)} triangles")
    print(f"Pod: {OUTER_X} x {OUTER_Y} x {BASE_HEIGHT + LID_PLATE} mm, "
          f"{OUTER_X + 2 * (STRAP_SLOT + LUG_BAR)} mm long with the strap bars")


if __name__ == "__main__":
    main()
