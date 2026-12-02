"""Small, explicitly authored 3D tile canvases for local map art passes."""
from collections import defaultdict
from pathlib import Path

from .pzlot import CELL, rebuild_cell_metadata, rewrite_cell
from .scene import Scene
from .tile_surfaces import _canonical_name
from .worlded import export_scene_cell


class ArtCanvas:
    def __init__(self, bounds):
        self.bounds = tuple(bounds)
        self.tiles = {}
        self.rooms = []
        self.room_owners = {}
        self.wall_state = {}

    def add(self, x, y, z, *tiles):
        _, _, width, height = self.bounds
        if not (0 <= x < width and 0 <= y < height and 0 <= z <= 31):
            raise ValueError(f"Art square outside canvas: {(x,y,z)}")
        stack = self.tiles.setdefault((x, y, z), [])
        for tile in tiles:
            tile = _canonical_name(tile)
            if tile not in stack:
                stack.append(tile)

    def floor(self, x, y, width, height, tile, z=0):
        self._rectangle(x, y, width, height, z)
        if any((xx,yy,z) in self.wall_state for xx in range(x,x+width) for yy in range(y,y+height)):
            raise ValueError("Paint floors before walls; floor would erase authored walls")
        for xx in range(x, x + width):
            for yy in range(y, y + height):
                self.tiles[xx, yy, z] = []
                self.add(xx, yy, z, tile)

    def room(self, name, x, y, width, height, *, building="main", z=0):
        self._rectangle(x, y, width, height, z)
        index = len(self.rooms)
        keys = [(xx, yy, z) for xx in range(x, x + width) for yy in range(y, y + height)]
        if any(key in self.room_owners for key in keys):
            raise ValueError("Overlapping authored rooms")
        for xx in range(x, x + width):
            for yy in range(y, y + height):
                key = xx, yy, z
                if key in self.room_owners:
                    raise ValueError(f"Overlapping authored rooms: {key}")
                self.room_owners[key] = index
        self.rooms.append((name, z, (x, y, width, height), building))

    def wall(self, x, y, z, direction, sheet, base, variants=None):
        key = x, y, z
        previous, directions = self.wall_state.get(key, (None, set()))
        directions = directions | {direction}
        if {"W", "N"} <= directions:
            offset = 2
        elif "W" in directions:
            offset = 0
        elif "N" in directions:
            offset = 1
        else:
            offset = 3
        if previous is not None:
            self.tiles[key].remove(previous)
        orientation = ("W", "N", "NW", "SE")[offset]
        tile = variants[orientation] if variants is not None else f"{sheet}_{base + offset}"
        self.add(x, y, z, tile)
        self.wall_state[key] = (tile, directions)

    def walls(self, x, y, width, height, *, z=0,
              sheet="walls_exterior_house_01", base=32, variants=None):
        self._rectangle(x, y, width + 1, height + 1, z)
        if variants is not None and set(variants)!={"W","N","NW","SE"}:
            raise ValueError("Explicit wall variants must define W, N, NW, SE")
        for xx in range(x, x + width):
            self.wall(xx, y, z, "N", sheet, base, variants)
            self.wall(xx, y + height, z, "N", sheet, base, variants)
        for yy in range(y, y + height):
            self.wall(x, yy, z, "W", sheet, base, variants)
            self.wall(x + width, yy, z, "W", sheet, base, variants)
        self.wall(x + width, y + height, z, "SE", sheet, base, variants)

    def _rectangle(self, x, y, width, height, z):
        _, _, canvas_width, canvas_height = self.bounds
        if not (width > 0 and height > 0 and 0 <= x < x + width <= canvas_width
                and 0 <= y < y + height <= canvas_height and 0 <= z <= 31):
            raise ValueError("Art rectangle outside canvas")

    def opening(self, x, y, z, *tiles):
        key = x, y, z
        old = self.wall_state.pop(key, None)
        if old is not None:
            self.tiles[key].remove(old[0])
        self.add(x, y, z, *tiles)

    def piece(self, pieces, role, x, y, orientation="N", z=0):
        for position, tile in pieces[role][orientation].items():
            dx, dy = map(int, position.split(","))
            self.add(x + dx, y + dy, z, tile)

    def export(self, output):
        """Compile this canvas using the existing lossless editor; no installation."""
        output = Path(output)
        x0, y0, width, height = self.bounds
        high = max([1] + [z for x, y, z in self.tiles])
        seed = output / "_seed"
        for cx in range(x0 // CELL, (x0 + width - 1) // CELL + 1):
            for cy in range(y0 // CELL, (y0 + height - 1) // CELL + 1):
                export_scene_cell(Scene(width=1, height=1), seed, cx, cy)
                rooms, groups, local_room_ids = [], defaultdict(list), {}
                for old_id, (name, z, (x, y, w, h), building) in enumerate(self.rooms):
                    left, top = max(x + x0, cx * CELL), max(y + y0, cy * CELL)
                    right, bottom = min(x + x0 + w, (cx + 1) * CELL), min(y + y0 + h, (cy + 1) * CELL)
                    if left >= right or top >= bottom:
                        continue
                    index = len(rooms)
                    local_room_ids[old_id] = index
                    rooms.append((name, z, [(left - cx * CELL, top - cy * CELL, right-left, bottom-top)]))
                    groups[building].append(index)
                header, mapping = rebuild_cell_metadata(
                    (seed / f"{cx}_{cy}.lotheader").read_bytes(), keep_rooms=[],
                    added_rooms=rooms, added_buildings=list(groups.values()), high=high)
                overrides, ids = {}, {}
                for (x, y, z), stack in self.tiles.items():
                    wx, wy = x + x0, y + y0
                    if wx // CELL != cx or wy // CELL != cy:
                        continue
                    key = wx, wy, z
                    overrides[key] = stack
                    owner = self.room_owners.get((x, y, z))
                    ids[key] = local_room_ids[owner] if owner is not None else -1
                rewrite_cell(seed, output, cx, cy, overrides, new_room_ids=ids,
                             header_override=header, room_id_map=mapping)
        return output
