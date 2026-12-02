#!/usr/bin/env python3
"""Manual first-game fairgrounds: arena, raised command gallery and separate kitchen."""
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT.parent/'KnoxMap-dev'))
from pzmapstudio.hand_art import ArtCanvas
from pzmapstudio.art_audit import audit_access,audit_viewpoint_geometry
from pzmapstudio.region_patch import replace_compiled_region
from pzmapstudio.natural_surfaces import GRASS,DIRT
from pzmapstudio.sod1_buildings import WOOD
from pzmapstudio.native_roofs import pitched_roof
from knoxbuild.catalog import FURNITURE

BOUNDS=(32920,2040,310,230)
ASPHALT='floors_exterior_street_01_16'
STONE='floors_exterior_street_01_0'
WOOD_FENCE={'W':'fencing_01_10','N':'fencing_01_8','NW':'fencing_01_12','SE':'fencing_01_13'}
ARENA_FENCE={'W':'fencing_01_16','N':'fencing_01_17','NW':'fencing_01_18','SE':'fencing_01_19'}
PARKING=((151,69),(156,69),(147,87),(165,87),(170,87))
TARGETS={'arena_north':(148,130,0),'arena_middle':(151,144,0),
         'arena_south':(148,159,0),'outdoor_free':(163,172,0),
         'indoor_free':(167,157,0),'storage':(167,131,0),
         'kitchen':(138,101,0),'dining':(154,103,0),
         'command':(125,152,1),'lookout':(125,134,1),
         **{f'parking_{i+1}':(x+2,y+3,0) for i,(x,y) in enumerate(PARKING)}}


def build():
    c=ArtCanvas(BOUNDS)
    c.floor(0,0,310,230,GRASS)
    # Existing north/south road is exactly this strip in the compiled map.
    c.floor(284,0,16,230,ASPHALT)
    c.floor(117,64,70,126,DIRT)
    c.floor(181,101,103,8,ASPHALT)
    c.floor(145,69,34,32,ASPHALT)
    for x,y in PARKING:
        c.floor(x,y,5,8,ASPHALT)
    # Three arena pads and the fourth outdoor pad remain unbuilt, as in SoD1.
    for x,y,w,h in ((144,126,9,9),(147,140,9,9),(144,155,9,9),(159,168,9,9)):
        c.floor(x,y,w,h,DIRT)
    for name,x,y,w,h,tile in (
        ('restaurantkitchen',133,96,11,10,'floors_interior_tilesandwood_01_0'),
        ('storage',162,124,11,13,WOOD),('storage',162,151,11,12,WOOD)):
        c.floor(x,y,w,h,tile);c.room(name,x,y,w,h,building=name+str(y))
    c.floor(146,96,17,11,WOOD) # open-sided dining canopy, not an indoor room
    c.floor(121,121,11,43,WOOD,z=1)
    c.room('office',121,146,9,12,z=1,building='grandstand')
    for x,y,w,h in ((133,96,11,10),(162,124,11,13),(162,151,11,12)):
        c.walls(x,y,w,h,sheet='walls_exterior_wooden_01',base=0)
    for x,y,axis in ((144,101,'W'),(162,131,'W'),(167,163,'N')):
        c.opening(x,y,0,f"walls_exterior_wooden_01_{10 if axis=='W' else 11}",
                  f"fixtures_doors_01_{0 if axis=='W' else 1}")
    for x,y,axis in ((136,96,'N'),(140,96,'N'),(173,128,'W'),(173,155,'W')):
        c.opening(x,y,0,f"walls_exterior_wooden_01_{8 if axis=='W' else 9}",
                  f"fixtures_windows_01_{0 if axis=='W' else 1}")
    # Raised gallery connects command booth and lookout. Native stairs end on
    # its southern landing; supports have ground beneath them, not floating.
    c.walls(121,121,11,43,z=1,variants=ARENA_FENCE)
    c.opening(131,164,1)
    c.walls(121,146,9,12,z=1,sheet='walls_exterior_wooden_01',base=0)
    c.opening(130,152,1,'walls_exterior_wooden_01_10','fixtures_doors_01_0')
    for y in (148,155):
        c.opening(130,y,1,'walls_exterior_wooden_01_8','fixtures_windows_01_0')
    for y,tile in ((166,96),(165,97),(164,98)):
        c.add(131,y,0,f'carpentry_02_{tile}')
    for x in (121,132):
        for y in (121,128,139,146,158,163):
            c.add(x,y,0,'carpentry_02_83')
    for x,y in ((146,96),(163,96),(146,107),(163,107)):
        c.add(x,y,0,'carpentry_02_83')
    pitched_roof(c,133,96,11,10,z=1)
    pitched_roof(c,162,124,11,13,z=1)
    pitched_roof(c,162,151,11,12,z=1)
    pitched_roof(c,146,96,17,11,z=1,kind='Peak30WE')
    pitched_roof(c,121,146,9,12,z=2)
    pitched_roof(c,121,128,9,11,z=2)
    c.piece(FURNITURE,'desk',122,148,z=1)
    c.piece(FURNITURE,'radio',123,148,z=1)
    c.piece(FURNITURE,'office_chair',124,150,z=1)
    for y in (123,141,160):
        c.piece(FURNITURE,'pew',122,y,z=1)
    for x,y in ((149,98),(155,98),(149,103),(155,103)):
        c.piece(FURNITURE,'picnic_table',x,y)
    for role,x,y in (('counter',134,97),('stove',137,97),('kitchen_sink',139,97),('fridge',142,103),
                      ('metal_rack',163,125),('metal_rack',168,125),('crate',164,134)):
        c.piece(FURNITURE,role,x,y)
    # Arena enclosure follows the north/south layout of the aligned original
    # facility markers. Fence openings preserve access around the empty pads.
    # Stepped round ends approximate the original oval on PZ's square grid.
    ring=((141,120),(156,120),(156,121),(158,121),(158,123),(160,123),
          (160,165),(158,165),(158,167),(156,167),(156,168),(141,168),
          (141,167),(139,167),(139,165),(137,165),(137,123),(139,123),
          (139,121),(141,121))
    for (ax,ay),(bx,by) in zip(ring,ring[1:]+ring[:1]):
        if ay==by:
            for x in range(min(ax,bx),max(ax,bx)):
                c.wall(x,ay,0,'N','',0,ARENA_FENCE)
        else:
            for y in range(min(ay,by),max(ay,by)):
                c.wall(ax,y,0,'W','',0,ARENA_FENCE)
    for x,y in ring:
        if (x,y,0) not in c.wall_state:c.wall(x,y,0,'SE','',0,ARENA_FENCE)
    for x,y in ((148,120),(148,168),(137,144),(160,144)):
        c.opening(x,y,0)
    c.walls(117,64,70,126,variants=WOOD_FENCE)
    for y in (104,105,106):c.opening(187,y,0,'fixtures_doors_fences_01_0')
    for x,y in ((100,54),(115,45),(150,45),(180,48),(202,72),(204,133),(203,183),(110,203)):
        c.add(x,y,0,'vegetation_trees_01_8')
    return c


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--stage',action='store_true')
    args=p.parse_args();canvas=build()
    result={'base':'Trumbull County Fairgrounds','bounds':BOUNDS,'draft':True,
       'layout_reference':'SoD1 Rodeo sockets and first-game facility screenshot; aligned to PZ axes',
       'exterior_reference_pending':True,'floor_heights_adapted_to_pz':True,
       'arena_outline_adapted':True,'parking_bays':len(PARKING),
       'access':audit_access(canvas,(291,0,0),TARGETS),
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
