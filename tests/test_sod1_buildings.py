from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'KnoxMap-dev'))
from pzmapstudio.hand_art import ArtCanvas
from pzmapstudio.sod1_buildings import place_cottage
from pzmapstudio.art_audit import audit_access,audit_viewpoint_geometry


class SharedCottageTests(unittest.TestCase):
    def test_multiple_houses_keep_separate_rooms_and_clear_facilities(self):
        c=ArtCanvas((0,0,84,38))
        c.floor(0,0,84,38,'floors_exterior_natural_01_16')
        place_cottage(c,5,5,building='first')
        place_cottage(c,48,5,building='second')
        self.assertEqual(len(c.rooms),12)
        self.assertEqual({room[3] for room in c.rooms},{'first','second'})
        targets={}
        for name,x in (('first',5),('second',48)):
            targets.update({name+'_kitchen':(x+4,8,0),name+'_bedroom':(x+16,8,0),
                            name+'_free_room':(x+16,14,0),name+'_radio':(x+17,21,0)})
        self.assertEqual(len(audit_access(c,(0,0,0),targets)['destinations_reached']),8)
        self.assertEqual(audit_viewpoint_geometry(c)['duplicate_stack_tiles'],0)
        first=c.room_owners[9,8,0];second=c.room_owners[52,8,0]
        self.assertNotEqual(first,second)
