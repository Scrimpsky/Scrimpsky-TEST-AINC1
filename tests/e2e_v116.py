"""v1.16.0 / v1.16.6: reviewed Fighter L1 pool (15/10/20), one reaction per hero, Q95–Q97/Q99/Q100 decided,
Q98 WAR-ABL-10 removed, reaction Available/Used box, Set 1 art.
   python tests/e2e_v116.py http://127.0.0.1:8794/ [shots-dir]
"""
import os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8794/'
SHOTS = (sys.argv[2] if len(sys.argv) > 2 else '/workspace/.mp-next/screenshots') + '/'
os.makedirs(SHOTS, exist_ok=True)
res, errors = [], []

def check(c, m):
    res.append(('PASS ' if c else 'FAIL ') + m)
    print(res[-1][:500], flush=True)

def J(page, js):
    return page.evaluate(f"(()=>{{const A=window.__AI,G=A&&A.G;{js}}})()")

NEW_IDS = ['WAR-EQP-13','WAR-EQP-14','WAR-EQP-15','ASN-ABL-11','WAR-ABL-11',
           'FTR-PWR-02','FTR-PWR-03','FTR-PWR-04','FTR-PWR-05','FTR-PWR-06',
           'FTR-PWR-07','FTR-PWR-08','FTR-PWR-09','FTR-PWR-10','FTR-PWR-11']
CUT = ['BAR-ABL-01','ASN-ABL-04','WAR-PWR-11','BAR-PWR-01','ASN-EQP-07']
EQP = ['WAR-EQP-04','WAR-EQP-08','WAR-EQP-01','ASN-EQP-03','WAR-EQP-05','WAR-EQP-06',
       'WAR-EQP-02','RNG-EQP-03','ARC-EQP-01','ARC-EQP-02','ASN-EQP-01','WAR-EQP-11',
       'WAR-EQP-13','WAR-EQP-14','WAR-EQP-15']
ABL = ['WAR-ABL-02','ARC-ABL-07','WAR-ABL-04','WAR-ABL-03','WAR-ABL-01','ARC-ABL-03',
       'ARC-ABL-01','ASN-ABL-03','ASN-ABL-11','WAR-ABL-11']
PWR = ['WAR-PWR-09','WAR-PWR-04','ARC-PWR-06','WAR-PWR-15','WAR-PWR-16','WAR-PWR-07',
       'ARC-PWR-01','ARC-PWR-02','ASN-PWR-04','ASN-PWR-05','FTR-PWR-02','FTR-PWR-03',
       'FTR-PWR-04','FTR-PWR-05','FTR-PWR-06','FTR-PWR-07','FTR-PWR-08','FTR-PWR-09',
       'FTR-PWR-10','FTR-PWR-11']

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    page = b.new_page(viewport={'width': 1400, 'height': 900})
    page.add_init_script("window.__TEST_PACE='test';window.__TEST_VIEW='dm';")
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(URL)
    page.wait_for_selector('#join, #create, #joinTable')
    if page.query_selector('#newPlayer'):
        page.fill('#newPlayer', 'V116')
        page.click('#join')
        page.wait_for_selector('#create, #joinTable')

    # ---------- pool / flags / art (lobby, no battle yet) ----------
    d = J(page, """
      const C=window.CONFIG, P=window.CREATOR_POOLS, FX=window.CARD_FX, CARD=(A&&A.mp&&A.mp.CARD)||window.CARD_BY_ID||window.CARD;
      const f=P.cards.filter(c=>c.cls==='Fighter');
      const by=t=>[...new Set(f.filter(c=>c.type===t&&c.level===1).map(c=>c.id))].filter(id=>CARD[id]).sort();
      const casterHasSW=P.cards.some(c=>c.cls==='Caster'&&c.id==='WAR-PWR-11') || (window.GROUP_POOL('Caster')||[]).includes('WAR-PWR-11');
      const fig=window.GROUP_POOL('Fighter')||[];
      const art={};
      for (const id of ['WAR-EQP-13','WAR-EQP-14','WAR-EQP-15','ASN-ABL-11','WAR-ABL-11',
                        'FTR-PWR-02','FTR-PWR-03','FTR-PWR-07','FTR-PWR-11','ARC-ABL-03','ASN-PWR-04']) {
        const c=CARD[id]||{};
        art[id]={img:c.img, hasArt:c.hasArt!==false, r16:!!c.r16, name:c.name};
      }
      return {
        ver:C.version, asset:C.assetVersion,
        eqp:by('equipment'), abl:by('abilities'), pwr:by('powerups'),
        cutInFighter:f.filter(c=>['BAR-ABL-01','ASN-ABL-04','WAR-PWR-11','BAR-PWR-01','ASN-EQP-07','WAR-ABL-10'].includes(c.id)).map(c=>c.id),
        abl10:{card:!!CARD['WAR-ABL-10'], fx:!!FX['WAR-ABL-10'], inGroup:fig.includes('WAR-ABL-10')},
        cleavePu:!!CARD['FTR-PWR-07'] && (CARD['FTR-PWR-07'].name==='Cleave') && fig.includes('FTR-PWR-07'),
        casterSW:casterHasSW,
        flags:{...C.openQuestions, reaction:C.reaction, imposeOn:C.v114&&C.v114.imposeOn, imposePush:C.v114&&C.v114.imposePush},
        art, kite:FX['WAR-EQP-05'], shortbow:FX['ARC-EQP-02']&&FX['ARC-EQP-02'].weapon,
        jav:FX['WAR-EQP-11']&&FX['WAR-EQP-11'].weapon, td:FX['ASN-EQP-01']&&FX['ASN-EQP-01'].weapon,
        instinct:CARD['ARC-ABL-03']&&CARD['ARC-ABL-03'].name
      };
    """)
    check(str(d.get('ver','')).startswith('v1.2') and d.get('asset')=='1.20.0', f"version v1.19 ({d.get('ver')}, asset {d.get('asset')})")
    check(d.get('eqp')==sorted(EQP) and len(d.get('eqp') or [])==15,
          f"Fighter L1 equipment pool is 15 ({len(d.get('eqp') or [])}: {d.get('eqp')})")
    check(d.get('abl')==sorted(ABL) and len(d.get('abl') or [])==10,
          f"Fighter L1 abilities pool is 10 ({len(d.get('abl') or [])}: {d.get('abl')})")
    check(d.get('pwr')==sorted(PWR) and len(d.get('pwr') or [])==20,
          f"Fighter L1 power-up pool is 20 ({len(d.get('pwr') or [])}: {d.get('pwr')})")
    check(d.get('cutInFighter')==[], f"CUT/RESERVE and WAR-ABL-10 are absent from the Fighter creator pool ({d.get('cutInFighter')})")
    check(d.get('abl10') and not d['abl10']['card'] and not d['abl10']['fx'] and not d['abl10']['inGroup'],
          f"Q98: L3 Ability Cleave (WAR-ABL-10) is gone from the next build ({d.get('abl10')})")
    check(d.get('cleavePu'), f"Q98: L1 Power-Up Cleave (FTR-PWR-07) remains ({d.get('cleavePu')})")
    check(not d.get('casterSW'), f"Caster L1 no longer has Second Wind (WAR-PWR-11 was cut) ({d.get('casterSW')})")
    fl = d.get('flags') or {}
    check(fl.get('thrownQtyUnlimited') is True and fl.get('reactionIgnoresToughCap') is True
          and fl.get('shortbowRangedCap') is None and fl.get('thrownIgnoreCloseQuarters') is True
          and fl.get('greatCleaveOnAnyHit') is None
          and (fl.get('reaction') or {}).get('equipmentUsesReaction') is True
          and (fl.get('reaction') or {}).get('equipmentUsesReactionFinal') is True
          and fl.get('imposeOn')==4 and fl.get('imposePush')==3,
          f"decided flags Q95–Q97/Q99/Q100 and Impose 4-6 / Push 3 ({fl})")
    check((d.get('shortbow') or {}).get('atk')==2, f"Shortbow is +2 Attack ({d.get('shortbow')})")
    check((d.get('jav') or {}).get('impose') and (d.get('jav') or {}).get('noPickup'),
          f"Q95: Javelin is unlimited / no pickup and has Impose ({d.get('jav')})")
    check((d.get('td') or {}).get('throwRange')==4 and (d.get('td') or {}).get('twice'),
          f"Twin Daggers Range 4 and a second attack ({d.get('td')})")
    check((d.get('kite') or {}).get('kiteAura') and (d.get('kite') or {}).get('shield')=='kiteAura',
          f"Kite Shield is always-on aura, not Block ({d.get('kite')})")
    check(d.get('instinct')=="Hunter's Instinct", f"ARC-ABL-03 is Hunter's Instinct ({d.get('instinct')})")
    art_ok = d.get('art') or {}
    missing_art = [i for i,a in art_ok.items() if not (a.get('r16') and a.get('hasArt') and 'r16/fighter/' in (a.get('img') or ''))]
    check(not missing_art, f"Set 1 art is wired on new and reworked cards ({missing_art or 'all ok'}; {art_ok})")

    # ---------- start a battle for engine / UI ----------
    J(page, """
      const S=A.store;
      const w={id:'v116War',v03:{t:1},owner:S.current,name:'War',type:'Fighter',style:'Warrior',level:1,
        classCard:'WAR-CLS-01',equipment:['WAR-EQP-02','WAR-EQP-05'],abilities:['WAR-ABL-11'],spells:[],
        powerups:['WAR-PWR-09','ASN-PWR-04','FTR-PWR-03','FTR-PWR-08','FTR-PWR-06','FTR-PWR-07','FTR-PWR-11'],control:'user'};
      const a={id:'v116Arc',v03:{t:1},owner:S.current,name:'Arc',type:'Fighter',style:'Archer',level:1,
        classCard:'ARC-CLS-01',equipment:['ARC-EQP-02','WAR-EQP-15'],abilities:['ARC-ABL-01'],spells:[],
        powerups:['ARC-PWR-01'],control:'user'};
      S.characters=S.characters.filter(c=>!String(c.id).startsWith('v116'));
      S.characters.push(w,a); S.seats=[w.id,a.id];
      S.dmMode='human'; S.encMode='custom';
      S.custom={items:[{kind:'Goblin',label:''},{kind:'Goblin',label:''}],area:'east'};
      S.mapId='goblin-lair'; localStorage.setItem('adventuresInc.v1',JSON.stringify(S));
    """)
    page.goto(URL)
    page.wait_for_selector('#joinTable'); page.click('#joinTable')
    page.wait_for_selector('#startBattle'); page.click('#startBattle')
    page.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase==='battle' && !window.__AI.G.busy", timeout=20000)

    # reaction box: Available
    box = J(page, """
      const boxes=[...document.querySelectorAll('.react-box')].map(e=>({id:e.getAttribute('data-react'),text:e.textContent.trim(),cls:[...e.classList]}));
      const h=G.heroes.filter(x=>!x.comp).map(x=>({id:x.id,name:x.name,used:x.reactionUsed||null}));
      return {boxes, h, count:boxes.length};
    """)
    check(box.get('count')>=2 and all(b['text']=='Reaction: Available' and 'available' in b['cls'] for b in box.get('boxes') or []),
          f"DM screen shows a green Reaction: Available box on each hero ({box})")
    page.screenshot(path=SHOTS + 'v116-reaction-available.png')

    used = J(page, """
      const h=G.heroes.find(x=>x.name==='War');
      A.t.spendReaction(h, 'Endurance');
      A.mp.renderTable();
      const el=document.querySelector('.react-box[data-react=\"'+h.id+'\"]');
      const boxes=[...document.querySelectorAll('.react-box')].map(e=>({id:e.getAttribute('data-react'),text:e.textContent.trim(),cls:[...e.classList]}));
      const warBox=boxes.find(b=>b.id===h.id);
      const arcBox=boxes.find(b=>b.id===G.heroes.find(x=>x.name==='Arc').id);
      return {
        can:A.t.canUseReaction(h),
        canArc:A.t.canUseReaction(G.heroes.find(x=>x.name==='Arc')),
        used:h.reactionUsed,
        warBox, arcBox,
        logs:(G.log||[]).map(x=>x.msg).filter(m=>/reaction/i.test(m||'')).slice(-4)
      };
    """)
    check(used.get('can') is False and used.get('canArc') is True
          and used.get('warBox') and used['warBox']['text']=='Reaction: Used' and 'used' in used['warBox']['cls']
          and used.get('arcBox') and used['arcBox']['text']=='Reaction: Available',
          f"one reaction: War is Used (grey), Arc stays Available; offer is blocked until War's next turn ({used})")
    page.screenshot(path=SHOTS + 'v116-reaction-used.png')

    reset = J(page, """
      const h=G.heroes.find(x=>x.name==='War');
      A.t.resetReaction(h);
      A.t.heroTurnStart(h);
      A.mp.renderTable();
      const el=document.querySelector('.react-box[data-react=\"'+h.id+'\"]');
      return {can:A.t.canUseReaction(h), used:h.reactionUsed||null, text:el&&el.textContent.trim(), cls:el&&[...el.classList]};
    """)
    check(reset.get('can') is True and not reset.get('used') and reset.get('text')=='Reaction: Available',
          f"reaction resets at the start of that hero's turn ({reset})")

    # Q100: Riposte and Glaive spend the reaction; a second reaction is blocked
    q100 = J(page, """
      const h=G.heroes.find(x=>x.name==='War');
      h.cards.equipment=['WAR-EQP-06','WAR-EQP-14'];
      A.t.resetReaction(h); h.glaiveUsed=false; h.riposteUsed=0;
      const before=A.t.canUseReaction(h);
      A.t.spendReaction(h, 'Buckler Riposte');
      const afterRiposte=A.t.canUseReaction(h);
      const openingOffered = A.t.reactionCardIds(h, 'reactMissed', {melee:true, attacker:G.monsters[0], forOpening:true});
      A.t.resetReaction(h);
      A.t.spendReaction(h, 'Glaive');
      const afterGlaive=A.t.canUseReaction(h);
      const braceIds=A.t.reactionCardIds(h, 'reactBeforeDamage', {});
      // Lifeward Pendant (future Caster reaction) uses the same hook
      const CARD=(A&&A.mp&&A.mp.CARD)||window.CARD, FX=window.CARD_FX;
      CARD['TEST-LIFEWARD']={id:'TEST-LIFEWARD',name:'Lifeward Pendant',type:'Equipment',text:'Once per round, heal a hero within 5 spaces 1 Life.',hasArt:false};
      FX['TEST-LIFEWARD']={usesReaction:true, when:'reactHit', do:[]};
      h.cards.equipment.push('TEST-LIFEWARD');
      A.t.resetReaction(h);
      const lifeAvail=A.t.reactionCardIds(h, 'reactHit', {}).includes('TEST-LIFEWARD');
      A.t.spendReaction(h, 'Lifeward Pendant');
      const lifeAfter=!A.t.canUseReaction(h);
      return {before, afterRiposte, openingOffered, afterGlaive, braceIds, lifeAvail, lifeAfter, final:!!(window.CONFIG.reaction&&window.CONFIG.reaction.equipmentUsesReactionFinal)};
    """)
    check(q100.get('before') is True and q100.get('afterRiposte') is False and q100.get('openingOffered')==[]
          and q100.get('afterGlaive') is False and q100.get('final') is True,
          f"Q100 FINAL: Buckler Riposte and Glaive spend the one reaction; other reactions are then blocked ({q100})")
    check(q100.get('lifeAvail') is True and q100.get('lifeAfter') is True,
          f"shared reaction hook covers a future Lifeward Pendant (lists when available; spend blocks a second use) ({q100})")

    # sample card effects
    fx = J(page, """
      const T=A.t114, C=window.CONFIG, FX=window.CARD_FX, AI=A;
      const war=G.heroes.find(x=>x.name==='War'), arc=G.heroes.find(x=>x.name==='Arc'), m=G.monsters[0];
      war.cards.equipment=['WAR-EQP-05','WAR-EQP-02'];
      war.c=5; war.r=5; arc.c=6; arc.r=5; m.c=8; m.r=5;
      const kiteSelf=T.effTough(war), kiteAlly=T.effTough(arc);
      const atkA={tok:{mode:{kind:'ranged'}},weapon:'ARC-EQP-02',kind:'ranged',mods:{},played:[],target:m.id};
      const atkParts=T.attackParts(arc, atkA);
      const capRow=atkParts.find(p=>p[0]==='L1 ranged cap');
      const sb=(atkParts.find(p=>p[0]==='Shortbow')||[])[1];
      const br=(atkParts.find(p=>p[0]==='Flickerguard Bracers')||[])[1];
      const fa=(atkParts.find(p=>p[0]==='Focused Aim')||[])[1];
      war.fx=[]; m.fx=[];
      T.applyProne(war, m);
      const noProne=!T.isProne(war) && AI.t.isUnshakable(war);
      const c0=war.c, r0=war.r;
      T.pushUnit(m, war, 3, 1);
      const noPush=war.c===c0 && war.r===r0;
      const helm=T.makeHero({name:'Helm',type:'Fighter',level:1,style:'Warrior',classCard:'WAR-CLS-01',equipment:['WAR-EQP-13'],abilities:[],powerups:[],spells:[]},9);
      const base=AI.levelBase('Fighter',1,'Warrior');
      arc.cards.abilities=['ARC-ABL-03'];
      return {
        kiteSelf, kiteAlly, arcTough:arc.stats.tough,
        atkParts, capRow:capRow||null, sb, br, fa,
        noProne, noPush, helmLife:helm.stats.life, baseLife:base&&base.life,
        hunters:!!FX['ARC-ABL-03']?.huntersInstinct, opportunist:!!FX['ASN-ABL-11']?.opportunist
      };
    """)
    check(fx.get('kiteAlly')==fx.get('arcTough')+1, f"Kite Shield gives +1 Toughness to an adjacent hero ({fx})")
    check(fx.get('sb')==2 and fx.get('br')==1 and fx.get('fa')==1 and fx.get('capRow') is None,
          f"Q97: Shortbow + Bracers + Focused Aim stack with no cap (2+1+1, no cap row) ({ {k:fx.get(k) for k in ('sb','br','fa','capRow','atkParts')} })")
    check(fx.get('noProne') and fx.get('noPush'), f"Unshakable blocks Prone and push ({fx.get('noProne')}, {fx.get('noPush')})")
    check(fx.get('helmLife')==((fx.get('baseLife') or 5)+1), f"Helm is +1 Life ({fx.get('helmLife')} vs base {fx.get('baseLife')})")
    check(fx.get('hunters') and fx.get('opportunist'), "Hunter's Instinct and Opportunist FX are registered")

    # art actually loads in the hand / gallery
    imgs = J(page, """
      const h=G.heroes.find(x=>x.name==='War');
      h.hand=['FTR-PWR-03','FTR-PWR-07','ASN-PWR-04'];
      h.cards.equipment=['WAR-EQP-13','WAR-EQP-14'];
      A.mp.renderTable();
      return true;
    """)
    page.wait_for_timeout(400)
    loaded = page.evaluate("""async () => {
      const A=window.__AI, CARD=A.mp.CARD;
      const want=['FTR-PWR-03','FTR-PWR-07','ASN-PWR-04','WAR-EQP-13','WAR-EQP-14','ARC-ABL-03'];
      const out={};
      for (const id of want) {
        const c=CARD[id]||{};
        const src=c.img || '';
        const w = await new Promise(res => { const im=new Image(); im.onload=()=>res(im.naturalWidth); im.onerror=()=>res(0); im.src=src; });
        const el=document.querySelector('img[data-zoom="'+id+'"], img.cardimg[src*="'+id+'"]');
        out[id]={src, w, hasArt:c.hasArt!==false, r16:!!c.r16, inDom:!!el, domW:el?el.naturalWidth:0};
      }
      return out;
    }""")
    art_load = loaded or {}
    check(all(v and v.get('w',0)>0 and 'r16/fighter/' in (v.get('src') or '') and v.get('r16') for v in art_load.values()),
          f"new and reworked card art files load ({art_load})")
    page.screenshot(path=SHOTS + 'v116-set1-art.png')

    # close-up of the reaction box (Used, then Available again already reset — re-spend for a tight crop)
    J(page, """
      const h=G.heroes.find(x=>x.name==='War');
      A.t.spendReaction(h, 'Sidestep');
      A.mp.renderTable();
    """)
    page.wait_for_timeout(200)
    page.screenshot(path=SHOTS + 'v116-reaction-box.png')
    # also a tight clip of the War panel box
    clip = J(page, """
      const h=G.heroes.find(x=>x.name==='War');
      const el=document.querySelector('.react-box[data-react=\"'+h.id+'\"]');
      if(!el) return null;
      const r=el.getBoundingClientRect();
      const p=el.closest('.hero-panel');
      const pr=p?p.getBoundingClientRect():r;
      return {x:Math.max(0,pr.x-8), y:Math.max(0,pr.y-8), width:Math.min(700,pr.width+16), height:Math.min(260,pr.height+16),
              box:{text:el.textContent.trim(), cls:[...el.classList], x:r.x,y:r.y,w:r.width,h:r.height}};
    """)
    if clip and clip.get('width'):
        page.screenshot(path=SHOTS + 'v116-reaction-box-closeup.png', clip={
            'x': clip['x'], 'y': clip['y'], 'width': clip['width'], 'height': clip['height']
        })
    check(bool(clip) and (clip.get('box') or {}).get('text')=='Reaction: Used',
          f"close-up screenshot of the Reaction: Used box ({clip})")

    b.close()

failed = [x for x in res if x.startswith('FAIL ')]
print('---')
print(f"{len(res)-len(failed)}/{len(res)} passed")
if errors:
    print('page errors:', errors[:8])
if failed:
    sys.exit(1)
