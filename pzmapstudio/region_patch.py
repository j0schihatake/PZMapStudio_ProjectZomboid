"""Stage a compiled local art replacement without rebuilding its surroundings."""
from pathlib import Path

from .pzlot import (
    CELL, read_cell_records, read_header_full, rebuild_cell_metadata, rewrite_cell,
)
from .tile_surfaces import full_floor_names


def replace_compiled_region(source, replacement, output, bounds):
    """Replace all levels inside world (x,y,width,height), preserving the rest.

    Source and replacement are compiled maps in the same world coordinates.
    Output is staging only. Reject cuts through rooms instead of silently
    clipping or deleting a neighbour's room. Empty replacement ground is an
    error; empty upper floors intentionally remove the old structures.
    """
    source, replacement, output = map(Path, (source, replacement, output))
    if output.resolve() in (source.resolve(), replacement.resolve()):
        raise ValueError("Use a separate staging directory")
    x0, y0, width, height = bounds
    if width <= 0 or height <= 0:
        raise ValueError("Region must have positive dimensions")
    x1, y1 = x0 + width, y0 + height
    def inside(x, y):
        return x0 <= x < x1 and y0 <= y < y1
    def selected_rooms(rooms, cx, cy):
        selected = []
        for room, (name, level, rectangles) in enumerate(rooms):
            hits = []
            contained = []
            for x, y, w, h in rectangles:
                x += cx * CELL
                y += cy * CELL
                hits.append(x < x1 and x + w > x0 and y < y1 and y + h > y0)
                contained.append(x0 <= x < x + w <= x1 and y0 <= y < y + h <= y1)
            if any(hits):
                if not all(contained):
                    raise ValueError(f"Region cuts through room {room} in cell {cx},{cy}; enlarge bounds")
                selected.append(room)
        return selected
    plans = []
    # Preflight every header before creating any staged cells.
    for cx in range(x0 // CELL, (x1 - 1) // CELL + 1):
        for cy in range(y0 // CELL, (y1 - 1) // CELL + 1):
            name = f"{cx}_{cy}.lotheader"
            old_header, old_rooms, old_buildings = read_header_full(source / name)
            new_header, new_rooms, new_buildings = read_header_full(replacement / name)
            removed = set(selected_rooms(old_rooms, cx, cy))
            selected = selected_rooms(new_rooms, cx, cy)
            keep = [r for r in range(len(old_rooms)) if r not in removed]
            local_ids = {old: new for new, old in enumerate(selected)}
            groups = [[local_ids[r] for r in group if r in local_ids] for group in new_buildings]
            raw, mapping = rebuild_cell_metadata(
                (source / name).read_bytes(), keep_rooms=keep,
                added_rooms=[new_rooms[r] for r in selected],
                added_buildings=[g for g in groups if g],
                low=min(old_header.low, new_header.low), high=max(old_header.high, new_header.high))
            new_ids = {old: len(keep) + new for old, new in local_ids.items()}
            plans.append((cx, cy, raw, mapping, new_ids, len(removed), len(selected)))
    totals = {"cells_staged": 0, "rooms_removed": 0, "rooms_added": 0,
              "replacement_squares": 0, "outside_squares_verified": 0}
    for cx, cy, raw, mapping, new_ids, removed_count, added_count in plans:
        before = {(x, y, z): (room, names) for x, y, z, room, names
                  in read_cell_records(source, cx, cy)}
        incoming = {(x, y, z): (room, names) for x, y, z, room, names
                    in read_cell_records(replacement, cx, cy) if inside(x, y)}
        for x in range(max(x0, cx * CELL), min(x1, (cx + 1) * CELL)):
            for y in range(max(y0, cy * CELL), min(y1, (cy + 1) * CELL)):
                if not full_floor_names(incoming.get((x, y, 0), (-1, []))[1]):
                    raise ValueError(f"Replacement has missing or transparent ground at {x},{y}")
        overrides = {key: [] for key in before if inside(key[0], key[1])}
        ids = {}
        for key, (room, names) in incoming.items():
            overrides[key] = names
            ids[key] = new_ids[room] if room >= 0 else -1
        rewrite_cell(source, output, cx, cy, overrides, new_room_ids=ids,
                     header_override=raw, room_id_map=mapping)
        expected = {key: (mapping[room] if room >= 0 else room, names)
                    for key, (room, names) in before.items() if not inside(key[0], key[1])}
        totals["outside_squares_verified"] += len(expected)
        expected.update({key: (ids[key], names) for key, (room, names) in incoming.items()})
        actual = {(x, y, z): (room, names) for x, y, z, room, names
                  in read_cell_records(output, cx, cy)}
        if actual != expected:
            raise ValueError(f"Region replacement round-trip failed in cell {cx},{cy}")
        totals["cells_staged"] += 1
        totals["rooms_removed"] += removed_count
        totals["rooms_added"] += added_count
        totals["replacement_squares"] += len(incoming)
    return totals
