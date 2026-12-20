#!/usr/bin/env python3
"""v1.10.2: card images for the Wizard L2/L3 spells patched in js/cards_patch.js (no full tools/build_data.py run, so the
NPC data stays at v1.9). For each card in WIZ_V1102_CARDS: if cards/out/wizard/<ID>.png exists (Angela's render), write
img/cards/<ID>.jpg (375x525) + img/cards/full/<ID>.jpg (750x1050) like build_data.py; otherwise write a TEXT card
(art pending) to img/cards/<ID>.jpg. Re-run after Angela renders WIZ-SPL-21..23, then remove them from ART_PENDING.
Usage (from the site folder): python3 tools/wizard_v1102_cards.py [--shared /home/box/shared/adventures-inc]"""
import json, os, subprocess, sys
from PIL import Image
SH = sys.argv[sys.argv.index('--shared') + 1] if '--shared' in sys.argv else '/home/box/shared/adventures-inc'
SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = "global.window={}; require('%s/js/cards_patch.js'); console.log(JSON.stringify(window.WIZ_V1102_CARDS));" % SITE
cards = json.loads(subprocess.check_output(['node', '-e', JS]))
src = open(os.path.join(SITE, 'tools', 'build_data.py')).read()
ns = {}   # reuse build_data.py's fallback_card() without running the script
exec('import os\nfrom PIL import Image, ImageDraw, ImageFont\n' + src[src.index('FONT_DIR ='):src.index('def header_map')], ns)
IMG = os.path.join(SITE, 'img', 'cards'); os.makedirs(os.path.join(IMG, 'full'), exist_ok=True)
for c in cards:
    png = os.path.join(SH, 'cards', 'out', 'wizard', c['id'] + '.png')
    if os.path.exists(png):
        im = Image.open(png).convert('RGB')
        im.resize((375, 525), Image.LANCZOS).save(os.path.join(IMG, c['id'] + '.jpg'), quality=82)
        im.resize((750, 1050), Image.LANCZOS).save(os.path.join(IMG, 'full', c['id'] + '.jpg'), quality=80)
        print('art ', c['id'], c['name'])
    else:
        ns['fallback_card'](c, 'Wizard', os.path.join(IMG, c['id'] + '.jpg'))
        print('text', c['id'], c['name'], '(art pending)')
