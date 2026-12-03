from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pzmapstudio.pzlot import CELL, read_cell_records, write_cell
from tools.repair_isilkul_cells import GRASS, work


class IsilkulRepairTest(unittest.TestCase):
    def test_repair_fills_world_coordinates_and_keeps_existing_tile(self):
        prop = "vegetation_ornamental_01_0"
        for cx, cy in ((0, 60), (2, 61), (-1, 60)):
            with self.subTest(cell=(cx, cy)), TemporaryDirectory() as raw:
                root = Path(raw)
                write_cell(root, cx, cy, {(0, 0): prop}, fallback=prop)
                self.assertEqual(work(cx, cy, root), (1, 0, 0))
                rows = {
                    (x, y, z): names
                    for x, y, z, room, names in read_cell_records(root, cx, cy)
                }
                x0, y0 = cx * CELL, cy * CELL
                self.assertEqual(len(rows), CELL * CELL)
                self.assertEqual(rows[x0, y0, 0], [GRASS, prop])
                self.assertIn(GRASS, rows[x0 + CELL - 1, y0 + CELL - 1, 0])
                self.assertEqual(work(cx, cy, root), (0, 0, 0))

    def test_existing_floor_and_missing_cell_are_noops(self):
        with TemporaryDirectory() as raw:
            root = Path(raw)
            write_cell(root, 0, 60, {}, fallback=GRASS)
            before = {p.name: p.read_bytes() for p in root.iterdir()}
            self.assertEqual(work(0, 60, root), (0, 0, 0))
            self.assertEqual(work(1, 60, root), (0, 0, 0))
            self.assertEqual({p.name: p.read_bytes() for p in root.iterdir()}, before)


if __name__ == "__main__":
    unittest.main()
