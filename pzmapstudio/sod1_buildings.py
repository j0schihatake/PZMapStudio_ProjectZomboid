"""Manually authored native-PZ structures shared by the first SoD's home sites.

Kirkman and McReady use the same original house interior footprint. This is
our tile adaptation, not an export of the original game's model or materials.
"""
from .native_roofs import pitched_roof

WOOD='floors_interior_tilesandwood_01_45'


def place_cottage(c,x,y,*,building='main'):
    from knoxbuild.catalog import FURNITURE
    c.floor(x,y+11,8,7,WOOD)
    layout=(("kitchen",0,0,8,7),("hall",8,0,4,7),("bedroom",12,0,9,7),
            ("livingroom",0,7,12,4),("livingroom",12,7,9,4),
            ("livingroom",8,11,13,7))
    for name,dx,dy,w,h in layout:
        c.floor(x+dx,y+dy,w,h,WOOD)
        c.room(name,x+dx,y+dy,w,h,building=building)
    for name,dx,dy,w,h in layout:c.walls(x+dx,y+dy,w,h)
    for dx,dy,axis in ((8,3,'W'),(12,3,'W'),(10,7,'N'),(16,7,'N'),
                       (12,9,'W'),(10,11,'N'),(16,11,'N'),(15,18,'N')):
        c.opening(x+dx,y+dy,0,f"walls_exterior_house_01_{42 if axis=='W' else 43}",
                  f"fixtures_doors_01_{0 if axis=='W' else 1}")
    for dx,dy,axis in ((0,3,'W'),(0,10,'W'),(21,3,'W'),(21,9,'W'),
                       (21,16,'W'),(3,0,'N'),(15,0,'N'),(3,11,'N')):
        c.opening(x+dx,y+dy,0,f"walls_exterior_house_01_{40 if axis=='W' else 41}",
                  f"fixtures_windows_01_{0 if axis=='W' else 1}")
    for role,dx,dy in (('stove',2,1),('fridge',6,1),('kitchen_sink',4,1),
                       ('bed',13,1),('bed',17,1),('wardrobe',19,5),
                       ('sofa',1,8),('coffee_table',4,9),('radio',17,16)):
        c.piece(FURNITURE,role,x+dx,y+dy)
    pitched_roof(c,x,y,21,11,kind='Peak30Quad')
    pitched_roof(c,x+8,y+11,13,7,kind='Peak30Quad')
    c.floor(x,y+11,8,7,'roofs_01_54',z=1)
    for dx in (0,7):c.add(x+dx,y+17,0,'walls_exterior_house_01_35')
