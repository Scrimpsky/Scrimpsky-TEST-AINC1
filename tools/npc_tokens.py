"""v1.11: circular NPC portrait tokens (upper body + face).
Uses Broheem's portraits at assets/tokens/npc/<card-id>.png when present; otherwise crops the NPC card art
(img/cards/<id>_full.jpg, art window ~x105-645, y66-627 of 750x1050) to a square around the upper body and
masks it to a circle. Output: img/tokens/npc/<id>.png (160x160). Per-card focus tweaks in FOCUS (cx, cy, side as fractions of the art window)."""
import os, sys
from PIL import Image, ImageDraw
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = (105, 66, 645, 627)
FOCUS = {'NPC-01': (0.62, 0.3, 0.55), 'NPC-07': (0.5, 0.3, 0.6), 'NPC-08': (0.5, 0.3, 0.6), 'NPC-13': (0.5, 0.3, 0.6), 'NPC-16': (0.5, 0.3, 0.6), 'NPC-22': (0.55, 0.3, 0.66)}
OUT = os.path.join(ROOT, 'img/tokens/npc'); os.makedirs(OUT, exist_ok=True)
used = {'broheem': [], 'crop': []}
for i in range(1, 32):
    cid = f'NPC-{i:02d}'
    src = os.path.join(ROOT, 'assets/tokens/npc', cid + '.png')
    if os.path.exists(src):
        im = Image.open(src).convert('RGB'); s = min(im.size); im = im.crop(((im.width - s) // 2, 0, (im.width - s) // 2 + s, s)); used['broheem'].append(cid)
    else:
        card = Image.open(os.path.join(ROOT, f'img/cards/{cid}_full.jpg')).convert('RGB')
        x0, y0, x1, y1 = ART; aw, ah = x1 - x0, y1 - y0
        cx, cy, side = FOCUS.get(cid, (0.5, 0.36, 0.66))
        s = side * aw; L = x0 + cx * aw - s / 2; T = y0 + cy * ah - s / 2
        L = max(x0, min(L, x1 - s)); T = max(y0, min(T, y1 - s))
        im = card.crop((int(L), int(T), int(L + s), int(T + s))); used['crop'].append(cid)
    im = im.resize((160, 160), Image.LANCZOS)
    m = Image.new('L', (160, 160), 0); ImageDraw.Draw(m).ellipse((0, 0, 159, 159), fill=255)
    o = Image.new('RGBA', (160, 160)); o.paste(im, (0, 0), m); o.save(os.path.join(OUT, cid + '.png'), optimize=True)
print('Broheem portraits:', len(used['broheem']), '| card-art fallback crops:', len(used['crop']))
