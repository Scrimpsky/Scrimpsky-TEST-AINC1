"""Run with a local game URL and optional PREVIEW folder."""
import os, sys
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--disable-gpu'])
    t=browser.new_page(viewport=dict(width=1600,height=900))
    t.set_default_timeout(4000)
    errors=[]
    t.on('pageerror',lambda e: errors.append(str(e)))
    t.goto(sys.argv[1])
    def shot(name):
        if os.getenv('PREVIEW'):
            t.wait_for_timeout(180)
            t.screenshot(path=os.path.join(os.getenv('PREVIEW'),name+'.png'))
    t.fill('#newPlayer','Aslan')
    t.click('#join')
    t.click('#create')
    for deck in ['Fighter','Caster','Hybrid']:
        t.click(f'[data-deck="{deck}"]')
        title=t.locator('.hero-heading h2')
        assert title.inner_text()==deck
        assert abs(title.evaluate('el=>el.getBoundingClientRect().x+el.offsetWidth/2-innerWidth/2'))<2
        assert t.inner_text('.hero-hint')=='Choose Your Hero!'
        if deck!='Hybrid':
            t.click('#crBack2')
    shot('Choose-Hero')
    t.click('[data-hero="RNG-CLS-01"]')
    t.click('#czSelect')
    def check(g,num,total):
        section=t.locator(f'[data-cg="{g}"]')
        assert section.locator('.cnt').inner_text()==f'{num}/{total}'
        assert section.locator('.cnt').evaluate('el=>getComputedStyle(el).color')==('rgb(140, 231, 154)' if num==total else 'rgb(255, 128, 119)')
        assert section.locator('.choose-count').count()==int(num==0)
        if not num:
            assert section.locator('.choose-count').inner_text()==f'Choose {total} cards from below'
    def select(group,n):
        t.locator(f'[data-pg="{group}"] [data-pz]').nth(n).evaluate('e=>e.click()')
        t.click('[data-czq="2"]' if group=='powerups' else '#czPick')
        if t.locator('#czClose').count(): t.click('#czClose')
    for g,n in [('equipment',2),('abilities',2),('powerups',10)]:check(g,0,n)
    shot('Empty-Deck')
    select('equipment',0)
    check('equipment',1,2)
    select('equipment',1)
    check('equipment',2,2)
    select('abilities',0)
    check('abilities',1,2)
    shot('Deck-Counts')
    t.locator('[data-rm^="equipment|"]').first.click()
    check('equipment',1,2)
    t.locator('[data-rm^="equipment|"]').first.click()
    check('equipment',0,2)
    for i in range(5):
        select('powerups',i)
        check('powerups',2*i+2,10)
    assert not errors,errors
    print('PASS headings, empty, partial, full, removal and duplicate Power-Ups')
    t.click('#crSpells')
    shot('Spell-Counts')
    for g in ['spells','equipment','abilities','powerups']:
        if g=='equipment':t.click('#crCardsScr')
        labels=t.locator(f'.g-{g} .card-category')
        assert labels.count()==2,g
        assert labels.nth(0).inner_text()==labels.nth(1).inner_text()
        colors=labels.evaluate_all("els=>els.map(e=>getComputedStyle(e).backgroundImage)")
        assert colors[0]==colors[1] and colors[0]!='none'
    print('PASS matching category labels')
