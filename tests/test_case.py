"""A: the wristband case (esp32/case/make_case.py): valid, watertight STL files, and the parts fit."""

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
        for name, shape in case.PIECES.items():
            with self.subTest(piece=name):
                count = edges(case.triangles(*shape()))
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
        sensors_end = max(case.MAX_AT[1] + case.pocket(case.MAX30102)[1],
                          case.MPU_AT[1] + case.pocket(case.MPU6050)[1])
        self.assertLessEqual(sensors_end, case.BATTERY_AT[1])
        self.assertLessEqual(case.MAX_AT[0] + case.pocket(case.MAX30102)[0], case.MPU_AT[0])

    def test_strap_slot_and_window_are_open(self):
        _, holes = case.base_shape()
        self.assertGreaterEqual(case.SLOT_LENGTH, case.STRAP_WIDTH + 1)
        # the middle of each strap slot is empty
        for x in (-case.STRAP_SLOT / 2, case.OUTER_X + case.STRAP_SLOT / 2):
            self.assertTrue(in_hole(holes, x, case.OUTER_Y / 2, 1))
        # the skin window goes right through the floor under the heart sensor
        w, d = case.pocket(case.MAX30102)
        mx, my = case.MAX_AT[0] + w / 2, case.MAX_AT[1] + d / 2
        self.assertTrue(in_hole(holes, mx, my, 0.1) and in_hole(holes, mx, my, case.FLOOR - 0.1))

    def test_usb_openings_face_the_ports(self):
        _, holes = case.base_shape()
        for part, (x, _) in ((case.TP4056, case.TP4056_AT), (case.C3_MINI, case.C3_AT)):
            self.assertTrue(in_hole(holes, x + part[0] / 2, case.OUTER_Y - 0.1, case.PORT_MIDDLE))


if __name__ == "__main__":
    unittest.main()
