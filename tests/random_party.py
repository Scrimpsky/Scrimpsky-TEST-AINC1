import os
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    t=b.new_page(viewport={'width':1440,'height':900})
    t.on('pageerror',lambda e:print(e))
    t.set_default_timeout(3500)
    t.goto((Path(__file__).resolve().parents[1]/'index.html').as_uri())
    t.fill('#newPlayer','Host')
    t.click('#join')
    def party():
        return t.locator('.roll-row span').all_inner_texts()
    t.click('#generateParty')
    first=party()
    assert len(set(first))==6
    t.click('[data-lock="1"]')
    t.click('[data-roll="0"]')
    assert first[0]!=party()[0] and first[1:]==party()[1:]
    for i in range(20):
        before=party()
        t.locator('#rerollAll').evaluate('e=>e.click()')
        assert len(set(party()))==6 and set(party())!=set(before) and first[1]==party()[1]
    if os.getenv('PREVIEW'):t.locator('dialog[open]').screenshot(path='/tmp/Party.png')
    t.click('[data-load]')
    assert t.locator('.cat-tile').count()==0 and t.locator('.stg.npc').count()==6
    t.locator('[data-saveguest]').first.click()
    assert t.evaluate("JSON.parse(localStorage['adventuresInc.v1']).characters.length")==1
    t.locator('[data-unstage]').last.click()
    t.click('#generateParty')
    assert first[1]==party()[1] and len(party())==6
    t.click('[data-cancel]')
    assert t.locator('.stg').count()==5
    t.click('#joinTable')
    assert t.evaluate('__AI.G.heroes.length')==5
    print('PASS temporary NPCs, unique parties, locking, reroll, save, fill, cancel and start')
