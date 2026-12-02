#!/usr/bin/env python3
"""Read original installed SoD1 home layout facts; export no original art assets."""
import argparse
import json
from pathlib import Path
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pzmapstudio.sod1_reference import inspect_level_xml, reference_svg


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    archive=args.game_dir/'Game/levels/Class3/level.pak'
    with zipfile.ZipFile(archive) as source:
        bases=inspect_level_xml(source.read('mission_mission0.xml'))
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'layout-facts.json').write_text(json.dumps(bases,ensure_ascii=False,indent=2)+'\n')
    for key,base in bases.items():(args.output/f'{key}.svg').write_text(reference_svg(base))
    print(json.dumps({key:{'name':base['name'],'facilities':len(base['facilities']),
          'area_candidates':len(base['area_candidates'])} for key,base in bases.items()}),flush=True)


if __name__=='__main__':main()
