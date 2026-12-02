"""Offline art-layout access checks using the installed game's tile flags.

This is not the game's pathfinder: actors, diagonal motion and dynamic damage
are intentionally not simulated. Doors are assumed openable; windows blocked.
"""
from collections import defaultdict, deque

from .tile_surfaces import _surface_data


def audit_access(canvas, start, targets):
    properties, _, _ = _surface_data(None)
    used = {tile for stack in canvas.tiles.values() for tile in stack}
    unknown = sorted(used - properties.keys())
    if unknown:
        raise ValueError(f"Unknown authored tile names: {unknown}")
    flags = {point: set().union(*(properties[tile].keys() for tile in stack))
             for point, stack in canvas.tiles.items() if stack}
    def walkable(point):
        values = flags.get(point, set())
        return (not values.intersection({"solid", "solidtrans"}) and
                ("solidfloor" in values or "diamondFloor" in values
                 or any(key.startswith("stairs") for key in values)))
    def barrier(point, axis):
        values = flags.get(point, set())
        if f"door{axis}" in values or f"DoorWall{axis}" in values:
            return False
        return bool(values.intersection({f"Wall{axis}", f"Wall{axis}Trans", f"Window{axis}",
                                         f"collide{axis}", "WallNW", "WallNWTrans"}))
    stairs = defaultdict(list)
    flights = 0
    for (x, y, z), values in flags.items():
        for axis, dx, dy in (("N", 0, -1), ("W", -1, 0)):
            if f"stairsB{axis}" not in values:
                continue
            middle, top = (x + dx, y + dy, z), (x + 2 * dx, y + 2 * dy, z)
            landing = x + 3 * dx, y + 3 * dy, z + 1
            if (f"stairsM{axis}" not in flags.get(middle, set())
                    or f"stairsT{axis}" not in flags.get(top, set()) or not walkable(landing)):
                raise ValueError(f"Incomplete stair flight or landing at {(x,y,z)}")
            bottom = x, y, z
            stairs[bottom].append(landing)
            stairs[landing].append(bottom)
            flights += 1
    if not walkable(start):
        raise ValueError(f"Access start is blocked: {start}")
    visited, queue = {start}, deque([start])
    while queue:
        point = queue.popleft()
        x, y, z = point
        neighbours = list(stairs[point])
        for dx, dy, axis in ((1,0,"W"),(-1,0,"W"),(0,1,"N"),(0,-1,"N")):
            other = x + dx, y + dy, z
            boundary = other if dx > 0 or dy > 0 else point
            if not barrier(boundary, axis):
                neighbours.append(other)
        for other in neighbours:
            if other not in visited and walkable(other):
                visited.add(other)
                queue.append(other)
    unreachable = [name for name, point in targets.items() if point not in visited]
    if unreachable:
        raise ValueError(f"Unreachable authored destinations: {unreachable}")
    return {"method": "offline cardinal walk with openable doors and native stair triples",
            "native_tiles_validated": len(used), "stair_flights_validated": flights,
            "destinations_reached": list(targets), "gameplay_tested": False}


def audit_viewpoint_geometry(canvas, wall_clearance=2):
    """Check authored geometry that commonly obstructs the first-person view.

    This is a placement/complexity audit, not a benchmark of Viewpoint's renderer.
    Uses native tree/hedge flags and a local wall index instead of all-pairs scans.
    """
    if not isinstance(wall_clearance,int) or wall_clearance < 0:
        raise ValueError("Wall clearance must be a nonnegative tile count")
    properties,_,_=_surface_data(None)
    walls=set(); vegetation=[]; count=0; upper=0; duplicates=[]
    for (x,y,z),stack in canvas.tiles.items():
        if len(stack)!=len(set(stack)):
            duplicates.append((x,y,z))
        count+=len(stack)
        if z>0: upper+=len(stack)
        for tile in stack:
            if tile not in properties:
                raise ValueError(f"Unknown authored tile name: {tile}")
            flags=properties[tile]
            if ('wall' in flags or any(k in flags for k in
                ('WallW','WallN','WallNW','WindowW','WindowN','DoorWallW','DoorWallN'))):
                walls.add((x,y,z))
            if ('tree' in flags or flags.get('Movement')=='HedgeHigh'
                    or (flags.get('GroupName')=='Tall' and 'vegitation' in flags)):
                vegetation.append((x,y,z))
    near=[]
    for x,y,z in vegetation:
        if any((x+dx,y+dy,z) in walls
               for dx in range(-wall_clearance,wall_clearance+1)
               for dy in range(-wall_clearance,wall_clearance+1)):
            near.append((x,y,z))
    if duplicates or near:
        raise ValueError(f"Viewpoint geometry conflicts: duplicate stacks={duplicates[:8]}, tall vegetation near walls={near[:8]}")
    return {"placed_sprites":count,"upper_level_sprites":upper,
            "tall_vegetation":len(vegetation),"wall_clearance_tiles":wall_clearance,
            "duplicate_stack_tiles":0,"tall_vegetation_near_walls":0,
            "runtime_fps_measured":False}
