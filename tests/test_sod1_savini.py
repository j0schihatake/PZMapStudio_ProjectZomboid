from pathlib import Path
import sys,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_sod1_savini import build,BOUNDS,TARGETS,PARKING,ASPHALT
from pzmapstudio.trumbull_river import terrain
from pzmapstudio.art_audit import audit_access,audit_viewpoint_geometry

class SaviniTests(unittest.TestCase):
 def test_restored_river_and_existing_road_survive(self):
  c=build();water=0
  for x in range(280):
   for y in range(280):
    if x<13:self.assertEqual(c.tiles[x,y,0],[ASPHALT])
    elif terrain(BOUNDS[0]+x,BOUNDS[1]+y):
     self.assertEqual(c.tiles[x,y,0],[terrain(BOUNDS[0]+x,BOUNDS[1]+y)]);water+=1
  self.assertGreater(water,10000)
 def test_facilities_native_stairs_and_clearance(self):
  c=build();r=audit_access(c,(5,200,0),TARGETS)
  self.assertEqual(len(r['destinations_reached']),11)
  self.assertEqual(r['stair_flights_validated'],1)
  self.assertEqual(audit_viewpoint_geometry(c)['tall_vegetation_near_walls'],0)
  self.assertIn((163,155,0),c.room_owners)
  self.assertNotIn((152,170,0),c.room_owners)
  for x,y in PARKING:
   for xx in range(x,x+5):
    for yy in range(y,y+8):
     self.assertEqual(c.tiles[xx,yy,0],[ASPHALT])
     self.assertFalse(any((xx,yy,z) in c.tiles for z in range(1,4)))
