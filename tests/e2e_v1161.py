"""v1.17.2: Silver Flute (BRD-EQP-01) activate, teleport range 5, cooldown, log;
Hand Axe no longer displays QTY-3.
   python tests/e2e_v1161.py http://127.0.0.1:8794/ [shots-dir]
"""
import os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8794/'
SHOTS = (sys.argv[2] if len(sys.argv) > 2 else '/workspace/.mp-next/screenshots') + '/'
os.makedirs(SHOTS, exist_ok=True)
res, errors = [], []

def check(c, m):
    res.append(('PASS ' if c else 'FAIL ') + m)
    print(res[-1][:600], flush=True)

def J(page, js):
    return page.evaluate(f"(()=>{{const A=window.__AI,G=A&&A.G,T=A&&A.t;{js}}})()")

def JA(page, js):
    return page.evaluate(f"(async()=>{{const A=window.__AI,G=A&&A.G,T=A&&A.t;{js}}})()")

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    page = b.new_page(viewport={'width': 1400, 'height': 900})
    page.add_init_script("window.__TEST_PACE='test';window.__TEST_VIEW='dm';")
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(URL)
    page.wait_for_selector('#join, #create, #joinTable')
    if page.query_selector('#newPlayer'):
        page.fill('#newPlayer', 'V1161')
        page.click('#join')
        page.wait_for_selector('#create, #joinTable')

    meta = J(page, """
      const C=window.CONFIG, CARD=(A&&A.mp&&A.mp.CARD)||window.CARD_BY_ID||window.CARD;
      const f=CARD['BRD-EQP-01']||{}, a=CARD['RNG-EQP-03']||{};
      const fx=window.CARD_FX&&window.CARD_FX['BRD-EQP-01'];
      return {
        ver:C.version, asset:C.assetVersion,
        flute:{name:f.name, text:f.text, stats:f.stats, textOnly:!!f.textOnly, hasArt:f.hasArt!==false, img:f.img, r16:!!f.r16},
        axe:{name:a.name, text:a.text, stats:a.stats},
        axeQty:/QTY/i.test(a.text||'')||/QTY/i.test(a.stats||''),
        fx:!!fx, label:fx&&fx.activate&&fx.activate.label, usesAction:!!(fx&&fx.activate&&fx.activate.usesAction)
      };
    """)
    check(str(meta.get('ver') or '').startswith('v1.2') and meta.get('asset')=='1.20.0',
          f"version v1.19 ({meta.get('ver')}, asset {meta.get('asset')})")
    fl = meta.get('flute') or {}
    check(fl.get('name')=='Silver Flute' and fl.get('text')=='Teleport up to 5 spaces, once every other turn.',
          f"BRD-EQP-01 is Silver Flute with the new text ({fl})")
    check(not fl.get('textOnly') and fl.get('hasArt') and 'r16/caster/BRD-EQP-01' in (fl.get('img') or ''),
          f"Silver Flute is playable and keeps r16 art ({fl})")
    check(meta.get('fx') and meta.get('label')=='Activate' and not meta.get('usesAction'),
          f"Silver Flute is a free Activate (not an action) ({meta})")
    ax = meta.get('axe') or {}
    check(not meta.get('axeQty') and 'QTY' not in (ax.get('text') or '') and 'QTY' not in (ax.get('stats') or ''),
          f"Hand Axe card text/stats do not display QTY ({ax})")

    # ---------- v1.16.2 Angela re-renders (Hand Axe + Silver Flute) ----------
    art = page.evaluate("""async () => {
      const A=window.__AI, CARD=(A&&A.mp&&A.mp.CARD)||window.CARD;
      const out={};
      for (const id of ['RNG-EQP-03','BRD-EQP-01']) {
        const c=CARD[id]||{};
        const src=c.img||'';
        const dim=await new Promise(res => { const im=new Image(); im.onload=()=>res({w:im.naturalWidth,h:im.naturalHeight,ok:true}); im.onerror=()=>res({w:0,h:0,ok:false}); im.src=src; });
        out[id]={src, r16:!!c.r16, name:c.name, ...dim};
      }
      return out;
    }""")
    axe_art = (art or {}).get('RNG-EQP-03') or {}
    flu_art = (art or {}).get('BRD-EQP-01') or {}
    check(axe_art.get('ok') and axe_art.get('w')==600 and axe_art.get('h')==840
          and 'r16/fighter/RNG-EQP-03' in (axe_art.get('src') or '') and '1.20.0' in (axe_art.get('src') or ''),
          f"Hand Axe r16 re-render loads at 600x840 ({axe_art})")
    check(flu_art.get('ok') and flu_art.get('w')==600 and flu_art.get('h')==840
          and 'r16/caster/BRD-EQP-01' in (flu_art.get('src') or '') and '1.20.0' in (flu_art.get('src') or ''),
          f"Silver Flute r16 re-render loads at 600x840 ({flu_art})")
    page.set_viewport_size({'width': 1400, 'height': 920})
    page.evaluate("""() => {
      const A=window.__AI, CARD=(A&&A.mp&&A.mp.CARD)||window.CARD;
      document.getElementById('v1162art')?.remove();
      const box=document.createElement('div');
      box.id='v1162art';
      box.style.cssText='position:fixed;inset:0;z-index:99999;background:#1c1814;display:flex;align-items:center;justify-content:center;gap:24px;padding:24px';
      for (const id of ['RNG-EQP-03','BRD-EQP-01']) {
        const im=document.createElement('img');
        im.src=CARD[id].img; im.alt=CARD[id].name;
        im.style.cssText='width:600px;height:840px;box-shadow:0 8px 24px #000';
        box.appendChild(im);
      }
      document.body.appendChild(box);
    }""")
    page.wait_for_function("""() => {
      const imgs=[...document.querySelectorAll('#v1162art img')];
      return imgs.length===2 && imgs.every(im => im.complete && im.naturalWidth===600);
    }""")
    page.screenshot(path=SHOTS + 'v1162-axe-and-flute.png')
    page.evaluate("document.getElementById('v1162art')?.remove()")
    page.set_viewport_size({'width': 1400, 'height': 900})
    check(os.path.isfile(SHOTS + 'v1162-axe-and-flute.png') and os.path.getsize(SHOTS + 'v1162-axe-and-flute.png')>1000,
          f"screenshot of both new cards saved ({SHOTS + 'v1162-axe-and-flute.png'})")

    J(page, """
      const S=A.store;
      const bard={id:'v1161Bard',v03:{t:1},owner:S.current,name:'Piper',type:'Caster',style:'Bard',level:1,
        classCard:'BRD-CLS-01',equipment:['BRD-EQP-01'],abilities:[],spells:['BRD-SPL-01'],
        powerups:[],control:'user'};
      const war={id:'v1161War',v03:{t:1},owner:S.current,name:'War',type:'Fighter',style:'Warrior',level:1,
        classCard:'WAR-CLS-01',equipment:['WAR-EQP-02'],abilities:[],spells:[],
        powerups:[],control:'user'};
      S.characters=S.characters.filter(c=>!String(c.id).startsWith('v1161'));
      S.characters.push(bard,war); S.seats=[bard.id,war.id];
      S.dmMode='human'; S.encMode='custom';
      S.custom={items:[{kind:'Goblin',label:''}],area:'east'};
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
      const gob=G.monsters[0];
      if (!bard || !war) return {ok:false, why:'missing heroes'};
      bard.c=8; bard.r=8; bard.control='user';
      war.c=3; war.r=3; war.control='user';
      if (gob) { gob.c=20; gob.r=3; }
      G.order=G.order.filter(id=>id===bard.id||id===war.id);
      if (!G.order.includes(bard.id)) G.order.unshift(bard.id);
      if (!G.order.includes(war.id)) G.order.push(war.id);
      // Bard first, start of round 2
      G.turn=G.order.indexOf(bard.id);
      G.round=2;
      G.over=false;
      T.heroTurnStart(bard);
      bard.moveLeft=bard.moveLeft||3;
      A.mp.renderTable();
      return {ok:true, bard:bard.id, war:war.id, gob:gob&&gob.id, round:G.round, turn:G.turn, cur:A.mp.current()&&A.mp.current().name,
              pos:{c:bard.c,r:bard.r}, has:T.hasSilverFlute(bard), why:T.fluteWhy(bard), cells:T.fluteCells(bard).length};
    """)
    check(placed and placed.get('ok') and placed.get('has') and placed.get('why') is None and (placed.get('cells') or 0) > 0,
          f"battle ready on Piper's turn in round 2 with Flute cells ({placed})")

    # ---------- 1. Activate shows range ----------
    J(page, """
      const h=G.heroes.find(x=>x.name==='Piper');
      window.__fluteP = T.useSilverFlute(h);
      return true;
    """)
    page.wait_for_function("() => window.__AI && window.__AI.mp && window.__AI.mp.PICK && window.__AI.mp.PICK.react", timeout=8000)
    rng = J(page, """
      const h=G.heroes.find(x=>x.name==='Piper');
      const R=A.mp.PICK.react;
      const cells=R?R.cells:[];
      const bad=cells.filter(p=>p.cost<1||p.cost>5||T.hexDist(h,p)>5||T.occupied(p.c,p.r,h)||!T.inMap(p.c,p.r));
      const here=cells.some(p=>p.c===h.c&&p.r===h.r);
      const polys=[...document.querySelectorAll('.overlay polygon.react')];
      const btn=document.querySelector('#reactCancel');
      const pick={label:R&&R.label, n:R&&R.n, teleport:!!(R&&R.teleport), cancelable:!!(R&&R.cancelable),
                  nCells:cells.length, nPoly:polys.length, bad:bad.length, includesSelf:here, cancel:!!btn};
      return pick;
    """)
    check(rng and rng.get('nCells',0)>0 and rng.get('nPoly')==rng.get('nCells') and rng.get('bad')==0
          and not rng.get('includesSelf') and rng.get('n')==5 and rng.get('teleport') and rng.get('cancel'),
          f"activate shows every legal empty hex within 5 (range, no pathing) and a Cancel button ({rng})")
    # screenshot of the range highlight
    clip = J(page, """
      const map=document.querySelector('#map, .map, .board') || document.querySelector('svg.overlay') || document.querySelector('.overlay');
      const el=map||document.body;
      const r=el.getBoundingClientRect();
      return {x:Math.max(0,r.x), y:Math.max(0,r.y), width:Math.min(1400,r.width), height:Math.min(900,r.height)};
    """)
    shot_range = SHOTS + 'v1161-flute-range.png'
    if clip and clip.get('width') and clip.get('height'):
        page.screenshot(path=shot_range, clip={k: clip[k] for k in ('x','y','width','height')})
    else:
        page.screenshot(path=shot_range)
    check(os.path.isfile(shot_range) and os.path.getsize(shot_range)>1000, f"range-highlight screenshot saved ({shot_range})")

    # ---------- 3. beyond-5 rejected (while still picking) ----------
    far = J(page, """
      const h=G.heroes.find(x=>x.name==='Piper');
      const gi=T.gridInfo();
      let far=null;
      for (let r=1;r<gi.rows && !far;r++) for (let c=0;c<gi.cols && !far;c++) {
        if (!T.inMap(c,r) || T.occupied(c,r,h)) continue;
        const d=T.hexDist(h,{c,r});
        if (d>=6) far={c,r,d};
      }
      const before={c:h.c,r:h.r};
      const tried=far?T.clickFluteHex(far.c,far.r):{ok:false,reason:'no far hex'};
      return {far, tried, stillPick:!!A.mp.PICK.react, pos:{c:h.c,r:h.r}, before, moved:h.c!==before.c||h.r!==before.r};
    """)
    check(far and far.get('far') and far.get('tried') and far['tried'].get('ok') is False
          and far.get('stillPick') and not far.get('moved'),
          f"beyond-5 hex is rejected and the piece does not move ({far})")

    # ---------- 2. teleport moves within 5 + 6. log line ----------
    moved = JA(page, """
      const h=G.heroes.find(x=>x.name==='Piper');
      const cells=A.mp.PICK.react.cells.slice().sort((a,b)=>b.cost-a.cost);
      const dest=cells.find(p=>p.cost===4) || cells.find(p=>p.cost>=3) || cells[0];
      const before={c:h.c,r:h.r};
      const tried=T.clickFluteHex(dest.c,dest.r);
      await window.__fluteP;
      const after={c:h.c,r:h.r};
      const d=T.hexDist(before, after);
      const logs=(G.log||[]).map(l=>l.msg||l);
      const line=logs.find(m=>/Silver Flute/.test(m));
      return {tried, before, after, dest, d, line, round:G.round, used:h.fluteUsedRound, picking:!!A.mp.PICK.react,
              moveLeft:h.moveLeft, reactionUsed:!!h.reactionUsed};
    """)
    check(moved and moved.get('tried',{}).get('ok') and moved.get('after')=={'c': moved['dest']['c'], 'r': moved['dest']['r']}
          and 1 <= (moved.get('d') or 0) <= 5,
          f"teleport moves the piece to a legal hex within 5 ({moved})")
    check(moved and moved.get('line') and f"Piper used Silver Flute: teleported {moved.get('d')} space" in (moved.get('line') or ''),
          f"Game Log records the teleport ({moved.get('line') if moved else None})")
    check(moved and moved.get('used')==2 and not moved.get('reactionUsed'),
          f"cooldown is stored on the hero and the teleport did not spend the reaction ({moved})")

    # ---------- 4. greyed the next round ----------
    grey = J(page, """
      const bard=G.heroes.find(x=>x.name==='Piper');
      const war=G.heroes.find(x=>x.name==='War');
      // advance to the Bard's turn in the next round without changing fluteUsedRound
      G.round = 3;
      G.turn = G.order.indexOf(bard.id);
      T.heroTurnStart(bard);
      A.mp.renderTable();
      const btn=[...document.querySelectorAll('[data-flute-act], button[data-act=\"BRD-EQP-01\"]')];
      const info=btn.map(b=>({text:b.textContent.trim(), disabled:b.disabled, title:b.getAttribute('title')||''}));
      const whyEls=[...document.querySelectorAll('.flute-why')].map(e=>e.textContent.trim());
      return {
        round:G.round, cur:A.mp.current()&&A.mp.current().name,
        why:T.fluteWhy(bard), onCd:T.fluteOnCooldown(bard), ready:T.fluteWhy(bard)==null,
        btns:info, whys:whyEls
      };
    """)
    reason_ok = grey and grey.get('why')=='Recharging, ready next round' and grey.get('onCd')
    btn_grey = grey and any(b.get('disabled') and (b.get('title')=='Recharging, ready next round' or 'Recharging' in (b.get('title') or '')) for b in (grey.get('btns') or []))
    why_shown = grey and any('Recharging, ready next round' in w for w in (grey.get('whys') or []))
    check(reason_ok and (btn_grey or why_shown),
          f"used in R2, greyed in R3 with 'Recharging, ready next round' ({grey})")
    shot_grey = SHOTS + 'v1161-flute-recharging.png'
    gclip = J(page, """
      const b=document.querySelector('[data-flute-act], button[data-act=\"BRD-EQP-01\"]');
      const w=document.querySelector('.flute-why');
      const el=(w&&w.parentElement)||b||document.querySelector('#cmdPanel, .dock-hero, .tray-in');
      if(!el) return null;
      const r=el.getBoundingClientRect();
      return {x:Math.max(0,r.x-8), y:Math.max(0,r.y-8), width:Math.min(640,r.width+24), height:Math.min(280,r.height+24),
              text:(b&&b.textContent||'')+' | '+(w&&w.textContent||'')};
    """)
    if gclip and gclip.get('width') and gclip.get('height') and gclip['width']>10 and gclip['height']>10:
        page.screenshot(path=shot_grey, clip={k: gclip[k] for k in ('x','y','width','height')})
    else:
        page.screenshot(path=shot_grey)
    check(os.path.isfile(shot_grey) and os.path.getsize(shot_grey)>400, f"greyed-button screenshot saved ({shot_grey})")

    # ---------- 5. ready the round after ----------
    ready = J(page, """
      const bard=G.heroes.find(x=>x.name==='Piper');
      G.round = 4;
      G.turn = G.order.indexOf(bard.id);
      T.heroTurnStart(bard);
      A.mp.renderTable();
      const btn=[...document.querySelectorAll('[data-flute-act], button[data-act=\"BRD-EQP-01\"]')];
      const info=btn.map(b=>({text:b.textContent.trim(), disabled:b.disabled, title:b.getAttribute('title')||''}));
      return {
        round:G.round, why:T.fluteWhy(bard), onCd:T.fluteOnCooldown(bard),
        used:bard.fluteUsedRound, btns:info, nCells:T.fluteCells(bard).length
      };
    """)
    enabled = ready and any((not b.get('disabled')) and 'Activate' in (b.get('text') or '') for b in (ready.get('btns') or []))
    check(ready and ready.get('why') is None and not ready.get('onCd') and enabled and ready.get('used')==2,
          f"ready again in R4 after a R2 use ({ready})")

    # cancel must not start cooldown: fresh state on a copy of position in R4 (already ready).
    # Start a pick, cancel, confirm still ready and not moved.
    cancel = JA(page, """
      const h=G.heroes.find(x=>x.name==='Piper');
      const before={c:h.c,r:h.r, used:h.fluteUsedRound};
      window.__fluteP2 = T.useSilverFlute(h);
      // wait a tick for PICK
      await new Promise(r=>setTimeout(r,40));
      const picking=!!A.mp.PICK.react;
      const cancelled=T.cancelFlute();
      await window.__fluteP2;
      return {picking, cancelled, after:{c:h.c,r:h.r}, used:h.fluteUsedRound, why:T.fluteWhy(h), before};
    """)
    check(cancel and cancel.get('picking') and cancel.get('cancelled')
          and cancel.get('after')=={'c': cancel['before']['c'], 'r': cancel['before']['r']}
          and cancel.get('used')==cancel['before']['used'] and cancel.get('why') is None,
          f"cancel leaves the piece in place and does not start the cooldown ({cancel})")

    # state-sync field is a plain hero property (encodeState / snapshot include it)
    sync = J(page, """
      const h=G.heroes.find(x=>x.name==='Piper');
      const snap=A.mp.snapshotGame(G);
      const g2=A.mp.decodeState(snap.state);
      const h2=g2.heroes.find(x=>x.id===h.id);
      return {used:h.fluteUsedRound, synced:h2&&h2.fluteUsedRound, same:h2&&h2.fluteUsedRound===h.fluteUsedRound};
    """)
    check(sync and sync.get('same') and sync.get('synced')==2,
          f"fluteUsedRound is included in the game snapshot for MP sync ({sync})")

    b.close()

failed = [x for x in res if x.startswith('FAIL ')]
print('---')
print(f"{len(res)-len(failed)}/{len(res)} passed")
if errors:
    print('page errors:', errors[:8])
if failed:
    sys.exit(1)
