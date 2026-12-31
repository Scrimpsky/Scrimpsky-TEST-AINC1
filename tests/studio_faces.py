"""Usage: python tests/studio_faces.py http://localhost:8000/
Uses a disposable Chromium context. Set CHROMIUM to override its executable."""
import os, sys
from playwright.sync_api import sync_playwright

with sync_playwright() as w:
    browser = w.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--disable-gpu'])
    page = browser.new_page(viewport={'width': 1440, 'height': 880})
    page.set_default_timeout(10000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('response', lambda r: errors.append((r.status, r.url)) if r.status>=400 and r.request.resource_type=='image' else None)
    page.goto(sys.argv[1])
    page.fill('#newPlayer','Art check')
    page.click('#join')
    def check(label):
        page.wait_for_function('Array.from(document.images).every(i=>i.complete)')
        broken = page.evaluate("Array.from(document.images).filter(i=>!i.naturalWidth||i.src.includes('placeholder-card')).map(i=>i.src)")
        assert not broken,(label, broken)
    page.click('#create')
    check('backs')
    seen = set()
    offered = set()
    previews = 0
    for group in ['Fighter','Hybrid','Caster']:
        page.click(f'[data-deck="{group}"]')
        check(group)
        heroes = page.locator('[data-hero]').evaluate_all('es=>es.map(e=>e.dataset.hero)')
        for hero in heroes:
            seen.add(hero)
            page.click(f'[data-hero="{hero}"]')
            page.click('#czSelect')
            check(hero)
            page.click('[data-universal="1"]')
            actual=page.locator('[data-pz]').evaluate_all("es=>es.map(e=>e.dataset.pz.split('|')[1]).sort()")
            expected=page.evaluate("STUDIO_CARDS.filter(r=>r[4]==='Universal').map(r=>r[1]).sort()")
            assert actual==expected and len(actual)==24,(hero,actual)
            page.click('[data-universal="0"]')
            if os.getenv('SCREEN_DIR') and hero=='WAR-CLS-01':
                page.screenshot(path=os.path.join(os.environ['SCREEN_DIR'],'Warrior.png'))
            for kind in ['cards','spells'] if group!='Fighter' else ['cards']:
                if kind=='spells':
                    page.click('#crSpells')
                    check('spells')
                offered.update(page.locator('[data-pz]').evaluate_all("es=>es.map(e=>e.dataset.pz.split('|')[1])"))
                problems = page.evaluate("""Array.from(document.querySelectorAll('[data-pz]')).filter(el=>{
                  const id=el.dataset.pz.split('|')[1], expected=STUDIO_FACES[id];
                  return !expected || el.getAttribute('src').split('?')[0]!==expected
                }).map(el=>el.dataset.pz)""")
                assert not problems,problems
                choice=page.locator('[data-pz][src*="studio-v23/"]').first
                if choice.count():
                    src=choice.get_attribute('src')
                    choice.evaluate('e=>e.click()')
                    page.locator('#czClose').wait_for()
                    check('zoom')
                    assert page.locator('figure img').last.get_attribute('src')==src
                    previews+=1
                    page.click('#czClose')
                if kind=='spells':page.click('#crCardsScr')
            page.click('#crBack2')
        page.click('#crBack2')
    assert len(seen)==10 and previews>=10
    page.click('#crCancel2')
    page.click('#dmSetup')
    check('DM setup')
    assert 'studio-v23/NPC-22.webp' in page.locator('img[data-zoom="NPC-22"]').first.get_attribute('src')
    urls=page.evaluate("""[...new Set([...Object.values(STUDIO_FACES),...NPC_CARDS.map(c=>c.img)])]""")
    for k in range(0,len(urls),10):
        bad=page.evaluate("""async urls=>(await Promise.all(urls.map(async url=>{
            let i=new Image(); i.src=url; try{await i.decode();return null}catch{return url}
        }))).filter(Boolean)""",urls[k:k+10])
        assert not bad,bad
    missing=set(page.evaluate("STUDIO_CARDS.filter(r=>!r[0].startsWith('D2-SET-')).map(r=>r[1])"))-offered
    assert not missing,missing
    print('PASS',len(offered),'unique options, 24 Universal per hero')
    assert not errors,errors
    print('PASS',len(seen),'heroes;',previews,'zooms; DM setup;',len(urls),'decoded Studio and NPC URLs')
    browser.close()
