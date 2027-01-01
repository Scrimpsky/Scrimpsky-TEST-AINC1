"""Offline check for the catalog boundary, saves and shared action styling."""
import json, os
from pathlib import Path
from playwright.sync_api import sync_playwright

archive = json.loads(Path('archive/hero-progression.json').read_text())
assert len(archive['cards']) == 118
assert all(row['card']['level'] in (2,3) for row in archive['cards'].values())
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--no-sandbox'])
    page = browser.new_page(viewport={'width':1440,'height':820})
    errors = []
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(Path('index.html').resolve().as_uri())
    page.fill('#newPlayer','Aslan')
    page.click('#join')
    ids = set(page.evaluate("Object.keys(CARD_FX)")) - set(page.evaluate("NPC_CARDS.map(c=>c.id)"))
    assert len(ids)==227 and set(ids).isdisjoint(archive['cards'])
    assert sorted(ids)==sorted(page.evaluate('Object.values(DECKS).flat().filter(c=>c.type!=="Class").map(c=>c.id)'))
    page.evaluate("""()=>{
      const a=__AI;
      a.store.characters=[{name:'Veteran',owner:'Aslan',id:'h1',style:'Warrior',level:2,
        classCard:'WAR-CLS-01',equipment:['WAR-EQP-01','D2-SET-EQP-01'],abilities:[],
        powerups:['FTR-PWR-07'],spells:[]}];
      a.mp.save();
    }""")
    page.reload()
    ch=page.evaluate('__AI.store.characters[0]')
    assert ch['equipment']==['WAR-EQP-01'] and ch['powerups']==[] and ch['level']==1
    assert ch['retiredBuild']['level']==2 and ch['retiredBuild']['powerups']==['FTR-PWR-07']
    assert page.evaluate('__AI.migrateV112()')==0
    def buttons():
        assert page.evaluate("""()=>Array.from(document.querySelectorAll(
          'button:not(.chair,.herofig,.deckback,.gal-th),select')).filter(b=>b.offsetWidth).every(b=>{
            const bg=getComputedStyle(b).backgroundImage;
            return bg.includes(b.matches('.on:enabled,.primary:enabled,.ready:enabled') ?
              '255, 240, 170':b.matches('.danger,.rm')?'115, 57, 43':'80, 53, 36');
          })""")
    buttons()
    page.evaluate("""()=>{const a=__AI;a.store.seats=['h1'];a.mp.startTable();a.renderTable()}""")
    page.wait_for_selector('#startBattle',state='attached',timeout=3000)
    buttons()
    assert not errors, errors
    print('PASS archive, active IDs, save migration, tavern and combat controls')
