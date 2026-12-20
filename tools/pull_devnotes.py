#!/usr/bin/env python3
"""Pull all Dev Notes (v1.20.0) from the NEXT worker into the shared playtest folder.

  python3 tools/pull_devnotes.py [--date YYYY-MM-DD] [--url https://adventures-inc-next.scrimpsky-ainc.workers.dev] [--out DIR]

Writes  <out>/<date>.jsonl                 one note per line (all notes on the server)
        <out>/<date>.md                   readable summary grouped by session
        <out>/sessions/<session>.json     session logs (full game log + that session's notes), for Mattrim
        <out>/sessions/<session>.md       readable session log
The dev key is read from DEVNOTES_KEY, or from the dev link in <site>/DEV_LINK.txt (never printed).
<date> defaults to today in America/Chicago; only notes created on that Chicago date go into <date>.jsonl unless --all is given.
"""
import argparse, json, os, sys, urllib.request, urllib.parse
from datetime import datetime
from zoneinfo import ZoneInfo

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHI = ZoneInfo('America/Chicago')

def dev_key():
    k = os.environ.get('DEVNOTES_KEY')
    if k: return k.strip()
    p = os.path.join(SITE, 'DEV_LINK.txt')
    link = open(p).read().strip()
    return urllib.parse.parse_qs(urllib.parse.urlparse(link).query)['dev'][0]

def get(url, key):
    req = urllib.request.Request(url, headers={'X-Dev-Key': key, 'User-Agent': 'adventures-inc-devnotes-pull'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())

def chi_date(note):
    try:
        return datetime.fromisoformat(note['created'].replace('Z', '+00:00')).astimezone(CHI).strftime('%Y-%m-%d')
    except Exception:
        return ''

def note_md(n):
    t = n.get('tags') or {}
    lc = t.get('lastCard') or {}
    head = f"- **{(t.get('time') or n.get('created'))}** · {n.get('source', '')} · {n.get('text', '')}"
    ctx = []
    for k, lab in (('version', 'version'), ('map', 'map'), ('round', 'round'), ('turn', 'turn'), ('hero', 'hero'), ('heroClass', 'class')):
        if t.get(k) not in (None, ''): ctx.append(f"{lab}: {t[k]}")
    if lc: ctx.append(f"last card: {lc.get('name')} ({lc.get('how')})")
    out = [head]
    if ctx: out.append('  - ' + '; '.join(ctx))
    st = t.get('state') or {}
    if st.get('heroes'):
        out.append('  - heroes: ' + ', '.join(f"{h['name']} {h['life']}/{h['max']} @({h['at'][0]},{h['at'][1]})" for h in st['heroes']))
    if st.get('npcs'):
        out.append('  - NPCs: ' + ', '.join(f"{m['name']} {m['life']}/{m['max']} @({m['at'][0]},{m['at'][1]})" for m in st['npcs']))
    for l in (t.get('log') or [])[:5]:
        out.append(f"  - log: {l}")
    return '\n'.join(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='https://adventures-inc-next.scrimpsky-ainc.workers.dev')
    ap.add_argument('--out', default='/home/box/shared/adventures-inc/playtest/devnotes')
    ap.add_argument('--date', default=datetime.now(CHI).strftime('%Y-%m-%d'))
    ap.add_argument('--all', action='store_true', help='put every note in the file, not only the chosen date')
    a = ap.parse_args()
    key = dev_key()
    base = a.url.rstrip('/')
    data = get(base + '/api/devnotes?sessions=1', key)
    notes = data.get('notes', [])
    sel = notes if a.all else [n for n in notes if chi_date(n) == a.date]
    os.makedirs(os.path.join(a.out, 'sessions'), exist_ok=True)
    with open(os.path.join(a.out, a.date + '.jsonl'), 'w') as f:
        for n in sel: f.write(json.dumps(n, ensure_ascii=False) + '\n')
    by = {}
    for n in sel: by.setdefault(n.get('session') or '(no session)', []).append(n)
    md = [f"# Dev Notes {a.date}{' (all dates)' if a.all else ''}", '', f"{len(sel)} note(s) in {len(by)} session(s); {len(notes)} note(s) on the server in total.", '']
    for s, ns in by.items():
        md += [f"## Session {s} ({len(ns)} notes)", ''] + [note_md(n) for n in ns] + ['']
    open(os.path.join(a.out, a.date + '.md'), 'w').write('\n'.join(md))
    ns_written = 0
    for sid in data.get('sessions', []):
        try: s = get(base + '/api/devnotes/session/' + urllib.parse.quote(sid), key).get('session')
        except Exception: continue
        if not s: continue
        json.dump(s, open(os.path.join(a.out, 'sessions', sid + '.json'), 'w'), ensure_ascii=False, indent=1)
        lines = [f"# Session log {sid}", '', f"Exported {s.get('exported', '')} · version {s.get('version', '')} · map {s.get('map', '')}", '', '## Dev notes', '']
        lines += [note_md(n) for n in s.get('notes', [])] or ['(none)']
        lines += ['', '## Game log', ''] + [f"- R{l.get('round')}: {l.get('msg')}" for l in s.get('log', [])]
        open(os.path.join(a.out, 'sessions', sid + '.md'), 'w').write('\n'.join(lines) + '\n')
        ns_written += 1
    print(f"pulled {len(sel)} note(s) -> {os.path.join(a.out, a.date + '.jsonl')} and {a.date}.md; {ns_written} session log(s) -> {os.path.join(a.out, 'sessions')}")

if __name__ == '__main__':
    main()
