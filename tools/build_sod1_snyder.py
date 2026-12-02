#!/usr/bin/env python3
"""Manual SoD1 Snyder warehouse draft based on aligned original layout facts."""
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT.parent/'KnoxMap-dev'))
from pzmapstudio.hand_art import ArtCanvas
from pzmapstudio.art_audit import audit_access,audit_viewpoint_geometry
from pzmapstudio.region_patch import replace_compiled_region
from pzmapstudio.natural_surfaces import GRASS,DIRT
from pzmapstudio.sod1_buildings import WOOD
from knoxbuild.catalog import FURNITURE

BOUNDS=(30120,1500,270,190)
STONE='floors_exterior_street_01_0'
ASPHALT='floors_exterior_street_01_16'
FENCE={'W':'fencing_01_10','N':'fencing_01_8','NW':'fencing_01_12','SE':'fencing_01_13'}
TARGETS={'workshop':(88,97,0),'storage':(79,108,0),'indoor_free':(92,111,0),
         'bedroom':(104,99,0),'hall':(102,110,0),'command':(114,112,0),
         'outside_one':(80,72,0),'outside_two':(68,72,0),
         'outside_three':(102,73,0),'outside_four':(116,73,0),
         'unbuilt_tower':(94,64,0),'office_roof':(114,110,1)}


def build():
    c=ArtCanvas(BOUNDS)
    c.floor(0,0,270,190,GRASS)
    c.floor(50,58,77,66,ASPHALT)
    c.floor(0,47,145,8,ASPHALT)
    c.floor(136,47,8,90,ASPHALT)
    for x,y,w,h in ((75,49,7,9),(97,49,7,9),(128,81,8,8),(128,98,8,8)):
        c.floor(x,y,w,h,ASPHALT)
    # Rotating the original outline into building axes gives a broad western
    # warehouse and two lower steps toward the office, not a single huge box.
    layout=(('garage',65,84,31,18,STONE),('storage',65,102,20,13,STONE),
            ('storage',85,102,11,13,STONE),('bedroom',96,95,13,9,WOOD),
            ('hall',96,104,13,11,WOOD),('office',109,101,9,14,WOOD))
    for name,x,y,w,h,tile in layout:
        c.floor(x,y,w,h,tile);c.room(name,x,y,w,h)
    for name,x,y,w,h,tile in layout:c.walls(x,y,w,h,sheet='walls_commercial_03',base=32)
    for x,y,axis in ((80,102,'N'),(85,109,'W'),(96,98,'W'),(96,109,'W'),
                     (102,104,'N'),(109,109,'W'),(118,110,'W'),(114,115,'N')):
        c.opening(x,y,0,f"walls_commercial_03_{42 if axis=='W' else 43}",
                  f"fixtures_doors_01_{0 if axis=='W' else 1}")
    # Real three-part native garage door; the complete opening remains clear.
    for x,tile in ((75,3),(76,4),(77,5)):
        c.opening(x,84,0,f'walls_garage_01_{tile}')
    for x,y,axis in ((99,95,'N'),(105,95,'N'),(112,101,'N'),(118,105,'W')):
        c.opening(x,y,0,f"walls_commercial_03_{40 if axis=='W' else 41}",
                  f"fixtures_windows_01_{0 if axis=='W' else 1}")
    c.floor(65,84,31,31,STONE,z=2)
    c.floor(96,95,13,20,STONE,z=1)
    c.floor(109,101,9,14,STONE,z=1)
    c.floor(118,108,3,5,STONE,z=1)
    c.walls(96,95,13,20,z=1,sheet='walls_exterior_house_low_01',base=56)
    c.walls(109,101,9,14,z=1,sheet='walls_exterior_house_low_01',base=56)
    c.opening(109,110,1);c.opening(118,110,1)
    c.walls(65,84,31,31,z=1,sheet='walls_commercial_03',base=32)
    for x in (69,73,81,86,91):
        c.opening(x,84,1,'walls_commercial_03_41','fixtures_windows_01_1')
    for y,tile in ((115,8),(114,9),(113,10)):
        c.add(119,y,0,f'fixtures_stairs_01_{tile}')
    for x,y in ((120,108),(120,113)):
        c.add(x,y,0,'walls_exterior_house_01_51')
    for x,y in ((67,86),(74,86),(85,86),(91,90),(67,98)):
        c.piece(FURNITURE,'metal_rack',x,y)
    for x,y in ((67,104),(72,104),(77,104),(81,104)):
        c.piece(FURNITURE,'metal_rack',x,y)
    for x,y in ((67,110),(73,110),(81,112)):
        c.piece(FURNITURE,'crate',x,y)
    c.piece(FURNITURE,'counter',86,90)
    for x in (98,104):c.piece(FURNITURE,'bunk_bed',x,96)
    c.piece(FURNITURE,'desk',111,103)
    c.piece(FURNITURE,'office_chair',112,105)
    c.piece(FURNITURE,'radio',114,112)
    c.walls(50,58,77,66,variants=FENCE)
    for x in (90,91,92):c.opening(x,58,0,'fixtures_doors_fences_01_1')
    for x,y,w,h in ((76,68,8,8),(64,68,8,8),(98,69,8,8),(112,69,8,8),(90,60,8,8)):
        c.floor(x,y,w,h,DIRT)
    for x,y in ((42,45),(55,40),(82,40),(111,40),(151,64),(151,92),(151,123),(43,137)):
        c.add(x,y,0,'vegetation_trees_01_8')
    return c


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--stage',action='store_true')
    args=p.parse_args();canvas=build()
    result={'base':'Snyder Trucking Warehouse','bounds':BOUNDS,'draft':True,
       'layout_reference':'installed SoD1 Warehouse sockets and stepped interior outline, rotated into building axes',
       'exterior_reference_pending':True,'floor_heights_adapted_to_pz':True,
       'access':audit_access(canvas,(0,50,0),TARGETS),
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
