#!/usr/bin/env python3
"""Restore ground tiles under object-only beautify props."""
from __future__ import annotations

import argparse
import shutil
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pzmapstudio.pzlot import read_cell_records, rewrite_cell

PROPS = {"furniture_seating_outdoor_01_0", "lighting_outdoor_01_0",
         "d_trash_1_0", "fencing_01_0", "fixtures_doors_fences_01_17"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--map", required=True)
    parser.add_argument("--legacy-root", required=True)
    args = parser.parse_args()
    map_dir = Path(args.map)
    legacy = Path(args.legacy_root)
    sources = {}
    for d in legacy.iterdir():
        if d.is_dir():
            for h in d.glob("*.lotheader"):
                p = h.stem.split("_")
                sources.setdefault((int(p[-2]), int(p[-1])), d)
    repaired = 0
    for h in sorted(map_dir.glob("*.lotheader")):
        p = h.stem.split("_"); cx, cy = int(p[-2]), int(p[-1])
        src = sources.get((cx, cy))
        if src is None:
            continue
        current = {(x, y, z): names for x, y, z, _room, names in read_cell_records(map_dir, cx, cy)}
        old = {(x, y, z): names for x, y, z, _room, names in read_cell_records(src, cx, cy)}
        overrides = {}
        for key, names in current.items():
            if not any(n in PROPS for n in names):
                continue
            ground = [n for n in old.get(key, []) if n not in PROPS]
            if not ground:
                continue
            merged = []
            for n in ground + names:
                if n not in merged:
                    merged.append(n)
            if merged != names:
                overrides[key] = merged
        if not overrides:
            continue
        out = map_dir / ".ground_tmp"
        if out.exists(): shutil.rmtree(out)
        rewrite_cell(map_dir, out, cx, cy, overrides)
        for name in (f"{cx}_{cy}.lotheader", f"world_{cx}_{cy}.lotpack"):
            shutil.copy2(out / name, map_dir / name)
        shutil.rmtree(out)
        repaired += 1
    print("repaired cells", repaired)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
