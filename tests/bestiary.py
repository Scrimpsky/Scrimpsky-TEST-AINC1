"""Exercise saved encounters, printed attacks and all deployed bestiary assets."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
app = (root/'js/app.js').read_text()
fixture = """
window.testBestiary = async () => {
  window.__TEST_PACE='test';
  const check=(v,msg)=>{if(!v)throw Error(msg)};
  check(store.pool==='Skeletons' && store.savedEncounters.demo.items[3].kind==='Skeleton Champion','save migration');
  check(!Object.keys(MON).some(k=>/goblin/i.test(k)),'legacy monster');
  store.current='Test';
  store.characters=[{id:'d',level:1,style:'Druid',classCard:classCardOf('Druid').id,
    name:'Maeve',owner:'Test',equipment:[],abilities:[],powerups:[],spells:[]}];
  store.seats=['d'];
  startTable();
  const [w,a,m,c]=G.monsters,h=G.heroes[0];
  check(w.name==='Bones' && G.enc.ep===10 && G.monsters.every(o=>o.level===1),'custom lineup');
  check(w.atks.length===1 && w.atks[0].melee && w.atks[0].dmg===1,'Rusty Blade');
  check(a.atks.length===1 && !a.atks[0].spell && a.atks[0].ranged && a.range===5 && a.atks[0].dmg===1,'Short Bow');
  check(m.range===5 && m.atks[0].spell && m.alt.radius===3 && m.alt.check==='skill','Mage');
  npcTurnStart(c);
  check(buildEncounter(4,1).list.every(o=>o.name.startsWith('Skeleton ')),'random pool');
  check(cleanItems([{kind:'Goblin Warchief'},{kind:'Skeleton Champion'}]).length===2,'Champion duplicates');
  check(c.attacksLeft===2 && c.atks[0].dmg===2 && c.alt.range===5 && c.alt.dmg===1,'Champion');
  check(npcAbil(c,'aura').kinds.join() === [w,a,m].map(o=>o.kind).join(),'aura targets');
  const monsters=Object.values(MON);
  check(monsters.length===31,'roster size');
  const images=monsters.flatMap(o=>[CARD[o.card].img, 'img/tokens/bestiary/'+o.card+'.webp']);
  images.push(CARD[STAG_CARD].img,'img/tokens/bestiary/stag.webp');
  check(new Set(images).size===64,'unique assets');
  await Promise.all(images.map(async url=>{
    const i=new Image();i.src=url;await i.decode();
    check(i.naturalWidth>=240,url);
  }));
  window.attackTest=async()=>{
    G.phase='battle';G.round=1;G.order=[w.id,a.id,m.id,c.id,h.id];G.turn=0;
    G.dmMode='human';h.control='npc';h.stats.res=0;h.stats.tough=6;
    const pos=(o,x,y=8)=>Object.assign(o,{c:x,r:y});
    pos(h,10);pos(w,11);pos(c,14);pos(a,17);pos(m,18);
    const before=h.life;
    await resolveNpcAttack(w,h,w.atks[0],{d6:3});
    check(h.life===before-1,'aura at 3');
    pos(c,15);
    await resolveNpcAttack(w,h,w.atks[0],{d6:3});
    check(h.life===before-1,'aura beyond 3');
    await npcAreaCheck(m,h,{...m.alt,forceD6:6});
    check(h.life===before-1,'resisted fire');
    await npcAreaCheck(m,h,{...m.alt,forceD6:1});
    check(h.life===before-2,'failed fire save');
    w.initRoll=11;w.initDie=6;renderTable();
  };
};
"""
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    t=browser.new_page(viewport={'width':1680,'height':950})
    errors=[]
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.route('**/js/app.js*',lambda r:r.fulfill(content_type='application/javascript',
        body=app[:app.rindex('})();')]+fixture+'})();'))
    t.add_init_script("""const enc={area:'east',items:['Goblin','Hob-Goblin','Goblin Mage','Goblin Warchief']
        .map((kind,i)=>({kind,label:i?'':'Bones'}))};
        localStorage.setItem('adventuresInc.v1',JSON.stringify({pool:'Goblins (Goblin, Hob-Goblin, Goblin Mage)',
            encMode:'custom',custom:enc,savedEncounters:{demo:enc}}))""")
    t.goto((root/'index.html').as_uri())
    t.evaluate('testBestiary()')
    assert t.locator('.token .npcp').count()==4
    assert t.locator('.token .stag').count()==1
    assert t.locator('.token .npcp,.token .stag').evaluate_all(
        "els=>els.every(e=>getComputedStyle(e).backgroundImage.includes('tokens/bestiary/'))")
    t.locator('.party-title').first.click()
    t.locator('[data-zoom="D2-DRU-CMP-01"]').first.click(timeout=3000)
    assert t.locator('.game-cards .gal-card').first.get_attribute('src').split('?')[0].endswith('D2-DRU-CMP-01.webp')
    t.locator('[data-close]').first.click()
    for width in (1680,1100):
        t.set_viewport_size({'width':width,'height':950})
        assert t.locator('#foeList .mon').count()==4
        assert t.locator('.mon-head').evaluate_all('els=>els.every(e=>e.scrollWidth<=e.clientWidth)')
        row=t.locator('#foeList .mon').first
        row.locator('.foe-title').click()
        assert row.locator('.chips').is_visible()
        row.locator('[data-d="-1"]').click()
        assert '1/2' in row.locator('.party-life').inner_text()
        row.locator('[data-d="1"]').click()
        row.locator('.foe-title').click()
        assert not row.locator('.chips').is_visible()
        row.locator('.npcthumb').click()
        assert 'NPC-01' in t.locator('.gal-card').first.get_attribute('src')
        t.click('#galClose')
    t.evaluate('attackTest()')
    assert t.locator('#foeList .mon.active #dmEnd').is_visible()
    assert t.locator('#foeList .mon.active').evaluate('e=>e.scrollWidth<=e.clientWidth')
    assert t.locator('#initTracker .init-score').first.inner_text()=='11'
    assert '6 (die) + 5 (bonus)' in t.locator('#initTracker .init-score').first.get_attribute('title')
    assert not errors,errors
    print('PASS 31 enemies, Stag, 64 images, converted saves, attacks, aura, saves and initiative')
