"""Compare the U-Bahn shapes in GTFS and check the U4 stops.

Run from the project folder: python3 -I scripts/check_subway_shapes.py
"""
import csv,collections,math,json,sys
from pyproj import Transformer
from shapely.geometry import LineString
T=Transformer.from_crs(4326,"+proj=tmerc +lat_0=0 +lon_0=11.25 +k=1 +ellps=WGS84 +units=m",always_xy=True)
o=lambda f:csv.DictReader(open('assets/gtfs/'+f,encoding='utf-8-sig',newline=''))
R={r['route_id']:r for r in o('routes.txt') if r['route_type']=='1'}
print('colours',sorted({(r['route_short_name'],r['route_color'],r['route_text_color']) for r in R.values()}))
D='20261110'; import datetime
wd=datetime.date(2026,11,10).strftime('%A').lower()
act={c['service_id'] for c in o('calendar.txt') if c[wd]=='1' and c['start_date']<=D<=c['end_date']}
for c in o('calendar_dates.txt'):
    if c['date']==D: (act.add if c['exception_type']=='1' else act.discard)(c['service_id'])
cnt=collections.defaultdict(collections.Counter); ex={}
for t in o('trips.txt'):
    if t['route_id'] in R and t['service_id'] in act:
        l=R[t['route_id']]['route_short_name']; cnt[l][(t['direction_id'],t['shape_id'],t['trip_headsign'])]+=1; ex.setdefault(t['shape_id'],t['trip_id'])
need={k[1] for c in cnt.values() for k in c}
P=collections.defaultdict(list)
for s in o('shapes.txt'):
    if s['shape_id'] in need: P[s['shape_id']].append((int(s['shape_pt_sequence']),float(s['shape_pt_lon']),float(s['shape_pt_lat'])))
G={}
for k,v in P.items():
    v.sort(); G[k]=LineString([T.transform(a,b) for _,a,b in v])
for l in sorted(cnt):
    print('==',l)
    for (d,s,h),n in cnt[l].most_common(8):
        g=G[s]; c=list(g.coords); seg=[math.dist(a,b) for a,b in zip(c,c[1:])]
        gs=LineString([g.interpolate(i*100) for i in range(int(g.length//100)+1)]); q=list(gs.coords)
        h_=[math.atan2(b[1]-a[1],b[0]-a[0]) for a,b in zip(q,q[1:])]
        turn=sum(abs((b-a+math.pi)%(2*math.pi)-math.pi) for a,b in zip(h_,h_[1:]))
        print(n,'dir',d,s,h,f'len {g.length:.0f} m, pts {len(c)}, median/max seg {sorted(seg)[len(seg)//2]:.0f}/{max(seg):.0f} m, sinuosity {g.length/math.dist(c[0],c[-1]):.2f}, turning {math.degrees(turn):.0f} deg')
tops={}
for l in cnt:
    for d in '01':
        x=[(n,s) for (dd,s,h),n in cnt[l].items() if dd==d]
        if x: tops[l,d]=max(x)[1]
a,b=G[tops['U4','0']],G[tops['U4','1']]
print('U4 directions: hausdorff m',round(a.hausdorff_distance(b),1))
off=sorted(a.interpolate(i*50).distance(b) for i in range(int(a.length//50))); print('offset between directions median/p95/max',[round(off[int(len(off)*p)],1) for p in (.5,.95)],round(off[-1],1))
tr={ex[tops['U4','0']]:0}
st=[]
for r in o('stop_times.txt'):
    if r['trip_id'] in tr: st.append((int(r['stop_sequence']),r['stop_id']))
S={s['stop_id']:s for s in o('stops.txt')}
for q,i in sorted(st):
    from shapely.geometry import Point
    s=S[i]; p=Point(T.transform(float(s['stop_lon']),float(s['stop_lat']))); print(q,i,s['stop_name'],'off shape %.1f m at %.0f'%(p.distance(a),a.project(p)))
