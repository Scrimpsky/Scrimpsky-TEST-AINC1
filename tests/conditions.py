"""Check condition timing, sidebar details and the real token and log renderers."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os
root=Path(__file__).resolve().parents[1]
app=(root/'js/app.js').read_text()
fixture="""
window.beginEffects=()=>{
  store.current='Host';store.settings.narrator=false;
  store.characters=['Warrior','Wizard'].map((style,i)=>({
    id:'u'+i,name:i?'Oswin':'Garran',owner:'Host',control:'npc',level:1,style,
    classCard:classCardOf(style).id,equipment:[],abilities:[],powerups:[],spells:[]}));
  for(const c of store.characters){
    const preset=QUICK_PLAY.heroes.find(h=>h.style===c.style);
    for(const group of CGROUPS)c[group]=preset[group].slice();
  }
  store.seats=['u0','u1'];store.encMode='custom';store.dmMode='auto';
  store.custom={area:'east',items:[{kind:'Skeleton Archer'},{kind:'Skeleton Warrior'}]};
  startTable();
  const [h,w]=G.heroes,[m]=G.monsters;
  Object.assign(G,{phase:'battle',round:1,turn:0,order:[h.id,m.id,w.id]});
  VIEW.pin='dm';
  poison(h,2,m);
  studioBuff(w,m,'L1X-028',{speed:-2},'bearerEndNextTurn');
  addFx(w,{tough:1},'ownerNextTurn',h,'Protection');
  renderTable();
  window.checks={h,w,m,poison,tickPoison,addFx,expireEndOfTurn,applyProne,retainEffects,renderTable,
    player:()=>{VIEW.pin=h.id;renderTable()},log:()=>G.log.map(l=>l.b||'').join(' ')};
};
"""
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    t=b.new_page(viewport={'width':1600,'height':960})
    t.set_default_timeout(4000)
    errors=[]
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.route('**/js/app.js*',lambda r:r.fulfill(content_type='application/javascript',body=app[:app.rindex('})();')]+fixture+'})();'))
    t.goto((root/'index.html').as_uri())
    t.evaluate('beginEffects()')
    assert t.locator('#map .token-effects').count()==3
    assert not t.locator('#map [title],#map title,#map .tcard').count()
    assert not t.is_visible('.turn-info')
    assert 'Garran has been poisoned for 2 turns!' in t.inner_text('.journal')
    assert 'Winter’s Grip' in t.inner_text('.journal')
    t.hover('[data-tok="h0"]')
    assert not t.is_visible('.condition-detail')
    t.hover('#heroList .sigil-poison')
    tip=t.locator('.condition-detail')
    assert '2 more' in tip.inner_text() and 'Skeleton Archer' in tip.inner_text()
    t.hover('#foeList .sigil-frost')
    assert 'next turn' in tip.inner_text() and 'Oswin' in tip.inner_text() and 'Speed −2' in tip.inner_text()
    assert tip.bounding_box()['x']>=t.locator('.side').bounding_box()['x']
    assert t.evaluate('''()=>{
        const a=document.querySelector('[data-tok="m0"] .sigil').getBoundingClientRect();
        const b=document.querySelector('[data-tok="m1"] .mbadge').getBoundingClientRect();
        return a.right<=b.left||a.bottom<=b.top||a.left>=b.right||a.top>=b.bottom;
    }''')
    if os.getenv('PREVIEW'):
        t.locator('.side').screenshot(path='/tmp/Conditions.png')
        t.locator('.journal').screenshot(path='/tmp/Journal.png')
        t.screenshot(path='/tmp/Board41.png')
    t.evaluate("""()=>{
      const {h,m,tickPoison,expireEndOfTurn,renderTable}=checks;
      tickPoison(h);expireEndOfTurn(m);renderTable()
    }""")
    assert t.locator('#foeList .sigil-frost').count()==1
    t.hover('#heroList .sigil-poison')
    assert '1 more' in tip.inner_text()
    t.evaluate("""()=>{
      const {h,m,tickPoison,expireEndOfTurn,renderTable}=checks;
      tickPoison(h);m.turnCount++;expireEndOfTurn(m);renderTable()
    }""")
    assert t.locator('.sigil-poison,.sigil-frost').count()==0
    assert "Garran's poison has subsided." in t.inner_text('.journal')
    assert 'Winter’s Grip ended for Skeleton Archer' in t.inner_text('.journal')
    t.evaluate('checks.applyProne(checks.h,checks.m);checks.player()')
    t.hover('#cmdPanel .sigil-prone')
    assert 'halved' in tip.inner_text()
    t.evaluate('checks.retainEffects(checks.h,f=>!f.prone);checks.renderTable()')
    assert not t.locator('.sigil-prone').count()
    assert 'back on their feet' in t.inner_text('.journal')
    t.evaluate('''()=>{
      const {h,m,addFx,expireEndOfTurn,renderTable}=checks;
      addFx(h,{tough:2},'ownerEndNextTurn',m,'Barrier');
      addFx(h,{silenced:true},'ownerEndNextTurn',m,'Lullaby');
      addFx(h,{speedZero:true},'ownerEndNextTurn',m,'Snare');
      expireEndOfTurn(h);renderTable()
    }''')
    assert t.locator('#cmdPanel .status-chip').count()==3
    assert t.locator('[data-tok="h0"] .sigil').count()==2
    t.evaluate('checks.m.turnCount++;checks.expireEndOfTurn(checks.m);checks.renderTable()')
    assert t.locator('#cmdPanel .status-chip').count()==0
    assert not errors,errors
    print('PASS poison ticks, Winter’s Grip expiry, early removal, both rosters, player sheet and quiet map')
