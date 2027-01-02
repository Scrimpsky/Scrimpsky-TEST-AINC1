"""Catalog identity, board hover, turn hints and non-blocking feedback."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
app=(root/'js/app.js').read_text()
fixture="""
window.testCatalog=()=>{
  store.current='Host';store.settings.narrator=false;
  store.characters=['Paladin','Paladin','Wizard'].map((style,i)=>({
    ...QUICK_PLAY.heroes.find(h=>h.style===style),style,id:'c'+i,
    name:['Barric the Radiant','Edric','Oswin'][i],owner:'Host',control:'user',
    level:1,classCard:classCardOf(style).id}));
  store.seats=[];store.encMode='custom';store.dmMode='auto';
  store.custom={area:'east',items:[{kind:'Skeleton Archer'},{kind:'Skeleton Warrior'}]};
  showLobby();
};
window.battleFixture=()=>{
  store.seats=['c0','c2'];startTable();
  const [h,w]=G.heroes,[m,n]=G.monsters;
  Object.assign(G,{phase:'battle',round:1,turn:0,order:[h.id,m.id,w.id,n.id],atk:null});
  Object.assign(h,{attacks:[],moveLeft:4,playsUsed:0,lohLeft:0,attackedThisTurn:true,c:9,r:8});
  Object.assign(w,{c:13,r:10,life:2});Object.assign(m,{c:17,r:8});Object.assign(n,{c:20,r:10});
  VIEW.pin=h.id;
  poison(h,2,m);m.stunned=true;
  renderTable();
  window.fxTest={h,m,n,w,damage,gainLife,animateAttack,missPuff,combatMotion};
};
"""
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    t=b.new_page(viewport={'width':1440,'height':900})
    t.set_default_timeout(3500)
    errors=[]
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.route('**/js/app.js*',lambda r:r.fulfill(content_type='application/javascript',body=app[:app.rindex('})();')]+fixture+'})();'))
    t.goto((root/'index.html').as_uri())
    t.evaluate('testCatalog()')
    t.click('.cat-tile .cardimg')
    assert t.inner_text('.catalog-view strong')=='Barric the Radiant'
    assert 'Level' not in t.inner_text('.catalog-view')
    if os.getenv('PREVIEW'):t.screenshot(path='/tmp/Catalog42.png')
    t.keyboard.press('ArrowRight')
    assert t.inner_text('.catalog-view strong')=='Edric'
    t.click('#czSelect')
    assert t.is_visible('.stg[data-char="c1"]')
    t.click('.cat-tile[data-char="c1"] .cardimg')
    assert t.inner_text('#czSelect')=='Leave Table'
    t.keyboard.press('Escape')
    t.click('.cat-tile .cardimg')
    t.set_viewport_size({'width':390,'height':760})
    assert t.locator('.czside').bounding_box()['y']>=t.locator('.hero-preview img').bounding_box()['height']
    t.click('#czExit')
    t.set_viewport_size({'width':1440,'height':900})
    t.evaluate('battleFixture()')
    t.hover('[data-tok="m0"]')
    assert 'Stunned' in t.inner_text('.token-nameplate')
    t.hover('[data-tok="h0"]')
    assert t.inner_text('.token-nameplate')=='Barric the Radiant\nPoisoned'
    assert t.inner_text('#moveInfo')=='Move: 4 spaces',t.inner_text('#moveInfo')
    assert 'No attacks left' in t.inner_text('.hero-turn')
    assert not t.is_visible('.condition-detail')
    assert t.evaluate("""()=>{
      const {h,m,n,w,damage,gainLife,animateAttack,missPuff}=fxTest;
      const d=animateAttack(h,m,'ranged');
      damage(m,2,{crit:true});gainLife(w,99,'Test');missPuff(n);
      for(const a of document.getAnimations())if(a.effect.target.closest('#fxLayer')){
        a.pause();a.currentTime=a.effect.getTiming().delay+a.effect.getTiming().duration*.36;
      }
      return d>0&&d<=240;
    }""")
    assert '−2' in t.inner_text('.fx-damage.critical')
    assert t.inner_text('.fx-heal')=='+'+str(t.evaluate('fxTest.w.maxLife-2'))
    assert t.inner_text('.fx-miss')=='Miss'
    if os.getenv('PREVIEW'):t.screenshot(path='/tmp/Combat42.png')
    t.evaluate('document.getAnimations().forEach(a=>a.play())')
    t.wait_for_selector('.fx-result',state='detached')
    t.mouse.move(10,10)
    assert not t.is_visible('.token-nameplate')
    t.emulate_media(reduced_motion='reduce')
    assert not t.evaluate('fxTest.combatMotion()')
    t.emulate_media(reduced_motion='no-preference')
    t.click('#settingsBtn')
    t.uncheck('#setMotion')
    t.click('.settings-modal [data-close]')
    assert t.evaluate("fxTest.animateAttack(fxTest.h,fxTest.m,'spell')")==0
    assert t.evaluate("fxTest.damage(fxTest.m,1)") == 1
    assert not t.locator('.fx-result,.fx-ring,.fx-proj').count()
    assert not errors,errors
    print('PASS catalog, hover, movement, damage, healing, miss, animation timing and opt out')
