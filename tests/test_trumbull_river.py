import unittest
from pzmapstudio.trumbull_river import ORIGIN_X,WIDTH,column,terrain,plan_records,WATER,BANK

class TrumbullRiverTests(unittest.TestCase):
    def test_column_corridor_is_continuous_and_banks_are_ground(self):
        previous=None
        for x in range(ORIGIN_X,ORIGIN_X+WIDTH):
            lo,hi=column(x)
            self.assertTrue(80<=hi-lo+1<=98)
            self.assertEqual(terrain(x,lo),WATER)
            self.assertEqual(terrain(x,lo-1),BANK)
            if previous:self.assertLessEqual(max(lo,previous[0]),min(hi,previous[1]))
            previous=(lo,hi)
        self.assertIsNone(column(ORIGIN_X-1))
        self.assertIsNone(column(ORIGIN_X+WIDTH))

    def test_paved_crossing_is_exact_but_does_not_hide_indoor_or_upper_conflicts(self):
        x=ORIGIN_X+3000;y=sum(column(x))//2
        ground='floors_exterior_natural_01_16';road='floors_exterior_street_01_16'
        changed,roads=plan_records([(x,y,0,-1,[road,'vegetation_trees_01_8']),
                                   (x+1,y,0,-1,[ground]),(x,y+400,0,0,['walls_commercial_01_48'])])
        self.assertEqual(roads,{(x,y)})
        self.assertEqual(changed,{(x+1,y,0):[WATER]})
        for record in ((x,y,0,0,[road]),(x,y,1,-1,[ground]),(x,y,0,-1,['furniture_tables_low_01_0'])):
            with self.assertRaises(ValueError):plan_records([record])
