# shared text-only card face (used by build_decks_v03.py and build_creator_pools.py)
import textwrap
from PIL import Image, ImageDraw, ImageFont
TINT = {'Class': (122, 46, 46), 'Equipment': (52, 98, 140), 'Ability': (58, 112, 70), 'Power-up': (176, 112, 30), 'Spell': (110, 72, 152)}
F = '/usr/share/fonts/truetype/dejavu/DejaVuSerif'
def face(c, W=750, H=1050):
    im = Image.new('RGB', (W, H), (240, 230, 205)); d = ImageDraw.Draw(im); t = TINT.get(c['type'], (90, 90, 90))
    d.rectangle([0, 0, W - 1, H - 1], outline=t, width=18); d.rectangle([18, 18, W - 19, 150], fill=t)
    fb = ImageFont.truetype(F + '-Bold.ttf', 50); fs = ImageFont.truetype(F + '.ttf', 30); fi = ImageFont.truetype(F + '.ttf', 26)
    d.text((W / 2, 70), c['name'], font=fb, fill='white', anchor='mm'); d.text((W / 2, 125), f"{c['type']} · Level {c['level']}" + (f" · {c['style']}" if c.get('style') else ''), font=fs, fill=(250, 240, 220), anchor='mm')   # v1.13: callers pass no style (note 4)
    y = 200
    for para in (c['text'] + (('\n' + c['stats']) if c.get('stats') else '')).split('\n'):
        for ln in textwrap.wrap(para, 36): d.text((50, y), ln, font=fs, fill=(40, 30, 20)); y += 42
        y += 14
    d.rectangle([18, H - 110, W - 19, H - 19], fill=(225, 212, 180)); d.text((W / 2, H - 64), c.get('footer') or 'v0.3 · text-only card · art coming', font=fi, fill=(110, 90, 60), anchor='mm')
    return im
