"""Browser checks for the party roster, initiative and spell inspection."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
app = (root / 'js/app.js').read_text()
fixture = """
window.showParty = () => {
  store.current = 'Aslan';
  store.characters = ['Druid','Ranger','Warrior','Wizard'].map((style,i)=>({
    name:['Maeve','Thalia the Tracker','Captain Alaric','Aldous'][i],
    owner:'Aslan',style,id:'char'+i,level:1,classCard:classCardOf(style).id,
    equipment:[],abilities:[],spells:i===3?['L1X-028','L1X-027']:[],powerups:[]
  }));
  store.seats=store.characters.map(x=>x.id);
  startTable();
  G.heroes.slice(0,3).forEach(u=>u.control='npc');
  renderTable();
};
window.battleTest = () => {
  const h=G.heroes[3];
  G.phase='battle';
  G.turn=0;
  G.order=[h.id,G.heroes[0].id];
  h.initDie=4;
  h.initRoll=9;
  VIEW.pin=h.id;
  renderTable();
};
"""
instrumented = app[:app.rindex('})();')] + fixture + '})();'
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    t = browser.new_page()
    t.set_default_timeout(4000)
    errors = []
    t.on('pageerror',lambda e: errors.append(str(e)))
    t.route('**/js/app.js*',lambda r:r.fulfill(content_type='application/javascript',body=instrumented))
    for width in (2048, 1100):
        t.set_viewport_size({'width':width,'height':984})
        t.goto((root/'index.html').as_uri())
        t.evaluate('showParty()')
        assert t.locator('#heroList .party-face').count() == 4
        assert t.locator('.hp-head').evaluate_all('els=>els.every(e=>e.scrollWidth<=e.clientWidth)')
        assert t.locator('.party-title b').evaluate_all('els=>els.every(e=>e.offsetHeight<25)')
        t.locator('.party-title').first.click()
        assert t.locator('.hp-body').first.is_visible()
        t.locator('.party-title').first.click()
        t.locator('.lifeadj [data-d="-1"]').first.click()
        assert '2/3' in t.locator('.party-life').first.inner_text()
        t.evaluate('battleTest()')
        assert t.locator('.init-score').first.inner_text() == '9'
        assert '4 (die) + 5 (bonus) = 9' in t.locator('.init-score').first.get_attribute('title')
        assert t.locator('.spell-preview').first.evaluate(
            'b=>b.getBoundingClientRect().top >= b.previousElementSibling.getBoundingClientRect().bottom')
        t.locator('.spell-preview').first.click()
        assert t.locator('.gal-card').first.is_visible()
        assert not errors, errors
        print('PASS party, Life, initiative and spell gallery at',width)
