import unittest
from pzmapstudio.natural_surfaces import GRASS,LAWN,DIRT,FIELD
from pzmapstudio.tile_surfaces import _surface_data


class NaturalSurfaceTests(unittest.TestCase):
    def test_native_materials_really_are_grass_and_dirt(self):
        properties,_,_=_surface_data(None)
        for tile in (GRASS,LAWN):
            self.assertIn('grassFloor',properties[tile])
            self.assertTrue(properties[tile]['FloorMaterial'].startswith('Grass_'))
        self.assertEqual(properties[DIRT]['FloorMaterial'],'Dirt')
        self.assertNotIn('grassFloor',properties[FIELD])
        self.assertEqual(len({GRASS,LAWN,DIRT,FIELD}),4)
