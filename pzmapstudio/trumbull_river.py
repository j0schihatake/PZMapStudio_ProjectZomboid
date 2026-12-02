"""Terrain for the river omitted by the district-only Trumbull merger.

Uses the original layout script's endpoints and approximate ninety-tile width.
Small bounded bank curves adapt that author plan to native square terrain.
It is not a reconstruction of the original SoD game's complete river network.
"""
from math import sin

ORIGIN_X=27904
WIDTH=7500
WATER='blends_natural_02_0'
BANK='blends_natural_01_64'
BANK_GRASS='blends_natural_01_80'


def column(world_x):
    x=world_x-ORIGIN_X
    if not 0<=x<WIDTH:return None
    centre=round(2500+1100*x/(WIDTH-1)+12*sin(x/180))
    half=round(44+4*sin(x/123))
    return centre-half,centre+half


def terrain(world_x,world_y):
    span=column(world_x)
    if span is None:return None
    lo,hi=span
    if lo<=world_y<=hi:return WATER
    gap=min(abs(world_y-lo),abs(world_y-hi))
    if gap<=2:return BANK
    if gap<=5:return BANK_GRASS
    return None


def plan_records(records):
    """Reject structures before painting; existing paved road stacks stay exact."""
    overrides={};roads=set()
    for x,y,z,room,names in records:
        tile=terrain(x,y)
        if tile is None:continue
        if room!=-1 or z!=0:
            raise ValueError(f'River intersects indoor/upper square {(x,y,z)}')
        if any(n.startswith('floors_exterior_street_01_') for n in names):
            roads.add((x,y));continue
        unknown=[n for n in names if not n.startswith((
            'blends_','floors_exterior_natural_','vegetation_','e_','f_bushes_'))]
        if unknown:raise ValueError(f'River intersects object at {(x,y,z)}: {unknown}')
        if names!=[tile]:overrides[x,y,z]=[tile]
    return overrides,roads
