"""Combat card viewer, full caster tray, woodland art, and Glaive movement reactions."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
app=(root/'js/app.js').read_text()
fixture="""
window.loadCards=style=>{
  window.__TEST_PACE='test';
  store.current='Host';store.settings.narrator=false;
  const preset=QUICK_PLAY.heroes.find(h=>h.style===style);
  store.characters=[{...preset,owner:'Host',id:'hero',level:1,control:'user',classCard:classCardOf(style).id}];
  store.seats=['hero'];store.encMode='custom';store.dmMode='human';
  store.custom={area:'east',items:['Squirrel','Raccoon','Fox','Rabbit'].map(art=>({kind:'Woodlan Creature',art}))};
  startTable();
  const h=G.heroes[0],m=G.monsters[0];
  window.test={h,m,paintPlay,openNpcCategory,VIEW,resolveMoveReactions,walkNpc,WALK,discardPowerUp,renderTable,snapshotGame,
    roll:()=>makeMonster(MON['Woodlan Creature'],0,1).art};
  Object.assign(G,{phase:'battle',round:1,turn:0,order:[h.id,m.id]});
  Object.assign(h,{c:10,r:8,hand:preset.powerups.slice(0,3),deck:preset.powerups.slice(3),playsUsed:0,moveLeft:4});
  Object.assign(m,{c:13,r:8,life:9,maxLife:9});
  DICE.fn=()=>.92;VIEW.pin=h.id;renderTable();
};
"""
with sync_playwright() as pw:
    t=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox']).new_page(viewport={'width':1800,'height':990})
    errors=[]
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.set_default_timeout(3000)
    t.route('**/js/app.js*',lambda r:r.fulfill(content_type='application/javascript',body=app[:app.rindex('})();')]+fixture+'})();'))
    t.goto((root/'index.html').as_uri())
    t.evaluate("loadCards('Bard')")
    def shot(name,sel='body'):
        if os.getenv('PREVIEW'):t.locator(sel).screenshot(path='/tmp/'+name+'.png')
    t.wait_for_timeout(300)
    t.evaluate('test.h.picks.slots=3;test.renderTable()')
    shot('fulltray','.tray')
    t.locator('.hand-card').last.click()
    assert t.is_visible('.game-cards .czside')
    t.keyboard.press('Escape')
    t.evaluate('test.discardPowerUp(test.h,test.h.hand[0]);test.renderTable()')
    assert t.inner_text('.discard-pile .plbl').endswith('1')
    shot('discard','.tray')
    t.click('.discard-pile .fcard')
    assert t.locator('.game-cards strong').first.inner_text()
    t.click('#czExit')
    t.locator('.spell-preview').last.click()
    shot('viewer')
    t.keyboard.press('ArrowLeft')
    t.click('#galClose')
    for w in [1920,1440,1280,1100]:
        t.set_viewport_size({'width':w,'height':920})
        shot('tray'+str(w),'.tray')
        assert t.eval_on_selector('.tray','e=>e.scrollWidth<=e.clientWidth+1'),w
    print('PASS hand, spell, discard and tray widths')
    t.set_viewport_size({'width':1600,'height':920})
    t.evaluate("loadCards('Warrior')")
    assert t.locator('.discard-pile').is_visible()
    t.evaluate('test.VIEW.pin="dm";test.renderTable()')
    for i,art in enumerate(['Squirrel','Raccoon','Fox','Rabbit']):
        suffix='NPC-04'+('' if i==0 else '-'+art)+'.webp'
        assert suffix in t.locator(f'.token[data-tok="m{i}"] .npcp').get_attribute('style')
        t.evaluate('i=>test.openNpcCategory("m"+i)',i)
        assert suffix in t.locator('dialog[open] .gal-card').get_attribute('src')
        t.locator('dialog[open] #galClose').click()
    t.evaluate('test.VIEW.pin=test.h.id;test.renderTable()')
    for state in [True,False]:
        t.evaluate('pending=>{__AI.G.aiPlay={actor:test.h.id,id:"WAR-EQP-14",pending};test.paintPlay()}',state)
        t.click('.play-face')
        assert 'Once per round' in t.inner_text('dialog[open] figcaption')
        t.keyboard.press('Escape')
        assert not t.locator('#battlePause').count()
    t.click('.pgroup[data-tcat="equip"] .plbl')
    t.keyboard.press('ArrowRight')
    assert 'Once per round' in t.inner_text('dialog[open] figcaption')
    shot('Glaive')
    t.mouse.click(7,150)
    assert not t.locator('.game-cards[open]').count()
    assert t.evaluate('new Set(Array.from({length:100},test.roll)).size===4')
    assert t.evaluate('test.snapshotGame().state.monsters.map(m=>m.art)')==['Squirrel','Raccoon','Fox','Rabbit']
    t.evaluate('test.h.reactionUsed="Other";test.done=test.resolveMoveReactions(Object.assign(test.m,{c:12}),{c:13,r:8})')
    assert not t.locator('.ask').count()
    t.evaluate('test.h.reactionUsed=false;test.done=test.resolveMoveReactions(test.m,{c:12,r:8})')
    assert not t.locator('.ask').count()
    t.evaluate('window.test.run=()=>{const {m}=test;m.c=13;test.walkNpc(m,[{c:12,r:8},{c:13,r:8}]);delete test.WALK[m.id];test.done=test.resolveMoveReactions(m,{c:13,r:8})};test.run()')
    t.get_by_role('button',name='Pass',exact=True).click()
    t.evaluate('test.done')
    assert t.evaluate('!test.h.reactionUsed && test.m.life===9')
    t.evaluate('test.run()')
    t.locator('.ask button').first.click()
    t.evaluate('test.done')
    assert t.evaluate('test.h.reactionUsed==="Glaive" && test.m.life<9 && test.m.c===13')
    assert t.evaluate('!__AI.G.log.filter(l=>l.dice).at(-1).dice.math.includes("Glaive")')
    t.evaluate('test.h.reactionUsed=false;test.run()')
    assert t.evaluate('test.h.glaiveRound===1 && !test.h.reactionUsed')
    t.evaluate('__AI.G.round++;test.run()')
    t.locator('.ask button').first.click()
    t.evaluate('test.done')
    assert t.evaluate('test.h.glaiveRound===2')
    assert not errors,errors
    print('PASS woodland art, Glaive path crossing, pass, hit, round cap and reset')
