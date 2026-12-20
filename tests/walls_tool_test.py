"""Checks tools/walls_from_paint.py on synthetic painted images (orange no-go fill + red wall lines), full size and scaled down."""
import subprocess, json, sys
ok = True
for f in ('synth_edges.png', 'synth_edges_small.jpg'):
    out = subprocess.run(['python3', 'tools/walls_from_paint.py', '/workspace/v1191/paint/' + f, 'MAP-BLDG-05', '--json', '/tmp/wt.json', '--overlay', '/tmp/wt.png'], capture_output=True, text=True, cwd='/workspace/.mp-next')
    d = json.load(open('/tmp/wt.json'))
    walls = {tuple(w) for w in d['walls']}; edges = {frozenset(map(tuple, e)) for e in d['wallEdges']}
    c1 = {(3, 3), (4, 3), (3, 4)} <= walls
    c2 = frozenset(((12, 8), (13, 8))) in edges and frozenset(((16, 12), (16, 13))) in edges
    c3 = (12, 8) not in walls and (13, 8) not in walls and (16, 12) not in walls
    print(('PASS ' if c1 and c2 and c3 else 'FAIL ') + f"{f}: orange hexes blocked {c1}, red lines become blocked edges {c2}, hexes beside a line stay standable {c3} ({len(walls)} blocked hexes, {len(edges)} edges)")
    ok &= c1 and c2 and c3
sys.exit(0 if ok else 1)
