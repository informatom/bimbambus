"""Check how complete OSM's S-Bahn route relations are inside Vienna: their stops in the city,
and with a third argument, gaps in the Stammstrecke and S7 relations near Wien Mitte.

    python3 -I scripts/tools/sbahn_probe.py assets/osm/2026-12-01/sbahn.json assets/osm/2026-12-01/boundary.json [gaps]"""
import json
import sys

from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import polygonize, unary_union

d = json.load(open(sys.argv[1]))
b = json.load(open(sys.argv[2]))
tr = Transformer.from_crs(4326, "+proj=tmerc +lat_0=0 +lon_0=11.25 +k=1 +ellps=WGS84 +units=m", always_xy=True)
segs = []
for e in b['elements']:
    for m in e.get('members', []):
        if m['type'] == 'way' and m.get('role') in ('outer', ''):
            segs.append(LineString([tr.transform(p['lon'], p['lat']) for p in m['geometry']]))
city = unary_union(list(polygonize(unary_union(segs))))
ways = {e['id']: e for e in d['elements'] if e['type'] == 'way'}
nodes = {e['id']: e for e in d['elements'] if e['type'] == 'node'}
rels = [e for e in d['elements'] if e['type'] == 'relation']
for r in sorted(rels, key=lambda r: r['tags'].get('ref', '')):
    t = r['tags']
    mw = [m for m in r['members'] if m['type'] == 'way' and m['role'] == '']
    tun = inlen = gaps = 0
    prev = None
    for m in mw:
        w = ways.get(m['ref'])
        if not w:
            gaps += 1
            continue
        ls = LineString([tr.transform(p['lon'], p['lat']) for p in w['geometry']])
        if prev is not None:
            ends = [Point(ls.coords[0]), Point(ls.coords[-1])]
            pe = [Point(prev.coords[0]), Point(prev.coords[-1])]
            if min(a.distance(c) for a in ends for c in pe) > 1:
                gaps += 1
        prev = ls
        part = ls.intersection(city)
        inlen += part.length
        if w['tags'].get('tunnel') == 'yes':
            tun += part.length
    stops = [m for m in r['members'] if m['type'] == 'node' and m['role'].startswith('stop')]
    sin = []
    for m in stops:
        n = nodes.get(m['ref'])
        if n and city.contains(Point(tr.transform(n['lon'], n['lat']))):
            sin.append(n.get('tags', {}).get('name', '?'))
    print(f"{t.get('ref'):4} {t.get('name')[:48]:48} ways={len(mw):4} gaps={gaps:2} "
          f"city={inlen / 1000:5.1f}km tunnel={tun / 1000:4.1f}km stops={len(sin):2} "
          f"ptv={t.get('public_transport:version', '-')}")
    print('      ', ' | '.join(sin))

# --- route near the Stammstrecke's central stations, and chain gaps
if len(sys.argv) > 3:
    probes = {'Wien Mitte': (16.3851, 48.2066), 'Rennweg': (16.3880, 48.1960),
              'Quartier Belvedere': (16.3795, 48.1903)}
    for r in rels:
        if r['tags'].get('ref') not in ('S', 'S7'):
            continue
        geo = []
        prev = None
        for m in r['members']:
            if m['type'] != 'way' or m['role'] != '':
                continue
            w = ways[m['ref']]
            ls = LineString([tr.transform(p['lon'], p['lat']) for p in w['geometry']])
            if prev is not None:
                g = min(Point(a).distance(Point(c)) for a in (ls.coords[0], ls.coords[-1])
                        for c in (prev.coords[0], prev.coords[-1]))
                if g > 1:
                    lon, lat = w['geometry'][0]['lon'], w['geometry'][0]['lat']
                    print('  gap', round(g), 'm before way', w['id'], w['tags'].get('name'), lat, lon)
            prev = ls
            geo.append(ls)
        u = unary_union(geo)
        print(r['tags']['name'], {k: round(u.distance(Point(tr.transform(*v)))) for k, v in probes.items()})
    names = sorted({n.get('tags', {}).get('name', '') for n in nodes.values()})
    print([x for x in names if any(s in x for s in ('Mitte', 'Rennweg', 'Belvedere'))])
