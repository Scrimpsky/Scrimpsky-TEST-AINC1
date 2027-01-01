"""Check roster stability, card inspection and cancellation of a running AI fight."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    t=browser.new_page(viewport={'width':1440,'height':850})
    errors=[]
    t.set_default_timeout(4000)
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.goto((Path(__file__).resolve().parents[1]/'index.html').as_uri())
    t.evaluate("""()=>{
      window.a=__AI;
      const s=a.store;
      s.current='Test';s.players=['Test'];s.settings.narrator=false;
      s.characters=['Druid','Warrior','Ranger'].map((style,i)=>({
        id:'u'+i,name:style,owner:'Test',control:'npc',level:1,style,
        classCard:['DRU','WAR','RNG'][i]+'-CLS-01',equipment:[],abilities:[],powerups:[],spells:[]}));
      s.seats=s.characters.map(c=>c.id);
      s.encMode='custom';s.dmMode='auto';
      s.custom={area:'east',items:['Skeleton Warrior','Skeleton Archer','Skeleton Mage','Skeleton Champion'].map(kind=>({kind,label:''}))};
      window.__TEST_PACE='test';CONFIG.autoDmDelayMs=180;CONFIG.heroAI.delayMs=180;
      a.mp.startTable()
    }""")
    def bounds():
        return t.evaluate("""()=>['.turn-info','#heroList','#foeList'].map(sel=>{
           const r=document.querySelector(sel).getBoundingClientRect();return [r.top,r.height]})""")
    start=bounds()
    t.locator('#heroList .party-title').first.click()
    assert bounds()==start
    t.locator('#foeList .foe-title').first.click()
    assert bounds()==start
    t.evaluate("document.querySelector('#heroList').scrollTop=80;a.renderTable()")
    assert t.eval_on_selector('#heroList','el=>el.scrollTop')==80
    for selector in ['.token[data-tok="m0"]','.token.comp','.token[data-tok="h0"]','#heroList .party-face']:
        t.locator(selector).first.click()
        t.wait_for_selector('.inspect .gal-card')
        assert t.locator('.inspect').bounding_box()['width']<=820
        if 'm0' not in selector:
            assert 'Base stats' in t.locator('.gal-info').inner_text()
        if selector=='.token.comp':
            assert 'CMP-01' in t.locator('.gal-card').get_attribute('src')
        t.click('#galClose')
    print('PASS roster positions and token/portrait inspection',flush=True)
    t.click('#startBattle')
    t.wait_for_function('a.G.aiTurn || (a.G.busy && a.G.turn>=0)')
    t.click('#pauseBattle')
    state='JSON.stringify(a.mp.snapshotGame().state)'
    frozen=t.evaluate(state)
    t.wait_for_timeout(800)
    assert t.evaluate(state)==frozen
    t.click('#resumeBattle')
    t.wait_for_function('before=>JSON.stringify(a.mp.snapshotGame().state)!==before',arg=frozen)
    t.click('#stopBattle')
    t.click('#confirmStop')
    t.wait_for_function("a.G.over==='stopped'")
    stopped=t.evaluate(state)
    t.wait_for_timeout(600)
    assert t.evaluate(state)==stopped
    t.click('#leave')
    t.wait_for_selector('body.lobby')
    assert t.evaluate('a.G===null && a.store.characters.length===3')
    t.evaluate('a.mp.startTable()')
    initial=t.evaluate(state)
    t.wait_for_timeout(1000)
    assert initial==t.evaluate(state)
    assert not errors, errors
    print('PASS Pause, Resume, Stop and clean restart')
