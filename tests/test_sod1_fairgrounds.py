from pathlib import Path
import sys,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_sod1_fairgrounds import build,PARKING,TARGETS,ASPHALT
from pzmapstudio.art_audit import audit_access,audit_viewpoint_geometry
from pzmapstudio.tile_surfaces import _surface_data

class FairgroundsTests(unittest.TestCase):
    def test_native_road_and_unroofed_parking_remain_clear(self):
        c=build();props,_,_=_surface_data(None)
        for x in range(284,300):
            for y in range(230):self.assertEqual(c.tiles[x,y,0],[ASPHALT])
        self.assertEqual(len(PARKING),5)
        for x,y in PARKING:
            for xx in range(x,x+5):
                for yy in range(y,y+8):
                    self.assertNotIn((xx,yy,0),c.room_owners)
                    self.assertFalse(any((xx,yy,z) in c.tiles for z in range(1,4)))
                    flags=set().union(*(props[t].keys() for t in c.tiles[xx,yy,0]))
                    self.assertFalse(flags & {'solid','solidtrans','WallW','WallN','WallNW'})

    def test_raised_posts_reachable_by_complete_native_stairs(self):
        c=build();report=audit_access(c,(291,0,0),TARGETS)
        self.assertEqual(report['stair_flights_validated'],1)
        self.assertEqual(len(report['destinations_reached']),15)
        self.assertFalse(report['gameplay_tested'])
        self.assertEqual(audit_viewpoint_geometry(c)['tall_vegetation_near_walls'],0)
        self.assertIn((125,152,1),c.room_owners)
        self.assertNotIn((154,103,0),c.room_owners) # dining is an open-sided canopy
