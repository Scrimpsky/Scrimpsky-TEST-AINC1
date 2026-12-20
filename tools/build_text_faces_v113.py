#!/usr/bin/env python3
"""v1.13.0 (note 4): re-render every text-only card face WITHOUT a style designation (header = "Type · Level N"), from the card text the
site shows (js/decks_v03.js strips class/style tags). Overwrites img/cards/<id>.jpg and img/cards/full/<id>.jpg for text-only cards only;
cards with art are never touched. Run: python3 tools/build_text_faces_v113.py"""
import json, os, subprocess, sys
from PIL import Image
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))
import build_decks_v03_face as bd
js = f"""global.window={{}};for(const f of ['config','data','cards_patch','effects','keywords','creator_pools','decks_v03_data','decks_v03'])require('{ROOT}/js/'+f+'.js');
const seen={{}},out=[];for(const c of Object.values(window.DECKS).flat()){{if(!c||seen[c.id]||c.type==='Class'||!c.textOnly)continue;seen[c.id]=1;
out.push({{id:c.id,name:c.name,type:c.type,level:c.level,text:c.text||'',stats:c.stats||'',v04:!!c.v04new}})}}console.log(JSON.stringify(out))"""
cards = json.loads(subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True).stdout)
for c in cards:
    t = c['text'] + (' (v0.4 design brief: not final card text)' if c['v04'] else '')
    im = bd.face({**c, 'text': t, 'stats': '' if c['v04'] else c['stats'], 'style': None, 'footer': ('v0.4' if c['v04'] else 'v0.3') + ' · text-only card · art coming'})
    im.save(f"{ROOT}/img/cards/full/{c['id']}.jpg", quality=88); im.resize((375, 525), Image.LANCZOS).save(f"{ROOT}/img/cards/{c['id']}.jpg", quality=88)
print(len(cards), 'text-only faces re-rendered without style:', ' '.join(c['id'] for c in cards))
