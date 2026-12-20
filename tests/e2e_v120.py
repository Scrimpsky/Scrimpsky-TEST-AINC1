"""v1.20.0 Dev Notes: hidden without the dev key, unlock with ?dev=, typed note, mocked speech (interim, final, auto-restart),
   tagging, local save, send, auto-send, session log, layout of the dev bar (no overlap) at 1280 and 1024x536.
   Needs the worker (wrangler dev or NEXT):  python tests/e2e_v120.py http://127.0.0.1:8787/ [shots-dir]
   The dev key is read from ../DEV_LINK.txt and never printed."""
import os, sys, json, time, urllib.request, urllib.parse
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8787/'
SHOTS = (sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'screenshots')) + '/'
os.makedirs(SHOTS, exist_ok=True)
SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
KEY = os.environ.get('DEVNOTES_KEY') or urllib.parse.parse_qs(urllib.parse.urlparse(open(os.path.join(SITE, 'DEV_LINK.txt')).read().strip()).query)['dev'][0]
res, errors = [], []
def check(c, m): res.append(('PASS ' if c else 'FAIL ') + m); print(res[-1][:600], flush=True)

def api(path, key=None, method='GET', body=None):
    req = urllib.request.Request(URL.rstrip('/') + path, method=method, data=json.dumps(body).encode() if body is not None else None)
    if key: req.add_header('X-Dev-Key', key)
    req.add_header('content-type', 'application/json'); req.add_header('User-Agent', 'adventures-inc-tests')
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e: return e.code, None

MOCK = """
window.__MockSR = class { constructor(){ this.continuous=false; this.interimResults=false; window.__sr = window.__sr || []; window.__sr.push(this); }
  start(){ this.started = true; setTimeout(()=>this.onstart && this.onstart(), 5); }
  stop(){ this.stopped = true; setTimeout(()=>this.onend && this.onend(), 5); }
  abort(){ this.stop(); }
  emit(text, isFinal){ const r = [{ transcript: text }]; r.isFinal = isFinal; this.onresult({ resultIndex: 0, results: [r] }); }
  end(){ this.onend && this.onend(); } };
window.__DevSpeechMock = window.__MockSR;
"""

def enter_battle(p):
    p.wait_for_selector('#joinTable, #newPlayer', timeout=15000)
    if p.query_selector('#newPlayer'): p.fill('#newPlayer', 'Radley'); p.click('#join')
    p.wait_for_selector('#create')
    p.evaluate("""()=>{const st=JSON.parse(localStorage.getItem('adventuresInc.v1')||'{}'); st.characters=[{id:'p1',v03:{t:1},name:'Bard',type:'Caster',style:'Bard',level:1,classCard:'BRD-CLS-01',equipment:[],abilities:[],spells:[],powerups:[],control:'user'}]; st.characters[0].owner=st.current; st.seats=['p1']; st.dmMode='human'; st.encMode='custom'; st.custom={items:[{kind:'Goblin',label:''},{kind:'Goblin',label:''}],area:'east'}; localStorage.setItem('adventuresInc.v1',JSON.stringify(st))}""")
    p.goto(URL); p.wait_for_timeout(600); p.wait_for_selector('#joinTable')
    if p.evaluate("document.querySelector('#joinTable').disabled"):
        p.evaluate("""()=>{const st=JSON.parse(localStorage.getItem('adventuresInc.v1')); st.seats=[st.characters[0].id]; localStorage.setItem('adventuresInc.v1',JSON.stringify(st))}""")
        p.goto(URL); p.wait_for_selector('#joinTable')
    p.click('#joinTable'); p.wait_for_selector('#startBattle'); p.click('#startBattle')
    p.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase==='battle'", timeout=25000); p.wait_for_timeout(800)
    p.evaluate("(()=>{const A=window.__AI,G=A.G,h=G.heroes[0]; G.order=[h.id,...G.monsters.map(m=>m.id)]; G.turn=0; (A.renderTable||A.t.renderTable)();})()"); p.wait_for_timeout(600)

LAYOUT = """(()=>{const g=s=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); return {l:r.left,t:r.top,r:r.right,b:r.bottom}};
 return {bar:g('#devBar'), map:g('#map'), cmd:g('#cmdPanel'), side:g('.table-grid.v111>.side'), tray:g('.table-grid.v111>.tray'), top:g('.topbar')}})()"""
def ov(a, b):
    if not a or not b: return False
    return not (a['r'] <= b['l'] + .5 or b['r'] <= a['l'] + .5 or a['b'] <= b['t'] + .5 or b['b'] <= a['t'] + .5)

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])

    # ---- API auth ----
    s1, _ = api('/api/devnotes'); s2, _ = api('/api/devnotes', 'wrong-key'); s3, _ = api('/api/devnotes', None, 'POST', {'notes': [{'id': 'X1', 'text': 'no'}]})
    s4, _ = api('/api/devnotes/check', 'wrong-key'); s5, j5 = api('/api/devnotes', KEY)
    check(s1 == 401 and s2 == 401 and s3 == 401 and s4 == 401 and s5 == 200, f"API: GET/POST without key or with a wrong key -> 401 ({s1}, {s2}, {s3}, {s4}); with the key -> {s5}")

    # ---- players without the key never see the button ----
    ctx = b.new_context(viewport={'width': 1280, 'height': 760}); p = ctx.new_page(); p.add_init_script("window.__TEST_PACE='test'")
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.goto(URL); p.evaluate('localStorage.clear()'); p.reload(); p.wait_for_timeout(1200)
    check(p.query_selector('#devBar') is None and p.query_selector('#devMic') is None, "no dev key: the Dev Notes bar/button is not shown")
    p.goto(URL + '?dev=wrong-key'); p.wait_for_timeout(1200)
    check(p.query_selector('#devBar') is None and not p.evaluate("localStorage.getItem('adventuresInc.devKey')"), "wrong ?dev= key: still hidden and nothing stored")
    src = urllib.request.urlopen(urllib.request.Request(URL.rstrip('/') + '/js/devnotes.js', headers={'User-Agent': 'adventures-inc-tests'})).read().decode()
    check(KEY not in src, "the dev key is not in the public js/devnotes.js")

    # ---- unlock ----
    p.goto(URL + '?dev=' + urllib.parse.quote(KEY)); p.wait_for_selector('#devBar', timeout=10000)
    check(p.query_selector('#devMic') is not None and 'dev=' not in p.url and p.evaluate("!!localStorage.getItem('adventuresInc.devKey')"), f"correct ?dev= key unlocks dev mode, key stored, removed from the address bar ({p.url.replace(KEY, '<key>')})")
    p.reload(); p.wait_for_selector('#devBar', timeout=10000)
    check(True, "dev mode stays unlocked after a reload (localStorage)")
    enter_battle(p)

    # ---- typed note + tags ----
    tc = p.query_selector('.tray [data-tcard]')
    if tc: tc.evaluate('e=>e.click()'); p.wait_for_timeout(500)
    for _ in range(3):
        if p.query_selector('.modal-back'):
            btn = p.query_selector('.modal-back button:has-text("Close")')
            if btn: btn.click()
            else: p.keyboard.press('Escape')
            p.wait_for_timeout(400)
    p.fill('#devType', 'Typed test note: the goblin looks too strong')
    p.click('#devAdd'); p.wait_for_timeout(300)
    n = p.evaluate("window.DEVNOTES.notes()")
    t = n[-1]['tags'] if n else {}
    need = ['time', 'version', 'map', 'round', 'turn', 'hero', 'heroClass', 'log', 'state']
    check(len(n) == 1 and n[0]['source'] == 'typed' and all(k in t for k in need) and t['version'].startswith('v1.21') and t['hero'] == 'Bard' and t['heroClass'] == 'Bard' and isinstance(t['log'], list) and t['state']['heroes'],
          f"typed note saved locally with tags (time {t.get('time')}, version {t.get('version')}, map {t.get('map')}, round {t.get('round')}, turn {t.get('turn')}, hero {t.get('hero')}/{t.get('heroClass')}, log lines {len(t.get('log') or [])}, last card {t.get('lastCard')})")
    check('CST' in str(t.get('time')) or 'CDT' in str(t.get('time')), f"timestamp is America/Chicago ({t.get('time')})")

    # ---- layout of the bar ----
    for (w, h, nm) in [(1280, 760, '1280'), (1024, 536, '1024x536')]:
        p.set_viewport_size({'width': w, 'height': h}); p.wait_for_timeout(500)
        L = p.evaluate(LAYOUT)
        bad = [k for k in ('map', 'cmd', 'side', 'tray', 'top') if ov(L['bar'], L[k])]
        below = L['top'] and L['bar']['b'] <= L['top']['t'] + 0.5
        tray_in = L['tray'] and L['tray']['b'] <= h + 0.5
        check(not bad and below and tray_in, f"dev bar at {w}x{h}: overlaps none of map / turn panel / sidebar / tray ({bad}); sits above the top bar ({below}); tray stays on screen ({tray_in})")
        p.screenshot(path=SHOTS + f'v120-devnotes-{nm}.png')
    p.set_viewport_size({'width': 1280, 'height': 760}); p.wait_for_timeout(400)

    # ---- send ----
    p.click('#devSend'); p.wait_for_timeout(1500)
    nid = n[0]['id']
    got = []
    for _ in range(30):   # KV list is eventually consistent (can lag up to ~60 s)
        s, j = api('/api/devnotes', KEY)
        got = [x for x in (j or {}).get('notes', []) if x['id'] == nid]
        if got: break
        time.sleep(3)
    got = [x for x in (j or {}).get('notes', []) if x['id'] == nid]
    check(len(got) == 1 and got[0]['text'].startswith('Typed test note') and got[0]['tags'].get('hero') == 'Bard', f"Send notes: the typed note is on the server with its tags ({len(got)})")
    check(p.evaluate("window.DEVNOTES.notes()[0].sent") is True, "sent note is marked sent locally")
    sess = n[0]['session']
    s, js = api('/api/devnotes/session/' + sess, KEY)
    check(s == 200 and js and len(js['session'].get('log', [])) > 0 and len(js['session'].get('notes', [])) >= 1, f"session log (full game log + notes) uploaded with the send (status {s}, log lines {len((js or {}).get('session', {}).get('log', []))})")
    s, _ = api('/api/devnotes/session/' + sess)
    check(s == 401, f"session log without the key -> {s}")

    # ---- mocked speech ----
    ctx2 = b.new_context(viewport={'width': 1280, 'height': 760}); q = ctx2.new_page(); q.add_init_script("window.__TEST_PACE='test'"); q.add_init_script(MOCK)
    q.on('pageerror', lambda e: errors.append(str(e)))
    q.goto(URL + '?dev=' + urllib.parse.quote(KEY)); q.wait_for_selector('#devBar', timeout=10000)
    enter_battle(q)
    q.click('#devMic'); q.wait_for_timeout(300)
    st = q.evaluate("({n:(window.__sr||[]).length, cont:__sr[0].continuous, interim:__sr[0].interimResults, rec:window.DEVNOTES.recording, cls:document.querySelector('#devBar').classList.contains('rec'), ind:document.querySelector('#devRec').textContent})")
    check(st['n'] == 1 and st['cont'] and st['interim'] and st['rec'] and st['cls'] and 'RECORDING' in st['ind'], f"mocked speech: starts continuous with interim results, recording indicator on ({st})")
    q.evaluate("__sr[0].emit('the map feels', false)"); q.wait_for_timeout(100)
    strip = q.evaluate("document.querySelector('#devStrip').textContent")
    check(strip == 'the map feels', f"interim transcript shown live in the strip ('{strip}')")
    q.screenshot(path=SHOTS + 'v120-devnotes-recording-1280.png')
    q.evaluate("__sr[0].emit('the map feels too dark', true)"); q.wait_for_timeout(200)
    vn = q.evaluate("window.DEVNOTES.notes()")
    check(len(vn) == 1 and vn[0]['source'] == 'voice' and vn[0]['text'] == 'the map feels too dark', f"final speech result saved as a voice note ({[(x['source'], x['text']) for x in vn]})")
    q.evaluate("__sr[0].end()"); q.wait_for_timeout(700)
    rs = q.evaluate("({n:__sr.length, rec:window.DEVNOTES.recording})")
    check(rs['n'] == 2 and rs['rec'], f"recognition timed out while toggled on: restarted automatically ({rs})")
    # auto-send every 3 notes
    for i in range(2):
        q.fill('#devType', f'auto send note {i}'); q.click('#devAdd'); q.wait_for_timeout(200)
    q.wait_for_timeout(1500)
    left = q.evaluate("window.DEVNOTES.notes().filter(n=>!n.sent).length")
    check(left == 0, f"auto-send after {3} notes: unsent left = {left}")
    q.click('#devMic'); q.wait_for_timeout(500)
    q.evaluate("__sr[__sr.length-1].end()"); q.wait_for_timeout(700)
    off = q.evaluate("({n:__sr.length, rec:window.DEVNOTES.recording})")
    check(off['n'] == 2 and not off['rec'], f"after Stop, recognition is not restarted ({off})")
    ctx2.close()

    # ---- pull script ----
    out = '/tmp/v120pull'
    os.system(f'rm -rf {out}')
    rc = os.system(f'python3 {SITE}/tools/pull_devnotes.py --url {URL} --out {out} --all > {out}.log 2>&1')
    files = sorted(os.listdir(out)) if os.path.isdir(out) else []
    jl = [f for f in files if f.endswith('.jsonl')]
    pulled = [json.loads(l) for l in open(os.path.join(out, jl[0]))] if jl else []
    sess_files = os.listdir(os.path.join(out, 'sessions')) if os.path.isdir(os.path.join(out, 'sessions')) else []
    check(rc == 0 and any(x['id'] == nid for x in pulled) and any(f.endswith('.md') for f in files) and any(f.startswith(sess) for f in sess_files),
          f"pull script: notes pulled back ({len(pulled)}), markdown summary and session logs written ({files}, sessions {len(sess_files)})")
    ctx.close(); b.close()
print('ERRORS:', errors or 'none')
print(sum(r.startswith('PASS') for r in res), 'passed,', sum(r.startswith('FAIL') for r in res), 'failed')
