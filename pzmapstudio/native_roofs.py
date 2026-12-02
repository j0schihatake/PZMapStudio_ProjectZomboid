"""Bounded 30-degree roofs using native WorldEd shapes and tile conventions.

A full pitch requires an odd cross-section no wider than eleven squares.
Reject unsupported dimensions instead of silently truncating the roof or adding
an enormous flat band. Tile indices follow PZMappingTools BuildingTiles.txt.
"""


def pitched_roof(canvas, x, y, width, height, *, z=1, kind="Peak30NS"):
    from knoxbuild.buildroofs import roof_squares

    if kind not in ("Peak30NS", "Peak30WE", "Peak30Quad"):
        raise ValueError("Unsupported full-pitch roof type")
    across = width if kind == "Peak30NS" else height if kind == "Peak30WE" else min(width,height)
    if across % 2 != 1 or not 1 <= across <= 11:
        raise ValueError("Full-pitch roof cross-section must be odd and at most eleven")
    # Validate cap squares too before mutating the canvas.
    canvas._rectangle(x,y,width+1,height+1,z)
    slopes, caps = {}, {}
    for i in range(1,7):
        for name,index in (("Slope30S",i-1),("Slope30E",14-i),
                           ("Slope30W",15+i),("Slope30N",30-i),
                           ("Peak30NS",95+i),("Peak30WE",110-i),
                           ("Peak30Quad",111+i),("OuterSlope30SE",63+i),
                           ("OuterSlope30NE",78-i),("OuterSlope30NW",94-i),
                           ("OuterSlope30SW",79+i)):
            slopes[f"{name}{i}"]=f"roofs_30_02_{index}"
        for name,index in (("CapSlope30RiseE",i-1),("CapSlope30FallE",14-i),
                           ("CapSlope30RiseS",15+i),("CapSlope30FallS",30-i),
                           ("CapPeak30E",31+i),("CapPeak30S",39+i)):
            caps[f"{name}{i}"]=f"walls_exterior_roofs_30_03_{index}"
    shape=dict(x=x,y=y,width=width,height=height,RoofType=kind,
               cappedN="true",cappedS="true",cappedW="true",cappedE="true")
    entries={1:caps,2:slopes}
    tiles=roof_squares(lambda n: entries[int(n)],{"RoofCap":1,"RoofSlope":2},shape)
    # Invisible lower ceiling is needed by the game. Every square additionally
    # receives the full-pitch surface; no tiles are put one floor higher.
    canvas.floor(x,y,width,height,"roofs_01_54",z=z)
    for (xx,yy),stack in tiles.items():
        canvas.add(xx,yy,z,*stack)
