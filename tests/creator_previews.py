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
    assert t.inner_text('.cr2-head h2')=='Character Creation'
    assert t.inner_text('.hero-hint')=='Choose Your Deck'
    for deck in ['Caster','Hybrid','Fighter']:
        btn=t.locator(f'[data-deck="{deck}"]')
        btn.hover()
        assert btn.locator('.deck-guide').is_visible()
        assert not btn.locator('img').evaluate('e=>e.draggable')
    shot('Decks')
    t.mouse.move(1,1)
    t.focus('#crCancel2')
    t.keyboard.press('Tab')
    assert t.locator('.deckback:focus-visible .deck-guide').is_visible()
    t.click('[data-deck="Fighter"]')
    assert not t.locator('.herofig img').evaluate_all('imgs=>imgs.some(i=>i.draggable)')
    t.evaluate('window.dragCount=0; document.addEventListener("dragstart",()=>window.dragCount++)')
    t.locator('.herofig img').first.drag_to(t.locator('.herofig img').last)
    assert t.evaluate('window.dragCount')==0
    t.click('[data-hero="WAR-CLS-01"]')
    t.click('#czSelect')
    for kind,selector in [('Equipment','[data-pz="equipment|ARC-EQP-02"]'),('Abilities','[data-pz^="abilities|"]'),('Power-Ups','[data-pz="powerups|FTR-PWR-11"]'),('Spells','[data-pz^="spells|"]')]:
        if kind=='Spells':
            t.click('#crBack2')
            t.click('#crBack2')
            t.click('[data-deck="Caster"]')
            t.click('[data-hero="WIZ-CLS-01"]')
            t.click('#czSelect')
            t.click('#crSpells')
        t.locator(selector).first.evaluate('e=>e.click()')
        assert kind.lower() in t.text_content('.guide-meta').lower()
        name=t.text_content('.card-preview strong')
        assert t.text_content('.card-preview figcaption p')
        if kind=='Power-Ups':
            for q in [2,0,1]:
                t.click(f'[data-czq="{q}"]')
                assert t.inner_text('[data-czq][aria-pressed=true]')==str(q)
        else:
            assert t.inner_text('#czPick')=='Select '+name
            t.click('#czPick')
            assert t.inner_text('#czPick')=='Remove '+name
            t.click('#czPick')
        shot(kind)
        t.keyboard.press('ArrowRight')
        assert name!=t.text_content('.card-preview strong')
        t.keyboard.press('ArrowLeft')
        assert name==t.text_content('.card-preview strong')
        t.keyboard.press('Escape')
        assert not t.locator('.card-preview').count()
    assert not errors,errors
    print('PASS 4 preview types, pick/remove, copies and keyboard navigation')
