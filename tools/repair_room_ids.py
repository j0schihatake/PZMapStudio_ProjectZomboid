#!/usr/bin/env python3
"""Validate room references and stage repairs for the legacy scene writer."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import shutil
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pzmapstudio.pzlot import read_header_full, read_cell_records, rewrite_cell
from pzmapstudio.tile_surfaces import full_floor_names, surface_seed

LEGACY_PALETTE = ["floors_exterior_natural_01_16", "floors_exterior_street_01_16",
                  "floors_exterior_street_01_0", "floors_interior_carpet_01_1",
                  "walls_commercial_01_48"]


def scan_rooms(data, header, solid_indices=None):
    position = 4 if data[:4] == b"LOTP" else 0
    position += 4
    count = struct.unpack_from("<i", data, position)[0]
    if count != 32 * 32:
        raise ValueError("Unexpected chunk count")
    offsets = struct.unpack_from(f"<{count}q", data, position + 4)
    squares_per_chunk = (header.high - header.low + 1) * 64
    references = []
    ground_squares = 0
    underlay_gaps = []
    for chunk_index, offset in enumerate(offsets):
        if offset < 0:
            continue
        index = 0
        while index < squares_per_chunk:
            size = struct.unpack_from("<i", data, offset)[0]
            if size == -1:
                run = struct.unpack_from("<i", data, offset + 4)[0]
                if run <= 0 or index + run > squares_per_chunk:
                    raise ValueError("Invalid empty-square run")
                index += run
                offset += 8
                continue
            if size < 1 or offset + 4 + size * 4 > len(data):
                raise ValueError("Invalid lotpack record")
            room = struct.unpack_from("<i", data, offset + 4)[0]
            if room < -1:
                raise ValueError("Invalid negative room reference")
            if room >= 0:
                references.append((offset + 4, room, header.low + index // 64))
            if size > 1 and header.low + index // 64 == 0:
                ground_squares += 1
                if solid_indices is not None:
                    first_tile = struct.unpack_from("<i", data, offset + 8)[0]
                    if first_tile not in solid_indices:
                        ids = struct.unpack_from(f"<{size - 1}i", data, offset + 8)
                        if not any(tile in solid_indices for tile in ids):
                            underlay_gaps.append((chunk_index, index % 64, room, ids))
            offset += 4 + size * 4
            index += 1
    return references, ground_squares, underlay_gaps


def repair(task):
    source_name, output_name, repair_underlays = task
    source, output = Path(source_name), Path(output_name)
    if source.parent.resolve() == output.resolve():
        raise ValueError("Output must be a separate staging directory")
    header, rooms, buildings = read_header_full(source)
    pack = source.with_name("world_" + source.stem + ".lotpack")
    data = bytearray(pack.read_bytes())
    solid_names = set(full_floor_names(header.names)) if repair_underlays else None
    solid_indices = {index for index, name in enumerate(header.names) if name in solid_names} if repair_underlays else None
    references, ground_squares, underlay_gaps = scan_rooms(data, header, solid_indices)
    if ground_squares != 256 * 256:
        raise ValueError(f"Ground coverage incomplete in {source}: {ground_squares} squares")
    invalid = sum(room >= len(rooms) for offset, room, level in references)
    if not invalid:
        if any(rooms[room][1] != level for offset, room, level in references):
            raise ValueError(f"Room level mismatch in {source}")
        if not underlay_gaps:
            return {"cells_validated": 1}
    known_layout = not rooms or header.names[:5] == LEGACY_PALETTE
    if invalid and (not known_layout or any(room > len(rooms) for offset, room, level in references)):
        raise ValueError(f"Unrecognised invalid room layout in {source}")
    for offset, room, level in references:
        corrected = room - 1 if invalid else room
        if corrected >= 0 and rooms[corrected][1] != level:
            raise ValueError(f"Legacy room level mismatch in {source}")
        struct.pack_into("<i", data, offset, corrected)
    output.mkdir(parents=True, exist_ok=True)
    if underlay_gaps:
        cx, cy = map(int, source.stem.split("_"))
        original = {(x, y, z): (room, names) for x, y, z, room, names in read_cell_records(source.parent, cx, cy)}
        overrides = {}
        for chunk, index, room, ids in underlay_gaps:
            x = cx * 256 + (chunk // 32) * 8 + index // 8
            y = cy * 256 + (chunk % 32) * 8 + index % 8
            names = [header.names[tile] for tile in ids]
            base = surface_seed(names)
            if base is None:
                nearby = Counter()
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    neighbour = original.get((x + dx, y + dy, 0))
                    if neighbour:
                        neighbour_floor = surface_seed(neighbour[1])
                        if neighbour_floor:
                            nearby[neighbour_floor] += 1
                if nearby:
                    base = nearby.most_common(1)[0][0]
            if base is None:
                inside = (room - 1 if invalid and room >= 0 else room) >= 0
                base = "floors_interior_carpet_01_1" if inside else "floors_exterior_natural_01_16"
            overrides[(x, y, 0)] = [base] + names
        rewrite_cell(source.parent, output, cx, cy, overrides, legacy_room_ids=bool(invalid))
        new_header, new_rooms, new_buildings = read_header_full(output / source.name)
        if (new_rooms, new_buildings) != (rooms, buildings):
            raise ValueError(f"Room/building metadata changed in {source}")
        repaired = {(x, y, z): (room, names) for x, y, z, room, names in read_cell_records(output, cx, cy)}
        expected = {key: ((room - 1 if invalid and room >= 0 else room), overrides.get(key, names))
                    for key, (room, names) in original.items()}
        if repaired != expected:
            raise ValueError(f"Unexpected tile change while restoring underlays in {source}")
        data = bytearray((output / pack.name).read_bytes())
        header = new_header
        solid_names = set(full_floor_names(header.names))
        solid_indices = {index for index, name in enumerate(header.names) if name in solid_names}
    else:
        shutil.copy2(source, output / source.name)
        (output / pack.name).write_bytes(data)
    checked, checked_ground, remaining_gaps = scan_rooms(data, header, solid_indices)
    if checked_ground != ground_squares:
        raise ValueError(f"Ground coverage changed in {source}")
    if any(room >= len(rooms) or rooms[room][1] != level for offset, room, level in checked):
        raise ValueError(f"Repaired room validation failed in {source}")
    if remaining_gaps:
        raise ValueError(f"Transparent ground without a full base remains in {source}")
    return {"cells_validated": 1, "cells_repaired": 1,
            "invalid_references_before": invalid, "references_shifted": len(references) if invalid else 0,
            "ground_underlays_restored": len(underlay_gaps)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", type=Path, default=Path("../KnoxMap-dev/dist"))
    parser.add_argument("--mod", choices=("omsk-expansion", "sod2-expansion"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int)
    parser.add_argument("--cell", action="append")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--repair-underlays", action="store_true")
    args = parser.parse_args()
    root = args.dist / args.mod / "common/media/maps"
    headers = [h for folder in sorted(root.iterdir()) if folder.is_dir()
               for h in sorted(folder.glob("*.lotheader"))]
    if args.cell:
        headers = [h for h in headers if h.stem in args.cell]
    stop = args.stop if args.stop is not None else len(headers)
    if args.start < 0 or stop <= args.start or stop > len(headers):
        parser.error("Invalid input range")
    tasks = [(str(header), str(args.output / args.mod / header.parent.name), args.repair_underlays)
             for header in headers[args.start:stop]]
    totals = Counter()
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as pool:
        for i, result in enumerate(pool.map(repair, tasks), 1):
            totals.update(result)
            if i % 100 == 0:
                print(json.dumps({"processed": args.start + i, **totals}), flush=True)
    report = {"mod": args.mod, "start": args.start, "stop": stop, **totals}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / f"room-report-{args.mod}-{args.start}-{stop}.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
