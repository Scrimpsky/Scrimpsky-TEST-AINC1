"""Quick play and drag-to-remove through the real creator and DM panel."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    t=b.new_page(viewport={'width':1440,'height':850})
    errors=[]
    t.on('pageerror',lambda e:(errors.append(str(e)),print(e)))
    t.set_default_timeout(3500)
    app=(root/'js/app.js').read_text()
    hooks='window.q={presetItems,cleanItems,encEp,store,C,typeOfStyle,classCardOf,get game(){return G}};'
    t.route('**/js/app.js*',lambda r:r.fulfill(content_type='application/javascript',body=app[:app.rindex('})();')]+hooks+'})();'))
    t.goto((root/'index.html').as_uri())
    t.fill('#newPlayer','Aslan')
    t.click('#join')
    t.evaluate("""()=>{
      for(const p of QUICK_PLAY.encounters){
        if(!q.C.maps.some(m=>m.id===p.map)||!q.C.monsterAreas[p.area]) throw Error(p.name)
        for(let n=1;n<=6;n++) for(const [d,sign] of [['Light',-1],['Standard',0],['Hard',1]]){
          const items=q.presetItems(p,n,d)
          if(p.map==="goblin-lair" && items.filter(it=>it.kind==="Skeleton Champion").length!==Number(d==="Hard")) throw Error(d+n)
          if(p.map==="goblin-lair" && items.some(it=>!it.kind.startsWith("Skeleton "))) throw Error(d+n)
          if(!items.length || JSON.stringify(q.cleanItems(items))!==JSON.stringify(items)
            || Math.sign(q.encEp(items,1)-q.C.epBudget(n,1))!==sign)
              throw Error(p.name+' '+d+n+JSON.stringify(items))
        }
      }
    }""")
    print('PASS encounter budgets and quantities')
    heroes=t.evaluate('QUICK_PLAY.heroes.map(h=>({...h,type:q.typeOfStyle(h.style),id:q.classCardOf(h.style).id}))')
    assert len(set(h['name'] for h in heroes))==len(set(h['style'] for h in heroes))==10
    def shot(name):
        if os.getenv('PREVIEW'):t.locator('dialog[open]').screenshot(path='/tmp/'+name+'.png')
    assert all(len(h['name'].split())==1 for h in heroes)
    for i,h in enumerate(heroes):
        t.click('#create')
        t.click(f'[data-deck="{h["type"]}"]')
        t.click(f'[data-hero="{h["id"]}"]')
        t.click('#czPremade')
        if i==0:
            t.click('dialog[open] [data-cancel]')
            assert t.is_visible('#czSelect')
            t.click('#czPremade')
        if h['style']=='Ranger':shot('Premade')
        t.click('dialog[open] [data-load]')
        assert t.is_enabled('#crSave'),h['style']
        advice=t.locator(".deck-check summary")
        if advice.count():
            assert h['style']=='Wizard' and 'no basic attack' in advice.get_attribute('title')
        t.click('#crSave')
        ch=t.evaluate('q.store.characters.at(-1)')
        for k in ['name','style','abilities','equipment','powerups','spells']:
            assert ch[k]==h[k],(k,h['style'],ch[k],h[k])
        if i==0: t.click('[data-stage]')
    print('PASS ten loadouts via creator')
    ranger=t.evaluate("q.store.characters.find(c=>c.style==='Ranger').id")
    t.click(f'[data-edit="{ranger}"]')
    for g in ['equipment','abilities','powerups','spells']:
        if g=='spells':t.click('#crSpells')
        picks=t.locator(f'[data-chz^="{g}|"]')
        n=picks.count()
        picks.first.drag_to(t.locator('#crName'))
        assert picks.count()==n
        picks.first.drag_to(t.locator('.cr2-pool'))
        assert picks.count()==n-1,(g,picks.count())
        assert t.is_disabled('#crSave')
    t.click('#crCancel2')
    print('PASS drag out, cancelled drags, all four groups')
    t.click('#presets')
    for i in range(6):
        t.click(f'[data-scenario="{i}"]')
        t.wait_for_function('document.querySelector(".qp-land img").naturalWidth>0')
    t.click('[data-scenario="0"]')
    t.click('[data-diff="Hard"]')
    t.wait_for_function("document.querySelectorAll('#qpRoster .ctok').length===1")
    if os.getenv('PREVIEW'):
        t.locator('#qpRoster .ctok').evaluate_all("""els=>Promise.all(els.map(el=>{
            const img=new Image()
            img.src=getComputedStyle(el).backgroundImage.slice(5,-2)
            return img.decode()
        }))""")
    shot('Encounters')
    t.click('[data-load]')
    assert t.evaluate('q.store.encMode==="custom" && q.store.mapId==="goblin-lair" && q.encEp(q.store.custom.items)===4')
    t.click('#dmSetup')
    t.click('#presets')
    t.click('[data-scenario="1"]')
    t.click('.qp-wide > footer [data-load]')
    if os.getenv('PREVIEW'):t.locator('#replaceEncounter').screenshot(path='/tmp/Replace-Encounter.png')
    t.click('#replaceEncounter [data-cancel]')
    assert t.evaluate('q.store.mapId==="goblin-lair"')
    t.click('.qp-wide > footer [data-load]')
    t.click('#replaceEncounter [data-load]')
    assert t.evaluate('q.store.mapId==="MAP-RIVR-04" && q.store.custom.area==="north"')
    t.click('#encUse')
    assert t.evaluate('q.game.heroes.length===1 && q.game.monsters.length===2')
    assert not errors,errors
    print('PASS encounter preview, load, replace and battle setup')
    b.close()
