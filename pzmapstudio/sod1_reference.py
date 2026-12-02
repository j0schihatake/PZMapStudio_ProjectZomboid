"""Read factual home-site layout references from an owned SoD1 level XML.

No meshes, textures, scripts or original XML are exported. Coordinates remain
in metres relative to each home marker; manual PZ designs use native PZ tiles.
"""
import math
import xml.etree.ElementTree as ET
from html import escape

HOME_NAMES={"Church":"Church of the Ascension", "BigJohn":"Kirkman Residence",
            "DanielFarm":"McReady Farmhouse", "Riverside":"Savini Residence",
            "Warehouse":"Snyder Trucking Warehouse", "Alamo":"The Alamo",
            "Rodeo":"Trumbull County Fairgrounds"}


def vector(text, length=3):
    values=tuple(map(float,text.split(',')))
    if len(values)!=length or not all(math.isfinite(v) for v in values):
        raise ValueError("Invalid reference position or rotation")
    return values


def rotated(point, quaternion):
    w,x,y,z=quaternion
    norm=math.sqrt(sum(v*v for v in quaternion))
    if norm==0:raise ValueError("Invalid zero rotation")
    w,x,y,z=(v/norm for v in (w,x,y,z))
    px,py,pz=point
    tx,ty,tz=2*(y*pz-z*py),2*(z*px-x*pz),2*(x*py-y*px)
    return (px+w*tx+y*tz-z*ty,py+w*ty+z*tx-x*tz,pz+w*tz+x*ty-y*tx)


def inspect_level_xml(data):
    entities=list(ET.fromstring(data).iter('Entity'))
    results={}
    for home in entities:
        prop=home.find('Properties')
        if home.get('EntityClass')!='HomeSite' or prop is None:continue
        key=prop.get('esHomeId')
        if key not in HOME_NAMES:continue
        if key in results:raise ValueError(f"Duplicate home marker {key}")
        origin=vector(home.get('Pos',''))
        result={"name":HOME_NAMES[key],"source_home_id":key,
                "world_position_m":origin,"facilities":[],"area_candidates":[],
                "manually_verified_exterior":False}
        for entity in entities:
            if not entity.get('Pos'):continue
            point=vector(entity.get('Pos'))
            relative=tuple(point[i]-origin[i] for i in range(3))
            cls=entity.get('EntityClass');name=entity.get('Name','')
            if cls=='FacilitySocket' and name.casefold().startswith(f'facility_{key}_'.casefold()):
                p=entity.find('Properties')
                if p is None:continue
                result['facilities'].append({"socket":p.get('SocketName'),
                    "type":p.get('esFacilityType'),"built_in":p.get('bBuiltIn')=='1',
                    "indoor":p.get('bIndoor')=='1',"outdoor":p.get('bOutdoor')=='1',
                    "relative_position_m":relative})
            if cls!='AreaShape' or math.hypot(*relative[:2])>65:continue
            architecture_name=any(word in name.casefold() for word in
                ('base','buildinginterior','bulidinginterior','homesite'))
            if entity.get('Layer')!='RTSvolumes' and not architecture_name:continue
            area=entity.find('Area')
            if area is None:continue
            rotation=vector(entity.get('Rotate','1,0,0,0'),4)
            points=[]
            for vertex in area.findall('Points/Point'):
                offset=rotated(vector(vertex.get('Pos','')),rotation)
                points.append(tuple(relative[i]+offset[i] for i in range(3)))
            if points:result['area_candidates'].append({"name":name,"layer":entity.get('Layer'),
                "height_m":float(area.get('Height','0')),"relative_polygon_m":points})
        result['facilities'].sort(key=lambda p:p['socket'] or '')
        results[key]=result
    if not results:raise ValueError('No original SoD1 home markers found')
    return results


def reference_svg(base):
    facilities=base['facilities'];areas=base['area_candidates']
    points=[p['relative_position_m'] for p in facilities]
    points += [v for a in areas for v in a['relative_polygon_m']]
    points += [(0,0,0)]
    lo_x=min(p[0] for p in points)-8;hi_x=max(p[0] for p in points)+12
    lo_y=min(p[1] for p in points)-8;hi_y=max(p[1] for p in points)+8
    scale=min(660/(hi_x-lo_x),610/(hi_y-lo_y))
    def xy(p):return 25+(p[0]-lo_x)*scale,65+(hi_y-p[1])*scale
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="750" viewBox="0 0 900 750">',
           '<rect width="900" height="750" fill="#faf8f2"/>',
           f'<text x="25" y="28" font-size="20">{escape(base["name"])}</text>',
           '<text x="25" y="49" font-size="12">SoD1 level coordinates in metres; area outlines are candidates, not verified room walls.</text>']
    for area in areas:
        coords=' '.join(f'{x:.2f},{y:.2f}' for x,y in map(xy,area['relative_polygon_m']))
        parts.append(f'<polygon points="{coords}" fill="none" stroke="#888" stroke-dasharray="5 4"/>')
    for p in facilities:
        x,y=xy(p['relative_position_m']);colour='#185e35' if p['built_in'] else '#ba651b'
        parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="{colour}"/>')
        parts.append(f'<text x="{x+6:.2f}" y="{y-6:.2f}" font-size="11" fill="{colour}">{escape(p["socket"] or "?")}</text>')
    x,y=xy((0,0,0));parts.append(f'<path d="M{x-5},{y}h10 M{x},{y-5}v10" stroke="black"/>')
    parts.append('<text x="25" y="723" font-size="12">Green: built in. Orange: free socket. Black cross: home marker. North is up.</text></svg>')
    return '\n'.join(parts)
