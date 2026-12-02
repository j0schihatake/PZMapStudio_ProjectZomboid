#!/usr/bin/env python3
"""Manual SoD1 Alamo draft: compact restaurant, storage annex and usable roof."""
from pathlib import Path
import argparse
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT.parent/'KnoxMap-dev'))
from pzmapstudio.hand_art import ArtCanvas
from pzmapstudio.art_audit import audit_access,audit_viewpoint_geometry
from pzmapstudio.region_patch import replace_compiled_region
from pzmapstudio.sod1_buildings import WOOD
from knoxbuild.catalog import FURNITURE

BOUNDS=(30780,980,110,110)
STONE='floors_exterior_street_01_0'
FENCE={'W':'fencing_01_2','N':'fencing_01_1','NW':'fencing_01_3','SE':'fencing_01_0'}
TARGETS={'dining_and_radio':(68,54,0),'indoor_free':(60,52,0),
         'kitchen':(60,62,0),'storage':(54,62,0),'courtyard':(48,52,0),
         'roof_free':(61,59,1),'lookout':(69,51,2)}


def build():
    c=ArtCanvas(BOUNDS)
    c.floor(0,0,110,110,STONE)
    c.floor(0,51,42,6,'floors_exterior_street_01_16')
    for x,y in ((37,56),(32,56),(29,48)):
        c.floor(x,y,5,7,'floors_exterior_street_01_16')
    # The original audio outline is about 14.6 x 15.6 metres. Storage is a
    # small western annex; facility markers do not justify a giant hall.
    for name,x,y,w,h,tile in (('restaurant',56,49,15,9,WOOD),
              ('restaurantkitchen',56,58,15,7,'floors_interior_tilesandwood_01_0'),
              ('storage',52,58,4,7,WOOD)):
        c.floor(x,y,w,h,tile);c.room(name,x,y,w,h)
    for x,y,w,h in ((56,49,15,9),(56,58,15,7),(52,58,4,7)):
        c.walls(x,y,w,h,sheet='walls_commercial_03',base=16)
    for x,y,axis in ((56,53,'W'),(63,58,'N'),(56,61,'W'),(61,65,'N')):
        c.opening(x,y,0,f"walls_commercial_03_{26 if axis=='W' else 27}",
                  f"fixtures_doors_01_{0 if axis=='W' else 1}")
    for x,y,axis in ((58,49,'N'),(63,49,'N'),(68,49,'N'),
                     (56,51,'W'),(56,56,'W'),(71,52,'W'),(71,56,'W')):
        c.opening(x,y,0,f"walls_commercial_03_{24 if axis=='W' else 25}",
                  f"fixtures_windows_01_{0 if axis=='W' else 1}")
    for x,y in ((58,53),(62,52),(60,55)):
        c.piece(FURNITURE,'diner_table',x,y)
    c.piece(FURNITURE,'radio',68,53)
    c.piece(FURNITURE,'counter',58,59)
    c.piece(FURNITURE,'stove',60,59)
    c.piece(FURNITURE,'kitchen_sink',62,59)
    c.piece(FURNITURE,'fridge',67,62)
    c.piece(FURNITURE,'metal_rack',53,59)
    c.piece(FURNITURE,'crate',53,63)
    c.floor(56,49,15,16,STONE,z=1)
    c.floor(52,58,4,7,STONE,z=1)
    c.walls(56,49,15,16,z=1,sheet='walls_exterior_house_low_01',base=56)
    c.walls(52,58,4,7,z=1,sheet='walls_exterior_house_low_01',base=56)
    c.opening(56,61,1)
    # Native internal stairs to the roof, with the necessary holes and a
    # handrail around them. A second flight serves the built-in roof lookout.
    c.walls(68,62,2,3,z=1,sheet='carpentry_02',base=40)
    c.opening(69,62,1)
    for y,tile in ((64,8),(63,9),(62,10)):
        c.tiles.pop((69,y,1),None)
        c.add(69,y,0,f'fixtures_stairs_01_{tile}')
    c.floor(67,49,4,5,WOOD,z=2)
    c.walls(67,49,4,5,z=2,sheet='carpentry_02',base=40)
    c.opening(69,54,2)
    for y,tile in ((56,8),(55,9),(54,10)):
        c.tiles.pop((69,y,2),None)
        c.add(69,y,1,f'fixtures_stairs_01_{tile}')
    for x,y in ((67,49),(71,49),(67,54),(71,54)):
        c.add(x,y,1,'walls_exterior_house_01_51')
    c.walls(42,42,31,26,variants=FENCE)
    for y in (52,53):c.opening(42,y,0,'fixtures_doors_fences_01_0')
    return c


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--stage',action='store_true')
    args=p.parse_args();canvas=build()
    result={'base':'The Alamo','bounds':BOUNDS,'draft':True,
       'layout_reference':'installed SoD1 Alamo facilities and audio/site outlines',
       'exterior_reference_pending':True,'floor_heights_adapted_to_pz':True,
       'access':audit_access(canvas,(0,53,0),TARGETS),
       'viewpoint_geometry':audit_viewpoint_geometry(canvas)}
    overlay=canvas.export(args.output/'overlay')
    if args.stage:
        source=ROOT.parent/'KnoxMap-dev/dist/sod2-expansion/common/media/maps/Trumbull Valley'
        staged=args.output/'staged/sod2-expansion/Trumbull Valley'
        result.update(replace_compiled_region(source,overlay,staged,BOUNDS));result['staged_map']=str(staged)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
