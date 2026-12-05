"""A 3D-printable case (a "pod") for the StepQuest wristband (owner: A).

Run it from the project folder:   python esp32/case/make_case.py
It writes these files next to this script:
  pod_print.stl     the base and the push-on lid side by side, to print in one go (Bambu Studio)
  fit_test.stl      only the bottom 5 mm of the base (about 15 minutes) to check the fit first
  pod_assembly.glb  the whole band with every part and wire, to look at (not to print)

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


LID_SPACING = 5                  # gap between the base's strap bar and the lid on the print bed


def print_plate_triangles():
    """Base and lid side by side, so one file prints both in one go.
    Built separately and then joined: they don't touch, so the slicer sees two solid objects."""
    shift = OUTER_X + STRAP_SLOT + LUG_BAR + LID_SPACING
    solids, holes = lid_shape()
    moved = [[(b[0] + shift, b[1], b[2], b[3] + shift, b[4], b[5]) for b in group] for group in (solids, holes)]
    return triangles(*base_shape()) + triangles(*moved)


def fit_test_triangles():
    return triangles(*fit_test_shape())


# The files to print. pod_print.stl = base + lid together; fit_test.stl = print this first.
PIECES = {"pod_print.stl": print_plate_triangles, "fit_test.stl": fit_test_triangles}


# ---- the whole band put together (for pod_assembly.glb and the 3D preview) -----------------
# Only for looking at: the positions come from the same numbers as the case, so if a size above
# changes, the picture moves with it. Small parts (chips, sockets) are typical sizes.
PCB = 1.6                        # board thickness
PITCH = 2.54                     # pin header spacing
PIN_TOP = 6                      # how far the pins stick up above the black header strip
WIRE = 1.0                       # wires drawn 1 mm thick
WRIST = (32, 20)                 # half-width and half-height of the wrist, for the strap's curve
STRAP_THICK = 2


def header(x_middle, y_edge, z, count):
    """A row of pins along a board's far edge: the black strip, then the pins on top of it."""
    half = count * PITCH / 2
    strip = box(x_middle - half, y_edge - PITCH, z, x_middle + half, y_edge, z + 2.5)
    pins = [box(px - 0.32, y_edge - PITCH / 2 - 0.32, z + 2.5, px + 0.32, y_edge - PITCH / 2 + 0.32,
                z + 2.5 + PIN_TOP) for px in pin_xs(x_middle, count)]
    return strip, pins


def pin_xs(x_middle, count):
    return [x_middle + (i - (count - 1) / 2) * PITCH for i in range(count)]


def wire(points):
    """A wire as straight 1 mm boxes between points (each step changes only x, y or z)."""
    r = WIRE / 2
    boxes = []
    for (ax, ay, az), (bx, by, bz) in zip(points, points[1:]):
        boxes.append(box(min(ax, bx) - r, min(ay, by) - r, min(az, bz) - r,
                         max(ax, bx) + r, max(ay, by) + r, max(az, bz) + r))
    return boxes


def assembly_parts():
    """Every part as {id, name, colour, info, boxes, lift}. lift = how far it moves up in the
    exploded view. Wires are listed separately (see assembly_wires)."""
    s = SPARE
    parts = []

    def add(pid, name, colour, info, boxes, lift):
        parts.append({"id": pid, "name": name, "colour": colour, "info": info, "boxes": boxes, "lift": lift})

    # Heart sensor: in its pocket, the sensor chip facing down into the skin window.
    mx0, my0, mz = MAX_AT[0] + s, MAX_AT[1] + s, FLOOR - POCKET_DEPTH
    mx1, my1 = mx0 + MAX30102[0], my0 + MAX30102[1]
    cx, cy = (mx0 + mx1) / 2, (my0 + my1) / 2
    strip, pins = header(cx, my1, mz + PCB, 7)
    add("max30102", "MAX30102 heart sensor", "#2e8b3a",
        f"{MAX30102[0]} x {MAX30102[1]} mm, sensor facing the skin through the window. "
        "Pins: VIN, SCL, SDA, INT, IRD, RD, GND.",
        [box(mx0, my0, mz, mx1, my1, mz + PCB)], 0)
    add("max-chip", "Heart sensor window chip", "#111111", "The light sensor itself: it must sit over the window.",
        [box(cx - 2.8, cy - 1.65, mz - 1.1, cx + 2.8, cy + 1.65, mz)], 0)
    add("max-pins", "MAX30102 pins", "#d4af37", "Soldered pin header, pointing up.", [strip] + pins, 0)

    # Motion sensor: in its pocket next to it.
    ux0, uy0 = MPU_AT[0] + s, MPU_AT[1] + s
    ux1, uy1 = ux0 + MPU6050[0], uy0 + MPU6050[1]
    ucx = (ux0 + ux1) / 2
    strip, pins = header(ucx, uy1, mz + PCB, 8)
    add("mpu6050", "MPU6050 motion sensor", "#1f4fa8",
        f"{MPU6050[0]} x {MPU6050[1]} mm, counts steps. Glue it down so it can't wobble. "
        "Pins: VCC, GND, SCL, SDA, XDA, XCL, AD0, INT.",
        [box(ux0, uy0, mz, ux1, uy1, mz + PCB),
         box(ucx - 2, (uy0 + uy1) / 2 - 2, mz + PCB, ucx + 2, (uy0 + uy1) / 2 + 2, mz + PCB + 0.9)], 0)
    add("mpu-pins", "MPU6050 pins", "#d4af37", "Soldered pin header, pointing up.", [strip] + pins, 0)

    # Battery flat on the floor, tape on top.
    bx0, by0 = BATTERY_AT[0] + s, BATTERY_AT[1] + s
    bx1, by1 = bx0 + BATTERY[0], by0 + BATTERY[1]
    add("battery", "LiPo battery 403040", "#c9cfd6",
        f"{BATTERY[0]} x {BATTERY[1]} x {BATTERY[2]} mm, 3.7 V. Wires come out at the sensor end.",
        [box(bx0, by0, FLOOR, bx1, by1, FLOOR + BATTERY[2])], 8)
    add("tape", "Insulation tape", "#e08a1e", "Kapton or electrical tape: keeps solder joints off the battery.",
        [box(bx0, by0, FLOOR + BATTERY[2], bx1, by1, BOARDS_BOTTOM)], 12)

    # Charger and ESP32 on the battery, USB-C sockets at the end wall.
    for pid, name, colour, part, (x, y), info in (
            ("tp4056", "TP4056 USB-C charger", "#2457b8", TP4056, TP4056_AT,
             "Charges the battery. B+/B- to the battery, OUT+/OUT- to the ESP32."),
            ("esp32", "ESP32-C3 SuperMini", "#2b2f36", C3_MINI, C3_AT,
             "The brain: reads both sensors and uploads steps over Wi-Fi. Its USB-C is for programming.")):
        x1, y1 = x + part[0], y + part[1]
        middle = x + part[0] / 2
        top = BOARDS_BOTTOM + PCB
        add(pid, name, colour, f"{part[0]} x {part[1]} mm. {info}",
            [box(x, y, BOARDS_BOTTOM, x1, y1, top),
             box(middle - 2.5, y + part[1] / 3 - 2.5, top, middle + 2.5, y + part[1] / 3 + 2.5, top + 0.9)], 16)
        add(pid + "-usb", name.split()[0] + " USB-C socket", "#b8bcc2", "Lines up with its opening in the end wall.",
            [box(middle - 4.5, y1 - 7.3, top, middle + 4.5, y1, top + 3.2)], 16)
    return parts


# Solder pads on the boards (x, y), all at the top of the board.
TP_PADS = {"OUT+": (TP4056_AT[0] + 1.5, TP4056_AT[1] + 1.2), "B+": (TP4056_AT[0] + 5, TP4056_AT[1] + 1.2),
           "B-": (TP4056_AT[0] + 12, TP4056_AT[1] + 1.2), "OUT-": (TP4056_AT[0] + 15.5, TP4056_AT[1] + 1.2)}
C3_PADS = {"5V": (C3_AT[0] + 0.8, C3_AT[1] + 19.5), "GND": (C3_AT[0] + 0.8, C3_AT[1] + 17),
           "3V3": (C3_AT[0] + 0.8, C3_AT[1] + 14.5), "GND2": (C3_AT[0] + C3_MINI[0] - 0.8, C3_AT[1] + 19),
           "SDA": (C3_AT[0] + C3_MINI[0] - 0.8, C3_AT[1] + 6.5), "SCL": (C3_AT[0] + C3_MINI[0] - 0.8, C3_AT[1] + 9)}


def assembly_wires():
    """The wires: each runs at its own height, so no two cross."""
    pad_z = BOARDS_BOTTOM + PCB + 0.5
    battery_end = BATTERY_AT[1] + SPARE
    max_y = MAX_AT[1] + SPARE + MAX30102[1] - PITCH / 2
    mpu_y = MPU_AT[1] + SPARE + MPU6050[1] - PITCH / 2
    max_pin = pin_xs(MAX_AT[0] + SPARE + MAX30102[0] / 2, 7)      # VIN SCL SDA INT IRD RD GND
    mpu_pin = pin_xs(MPU_AT[0] + SPARE + MPU6050[0] / 2, 8)       # VCC GND SCL SDA ...
    pin_top = FLOOR - POCKET_DEPTH + PCB + 2.5 + PIN_TOP + 0.5
    wires = []

    def run(name, colour, points):
        wires.append({"id": f"wire-{len(wires) + 1}", "name": name + " wire", "colour": colour,
                      "info": name, "boxes": wire(points), "lift": 0})

    def to_tp(pad, start_x, mid_y, z, colour, label):
        px, py = TP_PADS[pad]
        run(label, colour, [(start_x, battery_end, FLOOR + 2), (start_x, mid_y, FLOOR + 2), (start_x, mid_y, z),
                            (px, mid_y, z), (px, py, z), (px, py, pad_z)])

    to_tp("B+", 10, 27, 10, "#d62828", "Battery + to TP4056 B+")
    to_tp("B-", 13, 26, 11, "#222222", "Battery - to TP4056 B-")

    def tp_to_c3(tp_pad, c3_pad, side_x, y, z, colour, label):
        tx, ty = TP_PADS[tp_pad]
        cx, cy = C3_PADS[c3_pad]
        run(label, colour, [(tx, ty, pad_z), (tx, ty, z), (tx, y, z), (side_x, y, z), (side_x, cy, z),
                            (cx, cy, z), (cx, cy, pad_z)])

    tp_to_c3("OUT+", "5V", 24.5, 33, 12, "#d62828", "TP4056 OUT+ to ESP32 5V")
    tp_to_c3("OUT-", "GND", 23.5, 32, 10, "#222222", "TP4056 OUT- to ESP32 GND")

    # The sensor bus: from the ESP32 to the motion sensor, then on to the heart sensor.
    for c3_pad, mpu_i, max_i, z, branch_y, colour, label in (
            ("GND2", 1, 6, 13, 25, "#222222", "Sensor GND"),
            ("SDA", 3, 2, 14, 22, "#1e66d0", "Sensor SDA"),
            ("SCL", 2, 1, 15, 23, "#e0c020", "Sensor SCL"),
            ("3V3", 0, 0, 16, 24, "#f07020", "Sensor 3V3")):
        cx, cy = C3_PADS[c3_pad]
        ux = mpu_pin[mpu_i]
        run(label + " (ESP32 to MPU6050)", colour,
            [(cx, cy, pad_z), (cx, cy, z), (ux, cy, z), (ux, mpu_y, z), (ux, mpu_y, pin_top)])
        run(label + " (MPU6050 to MAX30102)", colour,
            [(ux, mpu_y, z), (ux, branch_y, z), (max_pin[max_i], branch_y, z), (max_pin[max_i], max_y, z),
             (max_pin[max_i], max_y, pin_top)])
    return wires


BUCKLE_AT = -2.74                # where the buckle sits on the wrist (an angle: lower left side)
TAIL_TURN = 1.2                  # how far the end folds back past the buckle (angle)
HOOK_TURN = 0.55                 # the last part of that end is the hook side


def wrist_point(t, grow=0.0):
    """A point on the strap's path round the wrist (an ellipse under the pod), at angle t.
    grow > 0 moves it outwards, for the end that lies on top of the strap after the buckle."""
    import math
    a, b = WRIST
    return (OUTER_X / 2 + (a + grow) * math.cos(t), -b + (b + grow) * math.sin(t))


def wrist_arc(t0, t1, grow=0.0, steps=24):
    return [wrist_point(t0 + (t1 - t0) * i / steps, grow) for i in range(steps + 1)]


def strap_paths():
    """The centre line of your one-piece velcro strap, in the x-z plane (mm).

    From the buckle it goes up the side of the wrist, up through the left slot, over the lid,
    down through the right slot, round under the wrist, through the buckle, and folds back on
    itself; the last bit of that end is the hook side that sticks to the fluffy side.
    The bottom of the pod stays free, so the heart sensor touches the skin.
    """
    import math
    a = WRIST[0]
    top = BASE_HEIGHT + LID_PLATE + STRAP_THICK / 2           # lying on the lid
    slot_l, slot_r = -STRAP_SLOT / 2, OUTER_X + STRAP_SLOT / 2
    t_left = math.acos((slot_l - OUTER_X / 2) / a) - 2 * math.pi  # same place, counted the other way round
    t_right = math.acos((slot_r - OUTER_X / 2) / a)
    fold = BUCKLE_AT - 0.12                                    # just past the buckle
    sewn = BUCKLE_AT - 0.18                                    # the end that is sewn to the buckle
    hook_start = fold + TAIL_TURN - HOOK_TURN
    strap = (wrist_arc(sewn, t_left)
             + [(slot_l, top), (slot_r, top)]
             + wrist_arc(t_right, fold, steps=48)
             + wrist_arc(fold, hook_start, grow=STRAP_THICK + 0.2))
    hook = wrist_arc(hook_start, fold + TAIL_TURN, grow=STRAP_THICK + 0.2, steps=12)
    return {"strap": strap, "hook": hook}


def path_triangles(path):
    """Slabs STRAP_THICK thick and STRAP_WIDTH wide (in y) along a path in the x-z plane."""
    import math
    y0 = (OUTER_Y - STRAP_WIDTH) / 2
    r = STRAP_THICK / 2
    tris = []
    for (ax, az), (bx, bz) in zip(path, path[1:]):
        length = math.hypot(bx - ax, bz - az)
        if length == 0:
            continue
        nx, nz = -(bz - az) / length * r, (bx - ax) / length * r      # sideways, half the thickness
        tris += slab([(ax - nx, az - nz), (bx - nx, bz - nz), (bx + nx, bz + nz), (ax + nx, az + nz)],
                     y0, y0 + STRAP_WIDTH)
    return tris


def buckle_triangles():
    """The plastic buckle: a rectangle the strap passes through. Seen from the side it is two bars
    (inside and outside the strap) joined by two side plates past the strap's edges."""
    import math
    a, b = WRIST
    t = BUCKLE_AT - 0.15
    px, pz = wrist_point(t)
    tx, tz = -a * math.sin(t), b * math.cos(t)                 # along the strap
    size = math.hypot(tx, tz)
    tx, tz = tx / size, tz / size
    nx, nz = tz, -tx                                           # outwards, away from the wrist

    def quad(t0, t1, n0, n1):
        return [(px + tx * u + nx * v, pz + tz * u + nz * v) for u, v in ((t0, n0), (t1, n0), (t1, n1), (t0, n1))]

    y0 = (OUTER_Y - STRAP_WIDTH) / 2
    y1 = y0 + STRAP_WIDTH
    inner, outer = (-2.6, -1.4), (STRAP_THICK * 2 + 0.6, STRAP_THICK * 2 + 1.8)
    tris = slab(quad(-1.5, 1.5, *inner), y0 - 3, y1 + 3) + slab(quad(-1.5, 1.5, *outer), y0 - 3, y1 + 3)
    for s0, s1 in ((y0 - 3, y0 - 1), (y1 + 1, y1 + 3)):
        tris += slab(quad(-1.5, 1.5, inner[0], outer[1]), s0, s1)
    return tris


def slab(quad, y0, y1):
    """A 4-sided shape in x-z (corners in order) pushed out from y0 to y1, as triangles."""
    def tri(a, b, c):
        ux, uy, uz = (b[i] - a[i] for i in range(3))
        vx, vy, vz = (c[i] - a[i] for i in range(3))
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        size = sum(v * v for v in n) ** 0.5 or 1
        return (tuple(v / size for v in n), a, b, c)

    front = [(x, y0, z) for x, z in quad]
    back = [(x, y1, z) for x, z in quad]
    faces = [front[::-1], back]
    for i in range(4):
        j = (i + 1) % 4
        faces.append([front[i], front[j], back[j], back[i]])
    result = []
    for f in faces:
        result += [tri(f[0], f[1], f[2]), tri(f[0], f[2], f[3])]
    return result


def placed_lid_triangles():
    """The lid turned over and pressed onto the base (it is printed upside down)."""
    top = BASE_HEIGHT + LID_PLATE
    flipped = []
    for (nx, ny, nz), a, b, c in triangles(*lid_shape()):
        a, b, c = ((p[0], p[1], top - p[2]) for p in (a, b, c))
        flipped.append(((nx, ny, -nz), a, c, b))        # a mirror turns the triangles inside out
    return flipped


def assembly_pieces():
    """Everything to draw: [{id, name, colour, info, lift, triangles}], case and strap included."""
    case = [{"id": "base", "name": "Pod base (printed)", "colour": "#3a8f73", "lift": 0,
             "info": f"{OUTER_X} x {OUTER_Y} x {BASE_HEIGHT} mm, PLA.", "triangles": triangles(*base_shape())},
            {"id": "lid", "name": "Pod lid (printed)", "colour": "#56b391", "lift": 30,
             "info": "Printed: it is the flat plate in pod_print.stl, nothing to buy. Push fit; the strap holds it down. Pop it off to unplug the battery (there is no switch).",
             "triangles": placed_lid_triangles()},
            {"id": "strap", "name": "Velcro strap (fluffy side)", "colour": "#2f4a3a", "lift": 0,
             "info": f"{STRAP_WIDTH} mm wide, one piece. Over the lid, down through both slots, round the "
                     "wrist, through the buckle and folded back.",
             "triangles": path_triangles(strap_paths()["strap"])},
            {"id": "hook", "name": "Velcro hook end", "colour": "#6f8f5a", "lift": 0,
             "info": "The short rough end: after the buckle, press it onto the fluffy side.",
             "triangles": path_triangles(strap_paths()["hook"])},
            {"id": "buckle", "name": "Plastic buckle", "colour": "#1b1d1c", "lift": 0,
             "info": "Sits on the side of the wrist. Pull the end through it, then fold it back.",
             "triangles": buckle_triangles()}]
    for p in assembly_parts() + assembly_wires():
        tris = []
        for b in p["boxes"]:
            tris += triangles([b], [])
        case.append({k: v for k, v in p.items() if k != "boxes"} | {"triangles": tris})
    return case


def assembly_glb():
    """pod_assembly.glb: every piece in its own colour. Uses the .glb writer from voxel_models.py."""
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from voxel_models import glb_bytes, srgb_to_linear

    middle = (OUTER_X / 2, OUTER_Y / 2, BASE_HEIGHT / 2)

    def gltf_point(p):
        # mm, z up  ->  metres, y up (glTF), centred on the pod
        x, y, z = (p[i] - middle[i] for i in range(3))
        return (x / 1000, z / 1000, -y / 1000)

    groups, colours = {}, {}
    for piece in assembly_pieces():
        positions, normals = [], []
        for (nx, ny, nz), a, b, c in piece["triangles"]:
            positions += [gltf_point(a), gltf_point(b), gltf_point(c)]
            normals += [(nx, nz, -ny)] * 3
        groups[piece["id"]] = (positions, normals, list(range(len(positions))))
        h = piece["colour"].lstrip("#")
        colours[piece["id"]] = tuple(srgb_to_linear(int(h[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)
    return glb_bytes(groups, colours, name="StepQuest band")


def main(folder=os.path.dirname(os.path.abspath(__file__))):
    for filename, make in PIECES.items():
        tris = make()
        with open(os.path.join(folder, filename), "wb") as f:
            f.write(stl_bytes(tris, filename))
        print(f"{filename}: {len(tris)} triangles")
    with open(os.path.join(folder, "pod_assembly.glb"), "wb") as f:
        f.write(assembly_glb())
    print("pod_assembly.glb: the whole band, for looking at")
    print(f"Pod: {OUTER_X} x {OUTER_Y} x {BASE_HEIGHT + LID_PLATE} mm, "
          f"{OUTER_X + 2 * (STRAP_SLOT + LUG_BAR)} mm long with the strap bars")


if __name__ == "__main__":
    main()
