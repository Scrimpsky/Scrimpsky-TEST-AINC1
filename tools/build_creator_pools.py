#!/usr/bin/env python3
"""v1.12.0: build js/creator_pools.js — the ONE data file the character creator reads.
If /home/box/shared/adventures-inc/rules/deck_grid_v0.4.xlsx exists it should be the source (Malcom's slot grid); until then this
writes PLACEHOLDER pools from the consolidated v0.3 decks (js/decks_v03_data.js): every card keeps its old ID, and its 'style' flag is its
v0.3 home style ('Shared' = anyone in the Class). Picks / swaps / play numbers come from the pool table in rules/deck_reset_brief_v0.4.md.
To drop the grid in: replace the "cards" list (id, cls, level, type, style) and, if they change, "picks"/"poolSize" — no code changes."""
import json, os, re, sys
ROOT = os.path.join(os.path.dirname(__file__), '..')
GRID = '/home/box/shared/adventures-inc/rules/deck_grid_v0.4.xlsx'
src = open(f'{ROOT}/js/decks_v03_data.js').read()
V = json.loads(src[src.index('=') + 1:].rstrip().rstrip(';'))
# card types/levels from data.js + new cards
import subprocess
meta = json.loads(subprocess.run(['node', '-e', f"""global.window={{}};for(const f of ['config','data','cards_patch','effects','keywords','decks_v03_data','decks_v03'])require('{ROOT}/js/'+f+'.js');
const o={{}};Object.values(window.DECKS).flat().forEach(c=>o[c.id]={{type:c.type,level:c.level}});console.log(JSON.stringify(o))"""], capture_output=True, text=True, check=True).stdout)
TY = {'Equipment': 'equipment', 'Ability': 'abilities', 'Power-up': 'powerups', 'Spell': 'spells', 'Class': 'hero'}
cards, newCards = [], []
if os.path.exists(GRID):
    # Malcom's grid: one row per slot (tabs Fighter / Caster / Hybrid); the slot's Level / Type / owner are authoritative (re-levelled cards
    # take the grid level). Slot owner 'Shared' = anyone in that Class. Tab 'NEW briefs' = cards with no site data yet (text-only faces).
    import openpyxl
    wb = openpyxl.load_workbook(GRID, data_only=True)
    for g in ['Fighter', 'Caster', 'Hybrid']:
        rs = list(wb[g].iter_rows(values_only=True)); h = [str(x) for x in rs[0]]
        for r in rs[1:]:
            if not r or not r[0]: continue
            d = dict(zip(h, r)); cid = str(d['Card ID']).strip()
            cards.append({'id': cid, 'cls': g, 'level': int(str(d['Level']).lstrip('L')), 'type': TY[str(d['Type']).strip()],
                          'style': str(d['Slot owner']).strip(), 'action': str(d.get('v0.4 action') or ''), 'scope': str(d.get('Shared scope') or '')})
    rs = list(wb['NEW briefs'].iter_rows(values_only=True)); h = [str(x) for x in rs[0]]
    for r in rs[1:]:
        if not r or not r[0]: continue
        d = dict(zip(h, r)); own = str(d['Owner'])
        newCards.append({'id': str(d['Card ID']).strip(), 'name': str(d['Name']), 'type': str(d['Type']), 'level': int(d['Level']),
                         'style': 'Shared' if 'shared' in own.lower() else own, 'text': str(d['One-line design brief'] or ''), 'owner': own})
    missing = sorted({c['id'] for c in cards} - set(meta) - {n['id'] for n in newCards})
    if missing: print('WARNING grid ids with no card data and no NEW brief:', missing, file=sys.stderr)
else:
    for g, o in V['groups'].items():
        for cid in o['ids']:
            m = meta[cid]; cards.append({'id': cid, 'cls': g, 'level': m['level'], 'type': TY[m['type']], 'style': o['home'][cid]})
# text-only faces for NEW grid cards (overwrite img/cards/<id>.jpg + full/ with real art later; this script skips ids that already have art)
if newCards:
    sys.path.insert(0, os.path.dirname(__file__))
    from PIL import Image
    import importlib.util
    spec = importlib.util.spec_from_file_location('bd', os.path.join(os.path.dirname(__file__), 'build_decks_v03_face.py')); bd = importlib.util.module_from_spec(spec); spec.loader.exec_module(bd)
    for c in newCards:
        full = f"{ROOT}/img/cards/full/{c['id']}.jpg"
        if os.path.exists(full): continue   # never overwrite (drop real art in as img/cards/<id>.jpg + full/<id>.jpg); delete to regenerate
        im = bd.face({**c, 'text': c['text'] + ' (v0.4 design brief: not final card text)'}); im.save(full, quality=88); im.resize((375, 525), Image.LANCZOS).save(f"{ROOT}/img/cards/{c['id']}.jpg", quality=88)
picks = {  # pool table, brief v0.4: [equipment, abilities, powerups, spells] new picks per level (power-ups: L1 = deck size, L2/L3 = max swaps)
  'Fighter': {1: [2, 2, 10, 0], 2: [1, 2, 5, 0], 3: [1, 1, 2, 0]},
  'Caster':  {1: [2, 2, 10, 3], 2: [1, 1, 3, 2], 3: [1, 1, 2, 2]},
  'Hybrid':  {1: [2, 2, 10, 2], 2: [1, 1, 4, 1], 3: [1, 1, 2, 1]},
}
pool = {  # target UNIQUE pool sizes per level (informative until the grid lands)
  'Fighter': {1: [12, 10, 12, 0], 2: [8, 10, 10, 0], 3: [6, 6, 8, 0]},
  'Caster':  {1: [10, 8, 10, 8], 2: [6, 6, 8, 8], 3: [4, 4, 6, 6]},
  'Hybrid':  {1: [12, 10, 10, 6], 2: [8, 8, 8, 6], 3: [6, 6, 6, 4]},
}
K = ['equipment', 'abilities', 'powerups', 'spells']
out = {
  'source': ('rules/deck_grid_v0.4.xlsx (DRAFT, Malcom 2026-10-29; card picks pending user)' if os.path.exists(GRID) else 'PLACEHOLDER: consolidated v0.3 pools (old IDs, v0.3 home style as the style flag) until rules/deck_grid_v0.4.xlsx lands'),
  'placeholder': not os.path.exists(GRID),
  'heroOrder': {'Fighter': ['Warrior', 'Barbarian', 'Archer', 'Assassin'], 'Caster': ['Wizard', 'Druid', 'Bard'], 'Hybrid': ['Paladin', 'Cleric', 'Ranger']},
  'picks': {c: {L: dict(zip(K, v)) for L, v in t.items()} for c, t in picks.items()},
  'poolSize': {c: {L: dict(zip(K, v)) for L, v in t.items()} for c, t in pool.items()},
  # cards that must be dropped when levelling (Wizard rule: L2 +2 -1 = 4 known, L3 +2 -1 = 5): applies to Caster spells
  'mustDrop': {'Caster': {2: {'spells': 1}, 3: {'spells': 1}}},
  'deckSize': 10, 'maxCopies': 2,
  'play': {'Fighter': {1: [2, 3], 2: [3, 4], 3: [4, 5]}, 'Caster': {1: [1, 2], 2: [2, 3], 3: [3, 4]}, 'Hybrid': {1: [1, 2], 2: [2, 3], 3: [3, 4]}},   # [play (= draw) per round, in play]
  'hybridAlso': 'the grid places Fighter-shared copies and the shared L3 Caster spell in the Hybrid tab directly',
  'cards': cards,
  'newCards': newCards,
}
open(f'{ROOT}/js/creator_pools.js', 'w').write('// GENERATED by tools/build_creator_pools.py (v1.12.0). The creator\'s pools, picks and play numbers.\n// Placeholder until Malcom\'s rules/deck_grid_v0.4.xlsx: replace "cards" (and "picks" if needed).\nwindow.CREATOR_POOLS = ' + json.dumps(out, indent=1) + ';\n')
print(out['source'], len(cards))
