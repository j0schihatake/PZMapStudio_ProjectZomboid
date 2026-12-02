#!/usr/bin/env python3
"""Individually authored SoD1 Kirkman draft, based on the original facility plan.

Exterior finish/proportions remain provisional pending additional original views.
Writes staging only; never installs or changes an existing save.
"""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pzmapstudio.hand_art import ArtCanvas
from pzmapstudio.art_audit import audit_access, audit_viewpoint_geometry
from pzmapstudio.region_patch import replace_compiled_region
from tools.build_sod1_church import GRASS, WOOD, STONE
from pzmapstudio.native_roofs import pitched_roof

BOUNDS = (28720, 3784, 194, 152)
TARGETS = {"kitchen": (49,45,0), "living": (56,45,0), "bedroom": (50,54,0),
           "hall": (56,54,0), "indoor_free": (63,54,0), "workshop": (42,54,0),
           "outside_free_north": (75,40,0), "outside_free_south": (75,52,0),
           "unbuilt_watchtower": (77,67,0)}


def build():
    c = ArtCanvas(BOUNDS)
    c.floor(0,0,BOUNDS[2],BOUNDS[3],GRASS)
    # Compact suburban yard, separated from the neighbouring industrial plots.
    c.floor(36,32,46,44,"blends_natural_01_16")
    c.floor(0,77,64,6,"floors_exterior_street_01_16")
    c.floor(34,61,11,22,"floors_exterior_street_01_16")
    # Two outdoor parking spaces; the tower site is deliberately unbuilt.
    for x in (47,55):
        c.floor(x,77,6,6,"floors_exterior_street_01_16")
    c.floor(39,59,31,3,STONE)
    c.floor(40,61,4,8,STONE)
    c.floor(46,58,22,3,WOOD)
    # One storey: kitchen/bedrooms to the west, open living area to the north,
    # central hall and a genuinely empty indoor facility room to the east.
    layout = (("kitchen",46,42,7,7), ("livingroom",53,42,15,7),
                          ("bedroom",46,49,7,9), ("hall",53,49,6,9),
                          ("livingroom",59,49,9,9), ("garage",39,49,7,9))
    for name,x,y,w,h in layout:
        c.floor(x,y,w,h,WOOD)
        c.room(name,x,y,w,h)
    for name,x,y,w,h in layout:
        c.walls(x,y,w,h)
    for x,y,axis in ((53,46,"W"),(53,54,"W"),(59,54,"W"),(56,49,"N"),
                     (56,58,"N"),(43,58,"N"),(63,42,"N")):
        c.opening(x,y,0,f"walls_exterior_house_01_{42 if axis=='W' else 43}",
                  f"fixtures_doors_01_{0 if axis=='W' else 1}")
    for x,y,axis in ((46,45,"W"),(46,53,"W"),(68,45,"W"),(68,53,"W"),
                     (49,42,"N"),(57,42,"N"),(49,58,"N"),(64,58,"N"),
                     (39,53,"W")):
        c.opening(x,y,0,f"walls_exterior_house_01_{40 if axis=='W' else 41}",
                  f"fixtures_windows_01_{0 if axis=='W' else 1}")
    # Built-in facilities, with clear doors and movement lanes.
    c.add(47,43,0,"appliances_cooking_01_0")
    c.add(51,43,0,"appliances_refrigeration_01_0")
    for x in (47,50):
        c.add(x,50,0,"furniture_bedding_01_0")
        c.add(x,51,0,"furniture_bedding_01_1")
    c.add(51,56,0,"furniture_storage_01_16")
    c.add(40,50,0,"furniture_storage_01_16")
    c.add(44,50,0,"furniture_storage_01_16")
    from knoxbuild.catalog import FURNITURE
    c.piece(FURNITURE,"radio",65,43)
    # Two complete pitched wings; the earlier 22-wide shape created a
    # sixteen-square flat band because the old profile only slopes three tiles.
    pitched_roof(c,46,42,11,16)
    pitched_roof(c,57,42,11,16)
    c.floor(39,49,7,9,"roofs_01_54",z=1)
    # Covered front porch, with real posts on solid ground.
    c.floor(46,58,22,3,"roofs_01_54",z=1)
    for x in (46,53,60,67):
        c.add(x,60,0,"walls_exterior_house_01_35")
    c.walls(36,32,46,44,sheet="walls_exterior_house_low_01",base=56)
    for y in (63,64):
        c.opening(36,y,0,"fixtures_doors_fences_01_0")
    # Keep facility spaces free of automatically installed player upgrades.
    for x,y,w,h in ((72,37,7,8),(72,49,7,8),(74,64,6,7)):
        c.floor(x,y,w,h,"blends_natural_01_32")
    for x,y in ((31,29),(43,27),(68,27),(88,33),(88,48),(88,67),(28,49),(67,86)):
        c.add(x,y,0,"vegetation_trees_01_8")
    return c


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--stage",action="store_true")
    args=parser.parse_args()
    canvas=build()
    access=audit_access(canvas,(0,79,0),TARGETS)
    overlay=canvas.export(args.output/"overlay")
    result={"base":"Kirkman Residence", "bounds":BOUNDS,"draft":True,
            "exterior_reference_pending":True,"access":access,
            "viewpoint_geometry":audit_viewpoint_geometry(canvas)}
    if args.stage:
        source=ROOT.parent/"KnoxMap-dev/dist/sod2-expansion/common/media/maps/Trumbull Valley"
        staged=args.output/"staged/sod2-expansion/Trumbull Valley"
        result.update(replace_compiled_region(source,overlay,staged,BOUNDS))
        result["staged_map"]=str(staged)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"report.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result),flush=True)


if __name__=="__main__":
    main()
