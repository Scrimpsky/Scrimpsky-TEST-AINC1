"""Check all ten creator screens against the printed faces, independent of pool metadata."""
import csv, os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

with Path(__file__).with_suffix('.csv').open() as f:
    faces = list(csv.DictReader(f))
assert len({r['id'] for r in faces}) == 230
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
    t = browser.new_page(viewport={'width':1600,'height':900})
    t.set_default_timeout(4500)
    errors = []
    t.on('pageerror', lambda e: errors.append(str(e)))
    t.goto(sys.argv[1])
    def click(selector):
        t.locator(selector).evaluate('e=>e.click()')
    def shown():
        return t.locator('[data-pz]').evaluate_all('els=>els.map(e=>e.dataset.pz)')
    t.fill('#newPlayer','Aslan')
    click('#join')
    click('#create')
    seen = set()
    for deck in ['Fighter','Caster','Hybrid']:
        click(f'[data-deck="{deck}"]')
        for hero in t.locator('[data-hero]').all():
            name = hero.get_attribute('aria-label').removeprefix('Preview ')
            seen.add(name)
            allowed = {name,deck,'Universal'}
            if deck != 'Fighter':
                allowed.add('Spellcasters')
            expected = sorted(r['category']+'|'+r['id'] for r in faces if r['level']=='1' and allowed.intersection(r['access'].split(' / ')))
            hero.evaluate('e=>e.click()')
            click('#czSelect')
            click('[data-universal="1"]')
            assert sorted(shown()) == sorted(r['category']+'|'+r['id'] for r in faces if r['access']=='Universal')
            click('[data-universal="0"]')
            actual = shown()
            if deck != 'Fighter':
                click('#crSpells')
                actual.extend(shown())
                click('#crCardsScr')
            assert sorted(actual)==expected,(name,set(actual)^set(expected))
            print(name,len(actual))
            click('#crBack2')
        click('#crBack2')
    assert len(seen)==10 and not errors,errors
    browser.close()
