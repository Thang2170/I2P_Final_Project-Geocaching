"""A: the wristband case (esp32/case/make_case.py): valid, watertight STL files, and the parts fit."""

import math
import os
import struct
import sys
import tempfile
import unittest
from collections import Counter

from tests import PROJECT_ROOT

sys.path.insert(0, os.path.join(PROJECT_ROOT, "esp32", "case"))

import make_case as case  # noqa: E402


def edges(tris):
    """Every triangle edge as (from, to). In a closed shape each edge appears once each way."""
    return Counter((p, q) for _, a, b, c in tris for p, q in ((a, b), (b, c), (c, a)))


def in_hole(holes, x, y, z):
    return any(h[0] <= x <= h[3] and h[1] <= y <= h[4] and h[2] <= z <= h[5] for h in holes)


class TestStl(unittest.TestCase):
    def test_files_are_valid_binary_stl(self):
        folder = tempfile.mkdtemp()
        case.main(folder)
        for name in case.PIECES:
            with self.subTest(file=name), open(os.path.join(folder, name), "rb") as f:
                data = f.read()
            count = struct.unpack("<I", data[80:84])[0]
            self.assertGreater(count, 0)
            self.assertEqual(len(data), 84 + 50 * count)

    def test_every_piece_is_watertight(self):
        # a slicer needs a closed surface: each edge shared by exactly two faces, opposite ways
        pieces = dict(case.PIECES, lid=lambda: case.triangles(*case.lid_shape()))
        for name, make in pieces.items():
            with self.subTest(piece=name):
                count = edges(make())
                for (p, q), n in count.items():
                    self.assertEqual(n, count[(q, p)], (p, q))

    def test_a_simple_box(self):
        tris = case.triangles([case.box(0, 0, 0, 1, 2, 3)], [])
        self.assertEqual(len(tris), 12)
        self.assertEqual(case.triangles([case.box(0, 0, 0, 1, 1, 1)], [case.box(0, 0, 0, 1, 1, 1)]), [])


class TestFit(unittest.TestCase):
    def test_parts_fit_inside(self):
        inner_x = case.OUTER_X - case.WALL
        inner_y = case.OUTER_Y - case.WALL
        for name, part, (x, y) in (("MAX30102", case.MAX30102, case.MAX_AT), ("MPU6050", case.MPU6050, case.MPU_AT),
                                   ("battery", case.BATTERY, case.BATTERY_AT), ("TP4056", case.TP4056, case.TP4056_AT),
                                   ("C3", case.C3_MINI, case.C3_AT)):
            with self.subTest(part=name):
                self.assertGreaterEqual(x, case.WALL)
                self.assertGreaterEqual(y, case.WALL)
                self.assertLessEqual(x + part[0], inner_x)
                self.assertLessEqual(y + part[1], inner_y)

    def test_sensor_boards_do_not_overlap_the_battery(self):
        sensors_end = max(case.MAX_AT[1] + case.pocket(case.MAX30102, case.MAX_SPARE)[1],
                          case.MPU_AT[1] + case.pocket(case.MPU6050, case.MPU_SPARE)[1])
        self.assertLessEqual(sensors_end, case.BATTERY_AT[1])
        self.assertLessEqual(case.MAX_AT[0] + case.pocket(case.MAX30102, case.MAX_SPARE)[0], case.MPU_AT[0])
        self.assertLessEqual(case.MPU_AT[0] + case.pocket(case.MPU6050, case.MPU_SPARE)[0], case.OUTER_X - case.WALL)

    def test_pockets_fit_your_measured_boards(self):
        # what you measured after the first fit test; the spare room is yours to tune
        self.assertEqual(case.MAX30102, (19, 14))
        self.assertEqual(case.MPU6050, (25, 16))
        self.assertEqual(case.BATTERY, (42, 30, 3))
        for part, spare in ((case.MAX30102, case.MAX_SPARE), (case.MPU6050, case.MPU_SPARE)):
            w, d = case.pocket(part, spare)
            self.assertGreater(w, part[0])
            self.assertGreater(d, part[1])
        self.assertEqual(len(case.boards()["mpu6050"]["pins"]), 10)

    def test_heart_sensor_rests_on_two_ledges_over_an_opening(self):
        shape = case.base_shape()
        x0 = case.MAX_AT[0] + case.MAX_SPARE                    # the board's left edge
        x1 = x0 + case.MAX30102[0]
        my = case.MAX_AT[1] + case.pocket(case.MAX30102, case.MAX_SPARE)[1] / 2
        # a ledge under each bare edge, no wider than the bare strip (under 1 mm)
        for x in (x0 + case.LEDGE / 2, x1 - case.LEDGE / 2):
            self.assertTrue(solid_at(shape, x, my, case.MAX_BOTTOM - 0.1), x)
            self.assertFalse(solid_at(shape, x, my, case.MAX_BOTTOM + 0.1), x)
        # even with the board pushed to one side
        self.assertLess(case.LEDGE + case.MAX_SPARE, 1.0)
        # open right through between the ledges, so the parts (and the sensor chip) reach the skin
        for x in (x0 + case.LEDGE + 0.1, (x0 + x1) / 2, x1 - case.LEDGE - 0.1):
            for z in (0.05, case.MAX_BOTTOM - 0.05):
                self.assertFalse(solid_at(shape, x, my, z), (x, z))
        self.assertEqual(case.MAX_BOTTOM - case.UNDER_PARTS, 0)

    def test_motion_board_parts_clear_the_floor(self):
        self.assertGreater(case.MPU_BOTTOM - case.UNDER_PARTS, case.FLOOR)
        # the fence still holds the board's edge
        self.assertGreater(case.FENCE_TOP, case.MPU_BOTTOM)

    def test_strap_slot_is_open(self):
        _, holes = case.base_shape()
        self.assertGreaterEqual(case.SLOT_LENGTH, case.STRAP_WIDTH + 1)
        # the middle of each strap slot is empty
        for x in (-case.STRAP_SLOT / 2, case.OUTER_X + case.STRAP_SLOT / 2):
            self.assertTrue(in_hole(holes, x, case.OUTER_Y / 2, 1))
        # and the channel the strap runs in under the pod
        self.assertTrue(in_hole(holes, case.OUTER_X / 2, case.OUTER_Y / 2, case.STRAP_CHANNEL - 0.1))

    def test_usb_openings_face_the_ports(self):
        _, holes = case.base_shape()
        for part, (x, _) in ((case.TP4056, case.TP4056_AT), (case.C3_MINI, case.C3_AT)):
            self.assertTrue(in_hole(holes, x + part[0] / 2, case.OUTER_Y - 0.1, case.PORT_MIDDLE))
        self.assertGreaterEqual(case.USB_HOLE[0], 15)    # your cable's plug needs this much
        self.assertGreaterEqual(case.USB_HOLE[1], 10)
        # the fit test is tall enough to try both USB openings
        self.assertGreaterEqual(case.FIT_TEST_HEIGHT, case.PORT_MIDDLE + case.USB_HOLE[1] / 2 + 0.5)

    def test_one_file_holds_base_and_lid_side_by_side(self):
        # print in one go: everything sits on the bed (z = 0) and fits the Bambu A1's 256 mm plate
        points = [p for _, a, b, c in case.print_plate_triangles() for p in (a, b, c)]
        xs, ys, zs = zip(*points)
        self.assertEqual(min(zs), 0)
        self.assertLessEqual(max(xs) - min(xs), 256)
        self.assertLessEqual(max(ys) - min(ys), 256)
        lid_start = case.OUTER_X + case.STRAP_SLOT + case.LUG_BAR + case.LID_SPACING
        self.assertGreater(lid_start, case.OUTER_X + case.STRAP_SLOT + case.LUG_BAR)  # not touching the bar
        self.assertEqual(max(xs), lid_start + case.OUTER_X)


def solid_at(shape, x, y, z):
    solids, holes = shape
    return in_open(solids, x, y, z) and not in_open(holes, x, y, z)


def in_open(boxes, x, y, z):
    return any(b[0] <= x < b[3] and b[1] <= y < b[4] and b[2] <= z < b[5] for b in boxes)


def samples(b, steps=5):
    """Points spread through the inside of a box (not on its faces)."""
    f = [(i + 0.5) / steps for i in range(steps)]
    return [(b[0] + (b[3] - b[0]) * u, b[1] + (b[4] - b[1]) * v, b[2] + (b[5] - b[2]) * w)
            for u in f for v in f for w in f]


class TestAssembly(unittest.TestCase):
    def test_no_two_parts_overlap(self):
        parts = case.assembly_parts()
        for i, p in enumerate(parts):
            for q in parts[i + 1:]:
                for a in p["boxes"]:
                    for b in q["boxes"]:
                        overlap = all(min(a[k + 3], b[k + 3]) - max(a[k], b[k]) > 1e-6 for k in range(3))
                        self.assertFalse(overlap, (p["id"], q["id"]))

    def test_parts_and_wires_stay_out_of_the_walls_and_lid(self):
        base = case.base_shape()
        top = case.BASE_HEIGHT + case.LID_PLATE
        lid = tuple([(b[0], b[1], top - b[5], b[3], b[4], top - b[2]) for b in group] for group in case.lid_shape())
        for p in case.assembly_parts() + case.assembly_wires():
            for b in p["boxes"]:
                for point in samples(b):
                    self.assertFalse(solid_at(base, *point) or solid_at(lid, *point), (p["id"], point))

    def test_strap_keeps_the_heart_sensor_free(self):
        # the strap runs under the hand half only, in its channel; the sensor half sits on the skin
        opening_end = case.MAX_AT[1] + case.pocket(case.MAX30102, case.MAX_SPARE)[1]
        self.assertLess(opening_end, case.STRAP_Y[0])
        for name, path in case.strap_paths().items():
            for _, a, b, c in case.path_triangles(path):
                for x, _, z in (a, b, c):
                    if 0 < x < case.OUTER_X:
                        self.assertTrue(z <= case.STRAP_CHANNEL or z <= -3, (name, x, z))

    def test_strap_fits_your_300_mm_strap(self):
        self.assertLessEqual(case.strap_length_needed(), case.STRAP_LENGTH)
        self.assertGreaterEqual(case.path_length(case.strap_paths()["hook"]), case.HOOK_LENGTH)

    def test_fluffy_faces_out_and_hook_faces_in(self):
        # so the hook end, folded back after the buckle, lands on the fluffy side
        middle = (case.OUTER_X / 2, -case.STRAP_RING[1])

        def outward(tri):
            """How much a triangle faces away from the wrist (+1) or towards it (-1)."""
            (nx, _, nz), *corners = tri
            cx = sum(p[0] for p in corners) / 3 - middle[0]
            cz = sum(p[2] for p in corners) / 3 - middle[1]
            return (nx * cx + nz * cz) / math.hypot(cx, cz)

        def big_faces(tris):
            # the wide faces of the strap (not its thin edges or the cut ends)
            return [t for t in tris if abs(outward(t)) > 0.7]

        pieces = {p["id"]: p["triangles"] for p in case.strap_pieces()}
        round_wrist = big_faces([t for t in pieces["strap-fluffy"] if max(p[2] for p in t[1:]) < -2])
        self.assertTrue(round_wrist)
        self.assertTrue(all(outward(t) > 0 for t in round_wrist))
        hook = big_faces(pieces["hook"])
        self.assertTrue(hook)
        self.assertTrue(all(outward(t) < 0 for t in hook))
        # under the pod the fluffy side faces up, against the pod, and the plain back is on the skin
        def middle_of(t):
            return [sum(p[i] for p in t[1:]) / 3 for i in range(3)]

        under = [t for t in pieces["strap-fluffy"] if abs(t[0][1]) < 0.5
                 and 0 < middle_of(t)[0] < case.OUTER_X and 0 <= middle_of(t)[2] <= case.STRAP_CHANNEL]
        self.assertTrue(under)
        self.assertTrue(all(t[0][2] > 0.99 for t in under))

    def test_every_board_has_pins_and_the_esp32_pins_hold_one_plug_each(self):
        boards = case.boards()
        self.assertEqual(set(boards), {"max30102", "mpu6050", "tp4056", "esp32"})
        for name, board in boards.items():
            with self.subTest(board=name):
                self.assertTrue(board["plugged"] <= set(board["pins"]))
        esp_pins = [row[2] for row in case.SPLICES] + ["5V"]
        self.assertEqual(len(esp_pins), len(set(esp_pins)))
        self.assertEqual(set(esp_pins), boards["esp32"]["plugged"])

    def test_wires_of_different_lines_never_cross(self):
        # wires of one line (e.g. all GND) meet at their splice; different lines must not touch
        wires = case.assembly_wires()
        line = lambda w: w["name"].split()[0].rstrip(":")
        for i, a in enumerate(wires):
            for b in wires[i + 1:]:
                if line(a) == line(b):
                    continue
                for p in a["boxes"]:
                    for q in b["boxes"]:
                        touch = all(min(p[k + 3], q[k + 3]) - max(p[k], q[k]) > 1e-6 for k in range(3))
                        self.assertFalse(touch, (a["name"], b["name"]))

    def test_plugs_and_wires_fit_under_the_lid(self):
        for p in case.assembly_parts() + case.assembly_wires():
            for b in p["boxes"]:
                self.assertLessEqual(b[5], case.BASE_HEIGHT, p["id"])

    def test_strap_goes_through_the_slots_not_the_walls(self):
        base = case.base_shape()
        top = case.BASE_HEIGHT + case.LID_PLATE
        lid = tuple([(b[0], b[1], top - b[5], b[3], b[4], top - b[2]) for b in group] for group in case.lid_shape())
        for path in case.strap_paths().values():
            for (ax, az), (bx, bz) in zip(path, path[1:]):
                for i in range(11):
                    x, z = ax + (bx - ax) * i / 10, az + (bz - az) * i / 10
                    self.assertFalse(solid_at(base, x, case.OUTER_Y / 2, z) or solid_at(lid, x, case.OUTER_Y / 2, z),
                                     (x, z))

    def test_glb_file_is_valid(self):
        data = case.assembly_glb()
        magic, version, length = struct.unpack("<4sII", data[:12])
        self.assertEqual((magic, version, length), (b"glTF", 2, len(data)))


if __name__ == "__main__":
    unittest.main()
