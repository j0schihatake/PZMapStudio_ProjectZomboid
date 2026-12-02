import math
import unittest
from pzmapstudio.sod1_reference import inspect_level_xml, rotated, reference_svg


class SoD1ReferenceTests(unittest.TestCase):
    def test_scopes_sockets_and_rotates_area_points_into_home_coordinates(self):
        xml='''<Mission><Entities>
        <Entity EntityClass="HomeSite" Pos="100,200,10"><Properties esHomeId="BigJohn"/></Entity>
        <Entity EntityClass="FacilitySocket" Name="Facility_BigJohn_Kitchen" Pos="101,203,10"><Properties SocketName="Kitchen" esFacilityType="Kitchen" bBuiltIn="1" bIndoor="1"/></Entity>
        <Entity EntityClass="FacilitySocket" Name="Facility_BigJohnOther_Kitchen" Pos="101,203,10"><Properties SocketName="Wrong"/></Entity>
        <Entity EntityClass="AreaShape" Layer="RTSvolumes" Name="Candidate" Pos="100,200,10" Rotate="0.7071067812,0,0,0.7071067812"><Area Height="5"><Points><Point Pos="1,0,0"/><Point Pos="1,2,0"/><Point Pos="0,2,0"/></Points></Area></Entity>
        <Entity EntityClass="HomeSite" Pos="0,0,0"><Properties esHomeId="RV"/></Entity>
        </Entities></Mission>'''
        bases=inspect_level_xml(xml)
        self.assertEqual(list(bases),['BigJohn'])
        home=bases['BigJohn'];self.assertEqual(len(home['facilities']),1)
        self.assertEqual(home['facilities'][0]['relative_position_m'],(1,3,0))
        point=home['area_candidates'][0]['relative_polygon_m'][0]
        self.assertAlmostEqual(point[0],0);self.assertAlmostEqual(point[1],1)
        self.assertFalse(home['manually_verified_exterior'])
        self.assertIn('Kitchen',reference_svg(home))

    def test_rejects_bad_reference_data(self):
        with self.assertRaises(ValueError):inspect_level_xml('<Mission/>')
        with self.assertRaises(ValueError):rotated((1,2,3),(0,0,0,0))
        xml='<Mission><Entity EntityClass="HomeSite" Pos="nan,0,0"><Properties esHomeId="Church"/></Entity></Mission>'
        with self.assertRaises(ValueError):inspect_level_xml(xml)
