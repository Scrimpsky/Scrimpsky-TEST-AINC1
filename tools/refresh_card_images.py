#!/usr/bin/env python3
"""IMAGES ONLY: refresh img/cards/*.jpg from Angela's re-renders in cards/out/<style>/ and cards/out/npc/ without touching
js/data.js (tools/build_data.py would also rebuild the card/NPC data, e.g. pull in unapproved NPC stats).
Only cards the site already knows are written (deck cards + class looks + NPC cards); contact sheets are skipped.
Sizes match build_data.py: 375x525 (q82); 750x1050 full copies (q80) for Spells / Power-ups (img/cards/full/<ID>.jpg) and NPCs (<ID>_full.jpg).
Usage (from the site folder): python3 tools/refresh_card_images.py [--shared /home/box/shared/adventures-inc] [--only wizard,npc]"""
import json, os, subprocess, sys
from PIL import Image
SH = sys.argv[sys.argv.index('--shared') + 1] if '--shared' in sys.argv else '/home/box/shared/adventures-inc'
ONLY = set(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else None
SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(SITE, 'img', 'cards'); os.makedirs(os.path.join(IMG, 'full'), exist_ok=True)
JS = """global.window={}; require('%s/js/data.js'); require('%s/js/cards_patch.js');
const d={}; for (const [s,D] of Object.entries(window.DECKS)) d[s.toLowerCase()]=D.filter(c=>!c.scrollOnly).flatMap(c=>(c.looks||[c.id]).map(id=>[id,c.type]));
d.npc=window.NPC_CARDS.filter(n=>n.img).map(n=>[n.id,'NPC']); console.log(JSON.stringify(d));""" % (SITE, SITE)
decks = json.loads(subprocess.check_output(['node', '-e', JS]))
total, missing = 0, []
for key, cards in decks.items():
    if ONLY and key not in ONLY: continue
    n = 0
    for cid, typ in cards:
        png = os.path.join(SH, 'cards', 'out', key, cid + '.png')
        if not os.path.exists(png): missing.append(cid); continue
        im = Image.open(png).convert('RGB')
        im.resize((375, 525), Image.LANCZOS).save(os.path.join(IMG, cid + '.jpg'), quality=82)
        if typ in ('Spell', 'Power-up'): im.resize((750, 1050), Image.LANCZOS).save(os.path.join(IMG, 'full', cid + '.jpg'), quality=80)
        if typ == 'NPC': im.resize((750, 1050), Image.LANCZOS).save(os.path.join(IMG, cid + '_full.jpg'), quality=80)
        n += 1
    print(f'{key:9s} {n:3d} images refreshed'); total += n
print('total', total, '| no PNG (kept old image):', missing or 'none')
