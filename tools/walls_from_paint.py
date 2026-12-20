#!/usr/bin/env python3
"""Turn a map image the user painted in MS Paint into invisible walls (v1.19.1 wall model).

  python3 tools/walls_from_paint.py PAINTED_IMAGE MAP_ID [--write] [--overlay OUT.png] [--starts keep|move] ...

Paint legend (user, 12/12):
  RED lines    = thin wall LINES (edges between hexes), not filled areas.
  ORANGE fill  = no-go areas.
Rules:
  (a) a hex is blocked (no-go) if its centre pixel, or a majority (--fill, default 0.5) of its area, is orange;
  (b) movement between two adjacent hexes is blocked if the straight segment between their centres crosses a red line
      (sampled along the segment and widened by --widen px, default 3, so anti-aliasing / small gaps do not break it);
  (c) a hex that a red line only clips is NOT blocked: tokens may stand there, against the wall, but cannot cross it.
Output data (stored on the map, base grid): map.walls = blocked hexes [[c,r],...];
  map.wallEdges = blocked edges [[[c1,r1],[c2,r2]],...]. Walls are never drawn.

The painted image may be smaller than 1920x1080 (e.g. 1090x613): colour masks are scaled to the map's srcSize
(nearest neighbour) before the hex math, so coordinates always match the game.

Grid: the same hex grid the game uses. Pointy-top, radius CONFIG.grid.hexRadius (40 px on the 1920x1080 art, or
CONFIG.mapGrids[id].hexRadius if set), odd rows shifted right by half a hex, centre of (c,r) at
(c*sqrt(3)*R + (r odd ? sqrt(3)*R/2 : 0), r*1.5*R); on the map when r >= 1 and the centre is >= min(20, R/2) px inside
the edges (app.js inBounds). (maps.js "grid": {"on","shifted"} are build-time alignment scores, not geometry.)

Start hexes: any heroStart / monStart on a blocked hex is reported; --starts move relocates it to the nearest open hex.
Connectivity of the walkable region is reported (isolated pockets).
--overlay writes a debug PNG: hex grid, blocked hexes (orange), blocked edges (red bars), start hexes.
--write stores walls / wallEdges (and moved starts) in js/maps.js for that map.
"""
import argparse, json, math, os, re, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def load_maps():
    s = open(os.path.join(ROOT, 'js', 'maps.js'), encoding='utf-8').read()
    a, b = s.index('['), s.rindex(']')
    return s, a, b, json.loads(s[a:b + 1])

def grid_radius(map_id, catalog_id):
    cfg = open(os.path.join(ROOT, 'js', 'config.js'), encoding='utf-8').read()
    m = re.search(r'grid:\s*\{\s*imgW:\s*(\d+),\s*imgH:\s*(\d+),\s*hexRadius:\s*([\d.]+)', cfg)
    W, H, R = (int(m.group(1)), int(m.group(2)), float(m.group(3))) if m else (1920, 1080, 40.0)
    mg = re.search(r'mapGrids:\s*\{(.*?)\}', cfg, re.S)
    if mg:
        for key in (map_id, catalog_id):
            o = re.search(r"['\"]%s['\"]\s*:\s*\{\s*hexRadius:\s*([\d.]+)" % re.escape(key), mg.group(1))
            if o: R = float(o.group(1))
    return W, H, R

def hex_owner(W, H, R):
    ys, xs = np.mgrid[0:H, 0:W]
    x = xs.astype(float); y = ys.astype(float)
    q = (math.sqrt(3) / 3 * x - y / 3) / R; rr = (2 / 3 * y) / R
    cx, cz = q, rr; cy = -cx - cz
    rx, ry, rz = np.round(cx), np.round(cy), np.round(cz)
    dx, dy, dz = np.abs(rx - cx), np.abs(ry - cy), np.abs(rz - cz)
    cx1 = (dx > dy) & (dx > dz); cz1 = (~cx1) & (dy > dz)
    rx = np.where(cx1, -ry - rz, rx); rz = np.where(cz1, -rx - ry, rz)
    c = rx + (rz - np.mod(rz, 2)) / 2
    return c.astype(int), rz.astype(int)

def hex_px(c, r, R):
    w = math.sqrt(3) * R
    return c * w + (w / 2 if r & 1 else 0), r * 1.5 * R

def in_bounds(c, r, W, H, R):
    x, y = hex_px(c, r, R); m = min(20, R / 2)
    return r >= 1 and y <= H - m and x >= m and x <= W - m

def neighbours(c, r):
    d = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1)] if r & 1 else [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, -1)]
    return [(c + a, r + b) for a, b in d]

def hex_dist(a, b):
    ax = a[0] - (a[1] - (a[1] & 1)) / 2; bx = b[0] - (b[1] - (b[1] & 1)) / 2
    return int(max(abs(ax - bx), abs(a[1] - b[1]), abs(-ax - a[1] + bx + b[1])))

def masks(im):
    a = np.asarray(im.convert('RGB')).astype(int)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    red = (R >= 150) & (G <= 100) & (B <= 110) & (R - np.maximum(G, B) >= 80) & (G - B <= 40) & (B - G <= 60) & (R - G >= 110)
    orange = (R >= 180) & (G >= 60) & (G <= 190) & (B <= 100) & (R - G >= 50) & (G - B >= 30)
    return red, orange

def scale_mask(m, W, H):
    if m.shape == (H, W): return m
    return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((W, H), Image.NEAREST)) > 127

def dilate(m, rad):
    if rad <= 0: return m
    out = m.copy()
    Hh, Ww = m.shape
    for dy in range(-rad, rad + 1):
        for dx in range(-rad, rad + 1):
            if dx * dx + dy * dy > rad * rad + 1: continue
            ys0, ys1 = max(0, dy), min(Hh, Hh + dy); xs0, xs1 = max(0, dx), min(Ww, Ww + dx)
            out[ys0:ys1, xs0:xs1] |= m[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
    return out

def seg_hits(mask, p, q, step=0.5, trim=0.12):
    (x0, y0), (x1, y1) = p, q
    L = math.hypot(x1 - x0, y1 - y0); n = max(2, int(L / step))
    H, W = mask.shape
    for i in range(n + 1):
        t = i / n
        if t < trim or t > 1 - trim: continue   # ignore the very ends (a line merely touching a centre)
        x = int(round(x0 + (x1 - x0) * t)); y = int(round(y0 + (y1 - y0) * t))
        if 0 <= x < W and 0 <= y < H and mask[y, x]: return True
    return False

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('image'); ap.add_argument('map_id')
    ap.add_argument('--fill', type=float, default=0.5, help='orange fraction of a hex that blocks it (default 0.5; the centre pixel also blocks)')
    ap.add_argument('--widen', type=int, default=3, help='px to widen red lines when testing edge crossings (default 3)')
    ap.add_argument('--overlay', default=None)
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--starts', choices=['keep', 'move'], default='keep')
    ap.add_argument('--json', default=None)
    a = ap.parse_args()

    src, ja, jb, maps = load_maps()
    mp = next((m for m in maps if a.map_id in (m['id'], m.get('catalogId'))), None)
    if not mp: sys.exit(f'unknown map id {a.map_id}')
    W, H, R = grid_radius(mp['id'], mp.get('catalogId', ''))
    im = Image.open(a.image)
    note = '' if im.size == (W, H) else f'image is {im.size[0]}x{im.size[1]}, scaled to {W}x{H}'
    red0, orange0 = masks(im)
    red = scale_mask(red0, W, H); orange = scale_mask(orange0, W, H)
    redw = dilate(red, a.widen)
    base = im.convert('RGB').resize((W, H), Image.LANCZOS)

    hc, hr = hex_owner(W, H, R)
    hexes = [(c, r) for r in range(0, int(H / (1.5 * R)) + 2) for c in range(0, int(W / (math.sqrt(3) * R)) + 2) if in_bounds(c, r, W, H, R)]
    hset = set(hexes)
    key = (hc + 50) * 1000 + (hr + 50)
    tot = np.bincount(key.ravel(), minlength=1000 * 1000)
    org = np.bincount(key.ravel(), weights=orange.ravel().astype(float), minlength=1000 * 1000)
    blocked = []
    frac = {}
    for c, r in hexes:
        k = (c + 50) * 1000 + (r + 50)
        f = org[k] / tot[k] if tot[k] else 0
        frac[(c, r)] = f
        x, y = hex_px(c, r, R); xi, yi = int(round(x)), int(round(y))
        centre = 0 <= xi < W and 0 <= yi < H and orange[yi, xi]
        if centre or f > a.fill: blocked.append([c, r])
    bset = {tuple(b) for b in blocked}

    edges = []
    for c, r in hexes:
        if (c, r) in bset: continue
        for n in neighbours(c, r):
            if n not in hset or n in bset or n < (c, r): continue
            if seg_hits(redw, hex_px(c, r, R), hex_px(*n, R)):
                edges.append([[c, r], list(n)])
    eset = {frozenset((tuple(e[0]), tuple(e[1]))) for e in edges}

    # connectivity of walkable hexes
    walk = [h for h in hexes if h not in bset]
    seen, comps = set(), []
    for h in walk:
        if h in seen: continue
        stack, comp = [h], []
        seen.add(h)
        while stack:
            u = stack.pop(); comp.append(u)
            for n in neighbours(*u):
                if n in hset and n not in bset and n not in seen and frozenset((u, n)) not in eset:
                    seen.add(n); stack.append(n)
        comps.append(comp)
    comps.sort(key=len, reverse=True)

    # starts
    report = []
    starts = {n: [list(s) for s in (mp.get(n) or [])] for n in ('heroStart', 'monStart')}
    allstart = {tuple(s) for n in starts for s in starts[n]}
    for n in ('heroStart', 'monStart'):
        new = []
        for s in starts[n]:
            t = tuple(s)
            if t in bset or t not in hset:
                if a.starts == 'move':
                    best = None
                    for h in walk:
                        if h in allstart: continue
                        d = hex_dist(t, h)
                        if best is None or d < best[0]: best = (d, h)
                    if best:
                        report.append(f'{n} {list(t)} is blocked -> moved to {list(best[1])}'); allstart.add(best[1]); new.append(list(best[1])); continue
                report.append(f'{n} {list(t)} is on a blocked hex')
            new.append(list(t))
        starts[n] = new
    comp_of = {}
    for i, comp in enumerate(comps):
        for h in comp: comp_of[h] = i
    start_comps = sorted({comp_of.get(tuple(s)) for n in starts for s in starts[n]} - {None})

    # overlay
    out = a.overlay or os.path.splitext(a.image)[0] + f'-walls-{mp["id"]}.png'
    ov = base.copy(); d = ImageDraw.Draw(ov, 'RGBA')
    try: font = ImageFont.truetype('DejaVuSans.ttf', 11)
    except Exception: font = ImageFont.load_default()
    for c, r in hexes:
        x, y = hex_px(c, r, R)
        pts = [(x + (R - 1) * math.cos(math.radians(60 * i - 30)), y + (R - 1) * math.sin(math.radians(60 * i - 30))) for i in range(6)]
        if (c, r) in bset: d.polygon(pts, fill=(255, 140, 0, 120))
        elif len(comps) > 1 and comp_of.get((c, r), 0) != 0: d.polygon(pts, fill=(80, 80, 255, 90))
        d.polygon(pts, outline=(0, 255, 255, 150))
        d.text((x - 11, y - 6), f'{c},{r}', fill=(255, 255, 255, 230), font=font)
    for e in edges:
        (x0, y0), (x1, y1) = hex_px(*e[0], R), hex_px(*e[1], R)
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        dx, dy = x1 - x0, y1 - y0; L = math.hypot(dx, dy); px, py = -dy / L, dx / L
        d.line([(mx - px * R * 0.5, my - py * R * 0.5), (mx + px * R * 0.5, my + py * R * 0.5)], fill=(255, 0, 0, 255), width=6)
    for s in starts['heroStart']:
        x, y = hex_px(*s, R); d.ellipse([x - 10, y - 10, x + 10, y + 10], outline=(0, 255, 0, 255), width=4)
    for s in starts['monStart']:
        x, y = hex_px(*s, R); d.ellipse([x - 10, y - 10, x + 10, y + 10], outline=(255, 0, 255, 255), width=4)
    d.rectangle([0, 0, 1180, 22], fill=(0, 0, 0, 180))
    d.text((6, 4), f'{mp["id"]} {mp.get("name","")}: {len(blocked)} blocked hexes (orange), {len(edges)} blocked edges (red bars), '
           f'{len(comps)} walkable region(s); green = hero start, magenta = NPC start, blue = pocket outside the main region', fill=(255, 255, 255, 255), font=font)
    ov.save(out)

    print(f'map {mp["id"]} ({mp.get("name","")}), grid radius {R}, {len(hexes)} hexes on the map' + (f'; {note}' if note else ''))
    print(f'red px {int(red.sum())}, orange px {int(orange.sum())}')
    print(f'blocked hexes: {len(blocked)}; blocked edges: {len(edges)}')
    print('walls =', json.dumps(sorted(blocked, key=lambda h: (h[1], h[0]))))
    print('wallEdges =', json.dumps(edges))
    print(f'walkable hexes: {len(walk)}; connected regions: {len(comps)}; sizes: {[len(c) for c in comps]}')
    for i, comp in enumerate(comps[1:], 1):
        print(f'  pocket {i}: {len(comp)} hexes, e.g. {sorted(comp)[:8]}')
    print('start hex regions:', start_comps)
    for line in report: print('start:', line)
    if not report: print('start hexes: none on a blocked hex')
    print('overlay:', out)

    if a.json:
        json.dump({'map': mp['id'], 'walls': blocked, 'wallEdges': edges, 'regions': [[list(h) for h in c] for c in comps], 'starts': starts, 'report': report}, open(a.json, 'w'), indent=1)
    if a.write:
        mp['walls'] = sorted(blocked, key=lambda h: (h[1], h[0])); mp['wallEdges'] = edges
        if a.starts == 'move':
            for n in starts: mp[n] = starts[n]
        open(os.path.join(ROOT, 'js', 'maps.js'), 'w', encoding='utf-8').write(src[:ja] + json.dumps(maps, ensure_ascii=False, separators=(',', ':')) + src[jb + 1:])
        print('written to js/maps.js')

if __name__ == '__main__':
    main()
