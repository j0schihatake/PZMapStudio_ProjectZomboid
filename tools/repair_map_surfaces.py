#!/usr/bin/env python3
"""Stage compiled-cell surface repairs using PZMapStudio's lossless editor."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pzmapstudio.pzlot import read_cell_records, read_header_full, rewrite_cell
from pzmapstudio.tile_surfaces import full_floor_names, surface_seed

GENERIC_WALL = "walls_commercial_01_48"
GRASS = "floors_exterior_natural_01_16"


def base_tiles(names):
    return full_floor_names(names)


def repair_cell(task):
    source, output, cx, cy, upper_terrain_only, wall_corners, wall_clearance, fill_ground_gaps = task
    source, output = Path(source), Path(output)
    records = list(read_cell_records(source, cx, cy))
    squares = {(x, y, z): names for x, y, z, room, names in records}
    overrides = {}
    new_room_ids = {}
    counts = Counter()
    ground_count = sum(z == 0 for x, y, z in squares)
    if ground_count < 256 * 256:
        counts["missing_ground_squares"] = 256 * 256 - ground_count
    if fill_ground_gaps and ground_count < 256 * 256:
        missing = {(cx * 256 + x, cy * 256 + y, 0)
                   for x in range(256) for y in range(256)} - squares.keys()
        surfaces = {}
        queue = deque()
        for key in sorted(missing):
            x, y, z = key
            nearby = Counter()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                seed = surface_seed(squares.get((x + dx, y + dy, 0), []))
                if seed:
                    nearby[seed] += 1
            if nearby:
                surfaces[key] = nearby.most_common(1)[0][0]
                queue.append(key)
        while queue:
            x, y, z = queue.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                neighbour = (x + dx, y + dy, 0)
                if neighbour in missing and neighbour not in surfaces:
                    surfaces[neighbour] = surfaces[(x, y, z)]
                    queue.append(neighbour)
        for key in missing:
            overrides[key] = [surfaces.get(key, GRASS)]
        _, room_definitions, _ = read_header_full(source / f"{cx}_{cy}.lotheader")
        original_rooms = {(x, y, z): room for x, y, z, room, names in records}
        for index, (name, level, rectangles) in enumerate(room_definitions):
            if level != 0:
                continue
            for rx, ry, width, height in rectangles:
                points = [(cx * 256 + x, cy * 256 + y, 0)
                          for x in range(rx, rx + width) for y in range(ry, ry + height)]
                room_ids = Counter(original_rooms[p] for p in points
                                   if p in original_rooms and original_rooms[p] >= 0)
                room_id = room_ids.most_common(1)[0][0] if room_ids else index
                for point in points:
                    if point in missing:
                        new_room_ids[point] = room_id
        counts["ground_gaps_filled"] = len(missing)
    if upper_terrain_only:
        _, rooms, _ = read_header_full(source / f"{cx}_{cy}.lotheader")
        room_levels = {z for name, z, rectangles in rooms}
        repeated = Counter(z for x, y, z, room, names in records
                           if z > 0 and room <= 0 and z not in room_levels
                           and names == squares.get((x, y, 0)))
        # The legacy writer duplicated a complete 256x256 ground plane into
        # unused upper levels. Require a nearly complete identical plane and
        # no declared rooms on that level before deleting any copied record.
        phantom_levels = {z for z, amount in repeated.items() if amount >= 256 * 256 * .95}
        for x, y, z, room, names in records:
            if z in phantom_levels and room <= 0 and names == squares.get((x, y, 0)):
                overrides[(x, y, z)] = []
                counts["phantom_upper_squares_removed"] += 1
        counts["phantom_levels_removed"] = len(phantom_levels)
    surface_records = () if upper_terrain_only else records
    for x, y, z, room, names in surface_records:
        chosen = list(names)
        if z == 0 and not base_tiles(names):
            neighbours = Counter()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                neighbours.update(base_tiles(squares.get((x + dx, y + dy, z), []))[:1])
            chosen.insert(0, neighbours.most_common(1)[0][0] if neighbours else GRASS)
            counts["ground_restored"] += 1
        if GENERIC_WALL in names:
            def wall_at(dx, dy):
                return any(n.startswith(("walls_commercial_01_", "fixtures_doors_"))
                           for n in squares.get((x + dx, y + dy, z), []))
            horizontal = wall_at(-1, 0) or wall_at(1, 0)
            vertical = wall_at(0, -1) or wall_at(0, 1)
            # Restrict this pass to unambiguous straight horizontal runs.
            # Corners and junctions need geometry-aware boundary reconstruction.
            if horizontal and not vertical:
                chosen[chosen.index(GENERIC_WALL)] = "walls_commercial_01_49"
                counts["horizontal_walls_oriented"] += 1
        if z == 0 and any(n.startswith("blends_grassoverlays_") for n in chosen):
            paved = any(n.startswith(("floors_exterior_street", "blends_street")) for n in chosen)
            near_paved = paved or any(
                any(n.startswith(("floors_exterior_street", "blends_street"))
                    for n in squares.get((x + dx, y + dy, 0), []))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            # Coordinate selection stays stable across repeated builds.
            thin = ((x * 73856093) ^ (y * 19349663)) % 100 < 40
            if near_paved or thin:
                kept = [n for n in chosen if not n.startswith("blends_grassoverlays_")]
                counts["grass_overlays_removed"] += len(chosen) - len(kept)
                chosen = kept
        if chosen != names:
            overrides[(x, y, z)] = chosen
    if wall_corners:
        for x, y, z, room, names in records:
            key = (x, y, z)
            chosen = list(overrides.get(key, names))
            if GENERIC_WALL not in chosen:
                continue
            def boundary_at(dx, dy):
                return any(n.startswith(("walls_commercial_01_", "fixtures_doors_"))
                           for n in squares.get((x + dx, y + dy, z), []))
            if boundary_at(1, 0) and boundary_at(0, 1) and not boundary_at(-1, 0) and not boundary_at(0, -1):
                chosen[chosen.index(GENERIC_WALL)] = "walls_commercial_01_50"
                overrides[key] = chosen
                counts["northwest_wall_corners_repaired"] += 1
    if wall_clearance:
        near_walls = set()
        for x, y, z, room, names in records:
            if z == 0 and any(n.startswith("walls_") for n in names):
                near_walls.update((x + dx, y + dy, 0)
                                  for dx in (-1, 0, 1) for dy in (-1, 0, 1))
        for key in near_walls:
            names = squares.get(key)
            if names is None:
                continue
            chosen = overrides.get(key, names)
            grass = [n for n in chosen if n.startswith("blends_grassoverlays_")]
            bushes = [n for n in chosen if n.startswith(("vegetation_foliage_", "vegetation_farm_01_"))]
            kept = [n for n in chosen if n not in grass and n not in bushes]
            if kept != chosen:
                overrides[key] = kept
                counts["wallside_grass_overlays_removed"] += len(grass)
                counts["wallside_bush_tiles_removed"] += len(bushes)
    if overrides:
        rewrite_cell(source, output, cx, cy, overrides, new_room_ids=new_room_ids)
        original_header = read_header_full(source / f"{cx}_{cy}.lotheader")
        repaired_header = read_header_full(output / f"{cx}_{cy}.lotheader")
        if original_header[1:] != repaired_header[1:]:
            raise RuntimeError(f"Room/building metadata changed at {cx},{cy}")
        repaired = {(x, y, z): (room, names) for x, y, z, room, names
                    in read_cell_records(output, cx, cy)}
        additions = {key: names for key, names in overrides.items() if key not in squares and names}
        expected_count = sum(bool(overrides.get((x, y, z), names)) for x, y, z, room, names in records) + len(additions)
        if len(repaired) != expected_count:
            raise RuntimeError(f"Square count changed at {cx},{cy}")
        for x, y, z, room, names in records:
            if overrides.get((x, y, z)) == []:
                if (x, y, z) in repaired:
                    raise RuntimeError(f"Phantom square survived at {x},{y},{z}")
                continue
            if repaired[(x, y, z)] != (room, overrides.get((x, y, z), names)):
                raise RuntimeError(f"Cell round-trip failed at {x},{y},{z}")
        for key, names in additions.items():
            if repaired.get(key) != (new_room_ids.get(key, -1), names):
                raise RuntimeError(f"Missing terrain repair failed at {key}")
        counts["changed_cells"] += 1
    return dict(counts)


def main():
    parser = argparse.ArgumentParser()
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument("--map", type=Path)
    source_group.add_argument("--maps-root", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--cell", action="append", help="Optional x_y cell selection")
    parser.add_argument("--skip-cells", type=int, default=0,
                        help="Resume after this many cells in the sorted input list")
    parser.add_argument("--max-cells", type=int, help="Process one bounded batch")
    parser.add_argument("--upper-terrain-only", action="store_true",
                        help="Remove proven complete copies of ground on unused upper levels")
    parser.add_argument("--wall-corners", action="store_true", help="Repair unambiguous northwest wall corners")
    parser.add_argument("--wall-clearance", action="store_true", help="Clear grass overlays within one tile of walls")
    parser.add_argument("--fill-ground-gaps", action="store_true", help="Continue neighbouring terrain into absent ground squares")
    args = parser.parse_args()
    source_root = args.map or args.maps_root
    if source_root.resolve() == args.output.resolve():
        parser.error("Output must be a separate staging directory")
    roots = [args.map] if args.map else sorted(p for p in args.maps_root.iterdir() if p.is_dir())
    tasks = []
    for root in roots:
        output = args.output if args.map else args.output / root.name
        for header in sorted(root.glob("*.lotheader")):
            if args.cell and header.stem not in args.cell:
                continue
            tasks.append((str(root), str(output), *map(int, header.stem.split("_")),
                          args.upper_terrain_only, args.wall_corners, args.wall_clearance, args.fill_ground_gaps))
    if not tasks:
        parser.error("No matching cells")
    if args.skip_cells < 0 or (args.max_cells is not None and args.max_cells < 1):
        parser.error("Invalid batch range")
    input_count = len(tasks)
    tasks = tasks[args.skip_cells:]
    if args.max_cells:
        tasks = tasks[:args.max_cells]
    if not tasks:
        parser.error("Batch starts beyond the available cells")
    totals = Counter()
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as pool:
        for i, counts in enumerate(pool.map(repair_cell, tasks), 1):
            totals.update(counts)
            if i % 50 == 0:
                print(json.dumps({"processed": args.skip_cells + i, **totals}), flush=True)
    report = {"source": str(source_root), "input_cells": input_count,
              "first_index": args.skip_cells, "cells_checked": len(tasks), **totals}
    args.output.mkdir(parents=True, exist_ok=True)
    report_name = f"surface-repair-report-{args.skip_cells}-{args.skip_cells + len(tasks)}.json"
    (args.output / report_name).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
