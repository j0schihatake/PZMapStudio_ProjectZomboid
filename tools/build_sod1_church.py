#!/usr/bin/env python3
"""Hand-authored Church of the Ascension art draft; writes staging only."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "KnoxMap-dev"))
from pzmapstudio.hand_art import ArtCanvas
from pzmapstudio.region_patch import replace_compiled_region
from pzmapstudio.art_audit import audit_access
from knoxbuild.catalog import TILE_ENTRIES, FURNITURE
from knoxbuild.buildroofs import roof_squares, band_squares

BOUNDS = (28720, 4044, 278, 180)
GRASS = "floors_exterior_natural_01_16"
WOOD = "floors_interior_tilesandwood_01_45"
STONE = "floors_exterior_street_01_0"


def roof(canvas, x, y, width, height, z=1):
    styles = {entry["category"]: entry["tiles"] for entry in reversed(TILE_ENTRIES)
              if entry["category"] in ("roof_caps", "roof_slopes", "roof_tops")}
    caps = {key: f"walls_exterior_roofs_03_{int(value.rsplit('_',1)[1])-72}"
            for key, value in styles["roof_caps"].items()}
    caps.update(CapGapE3="walls_exterior_roofs_03_40", CapGapS3="walls_exterior_roofs_03_41")
    # Brown shingle group 2; the old catalogue paired grey group-1 slopes
    # with brown group-2 flat tiles. Keep every used roof surface coherent.
    slopes = {key: f"roofs_01_{int(value.rsplit('_',1)[1])+32}"
              for key, value in styles["roof_slopes"].items()}
    caps.update(CapGapE3="walls_exterior_house_01_32", CapGapS3="walls_exterior_house_01_33")
    entries = {1: caps, 2: slopes, 3: styles["roof_tops"]}
    attrs = {"RoofCap": 1, "RoofSlope": 2, "RoofTop": 3}
    shape = dict(x=x, y=y, width=width, height=height, RoofType="PeakNS", Depth="Three",
                 cappedN="true", cappedS="true")
    canvas.floor(x, y, width, height, "roofs_01_54", z)
    for (xx, yy), tiles in roof_squares(lambda n: entries[int(n)], attrs, shape).items():
        canvas.add(xx, yy, z, *tiles)
    for (xx, yy), tiles in band_squares(lambda n: entries[int(n)], attrs, shape).items():
        canvas.add(xx, yy, z + 1, *tiles)


def build():
    c = ArtCanvas(BOUNDS)
    c.floor(0, 0, BOUNDS[2], BOUNDS[3], GRASS)
    # Individual measured composition; not the generic factory/base template.
    c.floor(58, 34, 36, 42, "blends_natural_01_16")
    c.floor(0, 79, 64, 6, "floors_exterior_street_01_16")
    c.floor(59, 78, 9, 6, "floors_exterior_street_01_16")  # one parking bay
    c.floor(60, 68, 4, 12, STONE)
    c.floor(61, 66, 15, 4, STONE)
    c.floor(72, 59, 5, 10, WOOD)  # entrance porch and approach
    c.floor(64, 40, 9, 19, WOOD)
    c.floor(73, 42, 6, 13, WOOD)
    c.floor(73, 55, 4, 5, WOOD)
    c.room("church", 64, 40, 9, 19)
    c.room("kitchen", 73, 42, 6, 6)
    c.room("bedroom", 73, 48, 6, 4)
    c.room("medical", 73, 52, 6, 3)
    c.room("church", 73, 55, 4, 5)
    c.room("church", 73, 55, 4, 5, z=1)
    c.room("church", 73, 55, 4, 5, z=2)
    c.walls(64, 40, 9, 19)
    c.walls(73, 42, 6, 6)
    c.walls(73, 48, 6, 4)
    c.walls(73, 52, 6, 3)
    c.walls(73, 55, 4, 5)
    c.floor(73, 55, 4, 5, WOOD, z=1)
    c.walls(73, 55, 4, 5, z=1)
    c.floor(73, 55, 4, 5, WOOD, z=2)
    c.walls(73, 55, 4, 5, z=2)
    for y in (43, 47, 51, 55):
        c.opening(64, y, 0, "walls_exterior_house_01_40", "fixtures_windows_01_0")
    for y in (44, 49, 53):
        c.opening(79, y, 0, "walls_exterior_house_01_40", "fixtures_windows_01_0")
    for x, y, direction in ((73, 46, "W"), (76, 48, "N"), (76, 52, "N"), (73, 57, "W")):
        c.opening(x, y, 0, f"walls_exterior_house_01_{42 if direction=='W' else 43}",
                  f"fixtures_doors_01_{0 if direction=='W' else 1}")
    c.opening(74, 60, 0, "walls_exterior_house_01_43", "fixtures_doors_01_1")
    c.opening(75, 60, 0, "walls_exterior_house_01_43", "fixtures_doors_01_1")
    c.opening(74, 55, 1, "walls_exterior_house_01_41", "fixtures_windows_01_1")
    c.opening(74, 55, 2, "walls_exterior_house_01_41", "fixtures_windows_01_1")
    c.opening(75, 60, 2, "walls_exterior_house_01_41", "fixtures_windows_01_1")
    for z in (0, 1):
        for y, tile in ((59, 8), (58, 9), (57, 10)):
            c.tiles.pop((74, y, z + 1), None)
            c.add(74, y, z, f"fixtures_stairs_01_{tile}")
    # Native church furniture, facing the altar; keep the central aisle clear.
    for y in (45, 48, 51, 54):
        c.piece(FURNITURE, "pew", 65, y, "S")
        c.piece(FURNITURE, "pew", 69, y, "S")
    c.piece(FURNITURE, "altar", 67, 41)
    c.piece(FURNITURE, "radio", 71, 57)
    c.add(74, 43, 0, "appliances_cooking_01_0")
    c.add(77, 43, 0, "appliances_refrigeration_01_0")
    c.add(74, 49, 0, "furniture_bedding_01_0")
    c.add(74, 50, 0, "furniture_bedding_01_1")
    c.add(74, 53, 0, "furniture_bedding_01_0")
    c.add(74, 54, 0, "furniture_bedding_01_1")
    c.add(77, 53, 0, "furniture_storage_01_16")
    roof(c, 64, 40, 9, 19)
    roof(c, 73, 42, 6, 13)
    roof(c, 73, 55, 4, 5, z=3)
    # Mount the cross above the roof rather than burying its lower pole in it.
    c.add(75, 58, 3, "walls_exterior_house_01_35")
    c.add(75, 58, 4, "location_community_church_small_01_37")
    # Stone perimeter with working iron gates on the roadside approach.
    c.walls(58, 34, 36, 42, sheet="walls_exterior_house_low_01", base=56)
    for x in (61, 62):
        c.opening(x, 76, 0, "fixtures_doors_fences_01_1")
    # Outdoor lookout: real raised floor, handrails and a native stair flight.
    c.floor(85, 68, 5, 5, WOOD, z=1)
    for x, y in ((85, 68), (90, 68), (85, 73), (90, 73)):
        c.add(x, y, 0, "walls_exterior_house_01_51")
    c.walls(85, 68, 5, 5, z=1, sheet="carpentry_02", base=40)
    c.opening(90, 70, 1)
    for x, tile in ((92, 0), (91, 1), (90, 2)):
        c.add(x, 70, 0, f"fixtures_stairs_01_{tile}")
    # Two undeveloped facility spaces and modest yard dressing.
    c.floor(59, 45, 4, 7, "blends_natural_01_32")
    c.floor(83, 39, 7, 7, "blends_natural_01_32")
    for x, y in ((83, 68), (84, 68), (90, 66)):
        c.add(x, y, 0, "crafted_01_32")
    # Native tree markers produce real game trees, including collision and
    # seasonal foliage. Keep them several squares away from the church walls.
    for x, y in ((53,29),(62,28),(78,27),(91,28),(101,34),(101,49),(100,66),
                 (103,78),(53,43),(53,57),(54,70),(56,83),(79,84),(96,84)):
        c.add(x, y, 0, "vegetation_trees_01_8")
    return c


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stage", action="store_true")
    args = parser.parse_args()
    canvas = build()
    access = audit_access(canvas, (61,79,0), {
        "nave": (68,56,0), "kitchen": (76,45,0), "bedroom": (76,50,0),
        "medical": (76,54,0), "belfry_lower": (75,56,1),
        "belfry_upper": (75,56,2), "lookout": (87,70,1)})
    overlay = canvas.export(args.output / "overlay")
    result = {"base": "Church of the Ascension", "bounds": BOUNDS, "draft": True,
              "access": access}
    if args.stage:
        source = ROOT.parent / "KnoxMap-dev/dist/sod2-expansion/common/media/maps/Trumbull Valley"
        staged = args.output / "staged/sod2-expansion/Trumbull Valley"
        result.update(replace_compiled_region(source, overlay, staged, BOUNDS))
        result["staged_map"] = str(staged)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
