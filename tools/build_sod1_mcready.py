#!/usr/bin/env python3
"""Manual SoD1 McReady farm draft, using installed DanielFarm layout facts."""
from pathlib import Path
import argparse
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT.parent/'KnoxMap-dev'))
from pzmapstudio.hand_art import ArtCanvas
from pzmapstudio.art_audit import audit_access,audit_viewpoint_geometry
from pzmapstudio.native_roofs import pitched_roof
from pzmapstudio.region_patch import replace_compiled_region
from pzmapstudio.sod1_buildings import place_cottage,WOOD
from knoxbuild.catalog import FURNITURE

BOUNDS=(34120,5920,430,330)
from pzmapstudio.natural_surfaces import GRASS, DIRT as SOIL, FIELD
TARGETS={'kitchen':(89,73,0),'bedroom':(101,73,0),'command':(102,86,0),
         'indoor_free':(101,79,0),'bunkhouse':(119,65,0),'storage':(127,83,0),
         'outside_free_one':(102,98,0),'outside_free_two':(116,94,0),
         'unbuilt_tower':(81,101,0)}


def build():
    c=ArtCanvas(BOUNDS)
    c.floor(0,0,BOUNDS[2],BOUNDS[3],GRASS)
    # Replace the oversized former house/barn/shed footprints with fields,
    # rather than leaving empty paved rectangles behind the compact farm.
    for x,y,w,h in ((165,24,112,124),(285,24,122,124),
                    (165,157,112,143),(285,157,122,143),(25,160,119,140)):
        c.floor(x,y,w,h,FIELD)
    c.floor(0,117,142,7,'floors_exterior_street_01_16')
    c.floor(136,111,12,100,SOIL)
    c.floor(75,54,66,60,'blends_natural_01_16')
    c.floor(90,87,7,37,SOIL)
    c.floor(94,103,42,6,SOIL)
    c.floor(117,67,5,39,SOIL)
    for x,y in ((90,105),(111,105),(129,95)):
        c.floor(x,y,6,8,'floors_exterior_street_01_16')
    # The original house interior is shared with Kirkman; facilities outside
    # it are specific to McReady and placed from DanielFarm's own sockets.
    place_cottage(c,85,70)
    c.floor(114,59,10,9,WOOD)
    c.room('bedroom',114,59,10,9,building='bunkhouse')
    c.walls(114,59,10,9,sheet='walls_exterior_wooden_01',base=0)
    c.opening(119,68,0,'walls_exterior_wooden_01_11','fixtures_doors_01_1')
    for x,y,axis in ((114,63,'W'),(124,63,'W'),(117,59,'N'),(121,59,'N')):
        c.opening(x,y,0,f"walls_exterior_wooden_01_{8 if axis=='W' else 9}",
                  f"fixtures_windows_01_{0 if axis=='W' else 1}")
    for x,y in ((115,60),(121,60),(115,64),(121,64)):
        c.piece(FURNITURE,'bunk_bed',x,y)
    pitched_roof(c,114,59,10,9,kind='Peak30WE')
    # Storage is flagged outdoor in the original: an open, roofed platform,
    # not an extra enclosed bedroom or an invented tower.
    c.floor(124,79,7,7,WOOD)
    c.floor(124,79,7,7,'roofs_01_54',z=1)
    for x,y in ((124,79),(131,79),(124,86),(131,86)):
        c.add(x,y,0,'walls_exterior_house_01_51')
    for x,y in ((125,80),(128,80),(125,84),(129,84)):
        c.piece(FURNITURE,'crate',x,y)
    c.piece(FURNITURE,'metal_rack',128,82)
    c.walls(75,54,66,60,sheet='carpentry_02',base=40)
    for x in (93,94):c.opening(x,114,0,'fixtures_doors_fences_01_1')
    for x,y,w,h in ((98,94,8,8),(112,90,8,8),(78,98,7,7)):
        c.floor(x,y,w,h,SOIL)
    for x,y in ((65,44),(87,44),(113,44),(150,48),(150,75),(150,101),
                (65,74),(65,102),(73,136),(111,137)):
        c.add(x,y,0,'vegetation_trees_01_8')
    return c


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--stage',action='store_true')
    args=parser.parse_args();canvas=build()
    result={'base':'McReady Farmhouse','bounds':BOUNDS,'draft':True,
            'layout_reference':'installed SoD1 DanielFarm facility sockets and house outline',
            'exterior_reference_pending':True,'bear_statues_pending':True,
            'access':audit_access(canvas,(0,120,0),TARGETS),
            'viewpoint_geometry':audit_viewpoint_geometry(canvas)}
    overlay=canvas.export(args.output/'overlay')
    if args.stage:
        source=ROOT.parent/'KnoxMap-dev/dist/sod2-expansion/common/media/maps/Trumbull Valley'
        staged=args.output/'staged/sod2-expansion/Trumbull Valley'
        result.update(replace_compiled_region(source,overlay,staged,BOUNDS))
        result['staged_map']=str(staged)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
