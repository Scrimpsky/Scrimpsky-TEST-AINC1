import os
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    t=b.new_page(viewport={'width':2048,'height':1050})
    t.on('pageerror',lambda e:print(e))
    t.set_default_timeout(3500)
    t.goto((Path(__file__).resolve().parents[1]/'index.html').as_uri())
    t.fill('#newPlayer','Host')
    t.click('#join')
    from collections import Counter
    def layout():
        return [t.locator(sel).bounding_box() for sel in ('#tavernSeats','.stagepanel')]
    empty=layout()
    t.click('#generateParty')
    t.click('[data-load]')
    assert layout()==empty
    t.locator('[data-saveguest]').first.click()
    if os.getenv('PREVIEW'):t.locator('.stagepanel').screenshot(path='/tmp/Adventure-Party.png')
    t.click('#presets')
    t.click('[data-scenario="0"]')
    t.click('[data-diff="Hard"]')
    assert '19 / 18 EP' in t.inner_text('#qpRoster')
    if os.getenv('PREVIEW'):t.locator('dialog[open]').screenshot(path='/tmp/Watch.png')
    t.click('[data-load]')
    def roster():
        return Counter(t.evaluate('__AI.store.custom.items.map(x=>x.kind)'))
    assert roster()=={'Skeleton Champion':1,'Skeleton Warrior':6,'Skeleton Archer':3,'Skeleton Mage':1},roster()
    t.click('#dmSetup')
    for i in range(4):t.click('[data-plus="Skeleton Champion"]')
    expected=roster()
    assert expected['Skeleton Champion']==5
    t.fill('#encName','Legion')
    t.click('#encSave')
    t.click('#encClear')
    t.click('#encLoad')
    assert roster()==expected
    t.click('#encUse')
    assert t.evaluate('__AI.G.monsters.length===15 && new Set(__AI.G.monsters.map(m=>m.c+","+m.r)).size===15')
    print('PASS party geometry, hard roster, custom duplicates, save, reload and deployment')
    b.close()
