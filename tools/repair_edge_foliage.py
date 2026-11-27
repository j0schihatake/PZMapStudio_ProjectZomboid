#!/usr/bin/env python3
"""Clear facade foliage across compiled-cell and map borders."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pzmapstudio.pzlot import read_cell_records, read_edge_records, rewrite_cell

OWNERS = {}
PLANTS = ("blends_grassoverlays_", "vegetation_foliage_", "vegetation_farm_01_")


def set_owners(owners):
    global OWNERS
    OWNERS = owners


def repair(task):
    source, output, cx, cy = task
    source, output = Path(source), Path(output)
    borders = {}
    for side in ("west", "east", "north", "south"):
        for x, y, z, room, names in read_edge_records(source, cx, cy, side, level=0):
            if any(name.startswith(PLANTS) for name in names):
                borders[(x, y, z)] = names
    if not borders:
        return {"cells_checked": 1}
    walls = set()
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx == dy == 0:
                continue
            neighbour = OWNERS.get((cx + dx, cy + dy))
            if neighbour is None:
                continue
            side = ("east" if dx < 0 else "west") if dx else ("south" if dy < 0 else "north")
            for x, y, z, room, names in read_edge_records(neighbour, cx + dx, cy + dy, side, level=0):
                if (cx * 256 - 1 <= x <= (cx + 1) * 256
                        and cy * 256 - 1 <= y <= (cy + 1) * 256
                        and any(name.startswith("walls_") for name in names)):
                    walls.add((x, y, z))
    clear = {(x + dx, y + dy, 0) for x, y, z in walls
             for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    overrides = {}
    removed = 0
    for key, names in borders.items():
        if key not in clear:
            continue
        kept = [name for name in names if not name.startswith(PLANTS)]
        if not kept:
            raise ValueError(f"Missing ground beneath facade foliage: {source}, {key}")
        overrides[key] = kept
        removed += len(names) - len(kept)
    if not overrides:
        return {"cells_checked": 1}
    rewrite_cell(source, output, cx, cy, overrides)
    header = f"{cx}_{cy}.lotheader"
    if (source / header).read_bytes() != (output / header).read_bytes():
        raise ValueError(f"Header changed during edge repair: {source}")
    before = {(x, y, z): (room, names) for x, y, z, room, names in read_cell_records(source, cx, cy)}
    after = {(x, y, z): (room, names) for x, y, z, room, names in read_cell_records(output, cx, cy)}
    for key, names in overrides.items():
        before[key] = before[key][0], names
    if before != after:
        raise ValueError(f"Unexpected tile change during edge repair: {source}")
    return {"cells_checked": 1, "cells_repaired": 1, "edge_plant_tiles_removed": removed}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", type=Path, default=Path("../KnoxMap-dev/dist"))
    parser.add_argument("--mod", choices=("omsk-expansion", "sod2-expansion"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--vanilla-map", type=Path, default=Path(__file__).resolve().parents[3] / "projectzomboid/media/maps/Muldraugh, KY")
    args = parser.parse_args()
    folders = [args.vanilla_map]
    for mod in ("omsk-expansion", "sod2-expansion"):
        folders.extend(p for p in (args.dist / mod / "common/media/maps").iterdir() if p.is_dir())
    owners = {}
    for folder in folders:
        for header in folder.glob("*.lotheader"):
            cell = tuple(map(int, header.stem.split("_")))
            if cell in owners:
                raise ValueError(f"Overlapping compiled cell: {cell}")
            owners[cell] = str(folder)
    root = args.dist / args.mod / "common/media/maps"
    headers = [h for folder in sorted(root.iterdir()) if folder.is_dir()
               for h in sorted(folder.glob("*.lotheader"))]
    stop = args.stop if args.stop is not None else len(headers)
    if args.start < 0 or stop <= args.start or stop > len(headers):
        parser.error("Invalid input range")
    tasks = [(str(h.parent), str(args.output / args.mod / h.parent.name), *map(int, h.stem.split("_")))
             for h in headers[args.start:stop]]
    totals = Counter()
    with ProcessPoolExecutor(max_workers=max(1, args.workers), initializer=set_owners, initargs=(owners,)) as pool:
        for i, result in enumerate(pool.map(repair, tasks), 1):
            totals.update(result)
            if i % 100 == 0:
                print(json.dumps({"processed": args.start + i, **totals}), flush=True)
    report = {"mod": args.mod, "start": args.start, "stop": stop, **totals}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / f"edge-report-{args.mod}-{args.start}-{stop}.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
