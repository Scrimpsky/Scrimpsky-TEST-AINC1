"""Exercise editing through the real level-one creator controls."""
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
    t.goto((root/'index.html').as_uri())
    def shot(name):
        if os.getenv('PREVIEW'):t.screenshot(path='/tmp/'+name+'.png')
    def picks(g):
        return t.locator(f'[data-cg="{g}"] [data-chz]').evaluate_all("els=>els.map(x=>x.dataset.chz.split('|')[1])")
    def pool(g):
        return t.locator(f'[data-pg="{g}"] [data-pz]').evaluate_all("els=>els.map(x=>x.dataset.pz.split('|')[1])")
    def quick(g,id,n=1):
        t.locator(f'[data-quick="{g}|{id}|{n}"]').evaluate('e=>e.click()')
    def zoom(g,id):
        t.locator(f'[data-pz="{g}|{id}"]').evaluate('e=>e.click()')
    def tip():
        return t.locator('.deck-check summary').get_attribute('title') if t.locator('.deck-check').count() else ''
    t.fill('#newPlayer','Aslan')
    for sel in ['#join','#create','[data-deck="Hybrid"]','[data-hero="RNG-CLS-01"]','#czSelect']:t.click(sel)
    e,a,u,s='equipment','abilities','powerups','spells'
    assert 'No weapon' in tip()
    t.click('[data-filter="Hybrid"]')
    assert 'WAR-EQP-01' in pool(e) and 'ARC-EQP-02' not in pool(e)
    t.click('[data-filter="Ranger"]')
    assert 'ARC-EQP-02' in pool(e) and 'WAR-EQP-01' not in pool(e)
    first=pool(a)[0]
    def drag(group,id,dest):
        src=t.locator(f'[data-pz="{group}|{id}"]')
        src.drag_to(t.locator(f'[data-cg="{dest}"]'),source_position=dict(x=10,y=30))
    drag(a,first,e)
    assert not picks(e)
    drag(a,first,a)
    assert picks(a)==[first]
    drag(e,'ARC-EQP-02',e)
    assert 'No weapon' not in tip()
    t.locator('[data-pz="equipment|RNG-EQP-03"]').hover(position={'x':12,'y':35})
    t.click('[data-quick="equipment|RNG-EQP-03|1"]')
    drag(e,pool(e)[2],e)
    assert t.locator('.deck-swap').is_visible()
    t.click('#swapCancel')
    assert picks(e)==['ARC-EQP-02','RNG-EQP-03']
    t.mouse.move(50,50)
    shot('ranger')
    t.click('[data-filter="all"]')
    quick(u,'FTR-PWR-03')
    assert 'shield' in tip()
    zoom(u,'FTR-PWR-03')
    assert 'shield' in t.inner_text('.deck-warning')
    assert t.locator('#czExit').bounding_box()['x']>1350
    t.click('#czExit')
    zoom(e,'WAR-EQP-01')
    t.click('#czPick')
    if os.getenv('PREVIEW'):t.locator('.deck-swap').screenshot(path='/tmp/replace.png')
    t.keyboard.press('Escape')
    assert t.locator('#czPick').is_visible() and picks(e)==['ARC-EQP-02','RNG-EQP-03']
    t.click('#czPick')
    t.click('[data-out="1"]')
    assert picks(e)==['ARC-EQP-02','WAR-EQP-01']
    t.click('#czExit')
    t.click('[data-chz="equipment|WAR-EQP-01"]')
    t.click('#czPick')
    assert picks(e)==['ARC-EQP-02']
    t.click('#czPick')
    assert len(picks(e))==2
    t.mouse.click(5,5)
    assert not t.locator('.cz').count()
    shield=t.evaluate("""()=>[...document.querySelectorAll('[data-pg="equipment"] [data-pz]')].find(x=>/Shield|Buckler/.test(x.alt)).dataset.pz.split('|')[1]""")
    quick(e,shield)
    t.click('[data-out="1"]')
    assert 'shield' not in tip()
    quick(a,pool(a)[0] if pool(a)[0]!=first else pool(a)[1])
    other=next(id for id in pool(a) if id not in picks(a))
    quick(a,other)
    t.click('[data-out="0"]')
    assert other in picks(a)
    quick(u,'FTR-PWR-03',-1)
    ids=pool(u)
    for id in ids[:5]:
        zoom(u,id)
        t.click('[data-czq="2"]')
        t.click('#czExit')
    before=picks(u)
    assert len(before)==10
    zoom(u,ids[5])
    t.click('[data-czq="2"]')
    t.click('[data-out="1"]')
    t.click('#swapCancel')
    assert picks(u)==before
    t.click('[data-czq="2"]')
    t.click('[data-out="1"]')
    t.click('[data-out="2"]')
    t.click('#swapApply')
    assert picks(u).count(ids[5])==2 and len(picks(u))==10
    t.click('#czExit')
    t.locator('[data-chz^="powerups|"]').first.click()
    assert t.locator('[data-czq]').count()==3
    t.click('#czExit')
    t.click('#crSpells')
    spells=pool(s)
    for id in spells[:3]:quick(s,id)
    t.click('[data-out="0"]')
    assert picks(s)==[spells[2],spells[1]]
    assert t.locator('#crSave').is_enabled()
    t.click('#crSave')
    assert t.evaluate('__AI.store.characters.at(-1).spells')==[spells[2],spells[1]]
    for sel in ['#create','[data-deck="Caster"]','[data-hero="DRU-CLS-01"]','#czSelect','[data-filter="Druid"]']:t.click(sel)
    assert all(t.evaluate("id=>STUDIO_CARDS.some(r=>r[1]===id && r[4].includes('Druid'))",id) for id in pool(u)+pool(a)+pool(e))
    t.click('#crSpells')
    assert t.get_attribute('[data-filter="Druid"]','aria-pressed')=='true'
    assert len(pool(s))>0
    assert not errors,errors
    print('PASS filters, drag/drop, swap all categories, multi-copy cancel, warnings, preview edits and save')
