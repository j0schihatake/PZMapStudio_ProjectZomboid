#!/usr/bin/env python3
"""Stage the missing Trumbull river without regenerating the map or its rooms."""
from pathlib import Path
from collections import deque
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pzmapstudio.pzlot import CELL,read_cell_records,read_header_full,rewrite_cell
from pzmapstudio.trumbull_river import ORIGIN_X,WIDTH,column,plan_records,WATER


def candidate_cells():
    cells=set()
    for x in range(ORIGIN_X,ORIGIN_X+WIDTH):
        lo,hi=column(x)
        cells.update((x//CELL,y//CELL) for y in range(lo-5,hi+6))
    return sorted(cells)


def road_crossings(roads):
    remaining=set(roads);groups=[]
    while remaining:
        start=remaining.pop();queue=deque([start]);points=[start]
        while queue:
            x,y=queue.popleft()
            for other in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                if other in remaining:
                    remaining.remove(other);queue.append(other);points.append(other)
        groups.append({'squares':len(points),'bounds':[min(x for x,y in points),min(y for x,y in points),
                       max(x for x,y in points)+1,max(y for x,y in points)+1]})
    return groups


def stage(source,out):
    plans={};roads=set();report={'cells_staged':0,'changed_squares':0,'water_squares_added':0,
        'squares_verified':0,'metadata_preserved':True,'gameplay_tested':False,
        'bridge_art_pending':True,'river_extent_matches_original_game':False}
    # Complete preflight before writing the first cell.
    for cx,cy in candidate_cells():
        overrides,crossings=plan_records(read_cell_records(source,cx,cy))
        roads.update(crossings)
        if overrides:plans[cx,cy]=overrides
    for (cx,cy),overrides in plans.items():
        rewrite_cell(source,out,cx,cy,overrides)
        before=read_header_full(source/f'{cx}_{cy}.lotheader')
        after=read_header_full(out/f'{cx}_{cy}.lotheader')
        if before[1:]!=after[1:]:raise RuntimeError('River changed room/building metadata')
        actual={(x,y,z):(room,names) for x,y,z,room,names in read_cell_records(out,cx,cy)}
        for x,y,z,room,names in read_cell_records(source,cx,cy):
            expected=overrides.get((x,y,z),names)
            if actual.pop((x,y,z),None)!=(room,expected):
                raise RuntimeError(f'River readback differs at {(x,y,z)}')
            report['squares_verified']+=1
        if actual:raise RuntimeError('River introduced unexpected squares')
        report['cells_staged']+=1
        report['changed_squares']+=len(overrides)
        report['water_squares_added']+=sum(names==[WATER] for names in overrides.values())
    report['road_crossings_preserved']=road_crossings(roads)
    report['staged_map']=str(out)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--map-dir',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    staged=args.output/'staged/sod2-expansion/Trumbull Valley'
    result=stage(args.map_dir,staged)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
