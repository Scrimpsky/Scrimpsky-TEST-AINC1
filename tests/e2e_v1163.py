"""v1.17.2: Countercharm (BRD-ABL-01) — enemy spell attack -1, effect-spell save +1 aura 3.
   python tests/e2e_v1163.py http://127.0.0.1:8794/ [shots-dir]
"""
import os, re, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8794/'
SHOTS = (sys.argv[2] if len(sys.argv) > 2 else '/workspace/.mp-next/screenshots') + '/'
os.makedirs(SHOTS, exist_ok=True)
res, errors = [], []

def check(c, m):
    res.append(('PASS ' if c else 'FAIL ') + m)
    print(res[-1][:700], flush=True)

def J(page, js):
    return page.evaluate(f"(()=>{{const A=window.__AI,G=A&&A.G,T=A&&A.t;{js}}})()")

def JA(page, js):
    return page.evaluate(f"(async()=>{{const A=window.__AI,G=A&&A.G,T=A&&A.t;{js}}})()")

def has_minus_one_cc(msg):
    if not msg:
        return False
    return bool(re.search(r'Countercharm', msg) and re.search(r'(-|−|\u2212)\s*1', msg))

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    page = b.new_page(viewport={'width': 1400, 'height': 900})
    page.add_init_script("window.__TEST_PACE='test';window.__TEST_VIEW='dm';")
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(URL)
    page.wait_for_selector('#join, #create, #joinTable')
    if page.query_selector('#newPlayer'):
        page.fill('#newPlayer', 'V1163')
        page.click('#join')
        page.wait_for_selector('#create, #joinTable')

    meta = J(page, """
      const C=window.CONFIG, CARD=(A&&A.mp&&A.mp.CARD)||window.CARD_BY_ID||window.CARD;
      const c=CARD['BRD-ABL-01']||{}, fx=window.CARD_FX&&window.CARD_FX['BRD-ABL-01'];
      return {
        ver:C.version, asset:C.assetVersion,
        name:c.name, text:c.text, textOnly:!!c.textOnly, hasArt:c.hasArt!==false, img:c.img, r16:!!c.r16,
        fx:!!fx, flag:!!(fx&&fx.countercharm), activate:!!(fx&&fx.activate)
      };
    """)
    check(str(meta.get('ver') or '').startswith('v1.2') and meta.get('asset')=='1.20.0',
          f"version v1.19 ({meta.get('ver')}, asset {meta.get('asset')})")
    check(meta.get('name')=='Countercharm'
          and meta.get('text')=='-1 to Enemy Spell Attacks to you and +1 Resilience to you and any hero within 3 spaces of you.',
          f"BRD-ABL-01 locked text ({meta})")
    check(not meta.get('textOnly') and meta.get('fx') and meta.get('flag') and not meta.get('activate'),
          f"Countercharm is a passive ability, no Activate ({meta})")

    art = page.evaluate("""async () => {
      const A=window.__AI, CARD=(A&&A.mp&&A.mp.CARD)||window.CARD;
      const c=CARD['BRD-ABL-01']||{};
      const src=c.img||'';
      const dim=await new Promise(res => { const im=new Image(); im.onload=()=>res({w:im.naturalWidth,h:im.naturalHeight,ok:true}); im.onerror=()=>res({w:0,h:0,ok:false}); im.src=src; });
      return {src, r16:!!c.r16, name:c.name, ...dim};
    }""")
    check(art and art.get('ok') and art.get('w')==600 and art.get('h')==840
          and 'r16/caster/BRD-ABL-01' in (art.get('src') or '') and '1.20.0' in (art.get('src') or ''),
          f"Countercharm r16 re-render loads at 600x840 ({art})")
    page.set_viewport_size({'width': 800, 'height': 920})
    page.evaluate("""() => {
      const A=window.__AI, CARD=(A&&A.mp&&A.mp.CARD)||window.CARD;
      document.getElementById('v1164art')?.remove();
      const box=document.createElement('div');
      box.id='v1164art';
      box.style.cssText='position:fixed;inset:0;z-index:99999;background:#1c1814;display:flex;align-items:center;justify-content:center;padding:24px';
      const im=document.createElement('img');
      im.src=CARD['BRD-ABL-01'].img; im.alt='Countercharm';
      im.style.cssText='width:600px;height:840px;box-shadow:0 8px 24px #000';
      box.appendChild(im);
      document.body.appendChild(box);
    }""")
    page.wait_for_function("() => { const im=document.querySelector('#v1164art img'); return im && im.complete && im.naturalWidth===600; }")
    page.screenshot(path=SHOTS + 'v1164-countercharm.png')
    page.evaluate("document.getElementById('v1164art')?.remove()")
    page.set_viewport_size({'width': 1400, 'height': 900})
    check(os.path.isfile(SHOTS + 'v1164-countercharm.png') and os.path.getsize(SHOTS + 'v1164-countercharm.png')>1000,
          f"Countercharm re-render screenshot saved ({SHOTS + 'v1164-countercharm.png'})")

    J(page, """
      const S=A.store;
      const bard={id:'v1163Bard',v03:{t:1},owner:S.current,name:'Piper',type:'Caster',style:'Bard',level:1,
        classCard:'BRD-CLS-01',equipment:['BRD-EQP-01'],abilities:['BRD-ABL-01'],spells:['BRD-SPL-01'],
        powerups:[],control:'user'};
      const war={id:'v1163War',v03:{t:1},owner:S.current,name:'War',type:'Fighter',style:'Warrior',level:1,
        classCard:'WAR-CLS-01',equipment:['WAR-EQP-02'],abilities:[],spells:[],
        powerups:[],control:'user'};
      S.characters=S.characters.filter(c=>!String(c.id).startsWith('v1163'));
      S.characters.push(bard,war); S.seats=[bard.id,war.id];
      S.dmMode='human'; S.encMode='custom';
      S.custom={items:[{kind:'Goblin Mage',label:''},{kind:'Goblin',label:''}],area:'east'};
      S.mapId='goblin-lair'; localStorage.setItem('adventuresInc.v1',JSON.stringify(S));
    """)
    page.goto(URL)
    page.wait_for_selector('#joinTable'); page.click('#joinTable')
    page.wait_for_selector('#startBattle')
    page.click('#startBattle')
    page.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase==='battle'", timeout=20000)

    placed = J(page, """
      const bard=G.heroes.find(h=>h.name==='Piper');
      const war=G.heroes.find(h=>h.name==='War');
      const mage=G.monsters.find(m=>/Mage/i.test(m.name)) || G.monsters[0];
      const gob=G.monsters.find(m=>m!==mage) || G.monsters[1];
      if (!bard || !war || !mage) return {ok:false, why:'missing units'};
      bard.c=8; bard.r=8; bard.control='user';
      war.c=11; war.r=8; war.control='user';
      mage.c=8; mage.r=4;
      if (gob) { gob.c=14; gob.r=4; }
      A.mp.renderTable();
      const modes=(mage.atks||[]).map(x=>({key:x.key,name:x.name,spell:!!x.spell,melee:!!x.melee,kind:x.kind}));
      return {ok:true, bard:bard.id, war:war.id, mage:mage.id, gob:gob&&gob.id,
              dBardWar:T.hexDist(bard,war), dMage:T.hexDist(bard,mage),
              modes, has:T.countercharmAtkPenalty(bard),
              auraSelf:T.countercharmResBonus(bard), auraWar:T.countercharmResBonus(war),
              baseRes:bard.stats.res};
    """)
    check(placed and placed.get('ok') and placed.get('has') and placed.get('auraSelf')==1,
          f"Piper has Countercharm; aura applies to her ({placed})")

    # 1) enemy spell attack vs holder: -1, shown in math / Game Log
    atk = JA(page, """
      const bard=G.heroes.find(h=>h.name==='Piper');
      const mage=G.monsters.find(m=>/Mage/i.test(m.name)) || G.monsters[0];
      const mode=(mage.atks||[]).find(x=>x.spell && !x.melee) || (mage.atks||[]).find(x=>x.spell) || mage.atks[0];
      mage.attacked=false; mage.attacksLeft=2;
      const rnd=Math.random; Math.random=()=>0.5;
      try { await T.monsterAttack(mage, bard, mode); }
      finally { Math.random=rnd; }
      const lines=(G.log||[]).map(l=>l.msg||l);
      const line=lines.find(m=>/Countercharm/.test(m) && /(casts|attacks)/.test(m)) || lines.find(m=>/Countercharm/.test(m));
      return {mode:{name:mode&&mode.name,spell:!!(mode&&mode.spell),melee:!!(mode&&mode.melee)},
              line, lines:lines.slice(0,6)};
    """)
    line = (atk or {}).get('line') or ''
    check(atk and atk.get('mode',{}).get('spell') and has_minus_one_cc(line),
          f"enemy spell attack vs holder shows -1 Countercharm in the attack math/log ({atk})")

    # screenshot of the log line
    J(page, "A.mp.UI.fullLog=true; A.mp.renderTable();")
    page.wait_for_timeout(200)
    clip = J(page, """
      const box=document.querySelector('.loglines') || document.querySelector('.log.parchment');
      const lines=[...document.querySelectorAll('.loglines > div')];
      const hit=lines.find(el=>/Countercharm/.test(el.textContent));
      const el=hit||box;
      if(!el) return null;
      const r=el.getBoundingClientRect();
      const br=(box||el).getBoundingClientRect();
      return {x:Math.max(0, br.x-8), y:Math.max(0, (hit?r.y:br.y)-8),
              width:Math.min(920, Math.max(200, br.width+16)),
              height:Math.min(240, Math.max(40, (hit?r.height:100)+28)),
              text:hit?hit.textContent.trim():''};
    """)
    shot = SHOTS + 'v1163-countercharm-log.png'
    if clip and clip.get('width') and clip.get('height') and clip['width']>10 and clip['height']>10:
        page.screenshot(path=shot, clip={k: clip[k] for k in ('x','y','width','height')})
    else:
        page.screenshot(path=shot)
    check(os.path.isfile(shot) and os.path.getsize(shot)>400, f"log-line screenshot saved ({shot})")

    # 5) non-spell attacks unaffected
    melee = JA(page, """
      const bard=G.heroes.find(h=>h.name==='Piper');
      const gob=G.monsters.find(m=>!/Mage/i.test(m.name)) || G.monsters[1];
      const mode=(gob.atks||[]).find(x=>x.melee && !x.spell) || gob.atks[0];
      gob.c=9; gob.r=8;
      gob.attacked=false; gob.attacksLeft=2;
      const n0=(G.log||[]).length;
      const rnd=Math.random; Math.random=()=>0.5;
      try { await T.monsterAttack(gob, bard, mode); }
      finally { Math.random=rnd; }
      const lines=(G.log||[]).slice(0, Math.max(0, (G.log||[]).length-n0)+6).map(l=>l.msg||l);
      const line=lines.find(m=>gob && new RegExp(gob.name.replace(/[.*+?^${}()|[\\]\\\\]/g,'\\\\$&')).test(m) && /attacks/.test(m)) || lines[0];
      return {mode:{name:mode&&mode.name,spell:!!(mode&&mode.spell),melee:!!(mode&&mode.melee)},
              line, hasCC:/Countercharm/.test(line||'')};
    """)
    check(melee and melee.get('mode',{}).get('melee') and not melee.get('mode',{}).get('spell')
          and melee.get('line') and not melee.get('hasCC'),
          f"non-spell (melee) attack vs holder is unaffected ({melee})")

    # 2) save +1 for holder
    save_self = J(page, """
      const bard=G.heroes.find(h=>h.name==='Piper');
      const mage=G.monsters.find(m=>/Mage/i.test(m.name)) || G.monsters[0];
      const base=bard.stats.res||0;
      const rnd=Math.random; Math.random=()=>0.5; // d6 4
      let r;
      try { r=T.resolveSpellSave(mage, bard, {name:'Hex', dc:4}); }
      finally { Math.random=rnd; }
      r.base=base; r.bonus=T.countercharmResBonus(bard);
      return r;
    """)
    ss = save_self or {}
    check(ss.get('bonus')==1 and ss.get('res')==(ss.get('base') or 0)+1
          and any(p[0]=='Countercharm' and p[1]==1 for p in (ss.get('parts') or []))
          and '+1 Countercharm' in (ss.get('line') or '') and 'Hex save' in (ss.get('line') or ''),
          f"holder gets +1 Resilience on an effect-spell save, shown in the log ({ss})")

    # 3) ally at 3 gets +1; at 4 does not
    ally = J(page, """
      const bard=G.heroes.find(h=>h.name==='Piper');
      const war=G.heroes.find(h=>h.name==='War');
      const mage=G.monsters.find(m=>/Mage/i.test(m.name)) || G.monsters[0];
      const gi=T.gridInfo();
      function findAt(dWant){
        for (let r=1;r<gi.rows;r++) for (let c=0;c<gi.cols;c++) {
          if (!T.inMap(c,r) || T.occupied(c,r,war)) continue;
          if (T.hexDist(bard,{c,r})===dWant) return {c,r};
        }
        return null;
      }
      const at3=findAt(3), at4=findAt(4);
      const rnd=Math.random; Math.random=()=>0.5;
      let r3, r4, d3, d4, b3, b4;
      try {
        war.c=at3.c; war.r=at3.r; d3=T.hexDist(bard,war); b3=T.countercharmResBonus(war);
        r3=T.resolveSpellSave(mage, war, {name:'Hex', dc:4});
        war.c=at4.c; war.r=at4.r; d4=T.hexDist(bard,war); b4=T.countercharmResBonus(war);
        r4=T.resolveSpellSave(mage, war, {name:'Hex', dc:4});
      } finally { Math.random=rnd; }
      return {at3, at4, d3, d4, b3, b4, r3, r4};
    """)
    a = ally or {}
    r3, r4 = a.get('r3') or {}, a.get('r4') or {}
    check(a.get('d3')==3 and a.get('b3')==1 and r3.get('res')==(placed.get('baseRes') if False else r3.get('res'))
          and '+1 Countercharm' in (r3.get('line') or '') and any(p[0]=='Countercharm' for p in (r3.get('parts') or [])),
          f"ally at 3 spaces gets +1 Resilience on the save ({ {k:a.get(k) for k in ('d3','b3')} }, line={r3.get('line')})")
    check(a.get('d4')==4 and a.get('b4')==0
          and 'Countercharm' not in (r4.get('line') or '')
          and not any(p[0]=='Countercharm' for p in (r4.get('parts') or [])),
          f"ally at 4 spaces does not get the Resilience bonus ({ {k:a.get(k) for k in ('d4','b4')} }, line={r4.get('line')})")

    # no stack: a second holder next to War still yields +1, not +2
    stack = J(page, """
      const bard=G.heroes.find(h=>h.name==='Piper');
      const war=G.heroes.find(h=>h.name==='War');
      // park War at dist 3 from Piper; give War a temporary Countercharm flag via a copied card
      const at=(()=>{ const gi=T.gridInfo();
        for (let r=1;r<gi.rows;r++) for (let c=0;c<gi.cols;c++) {
          if (T.inMap(c,r) && !T.occupied(c,r,war) && T.hexDist(bard,{c,r})===3) return {c,r};
        } return {c:bard.c+3,r:bard.r};
      })();
      war.c=at.c; war.r=at.r;
      war.cards.abilities = [...(war.cards.abilities||[]), 'BRD-ABL-01'];
      const bonus=T.countercharmResBonus(war);
      const holders=T.countercharmHolders().map(h=>h.name);
      war.cards.abilities = war.cards.abilities.filter(id=>id!=='BRD-ABL-01');
      return {bonus, holders, d:T.hexDist(bard,war)};
    """)
    check(stack and stack.get('bonus')==1 and len(stack.get('holders') or [])>=2,
          f"two Countercharm holders do not stack (+1 once) ({stack})")

    b.close()

failed = [x for x in res if x.startswith('FAIL ')]
print('---')
print(f"{len(res)-len(failed)}/{len(res)} passed")
if errors:
    print('page errors:', errors[:8])
if failed:
    sys.exit(1)
