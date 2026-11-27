"""Distinguish full ground tiles from transparent floor overlays."""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from .catalog import read_tile_properties


@lru_cache(maxsize=4)
def _surface_data(definitions: Path | None):
    if definitions is None:
        definitions = Path(__file__).resolve().parents[3] / "projectzomboid/media/tile_definitions/newtiledefinitions.tiles.txt"
    properties = read_tile_properties(definitions)
    full = {name for name, flags in properties.items()
            if "solidfloor" in flags or "diamondFloor" in flags}
    by_sheet = defaultdict(list)
    for name in sorted(full):
        sheet, number = name.rsplit("_", 1)
        if number.isdigit():
            by_sheet[sheet].append((int(number), name))
    return properties, full, by_sheet


@lru_cache(maxsize=65536)
def _canonical_name(name):
    sheet, separator, number = name.rpartition("_")
    return f"{sheet}_{int(number)}" if separator and number.isdigit() else name


def full_floor_names(names, *, definitions: Path | None = None):
    properties, full, by_sheet = _surface_data(definitions)
    result = []
    for name in names:
        canonical = _canonical_name(name)
        if canonical in full or (canonical not in properties
                and name.startswith(("floors_", "terrain_", "water_"))
                and not name.startswith("floors_overlay_")):
            result.append(name)
    return result


def surface_seed(names, *, definitions: Path | None = None):
    actual = full_floor_names(names, definitions=definitions)
    if actual:
        return actual[-1]
    properties, full, by_sheet = _surface_data(definitions)
    for name in reversed(names):
        sheet, separator, number = name.rpartition("_")
        if not separator or not number.isdigit():
            continue
        candidates = by_sheet.get(sheet, [])
        material = properties.get(_canonical_name(name), {}).get("FloorMaterial")
        if material:
            candidates = [(index, candidate) for index, candidate in candidates
                          if properties[candidate].get("FloorMaterial") == material]
        if candidates:
            preferred = int(number) // 16 * 16
            for index, candidate in candidates:
                if index == preferred:
                    return candidate
            return min(candidates, key=lambda item: (abs(item[0] - int(number)), item[0]))[1]
    return None
