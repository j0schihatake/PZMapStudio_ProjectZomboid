#!/usr/bin/env python3
"""Align the legacy whole-cell paper-map template to B42 compiled cells."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "KnoxMap-dev"))
from knoxbuild.worldmap_bin import read_bin, write_bin


def rectangle(feature, x0, y0, x1, y1, properties):
    geometry = ET.SubElement(feature, "geometry", type="Polygon")
    coordinates = ET.SubElement(geometry, "coordinates")
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)):
        ET.SubElement(coordinates, "point", x=str(x), y=str(y))
    props = ET.SubElement(feature, "properties")
    for name, value in properties:
        ET.SubElement(props, "property", name=name, value=value)


def repair_map(source, output):
    physical = {tuple(map(int, h.stem.split("_"))) for h in source.glob("*.lotheader")}
    original = ET.parse(source / "worldmap.xml").getroot()
    template = {}
    for cell in original.findall("cell"):
        key = int(cell.get("x")), int(cell.get("y"))
        features = cell.findall("feature")
        if len(features) != 1:
            raise ValueError(f"Detailed map requires separate handling: {source}")
        feature = features[0]
        points = {(int(p.get("x")), int(p.get("y"))) for p in feature.findall("geometry/coordinates/point")}
        if points != {(0, 0), (300, 0), (300, 300), (0, 300)}:
            raise ValueError(f"Unrecognised paper-map template: {source}")
        template[key] = [(p.get("name"), p.get("value")) for p in feature.findall("properties/property")]
    if set(template) != physical:
        raise ValueError(f"Template and compiled cells differ: {source}")
    tree = ET.Element("world", version="1.0")
    xml_cells = {}
    for cx, cy in sorted(physical):
        wx, wy = cx * 256, cy * 256
        for mx in range(wx // 300, (wx + 255) // 300 + 1):
            for my in range(wy // 300, (wy + 255) // 300 + 1):
                key = mx, my
                if key not in xml_cells:
                    xml_cells[key] = ET.SubElement(tree, "cell", x=str(mx), y=str(my))
                feature = ET.SubElement(xml_cells[key], "feature")
                rectangle(feature, max(wx, mx * 300) - mx * 300,
                          max(wy, my * 300) - my * 300,
                          min(wx + 256, (mx + 1) * 300) - mx * 300,
                          min(wy + 256, (my + 1) * 300) - my * 300, template[(cx, cy)])
    output.mkdir(parents=True, exist_ok=True)
    xml = output / "worldmap.xml"
    ET.indent(tree)
    ET.ElementTree(tree).write(xml, encoding="utf-8", xml_declaration=True)
    write_bin(str(xml), str(output / "worldmap.xml.bin"))
    repaired = read_bin(str(output / "worldmap.xml.bin"))
    if set(repaired) != physical:
        raise ValueError(f"Repaired paper-map coverage differs from compiled cells: {source}")
    for key, features in repaired.items():
        area = 0
        for kind, rings, props in features:
            for ring in rings:
                if any(not (0 <= x <= 256 and 0 <= y <= 256) for x, y in ring):
                    raise ValueError(f"Invalid local paper-map coordinate: {key}")
                area += abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1)
                                in zip(ring, ring[1:] + ring[:1]))) / 2
        if area != 256 * 256:
            raise ValueError(f"Incomplete paper-map cell: {key}, area={area}")
    return {"map": source.name, "cells_verified": len(physical)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    reports = []
    for mod in ("omsk-expansion", "sod2-expansion"):
        root = args.dist / mod / "common/media/maps"
        for source in sorted(root.iterdir()):
            if not source.is_dir() or not list(source.glob("*.lotheader")):
                continue
            report = repair_map(source, args.output / mod / source.name)
            reports.append({"mod": mod, **report})
            print(json.dumps(reports[-1]), flush=True)
    (args.output / "worldmap-coordinate-report.json").write_text(json.dumps(reports, indent=2) + "\n")


if __name__ == "__main__":
    main()
