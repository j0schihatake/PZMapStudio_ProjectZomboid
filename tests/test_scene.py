from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from pzmapstudio.address import google_maps_url, parse_nominatim, footprint_dimensions
from pzmapstudio.audit import audit_scene
from pzmapstudio.catalog import build_catalog
from pzmapstudio.save_audit import audit_map_root, audit_map_save
from pzmapstudio.shift import shift_map
from pzmapstudio.trim import trim_map
from pzmapstudio.validate import validate_map
from pzmapstudio.guide import format_help
from pzmapstudio.export import apply_scene_objects, export_bundle, export_pz_region, export_tmx
from pzmapstudio.render import render
from pzmapstudio.scene import Scene, SceneError, import_knoxmap, import_pz_map, import_pz_region


class SceneTests(unittest.TestCase):
    def test_build_house_floors_furniture_spawn(self):
        scene = Scene(width=200, height=200)
        result = scene.apply({
            "op": "build_house", "x": 10, "y": 10, "w": 80, "h": 60,
            "floors": 3, "rooms": 6,
        })
        self.assertEqual(result["floors"], 3)
        self.assertEqual(scene.stats()["buildings"], 1)
        self.assertEqual(scene.stats()["floors"], 3)
        self.assertGreater(scene.stats()["furniture"], 0)
        scene.apply({"op": "add_spawn", "x": 50, "y": 80})
        self.assertEqual(len(scene.spawns), 1)

    def test_add_floor_and_furniture(self):
        scene = Scene(width=100, height=100)
        scene.apply({"op": "build_house", "x": 10, "y": 10, "w": 30, "h": 30,
                     "floors": 1, "rooms": 1})
        scene.apply({"op": "add_floor", "building": "house-1", "z": 5, "rooms": 2})
        self.assertIn(5, scene.buildings["house-1"].floors)
        scene.apply({"op": "place_furniture", "building": "house-1",
                     "x": 15, "y": 15, "z": 5, "kind": "lamp"})
        self.assertTrue(any(f.kind == "lamp" for f in scene.buildings["house-1"].floors[5].furniture))

    def test_reference(self):
        scene = Scene(width=100, height=100)
        scene.apply({"op": "build_house", "x": 10, "y": 10, "w": 20, "h": 20})
        scene.apply({"op": "add_reference", "title": "photo", "url": "https://example.org",
                     "building": "house-1", "notes": "brick", "kind": "floorplan"})
        self.assertEqual(scene.references[0].title, "photo")
        self.assertEqual(scene.references[0].kind, "floorplan")
        with self.assertRaises(SceneError):
            scene.apply({"op": "add_reference", "title": "bad", "building": "missing"})

    def test_clean_interiors(self):
        scene = Scene(width=100, height=100)
        scene.paint("terrain", 0, 0, 100, 100, "grass")
        scene.apply({"op": "build_house", "x": 20, "y": 20, "w": 30, "h": 30,
                     "floors": 1, "rooms": 2})
        self.assertTrue(any(kind["kind"] == "outdoor-ground-inside"
                            for kind in audit_scene(scene)["issues"]))
        scene.apply({"op": "clean_interiors"})
        self.assertFalse(any(kind["kind"] == "outdoor-ground-inside"
                             for kind in audit_scene(scene)["issues"]))

    def test_art_pass(self):
        scene = Scene(width=100, height=100)
        scene.paint("terrain", 0, 0, 100, 100, "grass")
        scene.apply({"op": "build_house", "x": 10, "y": 10, "w": 40, "h": 40,
                     "floors": 2, "rooms": 4})
        result = scene.apply({"op": "art_pass", "min_roof_area": 120})
        self.assertGreater(result["roofs"]["added"], 0)
        self.assertFalse(any(kind["kind"] == "outdoor-ground-inside"
                             for kind in audit_scene(scene)["issues"]))

    def test_polygon_footprint(self):
        scene = Scene(width=100, height=100)
        result = scene.apply({"op": "build_footprint",
                              "points": [[10, 10], [50, 10], [55, 30], [30, 40], [10, 35]],
                              "floors": 2})
        self.assertEqual(result["points"], 5)
        self.assertIn("house-1", scene.buildings)
        self.assertGreater(len(scene.buildings["house-1"].outline), 2)

    def test_fence_gate_gap(self):
        scene = Scene(width=30, height=30)
        scene.apply({"op": "add_fence", "x": 5, "y": 5, "length": 10,
                     "axis": "x", "gate": True,
                     "tile": "fixtures_doors_fences_01_0"})
        self.assertEqual(len(scene.layers["objects"]), 9)
        self.assertNotIn((10, 5), scene.layers["objects"])

    def test_fence_tile_object_pass(self):
        from pzmapstudio.pzlot import read_cell_records, write_cell
        scene = Scene(width=256, height=256)
        scene.apply({"op": "add_fence", "x": 10, "y": 10, "length": 5,
                     "axis": "x", "tile": "fixtures_doors_fences_01_0"})
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            out = Path(td) / "out"
            write_cell(src, 0, 0, {(10, 10): "grass"})
            apply_scene_objects(src, scene, out, 0, 0)
            names = [names for x, y, z, room, names in read_cell_records(out, 0, 0)
                     if (x, y, z) == (10, 10, 0)]
            self.assertTrue(names)
            self.assertIn("fixtures_doors_fences_01_0", names[0])

    def test_area_query(self):
        scene = Scene(width=50, height=50)
        scene.paint("roads", 0, 0, 10, 10, "asphalt")
        scene.apply({"op": "add_spawn", "x": 5, "y": 5})
        result = scene.query_area(0, 0, 20, 20, "roads")
        self.assertEqual(len(result["layers"]["roads"]), 100)
        self.assertEqual(len(result["spawns"]), 1)

    def test_place_object(self):
        scene = Scene(width=20, height=20)
        scene.apply({"op": "place_object", "x": 5, "y": 6,
                     "tile": "furniture_tables_01_0"})
        self.assertEqual(scene.layers["objects"][(5, 6)], "furniture_tables_01_0")

    def test_audit_ground_under_road(self):
        scene = Scene(width=30, height=30)
        scene.paint("terrain", 0, 0, 10, 10, "grass")
        scene.paint("roads", 0, 0, 10, 10, "asphalt")
        self.assertTrue(any(item["kind"] == "ground-under-road"
                            for item in audit_scene(scene)["issues"]))
        scene.apply({"op": "clean_roads"})
        self.assertFalse(any(item["kind"] == "ground-under-road"
                             for item in audit_scene(scene)["issues"]))

    def test_road_and_fence(self):
        scene = Scene(width=100, height=100)
        scene.apply({"op": "add_road", "x": 5, "y": 5, "w": 80, "h": 10,
                     "material": "asphalt", "sidewalk": True})
        self.assertEqual(len(scene.layers["roads"]), 800)
        self.assertEqual(len(scene.layers["sidewalks"]), 160)
        scene.apply({"op": "add_fence", "x": 3, "y": 20, "length": 30,
                     "axis": "x", "kind": "picket", "gate": True})
        self.assertEqual(len(scene.fences), 1)

    def test_paint_and_erase(self):
        scene = Scene(width=100, height=100)
        scene.paint("roads", 0, 0, 100, 10, "asphalt")
        self.assertEqual(len(scene.layers["roads"]), 1000)
        scene.erase("roads", 0, 0, 10, 10)
        self.assertEqual(len(scene.layers["roads"]), 900)

    def test_out_of_bounds(self):
        scene = Scene(width=50, height=50)
        with self.assertRaises(SceneError):
            scene.paint("roads", 45, 45, 10, 10, "asphalt")

    def test_undo_redo(self):
        scene = Scene(width=100, height=100)
        scene.apply({"op": "build_house", "x": 10, "y": 10, "w": 20, "h": 20})
        self.assertEqual(scene.stats()["buildings"], 1)
        scene.apply({"op": "undo"})
        self.assertEqual(scene.stats()["buildings"], 0)
        scene.apply({"op": "redo"})
        self.assertEqual(scene.stats()["buildings"], 1)

    def test_save_load(self):
        scene = Scene(name="x", width=64, height=64)
        scene.apply({"op": "add_spawn", "x": 5, "y": 6})
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "scene.json"
            scene.save(path)
            loaded = Scene.load(path)
            self.assertEqual(loaded.stats(), scene.stats())
            self.assertEqual(loaded.spawns[0].x, 5)


class ExportTests(unittest.TestCase):
    def test_export_bundle_and_tmx(self):
        scene = Scene(name="test", width=64, height=64)
        scene.apply({"op": "build_house", "x": 4, "y": 4, "w": 16, "h": 16})
        scene.apply({"op": "add_spawn", "x": 10, "y": 10})
        with tempfile.TemporaryDirectory() as td:
            out = export_bundle(scene, Path(td) / "bundle")
            self.assertTrue((out / "map.info").exists())
            self.assertIn("posX = 10", (out / "spawnpoints.lua").read_text())
            tmx = export_tmx(scene, Path(td) / "scene.tmx")
            self.assertIn("<map", tmx.read_text())

    def test_pz_terrain_roundtrip(self):
        scene = Scene(width=256, height=256)
        scene.apply({"op": "add_road", "x": 0, "y": 100, "w": 256, "h": 16,
                     "material": "blends_street_01_64", "sidewalk": True})
        with tempfile.TemporaryDirectory() as td:
            out = export_pz_region(scene, Path(td) / "map", 0, 0)
            loaded = import_pz_region(out, 0, 0, 256, 256)
            self.assertEqual(loaded.width, 256)
            self.assertGreater(len(loaded.layers["roads"]), 0)

    def test_render(self):
        scene = Scene(name="test", width=64, height=64)
        scene.apply({"op": "add_spawn", "x": 10, "y": 10})
        with tempfile.TemporaryDirectory() as td:
            out = render(scene, Path(td) / "preview.png")
            self.assertTrue(out.exists())
            self.assertGreater(out.stat().st_size, 100)

    def test_import_pz_folder(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td) / "map"
            folder.mkdir()
            (folder / "0_0.lotheader").write_text("")
            (folder / "1_2.lotheader").write_text("")
            (folder / "spawnpoints.lua").write_text(
                "function SpawnPoints() return { unemployed = { { posX = 10, posY = 20, posZ = 0 } } } end"
            )
            scene = import_pz_map(folder)
            self.assertEqual(scene.width, 512)
            self.assertEqual(scene.height, 768)
            self.assertEqual(len(scene.spawns), 1)

    def test_import_knoxmap(self):
        pzw = """<?xml version=\"1.0\"?><world version=\"1.0\" width=\"2\" height=\"3\"/>"""
        spawn = "function SpawnPoints() return { unemployed = { { posX = 10, posY = 20, posZ = 0 } } } end"
        with tempfile.TemporaryDirectory() as td:
            pzw_path = Path(td) / "x.pzw"
            sp_path = Path(td) / "spawnpoints.lua"
            pzw_path.write_text(pzw)
            sp_path.write_text(spawn)
            scene = import_knoxmap(pzw_path, sp_path)
            self.assertEqual(scene.width, 600)
            self.assertEqual(scene.height, 900)
            self.assertEqual(len(scene.spawns), 1)


if __name__ == "__main__":
    unittest.main()


class PzLotTests(unittest.TestCase):
    def test_classify_street(self):
        from pzmapstudio.pzlot import classify_tile
        self.assertEqual(classify_tile(["blends_street_01_69"]), ("roads", "blends_street_01_69"))
        self.assertEqual(classify_tile(["grass_01_0"]), ("terrain", "grass_01_0"))
        self.assertEqual(classify_tile(["water_01_0"]), ("water", "water_01_0"))


class CatalogTests(unittest.TestCase):
    def test_transparent_ground_overlay_needs_full_base(self):
        from pzmapstudio.tile_surfaces import full_floor_names, surface_seed
        with tempfile.TemporaryDirectory() as folder:
            definitions = Path(folder) / "test.tiles.txt"
            definitions.write_text(
                "// blends_natural_01_16\ntile\n{\n solidfloor = \n FloorMaterial = Grass_Dark\n}\n"
                "// blends_natural_01_17\ntile\n{\n FloorOverlay = \n FloorMaterial = Grass_Dark\n}\n")
            self.assertEqual(full_floor_names(["blends_natural_01_17"], definitions=definitions), [])
            self.assertEqual(surface_seed(["blends_natural_01_17"], definitions=definitions),
                             "blends_natural_01_16")
            self.assertEqual(full_floor_names(["blends_natural_01_016"], definitions=definitions),
                             ["blends_natural_01_016"])

    def test_catalog_parser(self):
        with tempfile.TemporaryDirectory() as td:
            media = Path(td) / "media"
            (media / "tile_definitions").mkdir(parents=True)
            (media / "scripts").mkdir()
            (media / "lua/server/RandomizedWorldContent/StoryClutter").mkdir(parents=True)
            (media / "tile_definitions/test.tiles.txt").write_text(
                "tileset\n{\n  file = test\n  // test_0\n  // test_1\n}\n"
            )
            (media / "scripts/items.txt").write_text("item Axe\n{\n}\n")
            (media / "lua/server/RandomizedWorldContent/StoryClutter/StoryClutter_Definitions.lua").write_text(
                'StoryClutter.Murder = {\n    "Base.Knife",\n    "Base.Blood",\n}\n'
            )
            catalog = build_catalog(Path(td))
            self.assertIn("test_0", catalog.tiles)
            self.assertIn("Base.Axe", catalog.items)
            self.assertEqual(len(catalog.stories["Murder"]), 2)


class AddressTests(unittest.TestCase):
    def test_google_url(self):
        self.assertIn("google.com/maps", google_maps_url("Исилькуль"))

    def test_nominatim_shape(self):
        result = parse_nominatim("x", [{"display_name": "x", "lat": "55", "lon": "71",
                                        "boundingbox": ["54.99", "55.0", "71.2", "71.21"],
                                        "extratags": {"building:levels": "3"}}])
        self.assertEqual(result.lat, 55.0)
        dims = footprint_dimensions(result)
        self.assertEqual(dims["floors"], 3)
        self.assertGreater(dims["width_tiles"], 0)


class RewriteTests(unittest.TestCase):
    def test_export_keeps_upper_rooms_and_origin(self):
        from pzmapstudio.worlded import export_scene_cell
        from pzmapstudio.pzlot import read_header_full, read_cell_records
        scene = Scene(width=64, height=64)
        scene.build_house(5, 7, 20, 18, floors=2, rooms=2, furnish=False)
        with tempfile.TemporaryDirectory() as folder:
            export_scene_cell(scene, folder, 4, 5, origin_x=37, origin_y=51,
                              scene_cell_x=0, scene_cell_y=0)
            header, rooms, buildings = read_header_full(Path(folder) / "4_5.lotheader")
            self.assertEqual({level for name, level, rects in rooms}, {0, 1})
            self.assertEqual(len(rooms), 4)
            self.assertEqual(len(buildings), 1)
            expected = {(x, y, z): room for room, (name, z, rects) in enumerate(rooms)
                        for rx, ry, w, h in rects
                        for x in range(rx, rx + w) for y in range(ry, ry + h)}
            records = list(read_cell_records(folder, 4, 5))
            self.assertTrue(any(z == 1 and room >= 0 for x, y, z, room, names in records))
            for x, y, z, room, names in records:
                local = x - 4 * 256, y - 5 * 256, z
                self.assertEqual(room, expected.get(local, -1))

    def test_resumed_coordinator_preserves_later_committed_repairs(self):
        from tools.finish_surface_passes import commit, STRUCTURE
        from unittest.mock import patch
        from types import SimpleNamespace
        from contextlib import redirect_stdout
        import io
        message = "cells: completed structural phase"
        with patch("tools.finish_surface_passes.subprocess.run",
                   return_value=SimpleNamespace(stdout=message + "\n")):
            with patch("tools.finish_surface_passes.run") as mutate:
                with redirect_stdout(io.StringIO()):
                    commit(STRUCTURE, "omsk-expansion", 2400, 4069, message, 1468)
                mutate.assert_not_called()

    def test_overlapping_rooms_do_not_guess_missing_owner(self):
        from pzmapstudio.worlded import export_scene_cell
        from pzmapstudio.pzlot import rewrite_cell, read_header_full, read_cell_records
        from tools.restore_missing_rooms import repair
        from unittest.mock import patch
        scene = Scene(width=256, height=256)
        scene.apply({"op": "build_house", "x": 10, "y": 10, "w": 20,
                     "h": 20, "floors": 1, "rooms": 2})
        with tempfile.TemporaryDirectory() as folder:
            source, stripped, output = (Path(folder) / name for name in ("source", "stripped", "output"))
            export_scene_cell(scene, source, 0, 0)
            rewrite_cell(source, stripped, 0, 0, {}, strip_rooms=True)
            (stripped / "0_0.lotheader").write_bytes((source / "0_0.lotheader").read_bytes())
            header, rooms, buildings = read_header_full(source / "0_0.lotheader")
            with patch("tools.restore_missing_rooms.read_header_full",
                       return_value=(header, rooms + [rooms[0]], buildings)):
                result = repair((str(stripped / "0_0.lotheader"), str(output)))
            self.assertGreater(result["ambiguous_missing_room_links_preserved"], 0)
            expected = [(x, y, z, -1 if room == 0 else room, names)
                        for x, y, z, room, names in read_cell_records(source, 0, 0)]
            self.assertEqual(list(read_cell_records(output, 0, 0)), expected)

    def test_failed_coordinator_does_not_start_another_stage(self):
        from tools.finish_surface_passes import STOP, run, wait_report
        from unittest.mock import patch
        self.addCleanup(STOP.clear)
        STOP.set()
        with patch("tools.finish_surface_passes.subprocess.run") as child:
            with self.assertRaises(RuntimeError):
                run("tools/repair_room_ids.py")
            child.assert_not_called()
        with self.assertRaises(RuntimeError):
            wait_report(Path("not-a-real-repair-report.json"), {})

    def test_repair_coordinator_accepts_path_arguments(self):
        from tools.finish_surface_passes import run, ROOT
        from unittest.mock import patch
        from contextlib import redirect_stdout
        import io
        import sys
        with patch("tools.finish_surface_passes.subprocess.run") as child:
            with redirect_stdout(io.StringIO()) as output:
                run("tools/commit_surface_batch.py", "--staging", Path("stage"))
        self.assertIn('"stage"', output.getvalue())
        child.assert_called_once_with([sys.executable, "-B", "tools/commit_surface_batch.py",
                                       "--staging", "stage"], cwd=ROOT, check=True)

    def test_restore_missing_room_links_matches_original_export(self):
        from pzmapstudio.worlded import export_scene_cell
        from pzmapstudio.pzlot import rewrite_cell, read_cell_records
        from tools.restore_missing_rooms import repair
        scene = Scene(width=256, height=256)
        scene.apply({"op": "build_house", "x": 10, "y": 10, "w": 20,
                     "h": 20, "floors": 2, "rooms": 2})
        with tempfile.TemporaryDirectory() as folder:
            original, stripped, output = (Path(folder) / name for name in ("original", "stripped", "output"))
            export_scene_cell(scene, original, 0, 0)
            rewrite_cell(original, stripped, 0, 0, {}, strip_rooms=True)
            (stripped / "0_0.lotheader").write_bytes((original / "0_0.lotheader").read_bytes())
            result = repair((str(stripped / "0_0.lotheader"), str(output)))
            self.assertGreater(result["missing_room_links_restored"], 0)
            self.assertEqual(list(read_cell_records(original, 0, 0)),
                             list(read_cell_records(output, 0, 0)))
            untouched = Path(folder) / "untouched"
            self.assertEqual(repair((str(output / "0_0.lotheader"), str(untouched))),
                             {"cells_validated": 1})
            self.assertFalse(untouched.exists())

    def test_restore_transparent_ground_underlay_preserves_overlay(self):
        from pzmapstudio.pzlot import write_cell, rewrite_cell, read_cell_records
        from tools.repair_room_ids import repair
        from pzmapstudio.tile_surfaces import full_floor_names
        with tempfile.TemporaryDirectory() as folder:
            raw, source, output = (Path(folder) / name for name in ("raw", "source", "output"))
            write_cell(raw, 0, 0, {}, fallback="floors_exterior_natural_01_16")
            overlay = "blends_natural_01_17"
            rewrite_cell(raw, source, 0, 0, {(4, 5, 0): [overlay]})
            result = repair((str(source / "0_0.lotheader"), str(output), True))
            self.assertEqual(result["ground_underlays_restored"], 1)
            records = {(x, y, z): (room, names) for x, y, z, room, names
                       in read_cell_records(output, 0, 0)}
            room, names = records[(4, 5, 0)]
            self.assertEqual(room, -1)
            self.assertEqual(names[-1], overlay)
            self.assertTrue(full_floor_names(names))
            self.assertEqual(len(records), 256 * 256)

    def test_wall_clearance_crosses_cell_border(self):
        from pzmapstudio.pzlot import write_cell, rewrite_cell, read_cell_records
        from tools.repair_edge_foliage import repair, set_owners
        ground = "floors_exterior_natural_01_16"
        grass = "blends_grassoverlays_01_16"
        self.addCleanup(set_owners, {})
        with tempfile.TemporaryDirectory() as folder:
            raw, source, output = (Path(folder) / name for name in ("raw", "source", "output"))
            write_cell(raw, 0, 0, {}, fallback=ground)
            write_cell(raw, 1, 0, {}, fallback=ground)
            rewrite_cell(raw, source, 0, 0,
                         {(255, 5, 0): [ground, "walls_commercial_01_48"]})
            rewrite_cell(raw, source, 1, 0,
                         {(256, 5, 0): [ground, grass], (256, 20, 0): [ground, grass]})
            set_owners({(0, 0): str(source), (1, 0): str(source)})
            result = repair((str(source), str(output), 1, 0))
            self.assertEqual(result["edge_plant_tiles_removed"], 1)
            tiles = {(x, y, z): names for x, y, z, room, names in read_cell_records(output, 1, 0)}
            self.assertEqual(tiles[(256, 5, 0)], [ground])
            self.assertIn(grass, tiles[(256, 20, 0)])

    def test_edge_records_use_world_coordinates(self):
        from pzmapstudio.pzlot import read_edge_records, read_edge_roads, write_cell
        with tempfile.TemporaryDirectory() as folder:
            write_cell(folder, 1, 2, {(0, 3): "floors_exterior_street_01_16"},
                       fallback="floors_exterior_natural_01_16")
            edge = list(read_edge_records(folder, 1, 2, "west", level=0))
            self.assertEqual(len(edge), 256)
            self.assertTrue(all(x == 256 and 512 <= y < 768 and z == 0 for x, y, z, room, names in edge))
            self.assertEqual(read_edge_roads(folder, 1, 2, "west"), {3})

    def test_export_room_references_match_header(self):
        from pzmapstudio.worlded import export_scene_cell
        from pzmapstudio.pzlot import read_header_full, read_cell_records
        scene = Scene(width=256, height=256)
        scene.apply({"op": "build_house", "x": 10, "y": 10, "w": 20, "h": 20,
                     "floors": 2, "rooms": 2})
        with tempfile.TemporaryDirectory() as folder:
            export_scene_cell(scene, folder, 0, 0)
            _, rooms, _ = read_header_full(Path(folder) / "0_0.lotheader")
            outside = False
            for x, y, z, room, names in read_cell_records(folder, 0, 0):
                if room == -1:
                    outside = True
                    continue
                self.assertTrue(0 <= room < len(rooms))
                self.assertEqual(rooms[room][1], z)
            self.assertTrue(outside)

    def test_ground_below_props_and_wall_direction(self):
        from pzmapstudio.worlded import _tile_for, GRASS, WALL, WALL_NORTH, WALL_NORTHWEST, FOREST_OBJECT
        scene = Scene(width=20, height=20)
        scene.layers["objects"][(5, 5)] = "lighting_outdoor_01_0"
        self.assertEqual(_tile_for(scene, 5, 5, 0), [GRASS, "lighting_outdoor_01_0"])
        for x in range(3, 8):
            scene.layers["walls"][(x, 10)] = "wall"
        for y in range(10, 15):
            scene.layers["walls"][(3, y)] = "wall"
        self.assertIn(WALL_NORTH, _tile_for(scene, 5, 10, 0))
        self.assertIn(WALL, _tile_for(scene, 3, 12, 0))
        self.assertIn(WALL_NORTHWEST, _tile_for(scene, 3, 10, 0))
        self.assertIn(GRASS, _tile_for(scene, 5, 10, 0))
        scene.paint("terrain", 2, 12, 1, 1, "forest")
        scene.paint("terrain", 15, 15, 1, 1, "forest")
        self.assertNotIn(FOREST_OBJECT, _tile_for(scene, 2, 12, 0))
        self.assertIn(FOREST_OBJECT, _tile_for(scene, 15, 15, 0))
        scene.paint("roads", 15, 15, 1, 1, "asphalt")
        self.assertNotIn(FOREST_OBJECT, _tile_for(scene, 15, 15, 0))
        self.assertEqual(_tile_for(scene, 5, 5, 1), [])
        scene.apply({"op": "build_house", "x": 1, "y": 1, "w": 12, "h": 12,
                     "floors": 1, "rooms": 1})
        self.assertEqual(_tile_for(scene, 5, 5, 1), [])
        scene.apply({"op": "add_floor", "building": "house-1", "z": 1, "rooms": 1})
        self.assertTrue(_tile_for(scene, 5, 5, 1))
        self.assertNotIn(GRASS, _tile_for(scene, 5, 5, 1))

    def test_rewrite_preserves_header(self):
        from pzmapstudio.pzlot import read_header_full, rewrite_cell, write_cell, read_cell_records
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            out = Path(td) / "out"
            write_cell(src, 0, 0, {(1, 1): "grass"})
            before = read_header_full(src / "0_0.lotheader")
            rewrite_cell(src, out, 0, 0, {(1, 1, 0): ["grass"]})
            after = read_header_full(out / "0_0.lotheader")
            self.assertEqual(before[0].names, after[0].names)
            self.assertTrue((out / "world_0_0.lotpack").exists())
            self.assertLess((out / "world_0_0.lotpack").stat().st_size,
                            (src / "world_0_0.lotpack").stat().st_size * 2 + 1024)

    def test_rewrite_adds_missing_ground_square(self):
        from pzmapstudio.pzlot import rewrite_cell, write_cell, read_cell_records
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / "source", Path(folder) / "output"
            write_cell(source, 0, 0, {(1, 1): "grass"})
            sparse = Path(folder) / "sparse"
            rewrite_cell(source, sparse, 0, 0, {(2, 1, 0): []})
            rewrite_cell(sparse, output, 0, 0, {(2, 1, 0): ["grass"]})
            records = {(x, y, z): (room, names) for x, y, z, room, names
                       in read_cell_records(output, 0, 0)}
            self.assertIn((1, 1, 0), records)
            self.assertEqual(records[(2, 1, 0)], (-1, ["grass"]))


class HelpTests(unittest.TestCase):
    def test_help_lists_commands(self):
        text = format_help()
        self.assertIn("PZMapStudio", text)
        self.assertIn("build-footprint", text)
        self.assertIn("apply-object-pass", text)


class SaveAuditTests(unittest.TestCase):
    def test_empty_map_audit(self):
        from pzmapstudio.pzlot import write_cell
        with tempfile.TemporaryDirectory() as td:
            write_cell(td, 0, 0, {})
            report = audit_map_save(td)
            self.assertEqual(report["cells"], 1)
            self.assertGreater(report["total_with_world_bytes"], 0)
            combined = audit_map_root(Path(td).parent)
            self.assertGreaterEqual(combined["combined"]["cells"], 1)


class ShiftTests(unittest.TestCase):
    def test_shift_cells_and_spawns(self):
        from pzmapstudio.pzlot import write_cell
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            out = Path(td) / "out"
            write_cell(src, 0, 0, {(1, 1): "grass"})
            (src / "spawnpoints.lua").write_text(
                "function SpawnPoints() return { unemployed = { { posX = 10, posY = 20, posZ = 0 } } } end"
            )
            shift_map(src, out, 2, 3)
            self.assertTrue((out / "2_3.lotheader").exists())
            self.assertTrue((out / "world_2_3.lotpack").exists())
            self.assertIn("posX = 522", (out / "spawnpoints.lua").read_text())


class TrimTests(unittest.TestCase):
    def test_trim_cells(self):
        from pzmapstudio.pzlot import write_cell
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            out = Path(td) / "out"
            write_cell(src, 0, 0, {})
            write_cell(src, 5, 5, {})
            trim_map(src, out, 0, 0, 2, 2)
            self.assertTrue((out / "0_0.lotheader").exists())
            self.assertFalse((out / "5_5.lotheader").exists())


class ValidateTests(unittest.TestCase):
    def test_validate_synthetic_map(self):
        from pzmapstudio.pzlot import write_cell
        with tempfile.TemporaryDirectory() as td:
            write_cell(td, 0, 0, {})
            (Path(td) / "map.info").write_text("title=x\n")
            (Path(td) / "spawnpoints.lua").write_text(
                "function SpawnPoints() return { unemployed = { { posX = 10, posY = 20, posZ = 0 } } } end"
            )
            report = validate_map(td)
            self.assertTrue(report["ok"])
            self.assertEqual(report["cells"], 1)
