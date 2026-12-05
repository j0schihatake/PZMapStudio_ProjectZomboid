#!/usr/bin/env python3
"""Read-only road continuity report for adjacent compiled map cells."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pzmapstudio.pzlot import CELL, read_edge_records

DEFAULT_ROADS = ("floors_exterior_street_01_16",)
COORDS = re.compile(r"(-?\d+)_(-?\d+)\.lotheader\Z")
# Inspect each physical seam in one direction only.
SEAMS = (("east", "west", 1, 0), ("south", "north", 0, 1))


def report(root: Path, road_tiles=DEFAULT_ROADS) -> dict:
    classified = frozenset(road_tiles)
    by_coord = defaultdict(list)
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        for header in sorted(folder.glob("*.lotheader")):
            match = COORDS.fullmatch(header.name)
            if match:
                by_coord[tuple(map(int, match.groups()))].append(folder)
    edges = {}
    ignored = set()

    def edge(folder, x, y, side):
        key = (folder, x, y, side)
        if key not in edges:
            values = set()
            for wx, wy, z, _, tiles in read_edge_records(folder, x, y, side):
                ignored.update(t for t in tiles if t not in classified and
                               any(h in t.lower() for h in ("street", "road", "asphalt")))
                if classified.intersection(tiles):
                    offset = wy-y*CELL if side in ("west", "east") else wx-x*CELL
                    values.add((offset, z))
            edges[key] = values
        return edges[key]

    pairs = []
    for x, y in sorted(by_coord):
        for side, opposite, dx, dy in SEAMS:
            nx, ny = x + dx, y + dy
            for folder in by_coord[x, y]:
                for other in by_coord.get((nx, ny), []):
                    left, right = edge(folder, x, y, side), edge(other, nx, ny, opposite)
                    shared = sorted(left & right)
                    pairs.append({"a": folder.name, "b": other.name, "cell": [x, y],
                                  "side": side, "shared_road_tiles": len(shared),
                                  "samples": [offset for offset, _ in shared[:8]],
                                  "sample_levels": [z for _, z in shared[:8]],
                                  "road_tiles_a": len(left), "road_tiles_b": len(right)})
    return {"boundary_pairs": len(pairs),
            "matching_pairs": sum(bool(p["shared_road_tiles"]) for p in pairs),
            "road_tiles": sorted(classified), "unclassified_candidates": sorted(ignored),
            "pairs": pairs}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--map-root", required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--road-tile", action="append", default=[],
                        help="Add a validated drivable tile ID; repeat as needed")
    args = parser.parse_args()
    result = report(args.map_root, (*DEFAULT_ROADS, *args.road_tile))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"boundary pairs={result['boundary_pairs']} matching={result['matching_pairs']}")
        for p in result["pairs"]:
            if p["shared_road_tiles"]:
                print(p)
        if result["unclassified_candidates"]:
            print("UNCLASSIFIED:", ", ".join(result["unclassified_candidates"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
