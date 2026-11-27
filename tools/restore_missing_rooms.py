#!/usr/bin/env python3
"""Restore absent room links from existing, unambiguous header rectangles.

Only -1 references on populated squares are replaced. Tile payload, header,
existing room links and square count remain byte-for-byte unchanged.
"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse
import json
import shutil
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pzmapstudio.pzlot import read_header_full


def repair(task):
    source, output = map(Path, task)
    if source.parent.resolve() == output.resolve():
        raise ValueError("Use a separate staging directory")
    header, rooms, _ = read_header_full(source)
    if not rooms:
        return {"cells_validated": 1}
    ownership = {}
    for room, (name, level, rectangles) in enumerate(rooms):
        for x, y, width, height in rectangles:
            if width < 0 or height < 0:
                raise ValueError(f"Negative room extent: {source}")
            for sx in range(max(0, x), min(256, x + width)):
                for sy in range(max(0, y), min(256, y + height)):
                    key = level, sx, sy
                    if key not in ownership:
                        ownership[key] = room
                    elif ownership[key] != room:
                        # Nested yard/interior rooms can overlap in legacy maps.
                        # Existing links disambiguate them; never guess a new one.
                        ownership[key] = None
    pack = source.with_name("world_" + source.stem + ".lotpack")
    original = pack.read_bytes()
    data = bytearray(original)
    position = 8 if data[:4] == b"LOTP" else 4
    count = struct.unpack_from("<i", data, position)[0]
    if count != 1024:
        raise ValueError(f"Unexpected chunk count: {source}")
    offsets = struct.unpack_from(f"<{count}q", data, position + 4)
    fixes = []
    ambiguous_missing = 0
    for chunk, position in enumerate(offsets):
        if position < 0:
            continue
        index = 0
        limit = (header.high - header.low + 1) * 64
        while index < limit:
            size = struct.unpack_from("<i", data, position)[0]
            if size == -1:
                run = struct.unpack_from("<i", data, position + 4)[0]
                if run <= 0 or index + run > limit:
                    raise ValueError(f"Invalid empty-square run: {source}")
                index += run
                position += 8
                continue
            if size < 1 or position + 4 + size * 4 > len(data):
                raise ValueError(f"Invalid tile record: {source}")
            current = struct.unpack_from("<i", data, position + 4)[0]
            if current == -1 and size > 1:
                level = header.low + index // 64
                x = chunk // 32 * 8 + index % 64 // 8
                y = chunk % 32 * 8 + index % 8
                key = level, x, y
                room = ownership.get(key)
                if key in ownership and room is None:
                    ambiguous_missing += 1
                if room is not None:
                    struct.pack_into("<i", data, position + 4, room)
                    fixes.append((position + 4, room))
            index += 1
            position += 4 + size * 4
    if not fixes:
        return {"cells_validated": 1, **({"ambiguous_missing_room_links_preserved": ambiguous_missing}
                                       if ambiguous_missing else {})}
    output.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, output / source.name)
    target = output / pack.name
    target.write_bytes(data)
    checked = bytearray(target.read_bytes())
    for position, room in fixes:
        if struct.unpack_from("<i", checked, position)[0] != room:
            raise ValueError(f"Restored room reference lost: {source}")
        struct.pack_into("<i", checked, position, -1)
    if checked != original or (output / source.name).read_bytes() != source.read_bytes():
        raise ValueError(f"Unexpected payload/header modification: {source}")
    return {"cells_validated": 1, "cells_repaired": 1, "missing_room_links_restored": len(fixes),
            "ambiguous_missing_room_links_preserved": ambiguous_missing}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=Path("../KnoxMap-dev/dist"))
    parser.add_argument("--mod", choices=("omsk-expansion", "sod2-expansion"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    root = args.dist / args.mod / "common/media/maps"
    headers = [h for folder in sorted(root.iterdir()) if folder.is_dir()
               for h in sorted(folder.glob("*.lotheader"))]
    stop = len(headers) if args.stop is None else args.stop
    if args.start < 0 or not args.start < stop <= len(headers):
        parser.error("Invalid range")
    tasks = [(str(h), str(args.output / args.mod / h.parent.name))
             for h in headers[args.start:stop]]
    totals = Counter()
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as pool:
        for index, result in enumerate(pool.map(repair, tasks), args.start + 1):
            totals.update(result)
            if index % 100 == 0:
                print(json.dumps({"processed": index, **totals}), flush=True)
    report = {"mod": args.mod, "start": args.start, "stop": stop, **totals}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / f"missing-rooms-{args.mod}-{args.start}-{stop}.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
