#!/usr/bin/env python3
"""Manual SoD1 Savini river home, using native PZ tiles and preserved water."""
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT.parent/'KnoxMap-dev'))
from pzmapstudio.hand_art import ArtCanvas
from pzmapstudio.art_audit import audit_access,audit_viewpoint_geometry
from pzmapstudio.region_patch import replace_compiled_region
from pzmapstudio.natural_surfaces import GRASS,DIRT
from pzmapstudio.trumbull_river import terrain
from pzmapstudio.sod1_buildings import WOOD,place_cottage
from pzmapstudio.native_roofs import pitched_roof
from knoxbuild.catalog import FURNITURE

BOUNDS=(31900,3040,280,280)
ASPHALT='floors_exterior_street_01_16'
FENCE={'W':'fencing_01_10','N':'fencing_01_8','NW':'fencing_01_12','SE':'fencing_01_13'}
RAIL={'W':'fencing_01_16','N':'fencing_01_17','NW':'fencing_01_18','SE':'fencing_01_19'}
PARKING=((138,178),(144,178),(150,178))
TARGETS={'kitchen':(152,155,0),'library':(163,155,0),'bedroom':(153,160,0),
 'command':(163,161,0),'gazebo':(152,170,0),'watchtower':(139,136,1),
 'free_north':(165,136,0),'free_south':(165,146,0),
 **{f'parking_{i+1}':(x+2,y+3,0) for i,(x,y) in enumerate(PARKING)}}

def build():
 c=ArtCanvas(BOUNDS);c.floor(0,0,280,280,GRASS)
 # Preserve the already restored river, including its dirt/grass banks.
 for x in range(280):
  for y in range(280):
   t=terrain(BOUNDS[0]+x,BOUNDS[1]+y)
   if t:c.floor(x,y,1,1,t)
 # This site begins five tiles inside the original 18-tile-wide road strip.
 c.floor(0,0,13,280,ASPHALT)
 c.floor(13,190,224,8,ASPHALT)
 c.floor(137,176,21,14,ASPHALT)
 # Narrow worn routes connect facilities instead of filling the yard with paving.
 c.floor(144,144,2,34,DIRT)
 c.floor(140,143,6,2,DIRT)
 c.floor(146,149,25,2,DIRT)
 c.floor(156,163,3,14,DIRT)
 for x,y in PARKING:c.floor(x,y,5,8,ASPHALT)
 for x,y in ((161,132),(161,142)):c.floor(x,y,9,9,DIRT)
 rooms=(('kitchen',148,152,8,6),('hall',156,152,4,6),('library',160,152,6,6),
        ('bedroom',148,158,9,5),('livingroom',157,158,9,5))
 c.floor(148,163,18,3,WOOD)
 for name,x,y,w,h in rooms:
  c.floor(x,y,w,h,WOOD);c.room(name,x,y,w,h,building='savini')
 c.floor(148,166,9,9,WOOD) # gazebo is an open-sided free indoor socket
 c.floor(136,132,7,8,WOOD,z=1)
 for name,x,y,w,h in rooms:c.walls(x,y,w,h)
 for x,y,axis in ((156,155,'W'),(160,155,'W'),(152,158,'N'),(163,158,'N'),
                  (157,160,'W'),(161,163,'N')):
  c.opening(x,y,0,f"walls_exterior_house_01_{42 if axis=='W' else 43}",
            f"fixtures_doors_01_{0 if axis=='W' else 1}")
 for x,y,axis in ((151,152,'N'),(163,152,'N'),(148,155,'W'),(166,155,'W'),
                  (148,160,'W'),(166,160,'W'),(151,163,'N')):
  c.opening(x,y,0,f"walls_exterior_house_01_{40 if axis=='W' else 41}",
            f"fixtures_windows_01_{0 if axis=='W' else 1}")
 pitched_roof(c,148,152,18,11,kind='Peak30WE')
 # Porch and separate gazebo have their own complete native hip roofs.
 pitched_roof(c,148,163,18,3,kind='Peak30Quad')
 pitched_roof(c,148,166,9,9,kind='Peak30Quad')
 for x,y in ((148,164),(165,164),(148,166),(157,166),(148,175),(157,175)):
  c.add(x,y,0,'carpentry_02_83')
 c.walls(136,132,7,8,z=1,variants=RAIL)
 c.opening(140,140,1)
 for y,tile in ((142,96),(141,97),(140,98)):c.add(140,y,0,f'carpentry_02_{tile}')
 for x,y in ((136,132),(143,132),(136,140),(143,140)):c.add(x,y,0,'carpentry_02_83')
 pitched_roof(c,136,132,7,8,z=2,kind='Peak30Quad')
 for role,x,y,z in (('stove',149,153,0),('kitchen_sink',152,153,0),('fridge',154,153,0),
                    ('bookshelf',161,153,0),('bookshelf',164,153,0),
                    ('desk',161,156,0),('bed',149,159,0),('bed',154,159,0),
                    ('radio',159,159,0),('desk',161,159,0),('office_chair',163,160,0),
                    ('picnic_table',150,168,0),('pew',137,133,1)):
  c.piece(FURNITURE,role,x,y,z=z)
 c.walls(130,124,58,63,variants=FENCE)
 for x in (145,146,147):c.opening(x,187,0,'fixtures_doors_fences_01_1')
 # Three nearby homes retain a lived-in residential setting outside the base.
 for i,(x,y) in enumerate(((96,210),(150,210),(250,144))):
  place_cottage(c,x,y,building=f'neighbour_{i}')
 for x,y in ((133,136),(135,151),(182,129),(182,177),(66,175),(115,150),(121,220),(192,161),(208,213),(245,203),(231,243)):
  c.add(x,y,0,'vegetation_trees_01_8')
 return c

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--output',type=Path,required=True);p.add_argument('--stage',action='store_true')
 a=p.parse_args();c=build()
 report={'base':'Savini Residence','bounds':BOUNDS,'draft':True,
  'reference':'SoD1 Riverside home facilities and outline; dimensions adapted to native PZ',
  'exterior_reference_pending':True,'exact_original_geography':False,'parking_bays':len(PARKING),
  'access':audit_access(c,(5,200,0),TARGETS),'viewpoint_geometry':audit_viewpoint_geometry(c)}
 overlay=c.export(a.output/'overlay')
 if a.stage:
  source=ROOT.parent/'KnoxMap-dev/dist/sod2-expansion/common/media/maps/Trumbull Valley'
  staged=a.output/'staged/sod2-expansion/Trumbull Valley'
  report.update(replace_compiled_region(source,overlay,staged,BOUNDS));report['staged_map']=str(staged)
 a.output.mkdir(parents=True,exist_ok=True)
 (a.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report),flush=True)
if __name__=='__main__':main()
