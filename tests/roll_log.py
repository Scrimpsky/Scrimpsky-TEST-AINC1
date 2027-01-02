"""Actual combat rolls must survive the default log, full log and snapshots."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
app=(root/'js/app.js').read_text()
fixture="""
window.auditRolls=async()=>{
  window.__TEST_PACE='test';
  store.current='Host';store.settings.narrator=false;
  store.characters=[{name:'Garran',owner:'Host',id:'war',level:1,style:'Warrior',
    classCard:classCardOf('Warrior').id,equipment:[],abilities:[],powerups:[],spells:[]}];
  store.seats=['war'];store.encMode='custom';store.dmMode='human';
  store.custom={area:'east',items:[{kind:'Skeleton Warrior'}]};
  startTable();
  const h=G.heroes[0],m=G.monsters[0];
  Object.assign(h,{c:10,r:8});
  Object.assign(m,{c:11,r:8});
  let dice=[.93,.17];
  DICE.fn=()=>dice.shift()??.55;
  await startBattle();
  if(current()!==h)throw Error('unexpected order');
  const init=G.log.filter(l=>l.dice);
  if(init.length!==2||!init.every(l=>l.dice.math.endsWith(' = '+[h,m].find(u=>l.dice.title.startsWith(u.name)).initRoll)))throw Error('initiative');
  resolveSpellSave(h,m,{name:'Entangle',d6:2,dc:5});
  applyProne(m,h);
  h.fx.push({atk:-1,label:'Weakened'});
  G.atk=newAttack(h);G.atk.target=m.id;
  dice=[.19,.93];await rollHeroDice();
  renderTable();
  window.rollSnapshot=()=>snapshotGame().state.log;
};
"""
with sync_playwright() as pw:
    t=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox']).new_page(viewport={'width':1500,'height':960})
    errors=[]
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.route('**/js/app.js*',lambda r:r.fulfill(content_type='application/javascript',body=app[:app.rindex('})();')]+fixture+'})();'))
    t.goto((root/'index.html').as_uri())
    t.evaluate('auditRolls()')
    log=t.locator('.journal .loglines')
    text=log.inner_text()
    print(text)
    assert 'd6 2, 6 (keep 6)' in text and '− 1 Weakened' in text and 'CRITICAL HIT' in text
    assert 'Entangle save' in text and 'vs DC 5' in text and 'FAILED' in text
    assert text.count('Initiative')==2 and 'Speed' in text
    assert t.evaluate('rollSnapshot().filter(e=>e.dice).length')==4
    if os.getenv('PREVIEW'):
        t.locator('.journal .log').screenshot(path='/tmp/rolls.png')
    t.click('#logFull')
    assert 'Weakened' in log.inner_text() and 'd6 2, 6' in log.inner_text()
    assert not errors,errors
    print('PASS initiative, save, advantage, penalty, critical, full log and snapshot')
