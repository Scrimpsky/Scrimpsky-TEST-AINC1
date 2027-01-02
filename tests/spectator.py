"""Exercise the real host publisher and player snapshot renderer with an in-memory transport."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
net="""
window.connectTest=remote=>{
  me={nick:remote?'Guest':'Host'};
  roster={chars:[],staged:[],members:[{role:'dm',nick:'Host',online:true},{role:'player',nick:'Guest',online:true}]};
  ws={readyState:1,send:raw=>{const msg=JSON.parse(raw);if(msg.t==='state')window.sent=msg.per.Guest; if(msg.t==='fx'&&msg.fx[0]==='outcome')window.lastCue=msg.fx}};
  Object.assign(MP,{active:true,role:remote?'player':'dm',remote});
  window.receiveTest=applyState;window.receiveCue=playFx;
};
"""
app="""
window.fixture=()=>{
  const s=store;
  s.current='Host';s.settings.narrator=false;
  s.characters=['Host','Guest'].map((owner,i)=>({
    id:'c'+i,name:i?'Alaric':'Maeve',style:i?'Warrior':'Druid',owner,remoteOf:i?'Guest':undefined,level:1,
    control:i?'user':'npc',classCard:i?'WAR-CLS-01':'DRU-CLS-01',
    spells:[],abilities:[],equipment:i?['WAR-EQP-01']:[],powerups:[]}));
  s.seats=['c0','c1'];s.encMode='custom';s.dmMode='auto';
  s.custom={area:'east',items:['Skeleton Warrior','Skeleton Archer','Skeleton Mage','Skeleton Champion'].map(kind=>({kind,label:''}))};
  window.__TEST_PACE='test';CONFIG.autoDmDelayMs=1000;
  startTable();
  const [h,p]=G.heroes;
  Object.assign(G,{phase:'battle',round:1,turn:0,order:[h.id,p.id,...G.monsters.map(m=>m.id)],aiTurn:h.id});
  h.hand=['D2-UNI-PWR-07','FTR-PWR-08'];h.life=h.maxLife-1;h.playsUsed=0;
  p.hand=['FTR-PWR-02'];p.deck=['FTR-PWR-08'];p.picks.slots=2;
  window.refill=()=>{refillPU(p);renderTable()};
  window.play=()=>{playCard(h,h.hand[0]).then(()=>window.resolved=true)};
  window.attack=()=>{const m=G.monsters[0];m.c=11;h.c=10;h.r=m.r=8;
    G.turn=2;G.aiTurn=null;h.hand=[];renderTable();monsterAttack(m,h)};
  window.statusOfAI=()=>[h.life,h.hand.length,h.playsUsed];
  resolveSpellSave(h,G.monsters[0],{name:"Entangle",d6:2,dc:5});
  VIEW.pin='dm';renderTable();
};
"""
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    errors=[]
    def page(remote):
        t=browser.new_page(viewport={'width':1720,'height':960})
        t.set_default_timeout(4500)
        t.on('pageerror',lambda e:(errors.append(str(e)),print(e)))
        for js,fixture in [('net',net),('app',app)]:
            src=(root/('js/'+js+'.js')).read_text()
            body=src[:src.rindex('})();')]+fixture+'})();'
            t.route('**/js/'+js+'.js*',lambda r,req,body=body:r.fulfill(content_type='application/javascript',body=body))
        t.goto((root/'index.html').as_uri())
        t.evaluate('connectTest',remote)
        return t
    host=page(False)
    guest=page(True)
    host.evaluate('fixture()')
    host.wait_for_function('window.sent?.state.phase==="battle"')
    guest.evaluate('receiveTest',host.evaluate('sent'))
    assert "vs DC 5" in guest.inner_text(".journal .dice-line")
    assert guest.inner_text(".journal .dice-line")==host.inner_text(".journal .dice-line")
    tray=guest.locator('.tray .hand-card').first
    before=tray.bounding_box()
    for width in [1024,1366,1720]:
        host.set_viewport_size(dict(width=width,height=960))
        row=host.locator('.npcfan').bounding_box()
        cards=[el.bounding_box() for el in host.locator('.npccard').all()]
        assert len(cards)==4 and cards[-1]['x']+cards[-1]['width']-cards[0]['x']>.7*row['width'],cards
        assert all(a['x']+a['width']<b['x'] for a,b in zip(cards,cards[1:]))
    host.evaluate('''()=>{
      const a=__AI,g=a.G;window.rosterCopy=g.monsters;
      g.monsters=Array.from({length:16},(_,i)=>({...rosterCopy[i%4],id:'extra'+i}));
      a.renderTable();
    }''')
    assert host.locator('.npcfan').evaluate('r=>r.scrollWidth>r.clientWidth && r.firstElementChild.offsetLeft>=0')
    assert host.locator('.nc-cap b').evaluate_all('els=>els.every(x=>x.getBoundingClientRect().right<=x.parentNode.getBoundingClientRect().right)')
    host.evaluate('__AI.G.monsters=rosterCopy;__AI.renderTable()')
    original=host.evaluate('statusOfAI()')
    host.evaluate('play()')
    host.wait_for_function('window.sent.state.aiPlay?.pending')
    snap=host.evaluate('sent')
    assert snap['state']['heroes'][0]['hand']==['hidden','hidden']
    guest.evaluate('receiveTest',snap)
    for t in (host,guest):
        t.wait_for_function('document.querySelector(".play-face")?.naturalWidth>0')
        slot=t.locator('#aiPlay')
        assert 'Second Wind' in slot.inner_text() and 'Maeve' in slot.inner_text()
        assert slot.bounding_box()['x']+slot.bounding_box()['width']<=t.locator('.tray').bounding_box()['x']
    assert before==tray.bounding_box()
    assert original==host.evaluate('statusOfAI()')
    if os.getenv('PREVIEW'):
        host.locator('.npcfan').screenshot(path='/tmp/row.png')
        guest.locator('#aiPlay').screenshot(path='/tmp/card.png')
    host.wait_for_function('window.resolved')
    assert host.evaluate('statusOfAI()')==[original[0]+1,1,1]
    print('PASS selection precedes healing and discard, private hand masked, player deck undisturbed')
    cue=host.evaluate('lastCue')
    assert cue[:1]==['outcome'] and cue[1][:3]==['h0','heal',1],cue
    guest.evaluate('receiveCue',cue)
    assert guest.inner_text('.fx-heal')=='+1'
    print('PASS shared healing feedback')
    host.evaluate('refill()')
    host.wait_for_function('sent.state.heroes[1].drawCount===1')
    guest.evaluate('receiveTest',host.evaluate('sent'))
    assert guest.evaluate('document.querySelectorAll(".hand-card")[1].getAnimations().length')==1
    guest.evaluate('receiveTest',host.evaluate('sent'))
    assert guest.evaluate('document.querySelectorAll(".hand-card")[1].getAnimations().length')==0
    print('PASS owner draw animation plays once')
    host.evaluate('attack()')
    host.wait_for_selector('#aiPlay[data-kind=enemy][data-pending=true]')
    host.click('#pauseBattle')
    host.wait_for_timeout(1100)
    assert host.evaluate('__AI.G.aiPlay.pending && !__AI.G.monsters[0].attacked')
    host.click('#confirmStop')
    assert host.locator('#aiPlay').is_hidden()
    print('PASS enemy selection, pause and stop')
    host.evaluate('fixture()')
    host.evaluate('''()=>{
      const a=__AI,g=a.G,h=g.heroes[0],m=g.monsters[0];
      Object.assign(h,{c:10,r:8,hand:[],moveLeft:0,attacks:[{uid:'hit',kind:'normal'}]});
      h.cards.equipment=['WAR-EQP-01'];h.cards.abilities=['D2-UNI-ABL-03'];
      h.fx.push({prone:true});Object.assign(m,{c:11,r:8});
      CONFIG.autoDmDelayMs=400; CONFIG.heroAI.delayMs=50;
      a.mp.autoHeroTurn(h);
    }''')
    host.wait_for_function("__AI.G.aiPlay?.id==='D2-UNI-ABL-03' && __AI.G.aiPlay.pending")
    assert host.evaluate('__AI.G.heroes[0].fx.some(f=>f.prone)')
    host.wait_for_function("__AI.G.aiPlay?.id==='WAR-EQP-01' && __AI.G.aiPlay.pending")
    assert host.evaluate('__AI.G.atk.d6===null && !__AI.G.heroes[0].fx.some(f=>f.prone)')
    host.click('#stopBattle')
    host.click('#confirmStop')
    assert not errors,errors
    print('PASS AI chooses ability before standing and weapon before rolling')
    host.evaluate('fixture()')
    host.evaluate('''()=>{
      const a=__AI,g=a.G,h=g.heroes[0],m=g.monsters[0];
      Object.assign(h,{c:10,r:8,hand:[],moveLeft:0,spells:['L1X-028'],attacks:[{uid:'hit',kind:'normal'}]});
      Object.assign(m,{c:12,r:8});
      a.mp.autoHeroTurn(h);
    }''')
    host.wait_for_function("__AI.G.aiPlay?.id==='L1X-028' && __AI.G.aiPlay.pending")
    assert host.evaluate("!__AI.G.heroes[0].spellDown.has('L1X-028')")
    host.wait_for_function("__AI.G.heroes[0].spellDown.has('L1X-028')")
    assert not errors,errors
    print('PASS AI spell shown before flipping')
