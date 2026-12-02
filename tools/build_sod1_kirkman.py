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
sys.path.insert(0,str(ROOT.parent/"KnoxMap-dev"))
from pzmapstudio.hand_art import ArtCanvas
from pzmapstudio.art_audit import audit_access, audit_viewpoint_geometry
from pzmapstudio.region_patch import replace_compiled_region
from pzmapstudio.native_roofs import pitched_roof
from pzmapstudio.sod1_buildings import place_cottage, WOOD
from pzmapstudio.natural_surfaces import DIRT, GRASS
STONE="floors_exterior_street_01_0"

BOUNDS = (28720, 3784, 194, 152)
# Original SoD1 BigJohn site: yard is about 46 x 37 metres. In the game's
# house-aligned axes the workshop is detached, the front has a recess, and
# the tower socket is unbuilt. This manual PZ adaptation rotates the reference
# 180 degrees to put its parking along the existing southern district road.
TARGETS = {"kitchen": (57,47,0), "living": (59,53,0), "bedroom": (69,47,0),
           "hall": (63,47,0), "indoor_free": (69,53,0), "command": (70,60,0),
           "workshop": (48,53,0), "outside_free_north": (81,47,0),
           "outside_free_south": (81,62,0), "unbuilt_watchtower": (44,68,0)}


def build():
    from knoxbuild.catalog import FURNITURE
    c = ArtCanvas(BOUNDS)
    c.floor(0,0,BOUNDS[2],BOUNDS[3],GRASS)
    c.floor(41,34,46,37,"blends_natural_01_16")
    c.floor(0,77,74,6,"floors_exterior_street_01_16")
    for x in (47,62):
        c.floor(x,75,6,8,"floors_exterior_street_01_16")
    c.floor(60,66,4,12,STONE)
    c.floor(61,64,10,4,STONE)
    c.floor(67,61,4,6,WOOD)
    c.floor(53,55,8,7,WOOD)  # real recess rather than a full-width veranda
    c.floor(50,53,5,7,STONE)
    place_cottage(c,53,44)
    c.floor(45,49,6,7,WOOD)
    c.room("garage",45,49,6,7,building="workshop")
    c.walls(45,49,6,7)
    c.opening(51,53,0,"walls_exterior_house_01_42","fixtures_doors_01_0")
    c.opening(45,52,0,"walls_exterior_house_01_40","fixtures_windows_01_0")
    c.piece(FURNITURE,"metal_rack",46,50)
    c.piece(FURNITURE,"crate",49,50)
    pitched_roof(c,45,49,6,7,kind="Peak30WE")
    c.walls(41,34,46,37,sheet="walls_exterior_house_low_01",base=56)
    for x in (61,62):c.opening(x,71,0,"fixtures_doors_fences_01_1")
    for x,y,w,h in ((78,42,7,9),(78,58,7,9),(42,66,5,4)):
        c.floor(x,y,w,h,DIRT)
    for x,y in ((35,29),(47,27),(72,27),(93,34),(93,49),(93,68),(34,49),(77,86)):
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
            "exterior_reference_pending":True,"layout_reference":"original SoD1 BigJohn home marker, facility sockets and area outlines",
            "access":access,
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
