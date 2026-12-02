#!/usr/bin/env python3
"""Read back applied manual sites, including shared cells, without modifying maps."""
from pathlib import Path
import argparse
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tools'))
from pzmapstudio.pzlot import CELL,read_cell_records,read_header_full
from build_sod1_church import build as church
from build_sod1_kirkman import build as kirkman
from build_sod1_mcready import build as mcready
from build_sod1_alamo import build as alamo
from build_sod1_snyder import build as snyder
from build_sod1_fairgrounds import build as fairgrounds


def audit(canvas,source):
    x0,y0,w,h=canvas.bounds
    expected={(x0+x,y0+y,z):stack for (x,y,z),stack in canvas.tiles.items() if stack}
    actual={};metadata={};cells=0
    for cx in range(x0//CELL,(x0+w-1)//CELL+1):
        for cy in range(y0//CELL,(y0+h-1)//CELL+1):
            header,rooms,groups=read_header_full(source/f'{cx}_{cy}.lotheader')
            cells+=1
            for x,y,z,room,names in read_cell_records(source,cx,cy):
                if x0<=x<x0+w and y0<=y<y0+h:
                    actual[x,y,z]=names
                    owner=canvas.room_owners.get((x-x0,y-y0,z))
                    if owner is None:
                        if room!=-1:raise RuntimeError(f'Unexpected indoor square at {(x,y,z)}')
                    else:
                        key=cx,cy,owner
                        if key in metadata:
                            if metadata[key]!=room:raise RuntimeError('One authored room was split into unrelated IDs')
                        else:
                            name,level,(ox,oy,ow,oh),building=canvas.rooms[owner]
                            left=max(x0+ox,cx*CELL);top=max(y0+oy,cy*CELL)
                            right=min(x0+ox+ow,(cx+1)*CELL);bottom=min(y0+oy+oh,(cy+1)*CELL)
                            rectangle=(left-cx*CELL,top-cy*CELL,right-left,bottom-top)
                            if room<0 or room>=len(rooms) or rooms[room]!=(name,level,[rectangle]):
                                raise RuntimeError(f'Incorrect room definition at {(x,y,z)}')
                            metadata[key]=room
    differences=[k for k in expected.keys()|actual.keys() if expected.get(k)!=actual.get(k)]
    if differences:raise RuntimeError(f'Applied site differs at {len(differences)} squares: {differences[:6]}')
    return {'cells_read':cells,'squares_matched':len(actual),'tile_stacks_exact':True,
            'room_definitions_matched':True,'gameplay_tested':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--map-dir',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    result={name:audit(build(),args.map_dir) for name,build in
            [('church',church),('kirkman',kirkman),('mcready',mcready),('alamo',alamo),('snyder',snyder),('fairgrounds',fairgrounds)]}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
