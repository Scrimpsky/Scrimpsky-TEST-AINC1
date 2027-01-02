"""Isolated DM and two players, using the actual Worker Room message handler."""
import json,os,subprocess,threading
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(root)))
threading.Thread(target=srv.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{srv.server_port}/'
relay=subprocess.Popen(['node',str(root/'tests/room_harness.mjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
sockets=[]
disconnect=[]
def connect(ws):
    i=len(sockets)
    sockets.append(ws)
    def send(msg):
        relay.stdin.write(json.dumps([i,msg])+'\n')
        relay.stdin.flush()
        for dst,data in json.loads(relay.stdout.readline()):sockets[dst].send(data)
    ws.on_message(send)
    disconnect.append(lambda:send(None))
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    errors=[]
    def page():
        t=b.new_context(viewport={'width':1440,'height':900}).new_page()
        t.on('pageerror',lambda e:(errors.append(str(e)),print(e)))
        t.set_default_timeout(6000)
        t.route('**/api/ping',lambda r:r.fulfill(json={'rooms':True}))
        t.route('**/api/room',lambda r:r.fulfill(json={'code':'BCDFG'}))
        t.route_web_socket('**/ws/*',connect)
        return t
    dm=page()
    dm.goto(url)
    dm.fill('#newPlayer','Host')
    dm.click('#join')
    dm.click('#generateParty')
    dm.click('[data-load]')
    dm.locator('[data-saveguest]').first.click()
    dm.click('#mpHost')
    dm.wait_for_selector('#manageParty')
    def join(name):
        p=page()
        p.goto(url+'?room=BCDFG')
        p.fill('#mpNick',name)
        p.click('#mpJoin')
        p.wait_for_selector('#mpRoom')
        return p
    a=join('Amber')
    z=join('Zane')
    dm.wait_for_function('MP.debug().roster.members.length===3')
    assert a.locator('#toggleReady').count()==0
    dm.click('#manageParty')
    def assign(i,n):
        dm.select_option(f'[data-controller="{i}"]',str(n))
    def accept(p):
        p.click('#acceptHero')
        dm.wait_for_selector('#cancelOffer',state='detached')
    assign(0,2)
    a.click('#declineHero')
    dm.wait_for_selector('#cancelOffer',state='detached')
    assert dm.input_value('[data-controller="0"]')=='0'
    assign(0,2)
    if os.getenv('PREVIEW'):a.locator('#heroOffer').screenshot(path='/tmp/Offer.png')
    accept(a)
    assign(1,2)
    accept(a)
    assign(2,3)
    accept(z)
    if os.getenv('PREVIEW'):dm.locator('#controllers').screenshot(path='/tmp/Controllers.png')
    dm.click('#controlDone')
    def ready_count(t,text):
        t.wait_for_function("s=>document.querySelector('#readyCount')?.innerText===s",arg=text)
    ready_count(dm,'0 / 2 players ready')
    assert dm.locator('#toggleReady').count()==0
    a.click('#toggleReady')
    ready_count(dm,'1 / 2 players ready')
    z.click('#toggleReady')
    ready_count(a,'2 / 2 players ready')
    z.click('#toggleReady')
    ready_count(dm,'1 / 2 players ready')
    dm.click('#manageParty')
    assign(1,0)
    ready_count(dm,'0 / 2 players ready')
    assign(1,2)
    accept(a)
    dm.click('#controlDone')
    a.click('#toggleReady')
    z.click('#toggleReady')
    ready_count(dm,'2 / 2 players ready')
    # An edit invalidates exactly the controlling player's earlier review.
    dm.evaluate('''()=>{const A=__AI;A.store.characters[0].equipment.reverse();A.mp.showLobby()}''')
    ready_count(z,'1 / 2 players ready')
    a.wait_for_selector('#toggleReady[aria-pressed="false"]')
    assert z.get_attribute('#toggleReady','aria-pressed')=='true'
    if os.getenv('PREVIEW'):
        a.locator('#mpRoom img').evaluate_all('els=>Promise.all(els.map(el=>el.decode()))')
        a.locator('#mpRoom').screenshot(path='/tmp/Ready-Player.png')
    a.click('#toggleReady')
    ready_count(dm,'2 / 2 players ready')
    if os.getenv('PREVIEW'):
        dm.locator('#mpRoom img').evaluate_all('els=>Promise.all(els.map(el=>el.decode()))')
        dm.locator('#mpRoom').screenshot(path='/tmp/Ready.png')
    print('PASS one Ready per player, toggle off, reassignment clears readiness')
    dm.click('#joinTable')
    for p in [dm,a,z]:p.wait_for_function('__AI.G?.heroes.length===6')
    assert a.evaluate('__AI.G.heroes.slice(0,3).map(h=>h.owner)')==['Amber','Amber','Zane']
    assert dm.evaluate('__AI.store.characters[0].owner')=='Host'
    assert a.evaluate('__AI.store.characters.length')==0
    a.select_option('#myHeroes','h1')
    assert a.evaluate('MP.viewer().id')=='h1'
    def private(p,idx):
        return p.evaluate('(i)=>__AI.G.heroes[i].deck.every(v=>v==="hidden")',idx)
    assert not private(a,0) and not private(a,1) and private(a,2)
    assert private(z,0) and not private(z,2)
    print('PASS assignment, decline, multiple seats, original catalog and deck visibility')
    def locked():
        dm.evaluate('MP.manage()')
        for t in [dm,a,z]:
            assert not t.locator('#manageParty,#controllers,#manageBattle,[data-hctl],#toggleReady').count()
        assert dm.evaluate('__AI.G.heroes[1].owner')=='Amber'
    locked()
    dm.evaluate("""()=>{
        const g=__AI.G;
        g.phase='battle';g.round=1;g.turn=0;g.order=['h1','h2'];g.busy=false;
        __AI.mp.renderTable()
    }""")
    a.wait_for_function('__AI.G.phase==="battle"')
    locked()
    dm.evaluate('''()=>{window.answer=null;MP.routeAsk(__AI.G.heroes[1],"Reaction","Use reaction?",[{label:"Pass",value:42}]).then(v=>window.answer=v)}''')
    a.click('[data-pid] [data-i="0"]')
    dm.wait_for_function('window.answer===42')
    print('PASS setup and combat locked, reaction goes to assigned player')
    ac=a.context
    disconnect[1]()
    a.close()
    dm.wait_for_selector('#mpOffline')
    dm.evaluate('()=>{__AI.mp.autoHeroTurn=h=>{__AI.G.aiTurn=h.id;__AI.mp.renderTable()}}')
    dm.click('[data-off="ai"]')
    dm.wait_for_function('__AI.G.heroes[1].offlineCover && __AI.G.heroes[1].owner==="Amber"')
    a=ac.new_page()
    a.route_web_socket('**/ws/*',connect)
    a.goto(url+'?room=BCDFG')
    a.wait_for_function('window.__AI?.G?.heroes[1].control==="npc"')
    dm.evaluate('__AI.G.aiTurn=null;MP.returnOnlineHeroes();__AI.mp.renderTable()')
    a.wait_for_function('__AI.G.heroes[1].owner==="Amber" && __AI.G.heroes[1].control==="user"')
    dm.click('#leave')
    dm.click('#confirmStop')
    ready_count(dm,'0 / 2 players ready')
    ready_count(a,'0 / 2 players ready')
    print('PASS temporary cover, reconnect and new adventure resets readiness')
    assert not errors,errors
    b.close()
relay.terminate()
srv.shutdown()
