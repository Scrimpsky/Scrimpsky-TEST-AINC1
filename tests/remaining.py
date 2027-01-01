"""Run one or all of the nine active-card batches with real browser combat code."""
import os, sys, csv
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
suite=(root/'tests/remaining.js').read_text()
app=(root/'js/app.js').read_text()
# Keep private combat functions private in production. Inject the test suite only in this page.
instrumented=app[:app.rindex('})();')]+suite+'\n})();'
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    t=browser.new_page(viewport={'width':1440,'height':860})
    errors=[]
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.route('**/js/app.js*',lambda r:r.fulfill(content_type='application/javascript',body=instrumented))
    t.goto((root/'index.html').as_uri())
    if errors: raise Exception(errors)
    if sys.argv[1:]==['combos']:t.evaluate('window.checkInteractions()')
    batches=t.evaluate('window.caseIDs')
    if len(sys.argv)==1:
        with (root/'docs/Active-Card-Progress.csv').open() as f:
            expected={r['Runtime ID'] for r in csv.DictReader(f) if r['Batch'] not in ['1','2']}
        ids=[i for b in batches.values() for i in b]
        assert len(ids)==len(expected)==197 and set(ids)==expected
    for batch in sys.argv[1:] or batches.keys():
        failures=[]
        for card in batches[batch]:
            result=t.evaluate('id=>window.checkCard(id)',card)
            if result:failures.append((card,result))
        print(batch,len(batches[batch]),'tested',len(failures),'failed',flush=True)
        for card,err in failures: print(card,err[:175],flush=True)
        errors.extend(failures)
    if errors:sys.exit(1)
