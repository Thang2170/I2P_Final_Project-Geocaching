"""A 3D-printable case (a "pod") for the StepQuest wristband (owner: A).

Run it from the project folder:   python esp32/case/make_case.py
It writes these files next to this script:
  pod_print.stl     the base and the push-on lid side by side, to print in one go (Bambu Studio)
  fit_test.stl      only the bottom 15 mm of the base (about 40 minutes) to check the fit first
  pod_assembly.glb  the whole band with every part, plug, wire and the strap, to look at (not to print)

Plain Python, no extra library. Every size is a number at the top (in millimetres): change one
and run the script again. The shape is built only from boxes: solid boxes minus hole boxes.

Directions (looking at the band on your wrist):
  x = around the wrist (the way the strap runs), y = along the arm, z = up from the skin.

How it goes together (see README.md):
  * Every board has pins soldered on, with the long ends on the side away from the chips. All four
    boards lie chips-down, so the long pins point UP and female jumper plugs push onto them.
  * One ESP32 pin can hold only one plug, so the shared sensor wires (GND, 3V3, SDA, SCL) are
    Y-splices: one plug at the ESP32, two (or three) at the other end.
  * The velcro runs UNDER the hand half of the pod, in a channel, and wraps over the two bars like
    a watch strap. The heart sensor sits in the other half on two thin ledges, its parts on the skin.
"""

import math
import os
import struct

# ---- your parts (measured, in mm) ---------------------------------------------------------
SPARE = 0.5                      # extra room on each side of a part, so it slides in
MAX30102 = (19, 14)              # green heart-rate board (x, y): sensor chip down, long pins up
MAX_SPARE = 0.3                  # WHY less: its ledges are narrow, so the board must not slide much
MPU6050 = (25, 16)               # your 10-pin motion board (GY-9250 / GY-6500): chips down, long pins up
MPU_SPARE = 0.75                 # WHY more: your board measured bigger than expected once already
BATTERY = (42, 30, 3)            # LiPo: 42 x 30, 3 mm thick, wires out of the left end
TP4056 = (17, 28)                # USB-C charger board, USB in the middle of a short side
C3_MINI = (18, 22.5)             # ESP32-C3 SuperMini, USB in the middle of a short side
STRAP_WIDTH = 38                 # your velcro
STRAP_THICK = 2
STRAP_LENGTH = 300               # buckle to hook end
HOOK_LENGTH = 45                 # the rough hook part at the end (about, from your photo)

# ---- pins and jumper wires ----------------------------------------------------------------
PCB = 1.6                        # board thickness
PITCH = 2.54                     # pin spacing
PIN_STRIP = 2.5                  # the black plastic strip of a pin header
PIN_LONG = 6                     # the long pin ends, above the strip
PLUG = 14                        # a female jumper plug pushed onto a pin
WIRE = 1.0                       # jumper wires, drawn 1 mm thick
USB_SHELL = 3.2                  # USB-C socket height: chips-down, the C3 and TP4056 rest on it
USB_OUT = 1.0                    # how far each USB-C socket sticks out past its board's edge
UNDER_PARTS = 2.4                # the parts under both sensor boards (4 mm measured, minus the board)
FOAM = 3.0                       # double-sided foam tape under the motion board
TAPE = 0.3                       # insulation tape on the battery

# ---- the case -----------------------------------------------------------------------------
WALL = 3
FLOOR = 2
FENCE = 1.2                      # the thin wall between the two sensor pockets
FENCE_TOP = 5.5                  # the sensor pockets are this deep, so the boards can't slide
LEDGE = 0.5                      # the heart sensor rests on its bare left and right edges (under 1 mm);
                                 # WHY 0.5: even with the board pushed to one side, a ledge reaches only 0.8 mm under it
INNER = (48, 59)                 # room inside (x, y); the height comes from the plugs, below
STRAP_CHANNEL = STRAP_THICK + 0.5   # the strap runs under the pod's hand half in this channel
CHANNEL_FLOOR = 1.6              # floor above that channel
STRAP_SLOT = 4.5                 # slot between wall and bar: room for velcro up to about 4 mm thick
SLOT_LENGTH = STRAP_WIDTH + 1.5  # a little spare at each edge of the strap
LUG_HEIGHT = 5                   # the bars the strap wraps over
LUG_BAR = 3
LID_PLATE = 2
LID_LIP = 2                      # how far the lid's rim reaches into the base
LID_RIM = 1.2
LID_GAP = 0.2                    # between the rim and the base wall (a push fit)
USB_HOLE = (15, 10)              # your cable's plug is bigger than the usual 12.4 x 6.5

OUTER_X = INNER[0] + 2 * WALL    # 54
OUTER_Y = INNER[1] + 2 * WALL    # 65
SLOT_Y = (OUTER_Y - WALL - SLOT_LENGTH, OUTER_Y - WALL)       # the strap's half: y 22.5 .. 62
STRAP_Y = (SLOT_Y[0] + (SLOT_LENGTH - STRAP_WIDTH) / 2, SLOT_Y[1] - (SLOT_LENGTH - STRAP_WIDTH) / 2)
FLOOR_HIGH = STRAP_CHANNEL + CHANNEL_FLOOR                     # floor top over the strap channel


def pocket(part, spare=SPARE):
    """A board's size plus `spare` on every side."""
    return (part[0] + 2 * spare, part[1] + 2 * spare)


# Where things go inside (x, y of the lower-left corner). The two sensor pockets sit at the arm
# end, side by side; the battery lies flat at the hand end (over the strap channel) against the
# right wall, so its wires (left end) have room; the charger and the ESP32 lie on top of the
# battery with their USB-C ports in the end wall.
MAX_AT = (WALL, WALL)
MPU_AT = (MAX_AT[0] + pocket(MAX30102, MAX_SPARE)[0] + FENCE, WALL)
BATTERY_AT = (OUTER_X - WALL - pocket(BATTERY)[0], OUTER_Y - WALL - pocket(BATTERY)[1])
TP4056_AT = (WALL + 1, OUTER_Y - WALL - TP4056[1])
C3_AT = (OUTER_X - WALL - 1 - C3_MINI[0], OUTER_Y - WALL - C3_MINI[1])

# Heights (z). WHY derived: the plugs decide how tall the pod must be, so change PLUG or
# PIN_STRIP above and the pod, the lid and the USB openings all follow.
MAX_BOTTOM = UNDER_PARTS                               # on its ledges: its parts reach the skin (z = 0)
MPU_BOTTOM = FLOOR + FOAM                              # on foam tape: its parts hang clear of the floor
BOARDS_BOTTOM = FLOOR_HIGH + BATTERY[2] + TAPE         # top of the tape on the battery
UPPER_BOTTOM = BOARDS_BOTTOM + USB_SHELL               # C3 and TP4056, resting on their sockets
PORT_MIDDLE = BOARDS_BOTTOM + USB_SHELL / 2            # centre of both USB-C sockets
FIT_TEST_HEIGHT = round(PORT_MIDDLE + USB_HOLE[1] / 2 + 1)    # 15: the fit test includes both USB openings


def plug_top(board_bottom):
    """Top of a jumper plug on a board whose pins point up."""
    return board_bottom + PCB + PIN_STRIP + PLUG


# Each wire runs at its own height so no two cross: four just above the sensors' plugs,
# five just above the C3's and TP4056's plugs.
LOW_LEVELS = [round(plug_top(MPU_BOTTOM) + 1.0 + 1.1 * k, 2) for k in range(4)]
HIGH_LEVELS = [round(plug_top(UPPER_BOTTOM) + 1.0 + 1.1 * k, 2) for k in range(5)]
BASE_HEIGHT = round(HIGH_LEVELS[-1] + WIRE / 2 + 1.0, 1)       # about 36: room for the top wire, plus spare


def box(x0, y0, z0, x1, y1, z1):
    return (x0, y0, z0, x1, y1, z1)


# ---- the boards and their pins -------------------------------------------------------------
def mirrored_row(x_middle, y, names, pitch=PITCH):
    """Pins in a row along x. `names` are left to right as printed on the board, seen chips UP;
    the board lies chips-down, which swaps left and right, so the row is mirrored."""
    names = list(reversed(names))
    return {name: (x_middle + (i - (len(names) - 1) / 2) * pitch, y) for i, name in enumerate(names)}


def boards():
    """Every board: its outline (x0, y0, x1, y1), its bottom height, its pins {name: (x, y)},
    the black pin strips, and which pins get a jumper plug."""
    half = PITCH / 2
    mx0, my0 = MAX_AT[0] + MAX_SPARE, MAX_AT[1] + MAX_SPARE
    ux0, uy0 = MPU_AT[0] + MPU_SPARE, MPU_AT[1] + MPU_SPARE
    tx0, ty0 = TP4056_AT
    cx0, cy0 = C3_AT
    result = {}

    def row_strip(pins):
        xs = [x for x, _ in pins.values()]
        y = next(iter(pins.values()))[1]
        return [(min(xs) - half, y - half, max(xs) + half, y + half)]

    pins = mirrored_row(mx0 + MAX30102[0] / 2, my0 + MAX30102[1] - half,
                        ["GND", "RD", "IRD", "INT", "SDA", "SCL", "VIN"])     # checked on our board
    result["max30102"] = {"rect": (mx0, my0, mx0 + MAX30102[0], my0 + MAX30102[1]), "bottom": MAX_BOTTOM,
                          "pins": pins, "strips": row_strip(pins), "plugged": {"VIN", "SCL", "SDA", "GND"}}
    pins = mirrored_row(ux0 + MPU6050[0] / 2, uy0 + MPU6050[1] - half,       # 10 pins, checked on our board
                        ["FSYNC", "NCS", "INT", "AD0", "ECL", "EDA", "SDA", "SCL", "GND", "VCC"])
    result["mpu6050"] = {"rect": (ux0, uy0, ux0 + MPU6050[0], uy0 + MPU6050[1]), "bottom": MPU_BOTTOM,
                         "pins": pins, "strips": row_strip(pins), "plugged": {"VCC", "GND", "SCL", "SDA"}}
    # TP4056: single pins in its four pads (they are not 2.54 mm apart), at the end away from USB.
    # Seen chips up with USB at the top (checked on our board): OUT-, B-, B+, OUT+ from the left.
    pins = mirrored_row(tx0 + TP4056[0] / 2, ty0 + half, ["OUT-", "B-", "B+", "OUT+"], pitch=4)
    result["tp4056"] = {"rect": (tx0, ty0, tx0 + TP4056[0], ty0 + TP4056[1]), "bottom": UPPER_BOTTOM,
                        "pins": pins, "strips": [(x - half, y - half, x + half, y + half) for x, y in pins.values()],
                        "plugged": set(pins)}
    # ESP32-C3 SuperMini: two rows of 8 along its long sides. Seen chips up with USB at the top
    # (checked on our board), the left row is 5, 6, 7, 8, 9, 10, 20, 21 and the right row
    # 5V, GND, 3V3, 4, 3, 2, 1, 0. Chips-down, the left row ends up on the right (high x).
    left = ["GPIO5", "GPIO6", "GPIO7", "GPIO8", "GPIO9", "GPIO10", "GPIO20", "GPIO21"]
    right = ["5V", "GND", "3V3", "GPIO4", "GPIO3", "GPIO2", "GPIO1", "GPIO0"]
    y_middle = cy0 + C3_MINI[1] / 2
    pins = {}
    for i, (l_name, r_name) in enumerate(zip(left, right)):
        y = y_middle + (3.5 - i) * PITCH                    # i = 0 is next to the USB end
        pins[l_name] = (cx0 + C3_MINI[0] - half, y)
        pins[r_name] = (cx0 + half, y)
    strips = [(x - half, y_middle - 4 * PITCH, x + half, y_middle + 4 * PITCH)
              for x in (cx0 + half, cx0 + C3_MINI[0] - half)]
    result["esp32"] = {"rect": (cx0, cy0, cx0 + C3_MINI[0], cy0 + C3_MINI[1]), "bottom": UPPER_BOTTOM,
                       "pins": pins, "strips": strips, "plugged": {"5V", "GND", "3V3", "GPIO8", "GPIO9"}}
    return result


# ---- the printed case ----------------------------------------------------------------------
def base_shape():
    """(solid boxes, hole boxes) for the base."""
    solids = [box(0, 0, 0, OUTER_X, OUTER_Y, BASE_HEIGHT)]
    step = SLOT_Y[0] - 0.5               # where the floor steps up over the strap channel
    # WHY the sensor half is open only above FENCE_TOP: below it the plastic left between the
    # two pockets is what keeps the boards from sliding.
    holes = [box(WALL, WALL, FENCE_TOP, OUTER_X - WALL, step, BASE_HEIGHT),         # sensor half
             box(WALL, step, FLOOR_HIGH, OUTER_X - WALL, OUTER_Y - WALL, BASE_HEIGHT),  # battery half
             box(0, SLOT_Y[0], 0, OUTER_X, SLOT_Y[1], STRAP_CHANNEL)]                 # strap channel

    # Strap bars at both x ends: a bar held by two posts, with a slot between bar and wall.
    bar_y0, bar_y1 = SLOT_Y[0] - LUG_BAR, SLOT_Y[1] + LUG_BAR
    for side in (-1, 1):
        wall_x = 0 if side < 0 else OUTER_X
        gap_x = wall_x + side * STRAP_SLOT
        bar_x = gap_x + side * LUG_BAR
        x0, x1 = sorted((wall_x, bar_x))
        solids.append(box(x0, bar_y0, 0, x1, bar_y1, LUG_HEIGHT))
        g0, g1 = sorted((wall_x, gap_x))
        holes.append(box(g0, SLOT_Y[0], 0, g1, SLOT_Y[1], LUG_HEIGHT))

    # Heart sensor: a pocket above two ledges, and an opening right through the floor between them,
    # so its parts (sensor chip included) reach the skin.
    x, y = MAX_AT
    w, d = pocket(MAX30102, MAX_SPARE)
    holes.append(box(x, y, MAX_BOTTOM, x + w, y + d, FENCE_TOP))
    edge0, edge1 = x + MAX_SPARE, x + MAX_SPARE + MAX30102[0]         # the board's left and right edges
    holes.append(box(edge0 + LEDGE, y, 0, edge1 - LEDGE, y + d, MAX_BOTTOM))
    # Motion board: a plain pocket; it sits on foam tape on the floor.
    x, y = MPU_AT
    w, d = pocket(MPU6050, MPU_SPARE)
    holes.append(box(x, y, FLOOR, x + w, y + d, FENCE_TOP))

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
    """The base cut off at FIT_TEST_HEIGHT: pockets, ledges, strap channel, slots and USB openings."""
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
def wire(points):
    """A wire as straight 1 mm boxes between points (each step changes only x, y or z)."""
    r = WIRE / 2
    boxes = []
    for (ax, ay, az), (bx, by, bz) in zip(points, points[1:]):
        boxes.append(box(min(ax, bx) - r, min(ay, by) - r, min(az, bz) - r,
                         max(ax, bx) + r, max(ay, by) + r, max(az, bz) + r))
    return boxes


BOARD_LOOKS = {   # id: (name, colour, lift in the pulled-apart view, what it does)
    "max30102": ("MAX30102 heart sensor", "#2e8b3a", 0,
                 "Parts DOWN, resting on two ledges by its bare edges; its parts reach the skin through the "
                 "opening. Long pins up. Plugs on VIN, SCL, SDA, GND."),
    "mpu6050": ("MPU motion sensor (GY-9250)", "#1f4fa8", 0,
                "Chips down on 3 mm foam tape, long pins up. Counts steps; it must not wobble. "
                "Plugs on VCC, GND, SCL, SDA."),
    "tp4056": ("TP4056 USB-C charger", "#2457b8", 16,
               "Chips down on the battery, resting on its USB-C socket. B+/B- to the battery, OUT+/OUT- to the "
               "ESP32. Check the pad names printed on your board."),
    "esp32": ("ESP32-C3 SuperMini", "#2b2f36", 16,
              "Chips down on the battery, resting on its USB-C socket. 5V and GND from the charger; 3V3, GPIO8 "
              "(SDA) and GPIO9 (SCL) to the sensors. Its buttons now face down: program it over USB."),
}


def assembly_parts():
    """Every part as {id, kind, name, colour, info, boxes, lift}. lift = how far it moves up in the
    exploded view. Wires and splices are listed separately (see assembly_wires)."""
    parts = []

    def add(pid, name, colour, info, boxes, lift):
        parts.append({"id": pid, "kind": "part", "name": name, "colour": colour, "info": info,
                      "boxes": boxes, "lift": lift})

    all_boards = boards()
    for bid, board in all_boards.items():
        name, colour, lift, info = BOARD_LOOKS[bid]
        x0, y0, x1, y1 = board["rect"]
        z0 = board["bottom"]
        top = z0 + PCB
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        add(bid, name, colour, f"{x1 - x0:g} x {y1 - y0:g} mm. {info}", [box(x0, y0, z0, x1, y1, top)], lift)

        # what hangs under the board now that it lies chips-down
        if bid == "max30102":
            add("max-chip", "Heart sensor chip", "#111111",
                "The light sensor itself, flush with the bottom of the pod: it touches your skin.",
                [box(cx - 2.8, cy - 1.65, z0 - UNDER_PARTS, cx + 2.8, cy + 1.65, z0)], lift)
        elif bid == "mpu6050":
            add("mpu-chip", "MPU chip (underneath)", "#111111", "Faces the floor, clear of it thanks to the foam.",
                [box(cx - 2, cy - 2, z0 - UNDER_PARTS, cx + 2, cy + 2, z0)], lift)
            # WHY two strips at the ends: the foam must press on bare board, not on the parts
            add("mpu-foam", "MPU foam tape", "#e9e2c7",
                f"Two strips of double-sided foam tape, {FOAM:g} mm thick, on bare spots under the board.",
                [box(x0, y0, FLOOR, x0 + 4, y1, z0), box(x1 - 4, y0, FLOOR, x1, y1, z0)], lift)
        else:
            short = "TP4056" if bid == "tp4056" else "ESP32"
            add(bid + "-chip", short + " chip (underneath)", "#111111", "Faces the battery tape.",
                [box(cx - 2.5, cy - 2.5, z0 - 0.9, cx + 2.5, cy + 2.5, z0)], lift)
            add(bid + "-usb", short + " USB-C socket", "#b8bcc2",
                "Under the board now; it sticks 1 mm into its opening in the end wall.",
                [box(cx - 4.5, y1 + USB_OUT - 7.3, z0 - USB_SHELL, cx + 4.5, y1 + USB_OUT, z0)], lift)
            # a pad of double-sided foam tape holds up the other end, so the board lies level
            if bid == "tp4056":
                pad = box(x0 + 2, y0 + 4, BOARDS_BOTTOM, x1 - 2, y0 + 8, z0)
            else:
                pad = box(x0 + 3, y0, BOARDS_BOTTOM, x1 - 3, y0 + 3.5, z0)
            add(bid + "-foam", short + " foam pad", "#e9e2c7",
                f"Double-sided foam tape, about {USB_SHELL:g} mm thick, so the board lies level.", [pad], lift)

        # the pins: black strips, bare pins where nothing is plugged, a jumper plug where one is
        strip_top = top + PIN_STRIP
        pins = [box(x0s, y0s, top, x1s, y1s, strip_top) for x0s, y0s, x1s, y1s in board["strips"]]
        plugs = []
        for pin, (px, py) in board["pins"].items():
            if pin in board["plugged"]:
                plugs.append(box(px - PITCH / 2, py - PITCH / 2, strip_top, px + PITCH / 2, py + PITCH / 2,
                                 strip_top + PLUG))
            else:
                pins.append(box(px - 0.32, py - 0.32, strip_top, px + 0.32, py + 0.32, strip_top + PIN_LONG))
        add(bid + "-pins", name.split()[0] + " pins", "#d4af37",
            "Soldered pin header; the long ends point up.", pins, lift)
        add(bid + "-plugs", name.split()[0] + " jumper plugs", "#151515",
            "Female jumper plugs: " + ", ".join(sorted(board["plugged"])) + ".", plugs, lift)

    # Battery flat on the raised floor, tape on top.
    bx0, by0 = BATTERY_AT[0] + SPARE, BATTERY_AT[1] + SPARE
    bx1, by1 = bx0 + BATTERY[0], by0 + BATTERY[1]
    add("battery", "LiPo battery", "#c9cfd6",
        f"{BATTERY[0]} x {BATTERY[1]} x {BATTERY[2]} mm, 3.7 V. Against the right wall; its wires come out "
        "of the left end.",
        [box(bx0, by0, FLOOR_HIGH, bx1, by1, FLOOR_HIGH + BATTERY[2])], 8)
    add("tape", "Insulation tape", "#e08a1e",
        "Kapton or electrical tape over the whole battery: the boards' metal must never touch it.",
        [box(bx0, by0, FLOOR_HIGH + BATTERY[2], bx1, by1, BOARDS_BOTTOM)], 12)
    return parts


# The shared sensor wires. Each is a Y-splice (wires twisted and soldered together, then
# heat-shrink): one plug on the ESP32, one on each sensor. GND also takes the charger's OUT-.
#            net    colour     ESP32 pin  MPU      MAX30102
SPLICES = (("GND", "#222222", "GND", "GND", "GND"),
           ("3V3", "#f07020", "3V3", "VCC", "VIN"),
           ("SDA", "#1e66d0", "GPIO8", "SDA", "SDA"),
           ("SCL", "#e0c020", "GPIO9", "SCL", "SCL"))


def assembly_wires():
    """The jumper wires and splices. Each wire runs at its own height, so no two cross."""
    all_boards = boards()
    esp, mpu, mx, tp = (all_boards[k] for k in ("esp32", "mpu6050", "max30102", "tp4056"))
    upper_end = plug_top(UPPER_BOTTOM) + WIRE / 2       # where a wire meets a C3/TP4056 plug
    wires = []

    def run(name, colour, points, info=None):
        wires.append({"id": f"wire-{len(wires) + 1}", "kind": "wire", "name": name, "colour": colour,
                      "info": info or name, "boxes": wire(points), "lift": 0})

    for k, (net, colour, esp_pin, mpu_pin, max_pin) in enumerate(SPLICES):
        # WHY right above its own MPU pin: the wire down to the MPU then passes no other splice
        sx, sy = mpu["pins"][mpu_pin][0], SLOT_Y[0] + 0.5 + 2.2 * k
        low, high = LOW_LEVELS[k], HIGH_LEVELS[k]
        wires.append({"id": f"splice-{net.lower()}", "kind": "wire", "name": f"{net} Y-splice",
                      "colour": "#0d0d0d", "lift": 0, "boxes": [box(sx - 2, sy - 0.8, low - 0.8, sx + 2, sy + 0.8, low + 0.8)],
                      "info": f"Heat-shrink over the {net} wires twisted and soldered together: one ESP32 pin "
                              "can hold only one plug."})
        cx, cy = esp["pins"][esp_pin]
        run(f"{net}: ESP32 {esp_pin} to splice", colour,
            [(sx, sy, low), (sx, sy, high), (sx, cy, high), (cx, cy, high), (cx, cy, upper_end)])
        for board, pin, label in ((mpu, mpu_pin, "MPU"), (mx, max_pin, "MAX30102")):
            px, py = board["pins"][pin]
            run(f"{net}: splice to {label} {pin}", colour,
                [(sx, sy, low), (px, sy, low), (px, py, low), (px, py, plug_top(board["bottom"]) + WIRE / 2)])
        if net == "GND":       # the charger's OUT- joins the same splice
            tx, ty = tp["pins"]["OUT-"]
            side = sx             # runs alongside the ESP32's GND wire, then turns off to the charger
            run("GND: splice to TP4056 OUT-", colour,
                [(side, sy, low), (side, sy, high), (side, TP4056_AT[1] - 2, high), (tx, TP4056_AT[1] - 2, high),
                 (tx, ty, high), (tx, ty, upper_end)])

    # Power: battery to the charger, charger OUT+ to the ESP32's 5V pin.
    top_level = HIGH_LEVELS[4]
    left_end = BATTERY_AT[0] + SPARE
    middle_y = BATTERY_AT[1] + SPARE + BATTERY[1] / 2
    flat = FLOOR_HIGH + BATTERY[2] / 2
    # WHY: the wires run along the gap left of the battery (under the charger) and go up just before
    # the battery's sensor end, where no board is above them
    rise_y = BATTERY_AT[1] + SPARE - 0.7
    for pin, colour, side_x, out_y, level in (("B+", "#d62828", left_end - 1.3, middle_y - 1.5, HIGH_LEVELS[3]),
                                              ("B-", "#222222", left_end - 3.0, middle_y + 1.5, top_level)):
        px, py = tp["pins"][pin]
        run(f"{pin}: battery {'red' if pin == 'B+' else 'black'} wire to TP4056 {pin}", colour,
            [(left_end, out_y, flat), (side_x, out_y, flat), (side_x, rise_y, flat), (side_x, rise_y, level),
             (px, rise_y, level), (px, py, level), (px, py, upper_end)],
            "Solder a female jumper end onto the battery wire (cut a jumper wire in half).")
    tx, ty = tp["pins"]["OUT+"]
    cx, cy = esp["pins"]["5V"]
    past_pins = ty + 2.5           # WHY: along the pin row it would cut through the battery wires
    run("5V: TP4056 OUT+ to ESP32 5V", "#d62828",
        [(tx, ty, upper_end), (tx, ty, top_level), (tx, past_pins, top_level), (cx, past_pins, top_level),
         (cx, cy, top_level), (cx, cy, upper_end)])
    return wires


# ---- the velcro strap ----------------------------------------------------------------------
STRAP_RING = (OUTER_X / 2 + STRAP_SLOT + LUG_BAR + STRAP_THICK / 2 + 0.25, 20)   # loop round a ~17 cm wrist
BUCKLE_AT = math.pi + 0.55       # where the buckle sits (an angle round the wrist: lower left)
FOLD_EXTRA = 12                  # how far past the buckle the end folds back before the hook part
BUCKLE_LOOP = 10                 # strap sewn round the buckle


def ring_point(t, grow=0.0):
    """A point on the strap's loop round the wrist (an ellipse under the pod), at angle t.
    grow > 0 moves it outwards, for the end that lies on top of the strap after the buckle."""
    a, b = STRAP_RING
    return (OUTER_X / 2 + (a + grow) * math.cos(t), -b + (b + grow) * math.sin(t))


def ring_arc(t0, t1, grow=0.0, steps=24):
    return [ring_point(t0 + (t1 - t0) * i / steps, grow) for i in range(steps + 1)]


def ring_walk(t, length, grow):
    """Points from angle t onwards (t growing) until `length` mm of strap; also the end angle."""
    points, done = [ring_point(t, grow)], 0.0
    while done < length:
        t += 0.02
        nxt = ring_point(t, grow)
        done += math.dist(points[-1], nxt)
        points.append(nxt)
    return points[::3] + ([points[-1]] if (len(points) - 1) % 3 else []), t


def path_length(path):
    return sum(math.dist(a, b) for a, b in zip(path, path[1:]))


def strap_paths():
    """The centre line of your one-piece velcro strap, in the x-z plane (mm), in three stretches:

    "strap": from the buckle up the left of the wrist, over the left bar, down its slot, UNDER the
             pod (in the channel), up the right slot, over the right bar, round under the wrist and
             through the buckle;
    "end":   it folds back over itself;
    "hook":  the last part of that end, the rough hook side, pressed onto the fluffy side.
    Walking along it, the velcro side (fluffy, then hook at the end) is always on the left.
    """
    a, b = STRAP_RING
    under = STRAP_THICK / 2                             # under the pod, on the skin
    over = LUG_HEIGHT + STRAP_THICK / 2 + 0.25          # over the bars
    slot_l, slot_r = -STRAP_SLOT / 2, OUTER_X + STRAP_SLOT / 2
    side_l, side_r = OUTER_X / 2 - a, OUTER_X / 2 + a   # just outside the bars
    sewn, fold = BUCKLE_AT - 0.18, BUCKLE_AT - 0.12
    strap = (ring_arc(sewn, math.pi, steps=6)
             + [(side_l, over), (slot_l, over), (slot_l, under), (slot_r, under), (slot_r, over), (side_r, over)]
             + ring_arc(2 * math.pi, fold, steps=48))
    grow = STRAP_THICK + 0.2
    end, t = ring_walk(fold, FOLD_EXTRA, grow)
    hook, _ = ring_walk(t, HOOK_LENGTH, grow)
    return {"strap": strap, "end": [strap[-1]] + end, "hook": hook}


def strap_length_needed():
    """mm of strap the band uses: the loop, the folded-back end and the bit sewn round the buckle."""
    return sum(path_length(p) for p in strap_paths().values()) + BUCKLE_LOOP


def slab(shape, y0, y1):
    """A flat shape in x-z (a list of corners, no dents) pushed out from y0 to y1, as triangles facing outwards."""
    n = len(shape)
    area = sum(shape[i][0] * shape[(i + 1) % n][1] - shape[(i + 1) % n][0] * shape[i][1] for i in range(n))
    if area > 0:                         # WHY: counter-clockwise corners would face the triangles inwards
        shape = shape[::-1]

    def tri(a, b, c):
        ux, uy, uz = (b[i] - a[i] for i in range(3))
        vx, vy, vz = (c[i] - a[i] for i in range(3))
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        size = sum(v * v for v in n) ** 0.5 or 1
        return (tuple(v / size for v in n), a, b, c)

    front = [(x, y0, z) for x, z in shape]
    back = [(x, y1, z) for x, z in shape]
    # the two flat ends: triangles fanned out from the middle of the shape
    mx, mz = sum(x for x, _ in shape) / n, sum(z for _, z in shape) / n
    result = []
    for i in range(n):
        j = (i + 1) % n
        result.append(tri((mx, y0, mz), front[j], front[i]))
        result.append(tri((mx, y1, mz), back[i], back[j]))
        result += [tri(front[i], front[j], back[j]), tri(front[i], back[j], back[i])]   # the sides
    return result


def strap_faces(path, front):
    """One stretch of strap as triangles, sorted by face: {front: [...], "back": [...]}.
    The face on the left of the path is the velcro side (`front` = "fluffy" or "hook"); the face on
    the right is the plain back. The thin edges are split down the middle, half of each."""
    r = STRAP_THICK / 2
    out = {front: [], "back": []}
    for (ax, az), (bx, bz) in zip(path, path[1:]):
        length = math.hypot(bx - ax, bz - az)
        if length == 0:
            continue
        nx, nz = -(bz - az) / length, (bx - ax) / length       # to the left, 1 mm long
        # six corners, so each edge has a corner in the middle where the two sides meet
        shape = [(ax - nx * r, az - nz * r), (bx - nx * r, bz - nz * r), (bx, bz),
                 (bx + nx * r, bz + nz * r), (ax + nx * r, az + nz * r), (ax, az)]
        mx, mz = (ax + bx) / 2, (az + bz) / 2
        for t in slab(shape, STRAP_Y[0], STRAP_Y[1]):
            cx = sum(p[0] for p in t[1:]) / 3
            cz = sum(p[2] for p in t[1:]) / 3
            out[front if (cx - mx) * nx + (cz - mz) * nz > 0 else "back"].append(t)
    return out


def path_triangles(path):
    """All the triangles of one stretch of strap."""
    faces = strap_faces(path, "front")
    return faces["front"] + faces["back"]


def buckle_triangles():
    """The plastic buckle: a rectangle the strap passes through. Seen from the side it is two bars
    (inside and outside the strap) joined by two side plates past the strap's edges."""
    a, b = STRAP_RING
    t = BUCKLE_AT - 0.15
    px, pz = ring_point(t)
    tx, tz = -a * math.sin(t), b * math.cos(t)                 # along the strap
    size = math.hypot(tx, tz)
    tx, tz = tx / size, tz / size
    nx, nz = tz, -tx                                           # outwards, away from the wrist

    def quad(t0, t1, n0, n1):
        return [(px + tx * u + nx * v, pz + tz * u + nz * v) for u, v in ((t0, n0), (t1, n0), (t1, n1), (t0, n1))]

    y0, y1 = STRAP_Y
    inner, outer = (-2.6, -1.4), (STRAP_THICK * 2 + 0.6, STRAP_THICK * 2 + 1.8)
    tris = slab(quad(-1.5, 1.5, *inner), y0 - 3, y1 + 3) + slab(quad(-1.5, 1.5, *outer), y0 - 3, y1 + 3)
    for s0, s1 in ((y0 - 3, y0 - 1), (y1 + 1, y1 + 3)):
        tris += slab(quad(-1.5, 1.5, inner[0], outer[1]), s0, s1)
    return tris


def placed_lid_triangles():
    """The lid turned over and pressed onto the base (it is printed upside down)."""
    top = BASE_HEIGHT + LID_PLATE
    flipped = []
    for (nx, ny, nz), a, b, c in triangles(*lid_shape()):
        a, b, c = ((p[0], p[1], top - p[2]) for p in (a, b, c))
        flipped.append(((nx, ny, -nz), a, c, b))        # a mirror turns the triangles inside out
    return flipped


def strap_pieces():
    """The strap split so you can see which side is which. "group": "end" marks the folded end,
    which the 3D page can swing open to show the hook side."""
    paths = strap_paths()
    main = strap_faces(paths["strap"], "fluffy")
    end = strap_faces(paths["end"], "fluffy")
    hook = strap_faces(paths["hook"], "hook")

    def piece(pid, name, colour, info, tris, group="strap"):
        return {"id": pid, "kind": "strap", "group": group, "name": name, "colour": colour, "lift": 0,
                "info": info, "triangles": tris}

    return [piece("strap-fluffy", "Strap: fluffy side", "#4a6b52",
                  "The soft loop side. It faces AWAY from your wrist all the way round (up against the pod "
                  "underneath it), so the hook end can stick to it.", main["fluffy"]),
            piece("strap-back", "Strap: plain back", "#1f2a24",
                  "The smooth side: against your skin and wrapped round the two bars.", main["back"]),
            piece("end-fluffy", "Folded end: fluffy side", "#4a6b52",
                  "After the buckle the end folds back, so its fluffy side now faces in.", end["fluffy"], "end"),
            piece("end-back", "Folded end: plain back", "#1f2a24",
                  "What you see on the outside once it is fastened.", end["back"] + hook["back"], "end"),
            piece("hook", "Hook side (the rough end)", "#9cc06e",
                  f"About {HOOK_LENGTH} mm of tiny hooks at the very end. After the buckle it faces IN: press it "
                  "onto the fluffy side.", hook["hook"], "end"),
            piece("buckle", "Plastic buckle", "#141615",
                  "On the side of the wrist. Push the end through it, pull snug, fold back and press.",
                  buckle_triangles())]


def assembly_pieces():
    """Everything to draw: [{id, kind, name, colour, info, lift, triangles}]."""
    case = [{"id": "base", "kind": "case", "name": "Pod base (printed)", "colour": "#3a8f73", "lift": 0,
             "info": f"{OUTER_X} x {OUTER_Y} x {BASE_HEIGHT:g} mm, PLA. The strap runs in the channel underneath.",
             "triangles": triangles(*base_shape())},
            {"id": "lid", "kind": "case", "name": "Pod lid (printed)", "colour": "#56b391", "lift": 30,
             "info": "Printed: the flat plate in pod_print.stl, nothing to buy. Push fit; a strip of tape over "
                     "the edge keeps it on. Pop it off to unplug the battery (there is no switch).",
             "triangles": placed_lid_triangles()}]
    case += strap_pieces()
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
    print(f"Pod: {OUTER_X} x {OUTER_Y} x {BASE_HEIGHT + LID_PLATE:g} mm, "
          f"{OUTER_X + 2 * (STRAP_SLOT + LUG_BAR)} mm long with the strap bars")
    print(f"Strap used: about {strap_length_needed():.0f} of your {STRAP_LENGTH} mm")


if __name__ == "__main__":
    main()
