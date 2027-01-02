"""Exercise a human Druid through the real battle controls."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
app=(root/'js/app.js').read_text()
fixture="""
window.place=(c,r)=>({x:hexPx(c,r).x/GR.imgW,y:hexPx(c,r).y/GR.imgH});
window.sic=()=>{const h=current(),id='D2-DRU-PWR-04';h.hand=[id];h.playsUsed=0;playOptions(h,id)[0].fn()};
window.stagTest=()=>{
  window.__TEST_PACE='test';
  store.current='Test';
  store.characters=['Druid','Warrior'].map((style,i)=>({
    name:style,owner:'Test',id:'char'+i,level:1,style,classCard:classCardOf(style).id,
    equipment:[],abilities:[],powerups:[],spells:i?[]:['DRU-SPL-21']}));
  store.seats=store.characters.map(x=>x.id);
  store.encMode='custom';
  store.custom={area:'east',items:[{kind:'Skeleton Warrior'},{kind:'Skeleton Mage'}]};
  startTable();
  const [h,w]=G.heroes,s=compOf(h,'stag'),[a,b]=G.monsters;
  Object.assign(G,{phase:'battle',turn:0,order:[h.id,w.id,a.id,b.id],round:1,busy:false,dmMode:'human'});
  for(const u of [h,w,s])Object.assign(u,{control:'user',turnCount:1,moveLeft:u===s?0:3});
  [h,s,a,b,w].forEach((u,i)=>Object.assign(u,{c:[10,11,14,15,9][i],r:8}));
  h.attacks=[{kind:'normal',uid:'n'}];DICE.fn=()=>.6;VIEW.pin=null;SET().view='follow';renderTable();
};
window.probe=()=>({busy:G.busy,turn:current()?.name,view:viewer(),step:PICK.react?.stag,
  xy:[G.comps[0].c,G.comps[0].r],hp:G.monsters.map(m=>m.life),undo:UNDO.stack.length});
"""
with sync_playwright() as pw:
    t=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox']).new_page(viewport={'width':1366,'height':768})
    errors=[]
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.set_default_timeout(2200)
    t.route('**/js/app.js*',lambda r:r.fulfill(content_type='application/javascript',
        body=app[:app.rindex('})();')]+fixture+'})();'))
    t.goto((root/'index.html').as_uri())
    t.evaluate('stagTest()')
    t.click('#endTurn')
    assert not errors,errors
    assert t.evaluate('probe().step')=='move'
    assert t.is_enabled('#undo') and t.is_visible('#stagStay')
    assert t.evaluate("probe().view.id===__AI.G.heroes[0].id")
    t.click('#undo')
    assert t.is_enabled('#endTurn') and not t.evaluate('probe().busy')
    def at(c,r):
        return t.evaluate("""([c,r])=>{
          const b=document.getElementById('map').getBoundingClientRect(),p=place(c,r);
          return [b.left+b.width*p.x,b.top+b.height*p.y]
        }""",[c,r])
    def move(drag=False):
        if drag:
            t.mouse.move(*at(11,8))
            t.mouse.down()
            t.mouse.move(*at(13,8),steps=10)
            t.mouse.up()
        else:
            t.mouse.click(*at(13,8))
        t.wait_for_selector('[data-stag-hit]')
        assert t.evaluate('probe().xy')==[13,8]
    t.click('#endTurn')
    move()
    t.keyboard.press('Control+z')
    assert t.evaluate('probe().xy')==[11,8] and t.is_enabled('#endTurn')
    t.click('#endTurn')
    move(True)
    t.click('[data-stag-hit]')
    t.wait_for_function("probe().turn==='Warrior'")
    assert t.evaluate('probe().hp')==[1,2]
    t.click('#undo')
    assert t.evaluate('probe().hp')==[2,2] and t.evaluate('probe().xy')==[11,8]
    t.click('#endTurn')
    t.click('#stagSkip')
    t.wait_for_function("probe().turn==='Warrior'")
    assert t.evaluate('probe().hp')==[2,2]
    t.click('#undo')
    t.click('#endTurn')
    t.click('#stagStay')
    t.wait_for_function("probe().turn==='Warrior'")
    t.click('#undo')
    t.evaluate("""()=>{const g=__AI.G;g.comps[0].c=13;g.monsters[1].c=12;g.comps[0].fx=[{held:true}];__AI.renderTable()}""")
    t.click('#endTurn')
    t.click('#stagStay')
    assert t.locator('[data-stag-hit]').count()==2
    t.click('.token[data-tok="m1"]')
    t.wait_for_function("probe().turn==='Warrior'")
    assert t.evaluate('probe().hp')==[2,1]
    t.click('#undo')
    t.evaluate('sic()')
    t.wait_for_selector('#stagStay')
    t.click('#stagStay')
    t.click('#stagSkip')
    assert t.evaluate('probe().turn')=='Druid' and t.is_enabled('#endTurn')
    t.click('#endTurn')
    t.click('#stagSkip')
    t.wait_for_function("probe().turn==='Warrior'")
    t.click('#undo')
    t.evaluate('__AI.G.comps[0].life=0;__AI.renderTable()')
    t.click('#endTurn')
    t.wait_for_function("probe().turn==='Warrior'")
    assert not errors,errors
    print('PASS Stag move, drag, stay, target selection, skip, Undo, Sic ’Em and fallen Stag')
    t.reload()
    t.evaluate('stagTest()')
    t.click('[data-sel="spell|DRU-SPL-21"]')
    t.click("#czSelect")
    t.click('#attackBtn')
    t.click('#rollAtk')
    assert t.is_disabled('#endTurn')
    t.click('#applyDmg')
    assert t.is_enabled('#undo') and t.is_enabled('#endTurn')
    t.click('#endTurn')
    t.click('#undo')
    assert t.is_enabled('#endTurn') and t.evaluate('probe().hp')==[1,2]
    t.click('#endTurn')
    t.click('#stagSkip')
    t.wait_for_function("probe().turn==='Warrior'")
    assert not errors,errors
    print('PASS Floating Mote, finish damage, Stag step and Undo')
