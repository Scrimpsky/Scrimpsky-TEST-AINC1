"""Deterministic hits against both sides, using real reaction and roll controls."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
app = (root/'js/app.js').read_text()
fixture = """
const originalOutcome=showOutcome;
showOutcome=(u,...args)=>{window.cues.push(args);return originalOutcome(u,...args);};
window.setupHit=(side, card, dm='auto')=>{
  window.cues=[];
  window.__TEST_PACE='test';
  store.current='Test';
  store.settings.narrator=false;
  store.characters=[{name:'Tor',owner:'Test',id:'char0',level:1,style:'Warrior',
    classCard:classCardOf('Warrior').id,equipment:[],abilities:[],powerups:[],spells:[]}];
  store.seats=['char0'];
  store.encMode='custom';
  store.custom={area:'east',items:[{kind:'Skeleton Warrior'}]};
  startTable();
  const h=G.heroes[0], m=G.monsters[0];
  Object.assign(G,{phase:'battle',turn:side==='enemy'?1:0,order:[h.id,m.id],round:1,busy:false,dmMode:dm});
  Object.assign(h,{c:10,r:8,control:'user',turnCount:1,moveLeft:3,hand:card?[card]:[],playsUsed:0,
    attacks:[{kind:'normal',uid:'n'}]});
  Object.assign(m,{c:11,r:8,life:8,maxLife:8});
  let rolls=0; DICE.fn=()=>card==='D2-UNI-PWR-10' && !rolls++ ? 0 : .6; VIEW.pin=null; SET().view='follow';
  window.hp=()=>[h.life,m.life,!!h.reactionUsed,!!G.atk];
  window.done=false;
  if(side==='enemy'){
    renderTable();
    resolveNpcAttack(m,h,{name:'Sword',melee:true,dmg:2,atk:5}).then(()=>window.done=true);
  }else{
    UI.armed[h.id]=turnKey(); G.atk=newAttack(h); G.atk.target=m.id; renderTable();
  }
};
"""
with sync_playwright() as pw:
    t=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox']).new_page()
    errors=[]
    t.on('pageerror',lambda e:(errors.append(str(e)),print(e)))
    t.set_default_timeout(4000)
    t.route('**/js/app.js*',lambda r:r.fulfill(content_type='application/javascript',
        body=app[:app.rindex('})();')]+fixture+'})();'))
    t.goto((root/'index.html').as_uri())
    for choice in ['Play Brace','No','Play Arcane Shield','Stop']:
        t.evaluate("card=>setupHit('enemy',card)",'WIZ-PWR-04' if choice=='Play Arcane Shield' else 'FTR-PWR-08')
        before=t.evaluate('hp()[0]')
        t.wait_for_selector('.ask')
        t.wait_for_timeout(400)
        assert t.evaluate('hp()[0]')==before
        assert not t.evaluate('cues')
        assert 'd6 4 +' in t.inner_text('.dice-line') and 'vs Toughness' in t.inner_text('.dice-line')
        if choice=='Stop':
            t.click('.ask .danger')
            t.click('#resumeBattle')
            assert t.is_visible('.ask')
            t.click('.ask .danger')
            t.click('#confirmStop')
            t.wait_for_timeout(400)
            assert t.evaluate("!done && __AI.G.over==='stopped' && hp()[0]")==before
            continue
        t.get_by_role('button',name=choice,exact=True).click()
        t.wait_for_function('done')
        health,_,used,_=t.evaluate('hp()')
        assert health==before-{'Play Brace':1,'No':2,'Play Arcane Shield':0}[choice]
        assert used==(choice!='No')
        cues=t.evaluate('cues')
        assert len(cues)==1 and cues[0][:2]==['block' if choice=='Play Arcane Shield' else 'damage',before-health],cues
        if choice=='Play Brace':assert cues[0][3]==1,cues
        if choice=='Play Arcane Shield':
            assert 'avoids' in t.locator('.log').inner_text()
        print('PASS enemy hit',choice)
    for choice in ['auto','Power Hit','Pass','human']:
        card='FTR-PWR-02' if choice in ('Power Hit','Pass') else ''
        dm='human' if choice=='human' else 'auto'
        t.evaluate('args=>setupHit("player",...args)',[card,dm])
        t.click('#rollAtk')
        if card:
            t.wait_for_selector('.ask')
            assert t.evaluate('hp()[1]')==8
            t.get_by_role('button',name=choice,exact=True).click()
        if dm=='human':
            assert t.evaluate('hp()[1]')==8
            t.click('#applyDmg')
        t.wait_for_function('!hp()[3]')
        assert t.evaluate('hp()[1]')==(6 if choice=='Power Hit' else 7),t.evaluate('hp()')
        assert 'vs Toughness' in t.locator('.log').inner_text()
        assert 'd6 4 +' in t.locator('.dice-line').first.inner_text()
        print('PASS player hit',choice)
    t.click('#logFull')
    assert 'Toughness' in t.locator('.log').inner_text()
    t.click('#logFull')
    t.evaluate("setupHit('player','D2-UNI-PWR-10')")
    t.click('#rollAtk')
    t.get_by_role('button',name='Try Again',exact=True).click()
    t.wait_for_function('!hp()[3]')
    assert t.evaluate('hp()[1]')<8
    assert 'Try Again reroll' in t.locator('.log').inner_text()
    assert t.locator('.dice-line').count()==2
    assert 'd6 1' in t.locator('.dice-line').last.inner_text()
    print('PASS miss, reroll and automatic hit resolution')
    t.click('#leave')
    assert 'Leave encounter?' in t.locator('#battlePause').inner_text()
    t.click('#confirmStop')
    t.wait_for_selector('body.lobby')
    assert not errors,errors
