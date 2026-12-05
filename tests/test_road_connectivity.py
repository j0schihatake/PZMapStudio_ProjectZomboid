import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pzmapstudio.pzlot import CELL, write_cell
from tools.road_connectivity import DEFAULT_ROADS, report

ROAD, = DEFAULT_ROADS
WALK = "floors_exterior_street_01_0"


class RoadConnectivityTest(unittest.TestCase):
    def cli(self, same_folder, tile_a, tile_b, *extra):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_cell(root/"map", -1, 0, {(CELL-1, 17): tile_a})
            write_cell(root/("map" if same_folder else "other"), 0, 0, {(0, 17): tile_b})
            proc = subprocess.run([sys.executable, "tools/road_connectivity.py", "--map-root",
                                   str(root), "--json", *extra], check=True, capture_output=True, text=True)
            return json.loads(proc.stdout)

    def test_sidewalk_alignment_is_not_a_road(self):
        r = self.cli(False, WALK, WALK)
        self.assertEqual((r["boundary_pairs"], r["matching_pairs"]), (1, 0))
        self.assertIn(WALK, r["unclassified_candidates"])

    def test_same_folder_and_negative_coordinates(self):
        r = self.cli(True, ROAD, ROAD)
        self.assertEqual((r["boundary_pairs"], r["matching_pairs"]), (1, 1))
        self.assertEqual(r["pairs"][0]["cell"], [-1, 0])
        self.assertEqual(r["pairs"][0]["samples"], [17])

    def test_explicit_custom_road_and_cross_folder(self):
        r = self.cli(False, "custom_road_7", ROAD, "--road-tile", "custom_road_7")
        self.assertEqual((r["boundary_pairs"], r["matching_pairs"]), (1, 1))

    def test_same_offset_different_levels(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root/"map"
            folder.mkdir()
            for x in [-1, 0]:
                (folder/f"{x}_0.lotheader").touch()
            def records(folder, x, y, side):
                yield -1 if x == -1 else 0, 17, 0 if x == -1 else 1, -1, [ROAD]
            with patch("tools.road_connectivity.read_edge_records", side_effect=records):
                self.assertEqual(report(root)["matching_pairs"], 0)
