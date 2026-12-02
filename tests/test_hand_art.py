from pathlib import Path
import tempfile
import unittest

from pzmapstudio.hand_art import ArtCanvas
from pzmapstudio.art_audit import audit_access, audit_viewpoint_geometry
from pzmapstudio.pzlot import read_cell_records, read_header_full

GRASS = "floors_exterior_natural_01_16"
WOOD = "floors_interior_tilesandwood_01_45"


class HandArtTests(unittest.TestCase):
    def test_room_requires_door_and_windows_do_not_count_as_doors(self):
        c = ArtCanvas((0,0,12,12))
        c.floor(0,0,12,12,GRASS)
        c.floor(3,3,4,4,WOOD)
        c.walls(3,3,4,4)
        c.opening(3,5,0,"walls_exterior_house_01_40","fixtures_windows_01_0")
        with self.assertRaisesRegex(ValueError, "Unreachable"):
            audit_access(c,(0,0,0),{"inside":(4,4,0)})
        c.opening(5,7,0,"walls_exterior_house_01_43","fixtures_doors_01_1")
        report = audit_access(c,(0,0,0),{"inside":(4,4,0)})
        self.assertEqual(report["destinations_reached"],["inside"])
        self.assertFalse(report["gameplay_tested"])

    def test_stair_requires_all_parts_and_a_landing(self):
        c = ArtCanvas((0,0,12,12))
        c.floor(0,0,12,12,GRASS)
        c.floor(3,3,3,3,WOOD,z=1)
        for y,n in ((8,8),(7,9),(6,10)):
            c.add(4,y,0,f"fixtures_stairs_01_{n}")
        self.assertEqual(audit_access(c,(0,0,0),{"deck":(4,4,1)})["stair_flights_validated"],1)
        c.tiles[4,7,0].remove("fixtures_stairs_01_9")
        with self.assertRaisesRegex(ValueError,"Incomplete stair"):
            audit_access(c,(0,0,0),{"deck":(4,4,1)})
        c.add(4,7,0,"fixtures_stairs_01_9")
        del c.tiles[4,5,1]
        with self.assertRaisesRegex(ValueError,"landing"):
            audit_access(c,(0,0,0),{"deck":(4,4,1)})

    def test_rejects_unknown_game_sprites(self):
        c = ArtCanvas((0,0,4,4))
        c.floor(0,0,4,4,GRASS)
        c.add(1,1,0,"not_a_game_sprite_999")
        with self.assertRaisesRegex(ValueError,"Unknown authored tile"):
            audit_access(c,(0,0,0),{})

    def test_invalid_shapes_leave_canvas_unchanged(self):
        c = ArtCanvas((0,0,8,8))
        c.floor(0,0,8,8,GRASS)
        c.room("church",3,3,2,2)
        owners, rooms = dict(c.room_owners), list(c.rooms)
        tiles = {key:list(value) for key,value in c.tiles.items()}
        with self.assertRaises(ValueError):
            c.room("storage",2,2,4,4)
        with self.assertRaises(ValueError):
            c.floor(-1,0,4,4,WOOD)
        self.assertEqual(c.room_owners, owners)
        self.assertEqual(c.rooms, rooms)
        self.assertEqual(c.tiles, tiles)

    def test_export_preserves_levels_room_links_and_normalizes_tile_names(self):
        c = ArtCanvas((4,5,8,8))
        c.floor(0,0,8,8,GRASS)
        for z in (0,2):
            c.floor(2,2,4,4,WOOD,z=z)
            c.room("church",2,2,4,4,z=z)
        c.add(3,3,2,"crafted_01_032")
        c.add(3,3,3,"roofs_01_054")
        with tempfile.TemporaryDirectory() as folder:
            c.export(folder)
            header, rooms, buildings = read_header_full(Path(folder)/"0_0.lotheader")
            self.assertEqual(header.high,3)
            self.assertEqual({level for name,level,rects in rooms},{0,2})
            records = {(x,y,z):(room,names) for x,y,z,room,names in read_cell_records(folder,0,0)}
            self.assertIn("crafted_01_32",records[7,8,2][1])
            self.assertEqual(records[7,8,3],(-1,["roofs_01_54"]))
            for z in (0,2):
                owner = records[7,8,z][0]
                self.assertEqual(rooms[owner][1],z)
            self.assertEqual(len(buildings),1)


class ViewpointGeometryTests(unittest.TestCase):
    def test_native_tree_clearance_and_duplicate_detection(self):
        c=ArtCanvas((0,0,20,20))
        c.floor(0,0,20,20,GRASS)
        c.walls(6,6,6,6)
        c.add(5,8,0,"vegetation_trees_01_8")
        with self.assertRaisesRegex(ValueError,"tall vegetation near walls"):
            audit_viewpoint_geometry(c)
        c.tiles[5,8,0].remove("vegetation_trees_01_8")
        c.add(1,1,0,"vegetation_trees_01_8")
        report=audit_viewpoint_geometry(c)
        self.assertEqual(report["tall_vegetation"],1)
        self.assertFalse(report["runtime_fps_measured"])
        c.tiles[1,1,0].append("vegetation_trees_01_8")
        with self.assertRaisesRegex(ValueError,"duplicate stacks"):
            audit_viewpoint_geometry(c)


class NativeFenceVariantTests(unittest.TestCase):
    def test_explicit_native_fence_orientation_and_gate(self):
        c=ArtCanvas((0,0,20,20))
        c.floor(0,0,20,20,GRASS)
        variants={"W":"fencing_01_2","N":"fencing_01_1","NW":"fencing_01_3","SE":"fencing_01_0"}
        c.walls(5,5,8,8,variants=variants)
        self.assertIn("fencing_01_3",c.tiles[5,5,0])
        self.assertIn("fencing_01_1",c.tiles[7,5,0])
        self.assertIn("fencing_01_2",c.tiles[5,7,0])
        with self.assertRaisesRegex(ValueError,"Unreachable"):
            audit_access(c,(0,0,0),{"yard":(8,8,0)})
        c.opening(5,8,0,"fixtures_doors_fences_01_0")
        self.assertEqual(audit_access(c,(0,0,0),{"yard":(8,8,0)})["destinations_reached"],["yard"])


class FloorWallOrderTests(unittest.TestCase):
    def test_floor_cannot_partially_erase_existing_walls(self):
        c=ArtCanvas((0,0,14,14))
        c.floor(0,0,14,14,GRASS)
        c.walls(4,4,5,5)
        before={key:list(value) for key,value in c.tiles.items()}
        with self.assertRaisesRegex(ValueError,"Paint floors before walls"):
            c.floor(0,0,8,8,WOOD)
        self.assertEqual(c.tiles,before)
