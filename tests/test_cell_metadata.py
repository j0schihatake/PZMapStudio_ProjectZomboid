from pathlib import Path
import struct
import tempfile
import unittest

from pzmapstudio.scene import Scene
from pzmapstudio.worlded import export_scene_cell, export_scene_map
from pzmapstudio.region_patch import replace_compiled_region
from pzmapstudio.pzlot import (
    _decode_header, read_header_full, read_cell_records, rebuild_cell_metadata,
    rewrite_cell,
)


class CellMetadataTests(unittest.TestCase):
    def test_local_replacement_crosses_cell_border_preserving_neighbour(self):
        original = Scene(width=512, height=256)
        original.build_house(248, 10, 20, 20, floors=1, rooms=1, furnish=False)
        original.build_house(400, 60, 20, 20, floors=1, rooms=1, furnish=False)
        replacement = Scene(width=512, height=256)
        replacement.build_house(250, 12, 14, 14, floors=3, rooms=1, furnish=False)
        with tempfile.TemporaryDirectory() as folder:
            source, incoming, output = (Path(folder) / name for name in ("source", "incoming", "output"))
            export_scene_map(original, source)
            export_scene_map(replacement, incoming)
            before = list(read_cell_records(source, 1, 0))
            old_rooms = read_header_full(source / "1_0.lotheader")[1]
            report = replace_compiled_region(source, incoming, output, (240, 0, 48, 40))
            self.assertEqual(report["cells_staged"], 2)
            self.assertGreater(report["outside_squares_verified"], 100000)
            self.assertTrue(any(z == 2 for x, y, z, room, names in read_cell_records(output, 0, 0)))
            after = {(x, y, z): (room, names) for x, y, z, room, names in read_cell_records(output, 1, 0)}
            new_rooms = read_header_full(output / "1_0.lotheader")[1]
            for x, y, z, room, names in before:
                if x >= 288:
                    new_room, new_names = after[x, y, z]
                    self.assertEqual(new_names, names)
                    if room >= 0:
                        self.assertEqual(new_rooms[new_room], old_rooms[room])
                    else:
                        self.assertEqual(new_room, room)
            self.assertEqual(list(read_cell_records(source, 1, 0)), before)

    def test_room_cut_is_rejected_before_staging(self):
        scene = Scene(width=256, height=256)
        scene.build_house(10, 10, 20, 20, floors=1, rooms=1, furnish=False)
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / "source", Path(folder) / "output"
            export_scene_cell(scene, source, 0, 0)
            with self.assertRaisesRegex(ValueError, "cuts through room"):
                replace_compiled_region(source, source, output, (15, 15, 20, 20))
            self.assertFalse(output.exists())

    def test_replace_rooms_preserves_outside_objects_and_tail_and_adds_roof(self):
        scene = Scene(width=256, height=256)
        scene.build_house(10, 10, 12, 12, floors=1, rooms=1, furnish=False)
        scene.build_house(60, 60, 12, 12, floors=1, rooms=1, furnish=False)
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / "source", Path(folder) / "output"
            export_scene_cell(scene, source, 0, 0)
            path = source / "0_0.lotheader"
            header, rooms, buildings, prefix, raw_rooms, tail = _decode_header(path.read_bytes())
            self.assertEqual(len(rooms), 2)
            raw_rooms[1] = raw_rooms[1][:-4] + struct.pack("<4i", 1, 3, 61, 61)
            raw = prefix + struct.pack("<i", 2) + b"".join(raw_rooms)
            raw += struct.pack("<i", len(buildings))
            for group in buildings:
                raw += struct.pack("<i", len(group)) + struct.pack(f"<{len(group)}i", *group)
            raw += tail + b"opaque-tail-check"
            path.write_bytes(raw)
            before = {(x, y, z): (room, names) for x, y, z, room, names in read_cell_records(source, 0, 0)}
            updated, mapping = rebuild_cell_metadata(
                raw, keep_rooms=[1], added_rooms=[("storage", 0, [(14, 14, 3, 3)])],
                added_buildings=[[0]], high=2)
            replacement = "floors_interior_tilesandwood_01_0"
            overrides = {(15, 15, 0): [replacement], (15, 15, 2): [replacement]}
            rewrite_cell(source, output, 0, 0, overrides, header_override=updated,
                         room_id_map=mapping, new_room_ids={(15, 15, 0): 1})
            new_header, new_rooms, new_buildings = read_header_full(output / path.name)
            self.assertEqual(new_header.high, 2)
            self.assertEqual(new_rooms[0], rooms[1])
            self.assertEqual(new_buildings, [[0], [1]])
            decoded = _decode_header((output / path.name).read_bytes())
            self.assertEqual(decoded[4][0], raw_rooms[1])
            self.assertEqual(decoded[5], tail + b"opaque-tail-check")
            after = {(x, y, z): (room, names) for x, y, z, room, names in read_cell_records(output, 0, 0)}
            for key, (room, names) in before.items():
                if key not in overrides:
                    self.assertEqual(after[key], (mapping[room] if room >= 0 else room, names))
            self.assertEqual(after[(15, 15, 0)], (1, [replacement]))
            self.assertEqual(after[(15, 15, 2)], (-1, [replacement]))
            self.assertEqual(path.read_bytes(), raw)

    def test_rejects_invalid_palette_and_room_level(self):
        scene = Scene(width=256, height=256)
        scene.build_house(10, 10, 12, 12, floors=1, rooms=1, furnish=False)
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / "source", Path(folder) / "output"
            export_scene_cell(scene, source, 0, 0)
            raw = (source / "0_0.lotheader").read_bytes()
            wrong_palette = raw.replace(b"floors_exterior_natural_01_16", b"floors_exterior_natural_01_17", 1)
            with self.assertRaisesRegex(ValueError, "palette"):
                rewrite_cell(source, output, 0, 0, {}, header_override=wrong_palette)
            updated, mapping = rebuild_cell_metadata(raw, keep_rooms=[0], high=2)
            with self.assertRaisesRegex(ValueError, "room reference or level"):
                rewrite_cell(source, output, 0, 0,
                             {(15, 15, 2): ["floors_interior_carpet_01_1"]},
                             header_override=updated, room_id_map=mapping,
                             new_room_ids={(15, 15, 2): 0})
