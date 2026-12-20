#!/usr/bin/env python3
"""v1.8: load every Basic map from maps/maps_catalog.csv into the site.
- copies maps/images/<id>_v1.jpg -> img/maps/<id>.jpg (1920x1080, the hexgrid.py layout: radius 40, pointy-top, odd rows shifted)
- checks the printed hex grid lines up with the site's grid (edge darkness vs a half-hex-shifted grid)
- marks hexes that look like water or a dark pit/void (start positions avoid them; NOT walls: the site has no walls yet)
- picks sensible start hexes (heroes west, creatures east) per map
- writes js/maps.js  (window.MAPS_CATALOG). The 3 v1.0 maps keep their ids and images (same pictures as MAP-CAVE-03/-01, MAP-RIVR-01).
usage: python3 tools/build_maps.py [maps_dir]"""
import csv, json, math, os, sys
from PIL import Image, ImageStat
SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MD = sys.argv[1] if len(sys.argv) > 1 else '/workspace/adventures-inc/maps'
R = 40; HW = math.sqrt(3) * R; HH = 1.5 * R; W, H = 1920, 1080
LEGACY = {'MAP-CAVE-03': ('goblin-lair', 'Goblin Lair'), 'MAP-CAVE-01': ('mushroom-cavern', 'Mushroom Cavern'), 'MAP-RIVR-01': ('forest-river', 'Forest River Crossing')}
# hand-checked start zones where the default west/east zones would put tokens in water (cols, rows)
ZONES = {'MAP-SEWR-01': (((5, 11), (12, 14)), ((15, 21), (2, 4))), 'MAP-CAVE-04': (((19, 23), (11, 15)), ((18, 22), (2, 7)))}
ENV_ORDER = ['Cave', 'Buildings', 'City', 'Sewer', 'Mountain', 'River', 'Coast']
def hexpx(c, r): return c * HW + (HW / 2 if r & 1 else 0), r * HH
def inmap(c, r): x, y = hexpx(c, r); return r >= 1 and y <= H - 20 and 20 <= x <= W - 20
CELLS = [(c, r) for r in range(0, 19) for c in range(0, 29) if inmap(c, r)]
def edge_score(g, dx):
    s = n = 0
    for (c, r) in CELLS[::3]:
        x, y = hexpx(c, r); x += dx
        for i in range(6):
            a = math.radians(60 * i - 30); b = math.radians(60 * i + 30)
            for t in (0.3, 0.5, 0.7):
                px = x + R * ((1 - t) * math.cos(a) + t * math.cos(b)); py = y + R * ((1 - t) * math.sin(a) + t * math.sin(b))
                if 0 <= px < W and 0 <= py < H: s += g.getpixel((int(px), int(py))); n += 1
    return s / max(1, n)
def classify(im):
    bad = {}
    for (c, r) in CELLS:
        x, y = hexpx(c, r); box = (int(x - 18), int(y - 18), int(x + 18), int(y + 18))
        st = ImageStat.Stat(im.crop(box)); rr, gg, bb = st.mean; lum = 0.3 * rr + 0.59 * gg + 0.11 * bb
        if lum < 32: bad[f'{c},{r}'] = 'dark'
        elif bb > rr + 18 and bb >= gg - 4: bad[f'{c},{r}'] = 'water'
    return bad
def hdist(a, b):
    def cube(c, r): x = c - (r - (r & 1)) // 2; return x, -x - r, r
    A, B = cube(*a), cube(*b); return max(abs(A[i] - B[i]) for i in range(3))
def pick(bad, zone, prefer_x, n):
    (c0, c1), (r0, r1) = zone
    ctr = ((c0 + c1) / 2, (r0 + r1) / 2)
    good = [p for p in CELLS if f'{p[0]},{p[1]}' not in bad]
    # neighbours of good cells that are also good (avoid single islands)
    gs = set(good); good = [p for p in good if sum((q in gs) for q in [(p[0]+1,p[1]),(p[0]-1,p[1]),(p[0],p[1]+1),(p[0],p[1]-1)]) >= 2]
    inzone = [p for p in good if c0 <= p[0] <= c1 and r0 <= p[1] <= r1]
    rest = sorted([p for p in good if p not in inzone], key=lambda p: (abs(p[0] - ctr[0]) * 1.0 + abs(p[1] - ctr[1]) * 0.8, abs(p[0] - prefer_x)))
    inzone.sort(key=lambda p: abs(p[0] - ctr[0]) * 0.6 + abs(p[1] - ctr[1]))
    out = (inzone + rest)[:n]
    return [list(p) for p in out]
rows = list(csv.DictReader(open(os.path.join(MD, 'maps_catalog.csv'))))
out, report = [], []
os.makedirs(os.path.join(SITE, 'img', 'maps'), exist_ok=True)
for row in rows:
    if row.get('type', '').strip().lower() != 'basic': continue
    mid = row['id'].strip(); src = os.path.join(os.path.dirname(MD), row['image_file']) if row['image_file'].startswith('maps/') else os.path.join(MD, row['image_file'])
    if not os.path.exists(src): src = os.path.join(MD, 'images', f'{mid}_v1.jpg')
    if not os.path.exists(src): report.append(f'{mid}: image missing'); continue
    im = Image.open(src).convert('RGB')
    size = im.size
    if size != (W, H): im = im.resize((W, H), Image.LANCZOS)
    legacy = LEGACY.get(mid)
    sid = legacy[0] if legacy else mid
    dst = os.path.join(SITE, 'img', 'maps', sid + '.jpg')
    if not legacy: im.save(dst, quality=80, optimize=True)
    g = im.convert('L')
    on, off = edge_score(g, 0), edge_score(g, HW / 2)
    off2 = edge_score(g, R * 0.5)
    grid_ok = on < min(off, off2) - 2
    bad = classify(im)
    hz, mz = ZONES.get(mid, (((6, 9), (6, 11)), ((16, 19), (4, 13))))
    heroes = pick(bad, hz, 0, 14)
    mons = pick(bad, mz, 27, 18)
    mons = [p for p in mons if all(hdist(p, h) >= 5 for h in heroes)] or mons
    out.append(dict(id=sid, catalogId=mid, name=legacy[1] if legacy else row['name'].strip(), env=row['environment'].strip(), img=f'img/maps/{sid}.jpg',
                    srcSize=list(size), grid=dict(ok=grid_ok, on=round(on, 1), shifted=round(min(off, off2), 1)),
                    avoid=bad, heroStart=heroes, monStart=mons, description=row.get('description', '')))
    report.append(f'{mid:12s} {sid:16s} {row["environment"]:9s} src {size[0]}x{size[1]} grid {"OK " if grid_ok else "?? "} (edge lum {on:.0f} vs shifted {min(off, off2):.0f})  water/dark hexes {len(bad):3d}  starts H{len(heroes)} M{len(mons)}')
out.sort(key=lambda m: (ENV_ORDER.index(m['env']) if m['env'] in ENV_ORDER else 99, m['catalogId']))
with open(os.path.join(SITE, 'js', 'maps.js'), 'w') as f:
    f.write('// GENERATED by tools/build_maps.py from maps/maps_catalog.csv (Basic maps). Do not hand-edit.\n')
    f.write('// avoid = hexes that look like water or a dark pit (start positions skip them; there are no walls/impassable hexes yet, OPEN).\n')
    f.write('window.MAPS_CATALOG = ' + json.dumps(out, separators=(',', ':')) + ';\n')
print('\n'.join(report)); print(len(out), 'Basic maps')
