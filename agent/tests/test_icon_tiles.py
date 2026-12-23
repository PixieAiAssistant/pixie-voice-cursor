"""The icon detector looks at a window in tiles of one size, so it stays under 1 GB of video memory."""

import _boot  # noqa: F401

import unittest

import icon_detector as det


class TilesTest(unittest.TestCase):
    def test_every_point_is_covered_and_tiles_overlap(self):
        for size in ((300, 200), (640, 736), (641, 737), (1216, 684), (684, 1216), (1216, 1216)):
            corners = det.tiles(*size)
            self.assertLessEqual(len(corners), 4, size)
            for axis, tile in ((0, det.TILE_W), (1, det.TILE_H)):
                starts = sorted({c[axis] for c in corners})
                self.assertEqual(starts[0], 0)
                self.assertGreaterEqual(starts[-1] + tile, size[axis])
                for a, b in zip(starts, starts[1:]):
                    self.assertGreaterEqual(a + tile - b, 64, size)

    def test_a_control_seen_twice_is_kept_once(self):
        found = [((0, 0), [(0.9, (590, 10, 620, 40))]), ((576, 0), [(0.8, (14, 10, 44, 40))])]
        self.assertEqual(det.join_tiles(found, 1216, 700), [(0.9, (590, 10, 620, 40))])

    def test_halves_of_a_wide_field_are_joined(self):
        found = [((0, 0), [(0.7, (300, 10, 640, 40))]), ((576, 0), [(0.6, (0, 10, 400, 40))])]
        self.assertEqual(det.join_tiles(found, 1216, 700), [(0.7, (300, 10, 976, 40))])

    def test_neighbours_across_the_seam_stay_two(self):
        found = [((0, 0), [(0.7, (400, 10, 560, 40))]), ((576, 0), [(0.6, (70, 10, 200, 40))])]
        self.assertEqual(len(det.join_tiles(found, 1216, 700)), 2)


if __name__ == "__main__":
    unittest.main()
