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
    layout=(("kitchen",53,44,8,7),("hall",61,44,4,7),
            ("bedroom",65,44,9,7),("livingroom",53,51,12,4),
            ("livingroom",65,51,9,4),("livingroom",61,55,13,7),
            ("garage",45,49,6,7))
    for name,x,y,w,h in layout:
        c.floor(x,y,w,h,WOOD)
        c.room(name,x,y,w,h,building="workshop" if name=="garage" else "main")
    for name,x,y,w,h in layout:c.walls(x,y,w,h)
    for x,y,axis in ((61,47,"W"),(65,47,"W"),(63,51,"N"),(69,51,"N"),
                     (65,53,"W"),(63,55,"N"),(69,55,"N"),(68,62,"N"),
                     (51,53,"W")):
        c.opening(x,y,0,f"walls_exterior_house_01_{42 if axis=='W' else 43}",
                  f"fixtures_doors_01_{0 if axis=='W' else 1}")
    for x,y,axis in ((53,47,"W"),(53,54,"W"),(74,47,"W"),(74,53,"W"),
                     (74,60,"W"),(56,44,"N"),(68,44,"N"),(56,55,"N"),
                     (45,52,"W")):
        c.opening(x,y,0,f"walls_exterior_house_01_{40 if axis=='W' else 41}",
                  f"fixtures_windows_01_{0 if axis=='W' else 1}")
    c.piece(FURNITURE,"stove",55,45)
    c.piece(FURNITURE,"fridge",59,45)
    c.piece(FURNITURE,"kitchen_sink",57,45)
    for x in (66,70):c.piece(FURNITURE,"bed",x,45)
    c.piece(FURNITURE,"wardrobe",72,49)
    c.piece(FURNITURE,"sofa",54,52)
    c.piece(FURNITURE,"coffee_table",57,53)
    c.piece(FURNITURE,"radio",70,60)
    c.piece(FURNITURE,"metal_rack",46,50)
    c.piece(FURNITURE,"crate",49,50)
    # The original exterior roof finish still needs an additional visual view.
    pitched_roof(c,53,44,21,11,kind="Peak30Quad")
    pitched_roof(c,61,55,13,7,kind="Peak30Quad")
    pitched_roof(c,45,49,6,7,kind="Peak30WE")
    c.floor(53,55,8,7,"roofs_01_54",z=1)
    for x in (53,60):c.add(x,61,0,"walls_exterior_house_01_35")
    c.walls(41,34,46,37,sheet="walls_exterior_house_low_01",base=56)
    for x in (61,62):c.opening(x,71,0,"fixtures_doors_fences_01_1")
    for x,y,w,h in ((78,42,7,9),(78,58,7,9),(42,66,5,4)):
        c.floor(x,y,w,h,"blends_natural_01_32")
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
