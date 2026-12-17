"""Synthetic coordinate study only. No scenario reader or runtime integration."""

import unittest


# Hand-labeled in record order A through L. Each line is one map row.
WIDE = (
    (0, 0), (2, 0), (4, 0),
    (1, 1), (3, 1), (5, 1),
    (0, 2), (2, 2), (4, 2),
    (1, 3), (3, 3), (5, 3),
)
TALL = (
    (0, 0), (2, 0),
    (1, 1), (3, 1),
    (0, 2), (2, 2),
    (1, 3), (3, 3),
    (0, 4), (2, 4),
    (1, 5), (3, 5),
)
REVERSED_WIDE = (
    (1, 3), (3, 3), (5, 3),
    (0, 2), (2, 2), (4, 2),
    (1, 1), (3, 1), (5, 1),
    (0, 0), (2, 0), (4, 0),
)
REVERSED_TALL = (
    (1, 5), (3, 5),
    (0, 4), (2, 4),
    (1, 3), (3, 3),
    (0, 2), (2, 2),
    (1, 1), (3, 1),
    (0, 0), (2, 0),
)


def _row_size(width, height):
    # Experiment bounds only. The published dimensions are checked separately.
    if not (2 <= width <= 6 and width % 2 == 0 and 1 <= height <= 6):
        raise ValueError("dimensions")
    return width // 2


def _coordinate(width, height, index, reverse):
    size = _row_size(width, height)
    if not 0 <= index < size * height:
        raise ValueError("index")
    row, column = divmod(index, size)
    y = height - 1 - row if reverse else row
    return 2 * column + y % 2, y


def _index(width, height, x, y, reverse):
    size = _row_size(width, height)
    if not (0 <= x < width and 0 <= y < height and x % 2 == y % 2):
        raise ValueError("coordinate")
    row = height - 1 - y if reverse else y
    return row * size + x // 2


class CoordinateStudy(unittest.TestCase):
    def test_both_orders_match_hand_labels_and_cover_each_cell_once(self):
        for width, height, forward, backward in [(6, 4, WIDE, REVERSED_WIDE),
                                                  (4, 6, TALL, REVERSED_TALL)]:
            for reverse, labels in [(False, forward), (True, backward)]:
                with self.subTest(width=width, reverse=reverse):
                    points = [_coordinate(width, height, i, reverse) for i in range(12)]
                    self.assertEqual(tuple(points), labels)
                    self.assertEqual(len(set(points)), 12)
                    indices = set()
                    for i, (x, y) in enumerate(labels):
                        index = _index(width, height, x, y, reverse)
                        self.assertEqual(index, i)
                        self.assertEqual(_coordinate(width, height, index, reverse), (x, y))
                        self.assertEqual(_index(width, height, *points[i], reverse), i)
                        indices.add(index)
                    self.assertEqual(indices, set(range(12)))

    def test_record_d_distinguishes_row_order_and_swapped_dimensions(self):
        self.assertEqual(_coordinate(6, 4, 3, False), (1, 1))
        self.assertEqual(_coordinate(6, 4, 3, True), (0, 2))
        self.assertEqual(_coordinate(4, 6, 3, False), (3, 1))
        self.assertEqual(_index(6, 4, 1, 1, True), 6)

    def test_edges_do_not_wrap_and_wrong_parity_cannot_alias_valid_cells(self):
        for reverse in (False, True):
            for width, height in [(6, 4), (4, 6)]:
                for i in (-1, 12):
                    with self.assertRaisesRegex(ValueError, "index"):
                        _coordinate(width, height, i, reverse)
                for x, y in [(-1, 1), (width, 0), (1, -1), (0, height), (1, 0), (0, 1)]:
                    with self.assertRaisesRegex(ValueError, "coordinate"):
                        _index(width, height, x, y, reverse)

    def test_invalid_dimensions_are_rejected_in_both_directions(self):
        for width, height in [(0, 4), (-2, 4), (5, 4), (6, 0), (6, -1), (8, 4), (4, 7)]:
            for reverse in (False, True):
                with self.assertRaisesRegex(ValueError, "dimensions"):
                    _coordinate(width, height, 0, reverse)
                with self.assertRaisesRegex(ValueError, "dimensions"):
                    _index(width, height, 0, 0, reverse)

    def test_published_dimensions_agree_with_record_counts(self):
        for width, height, count in [(90, 84, 3780), (60, 120, 3600), (60, 60, 1800)]:
            self.assertEqual(width % 2, 0)
            self.assertEqual(width // 2 * height, count)
