# Road connectivity tools

## Report

```bash
python3 tools/road_connectivity.py --map-root /path/to/maps
python3 tools/road_connectivity.py --map-root /path/to/maps --json
```

Uses only edge chunks, so it is much faster than scanning every cell.

The report compares equal edge positions **and elevation**, counts each
neighbor pair once (including cells in the same map folder), and distinguishes
adjacency from a matching road. Only verified road IDs are counted; by default
this is the MapStudio road tile `floors_exterior_street_01_16`. Supply additional
known drivable IDs via repeated `--road-tile` arguments. Candidate tiles not on the
allowlist appear in the JSON report; a matching sidewalk is not road evidence.
Geometric continuity is not an in-game vehicle, NPC or pedestrian test.
The Align tool is separate and has not been changed by this check.

## Align

```bash
python3 tools/road_align.py --map-root /path/to/maps
python3 tools/road_align.py --map-root /path/to/maps --apply
```

Copies road positions across adjacent cell borders and extends them 8 tiles
inward. The header/buildings are preserved.

Current result after alignment:

```text
boundary pairs with roads: 16
matching pairs: 16
```

Some map pairs still have no road at the border; they need explicit connector
roads or a bridge map.

## Entrances

```bash
python3 tools/city_entrances.py --map-root /path/to/maps
```

Adds four-side road stubs to each city.
