from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"KnoxMap-dev"))
from pzmapstudio.hand_art import ArtCanvas
from pzmapstudio.native_roofs import pitched_roof
from pzmapstudio.tile_surfaces import _surface_data


class NativeRoofTests(unittest.TestCase):
    def test_full_pitch_covers_every_square_without_upper_flat_band(self):
        c=ArtCanvas((0,0,24,24))
        pitched_roof(c,3,3,9,16)
        properties,_,_=_surface_data(None)
        for x in range(3,12):
            for y in range(3,19):
                self.assertTrue(any(t.startswith('roofs_30_02_') for t in c.tiles[x,y,1]))
        self.assertEqual({z for x,y,z in c.tiles},{1})
        for stack in c.tiles.values():
            for tile in stack:
                self.assertIn(tile,properties)

    def test_hip_has_real_corner_tiles_and_no_gable_caps(self):
        c=ArtCanvas((0,0,12,12))
        pitched_roof(c,2,2,5,5,kind='Peak30Quad')
        corners=[c.tiles[x,y,1][-1] for x,y in ((2,2),(6,2),(2,6),(6,6))]
        self.assertEqual(len(set(corners)),4)
        self.assertFalse(any(t.startswith('walls_exterior_roofs') for s in c.tiles.values() for t in s))
        self.assertIn('roofs_30_02_114',c.tiles[4,4,1])

    def test_rejects_truncated_or_even_pitch_before_painting(self):
        for width,kind in ((12,'Peak30NS'),(4,'Peak30NS'),(6,'Peak30Quad')):
            c=ArtCanvas((0,0,24,24))
            with self.assertRaises(ValueError):
                pitched_roof(c,3,3,width,8,kind=kind)
            self.assertEqual(c.tiles,{})
