#!/usr/bin/env python3
"""Rebuild js/data.js and img/cards/*.jpg from the shared team files. Safe to re-run any time.

Picks up every  cards/<style>_deck.xlsx  (skips *_v0.x backups and the superseded fighter_deck.xlsx)
and its rendered art in  cards/out/<style>/<CardID>.png  (plus optional <ClassID>b.png alt look).
A deck is "complete" when every card ID has a rendered PNG. Cards with no PNG yet get a TEXT-ONLY
fallback card (name, type, level, rules text from the sheet) so the deck is still playable; re-run this
script after Angela renders the art and the real PNGs replace the fallbacks automatically.

Usage (from the site folder):  python3 tools/build_data.py [--shared /home/box/shared/adventures-inc]
"""
import argparse, glob, json, os, re, sys
import openpyxl
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument('--shared', default='/home/box/shared/adventures-inc')
ap.add_argument('--stats', default='/workspace/Adventure_Inc_Core_Stats.xlsx')
ap.add_argument('--npc', default=None, help='NPC deck xlsx (default <shared>/adventure/npc_deck.xlsx)')
args = ap.parse_args()
SH = args.shared
SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(SITE, 'img', 'cards')
os.makedirs(IMG, exist_ok=True)
SKIP = re.compile(r'(_v\d+(\.\d+)*\.xlsx$)|(^fighter_deck\.xlsx$)')

FONT_DIR = '/usr/share/fonts/truetype/dejavu/'
def _font(name, size):
    try: return ImageFont.truetype(FONT_DIR + name, size)
    except Exception: return ImageFont.load_default()
TYPE_COLORS = {'Class': (92, 64, 32), 'Equipment': (70, 84, 96), 'Ability': (54, 92, 60), 'Power-up': (96, 40, 110), 'Spell': (40, 64, 120)}
def _wrap(d, text, font, width):
    out = []
    for para in str(text or '').split('\n'):
        line = ''
        for w in para.split():
            t = (line + ' ' + w).strip()
            if d.textlength(t, font=font) <= width: line = t
            else: out.append(line); line = w
        out.append(line)
    return out
def fallback_card(c, style, dest):
    """Text-only card (art pending) built from the sheet row. 375x525 like the rendered cards."""
    W, H = 375, 525; col = TYPE_COLORS.get(c['type'], (80, 80, 80))
    im = Image.new('RGB', (W, H), (236, 224, 196)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W - 1, H - 1], outline=col, width=10)
    d.rectangle([10, 10, W - 11, 74], fill=col)
    fN = _font('DejaVuSerif-Bold.ttf', 24); fS = _font('DejaVuSans.ttf', 14); fT = _font('DejaVuSerif.ttf', 17); fI = _font('DejaVuSerif-Italic.ttf', 14) if os.path.exists(FONT_DIR + 'DejaVuSerif-Italic.ttf') else fS
    name = str(c['name']); size = 24
    while d.textlength(name, font=fN) > W - 40 and size > 14: size -= 1; fN = _font('DejaVuSerif-Bold.ttf', size)
    d.text((22, 18), name, font=fN, fill=(255, 248, 230))
    d.text((22, 50), f"{c['type']} · Level {c['level']} · {style}", font=fS, fill=(240, 228, 205))
    y = 92
    for ln in _wrap(d, c.get('text'), fT, W - 50):
        d.text((25, y), ln, font=fT, fill=(40, 30, 20)); y += 23
        if y > H - 120: break
    if c.get('stats'):
        y += 8
        for ln in _wrap(d, c['stats'], fS, W - 50)[:3]: d.text((25, y), ln, font=fS, fill=col); y += 19
    fy = H - 92
    for ln in _wrap(d, c.get('flavor'), fI, W - 50)[:2]: d.text((25, fy), ln, font=fI, fill=(110, 90, 60)); fy += 18
    d.rectangle([10, H - 44, W - 11, H - 11], fill=(60, 50, 40))
    d.text((22, H - 37), f"{c['id']}  ·  text card (art pending)", font=fS, fill=(230, 210, 170))
    im.save(dest, quality=85)

def header_map(row):
    return {str(v).strip().lower(): i for i, v in enumerate(row) if v is not None}

decks, report = {}, []
for path in sorted(glob.glob(os.path.join(SH, 'cards', '*_deck.xlsx'))):
    fn = os.path.basename(path)
    if SKIP.search(fn):
        continue
    key = fn[:-len('_deck.xlsx')]
    style = key.capitalize()
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb[f'{style} Deck'] if f'{style} Deck' in wb.sheetnames else wb[wb.sheetnames[1]]
    rows = list(ws.iter_rows(values_only=True))
    version = str(rows[0][0] or '')
    hi = next(i for i, r in enumerate(rows) if r and str(r[0]).strip().lower() == 'card id')
    H = header_map(rows[hi])
    col = lambda r, name: r[H[name]] if name in H and H[name] < len(r) else None
    out_dir = os.path.join(SH, 'cards', 'out', key)
    cards, missing = [], []
    for r in rows[hi + 1:]:
        cid = r[0]
        if not cid or not re.match(r'^[A-Z]{3}-[A-Z]{3}-\d+', str(cid)):
            continue
        cid = str(cid).strip()
        png = os.path.join(out_dir, cid + '.png')
        has = os.path.exists(png)
        ctype = str(col(r, 'card type') or '')
        full = None
        if has:
            im = Image.open(png).convert('RGB')
            im.resize((375, 525), Image.LANCZOS).save(os.path.join(IMG, cid + '.jpg'), quality=82)
            # v1.6: full-size copy (750x1050) of the cards you play from your hand, for the card browser's close-up zoom
            if ctype in ('Power-up', 'Spell'):
                os.makedirs(os.path.join(IMG, 'full'), exist_ok=True)
                im.resize((750, 1050), Image.LANCZOS).save(os.path.join(IMG, 'full', cid + '.jpg'), quality=80)
                full = f'img/cards/full/{cid}.jpg'
        else:
            missing.append(cid)
        school = col(r, 'spell school/element')
        c = dict(id=cid, type=col(r, 'card type'), name=col(r, 'name'), level=int(col(r, 'level') or 1),
                 text=col(r, 'rules text'), flavor=col(r, 'flavor/description'), stats=col(r, 'stats'),
                 img=f'img/cards/{cid}.jpg', hasArt=has)
        if full: c['imgFull'] = full
        if school and str(school).strip().lower() not in ('n/a', 'none', ''): c['school'] = str(school).strip()
        if not has:  # text-only fallback until the real PNG exists (re-run this script to swap it in)
            fallback_card(c, style, os.path.join(IMG, cid + '.jpg'))
        cards.append(c)
        if c['type'] == 'Class':  # alternate looks: <ID>b.png, <ID>c.png ...
            looks = [cid]
            for suf in 'bcd':
                alt = os.path.join(out_dir, cid + suf + '.png')
                if os.path.exists(alt):
                    Image.open(alt).convert('RGB').resize((375, 525), Image.LANCZOS).save(os.path.join(IMG, cid + suf + '.jpg'), quality=82)
                    looks.append(cid + suf)
            c['looks'] = looks
    decks[style] = dict(style=style, file=fn, version=version, complete=not missing and bool(cards), playable=bool(cards), missingArt=missing, cards=cards)
    report.append(f'{style:9s} {len(cards):2d} cards  {version[:40]:40s}  ' + ('COMPLETE' if not missing else f'missing art: {len(missing)} (text-only fallback cards)'))

# ---- creature roster: Core Stats "Level 1/2/3 NPCs" tabs (columns located by header; sheet is never modified) ----
wb = openpyxl.load_workbook(args.stats, data_only=True, read_only=True)
# display-only fixes for obvious typos; `name` keeps the sheet spelling (encounter pools / saves key on it)
DISPLAY_FIX = {'Woodlan Creature': 'Woodland Creature', 'Soldier/Mecernary': 'Soldier/Mercenary'}
mons = []
for lvl in (1, 2, 3):
    tab = f'Level {lvl} NPCs'
    if tab not in wb.sheetnames: continue
    rows = list(wb[tab].iter_rows(values_only=True))
    hdr = [str(h or '').strip().lower() for h in rows[0]]
    col = lambda *names: next((i for i, h in enumerate(hdr) if h in names), None)
    CI = dict(name=col('name'), ep=col('ep'), qty=col('qty'), life=col('life'), speed=col('speed'), tough=col('tough', 'toughness'),
              atk=col('attack', 'atk'), res=col('res', 'resilience'), skill=col('skill'), tactic=col('tactic'), role=col('role'), card=col('card id'))
    for r in rows[1:]:
        if not r or not r[CI['name']]: continue
        nm = str(r[CI['name']]).strip()
        m = dict(name=nm, display=DISPLAY_FIX.get(nm, nm), key=re.sub(r'[^a-z0-9]+', '-', nm.lower()).strip('-'), level=lvl)
        for k in ('ep', 'qty', 'life', 'speed', 'tough', 'atk', 'res', 'skill'):
            v = r[CI[k]]; m[k] = int(v) if isinstance(v, (int, float)) else 0
        if CI['tactic'] is not None and r[CI['tactic']]: m['tactic'] = str(r[CI['tactic']]).strip()
        if CI['role'] is not None and r[CI['role']]: m['role'] = str(r[CI['role']]).strip()
        mons.append(m)

# ---- David's NPC deck: adventure/npc_deck.xlsx + cards/out/npc/NPC-##.png ----
# The NPC deck wins where it disagrees with the Core Stats sheet; every difference is listed in NPC_DIFFS.
npc_path = args.npc or os.path.join(SH, 'adventure', 'npc_deck.xlsx')
npcs, npc_diffs, npc_version, npc_rulings = [], [], '', []
STAT = {'ep': 'ep', 'qty': 'qty', 'life': 'life', 'speed': 'speed', 'toughness': 'tough', 'attack': 'atk', 'resilience': 'res', 'skill': 'skill', 'level': 'level'}
NONE = ('none', '-', 'no', 'n/a', '')
def _int(v, d=None):
    if isinstance(v, (int, float)): return int(v)
    m = re.search(r'-?\d+', str(v or '')); return int(m.group(0)) if m else d
def parse_attack(name, typ, rng, mod, dmg):
    """One attack option from the sheet: kind melee/ranged/spell, range, area, damage or an effect instead of Damage."""
    t = str(typ or '').strip(); tl = t.lower(); rs = str(rng if rng is not None else '').strip().lower()
    melee = tl.startswith('melee')
    spell = 'spell' in tl
    area = 'area' in tl or 'burst' in rs
    rm = re.search(r'range\s*(\d+)', t, re.I)
    if melee: r = 1
    elif isinstance(rng, (int, float)): r = int(rng)
    elif rm: r = int(rm.group(1))
    else: r = _int(rs, 3)
    a = dict(name=str(name).strip(), type=t, kind='melee' if melee and not spell else ('spell' if spell else 'ranged'), melee=melee, spell=spell, range=r,
             atk=_int(mod, 0) if str(mod or '').strip().lower() not in NONE else 0, area=area)
    if 'burst' in rs: a['burst'] = _int(rs, 2)
    ds = str(dmg if dmg is not None else '1').strip()
    if isinstance(dmg, (int, float)): a['dmg'] = int(dmg)
    else:
        a['dmg'] = 0 if 'no damage' in ds.lower() else (_int(ds, 1) if not re.search(r'poison|push', ds, re.I) else 1)
        pm = re.search(r'poisoned\s*(\d+)', ds, re.I); pu = re.search(r'push\s*(\d+)', ds, re.I)
        if pm: a['poison'] = int(pm.group(1))
        if pu: a['push'] = int(pu.group(1))
        a['dmgText'] = ds
    return a
if os.path.exists(npc_path):
    nwb = openpyxl.load_workbook(npc_path, data_only=True, read_only=True)
    nws = nwb['NPC Deck'] if 'NPC Deck' in nwb.sheetnames else nwb[nwb.sheetnames[1]]
    nrows = list(nws.iter_rows(values_only=True))
    npc_version = str(nrows[0][0] or '')
    if 'READ ME' in nwb.sheetnames:
        npc_rulings = [[str(x).strip() for x in r[:2] if x is not None] for r in nwb['READ ME'].iter_rows(values_only=True) if r and r[0]]
    hi = next(i for i, r in enumerate(nrows) if r and str(r[0]).strip().lower() == 'card id')
    H = header_map(nrows[hi]); g = lambda r, k: r[H[k]] if k in H and H[k] < len(r) else None
    out_dir = os.path.join(SH, 'cards', 'out', 'npc')
    by_src = {m['name']: m for m in mons}
    for r in nrows[hi + 1:]:
        cid = g(r, 'card id')
        if not cid or not str(cid).startswith('NPC'): continue
        src = str(g(r, 'source name') or g(r, 'name')).strip()
        atype = str(g(r, 'attack type') or 'Melee')
        rm = re.search(r'range\s*(\d+)', atype, re.I)
        kind = 'spell' if 'spell' in atype.lower() else ('ranged' if rm else 'melee')
        abil = str(g(r, 'ability') or 'none').strip()
        # v1.8: abilities are separated by ';' (v0.2+ sheets); older sheets used ',' or '+'
        parts = [a.strip() for a in re.split(r';' if ';' in abil or ':' in abil else r'[,+/]', abil) if a.strip()] if abil.lower() not in NONE else []
        n = dict(id=cid, name=str(g(r, 'name')).strip(), source=src, creatureType=g(r, 'creature type') or '', level=g(r, 'level') or 1,
                 attackName=g(r, 'attack name') or 'Attack', attackType=atype, attackKind=kind, range=int(rm.group(1)) if rm else 1,
                 attackDamage=_int(g(r, 'attack damage'), 1),
                 abilities=parts, abilityText=abil if abil.lower() not in NONE else '',
                 tactic=str(g(r, 'tactic') or '').strip(), role=str(g(r, 'role') or '').strip(),
                 uses=str(g(r, 'area / uses') or '').strip() if str(g(r, 'area / uses') or '').strip().lower() not in NONE else '',
                 legendary=str(g(r, 'legendary action') or '').strip() if str(g(r, 'legendary action') or '').strip().lower() not in NONE else '',
                 text=g(r, 'rules text') or '', flavor=g(r, 'flavor/description') or '', open=g(r, 'open / rule check') or '', status=g(r, 'status') or '')
        # second attack option: v0.2+ "Attack 2 ..." columns (v0.1.3 used "Ranged Attack ..."). Any of these header spellings work.
        g2 = lambda *ks: next((g(r, k) for k in ks if g(r, k) not in (None, '')), None)
        a2n = g2('attack 2 name', 'ranged attack name', 'second attack name', 'ranged attack')
        if a2n is not None:
            if str(a2n).strip().lower() in NONE:
                n['attack2'] = dict(none=True)
            else:
                a2t = str(g2('attack 2 type', 'ranged attack type', 'second attack type') or 'Ranged (Range 3)')
                n['attack2'] = parse_attack(a2n, a2t, g2('attack 2 range', 'ranged range', 'second attack range'),
                                            g2('attack 2 modifier', 'ranged modifier', 'ranged attack bonus', 'second attack bonus', 'attack 2 bonus'), g2('attack 2 damage'))
                if 'primary' in (str(a2n) + a2t).lower(): n['attack2']['primary'] = True   # casters: the Spell Attack is already their main attack
        for hk_, k in STAT.items():
            v = g(r, hk_); n[k] = int(v) if isinstance(v, (int, float)) else (n.get(k) if k == 'level' else 0)
        png = os.path.join(out_dir, cid + '.png')
        if os.path.exists(png):
            Image.open(png).convert('RGB').resize((375, 525), Image.LANCZOS).save(os.path.join(IMG, cid + '.jpg'), quality=82)
            n['img'] = f'img/cards/{cid}.jpg'
            Image.open(png).convert('RGB').save(os.path.join(IMG, cid + '_full.jpg'), quality=86)
            n['imgFull'] = f'img/cards/{cid}_full.jpg'
        m = by_src.get(src)
        if m is None:
            npc_diffs.append(f'{cid} {n["name"]}: not in the Core Stats sheet (added from the NPC deck)')
            m = dict(name=src, display=n['name'], key=re.sub(r'[^a-z0-9]+', '-', src.lower()).strip('-'), level=n['level']); mons.append(m); by_src[src] = m
        for k in STAT.values():
            if m.get(k) != n[k]:
                if k in m: npc_diffs.append(f'{cid} {n["name"]}: {k} sheet={m.get(k)} deck={n[k]} -> using deck')
                m[k] = n[k]
        for k in ('tactic', 'role'):
            if n.get(k) and m.get(k) and m[k] != n[k]: npc_diffs.append(f'{cid} {n["name"]}: {k} sheet={m[k]} deck={n[k]} -> using deck')
            if n.get(k): m[k] = n[k]
        if m.get('display') != n['name']:
            m['display'] = n['name']
        m['card'] = cid
        npcs.append(n)
    for m in mons:
        if 'card' not in m: npc_diffs.append(f'{m["name"]}: in the Core Stats sheet but has no NPC card')
    report.append(f'NPC deck  {len(npcs):2d} cards  {npc_version[:40]:40s}  ' + ('art ' + str(sum(1 for n in npcs if n.get("img"))) + '/' + str(len(npcs)))
                  + '  levels ' + ' '.join(f'L{l}:{sum(1 for n in npcs if n["level"] == l)}' for l in (1, 2, 3)))

with open(os.path.join(SITE, 'js', 'data.js'), 'w') as f:
    f.write('// GENERATED by tools/build_data.py from cards/<style>_deck.xlsx + cards/out/<style>/ and Core Stats "Level 1 NPCs".\n')
    f.write('// Do not hand-edit: re-run the script when a deck sheet or its rendered cards change.\n')
    f.write('window.DECK_META = ' + json.dumps({k: {kk: vv for kk, vv in v.items() if kk != 'cards'} for k, v in decks.items()}, indent=1) + ';\n')
    f.write('window.DECKS = ' + json.dumps({k: v['cards'] for k, v in decks.items()}, indent=1, ensure_ascii=False) + ';\n')
    f.write('window.MONSTERS_L1 = ' + json.dumps(mons, indent=1) + ';\n')
    f.write('window.MONSTERS = window.MONSTERS_L1;   // v1.8: every level (each creature has .level); old name kept for saved data\n')
    f.write('window.NPC_META = ' + json.dumps(dict(file=os.path.basename(npc_path), version=npc_version, diffs=npc_diffs, rulings=npc_rulings), indent=1, ensure_ascii=False) + ';\n')
    f.write('window.NPC_CARDS = ' + json.dumps(npcs, indent=1, ensure_ascii=False) + ';\n')
print('\n'.join(report))
print(len(mons), 'monsters;', 'NPC deck vs Core Stats differences:', npc_diffs or 'none')
