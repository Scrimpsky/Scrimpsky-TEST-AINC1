import os,sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--disable-gpu'])
 t=b.new_page(viewport=dict(width=1440,height=850))
 t.set_default_timeout(3600)
 e=[];t.on('pageerror',lambda r:(print(r),e.append(str(r))))
 t.goto(sys.argv[1])
 def shot(name):
  t.wait_for_timeout(280)
  if os.getenv('PREVIEW'):t.screenshot(path='/tmp/inn-'+name+'.png')
  assert not t.evaluate(r"""Array.from(document.querySelectorAll('button')).filter(x=>/\p{Extended_Pictographic}/u.test(x.textContent)).map(x=>x.textContent)""")
 shot('start')
 t.fill('#newPlayer','Aslan');t.click('#join')
 shot('empty');t.click('.vacant');t.click('[data-new]');shot('deck')
 t.click('[data-deck="Fighter"]');shot('hero');t.click('[data-hero="WAR-CLS-01"]');t.click('#czSelect');shot('builder');t.click('#crCancel2')
 t.evaluate("""()=>{let A=__AI; A.store.characters=['Warrior','Archer','Bard','Ranger','Wizard','Druid'].map((s,i)=>({name:['Sir Duncan the Bright','Eryndor','Pip','Ilyra','Jasper','Rowan'][i],owner:'Aslan',id:'H'+i,style:s,classCard:['WAR','ARC','BRD','RNG','WIZ','DRU'][i]+'-CLS-01',level:1,equipment:[],abilities:[],powerups:[],spells:[]}));A.mp.showLobby()}""")
 t.click('.vacant');shot('choose');t.click('[data-choose="0"]')
 def positions():return t.evaluate("__AI.store.tavernChairs.map((v,i)=>v?i:-1).filter(i=>i>=0)")
 def check_party(n):
  cards=t.locator('#staging .stg')
  assert cards.count()==n
  boxes=[cards.nth(i).bounding_box() for i in range(n)]
  panel=t.locator('.stagepanel').bounding_box()
  first,last=boxes[0],boxes[min(n,3)-1]
  assert abs(first['x']+last['x']+last['width']-2*panel['x']-panel['width'])<2,boxes
  for i,box in enumerate(boxes):
   assert abs(box['x']-boxes[i%3]['x'])<1,boxes
   assert abs(box['y']-boxes[i//3*3]['y'])<1,boxes
   if i%3:assert box['x']>=boxes[i-1]['x']+boxes[i-1]['width'],boxes
   if i>=3:assert box['y']>=first['y']+first['height'],boxes
 check_party(1)
 assert t.locator('#staging .ctl button').first.inner_text()=='Player'
 assert t.locator('#staging .unstage').first.evaluate("b=>getComputedStyle(b).textDecorationLine")=='none'
 first=positions()[0]
 t.click('[data-stage="H1"]')
 assert positions()==sorted([first,(first+3)%6])
 t.click('[data-ctl="H1|npc"]')
 assert t.get_attribute('[data-ctl="H1|npc"]','aria-pressed')=='true'
 check_party(2)
 shot('party')
 for i in range(2,6):
  t.click('[data-stage="H%d"]'%i)
  check_party(i+1)
 assert t.locator('.occupied').count()==6
 shot('full')
 for width,height in [(1280,720),(1024,768),(390,844),(1920,1080)]:
  t.set_viewport_size(dict(width=width,height=height))
  check_party(6)
  assert t.evaluate('''[...document.querySelectorAll(".stg")].every(x=>{
   const ctl=x.querySelector(".ctl").getBoundingClientRect(), leave=x.querySelector(".unstage").getBoundingClientRect()
   return (ctl.right<=leave.left || ctl.bottom<=leave.top) && x.scrollWidth<=x.clientWidth+1
  })'''),width
 t.set_viewport_size(dict(width=1440,height=850))
 for i in (0,2,3,4):t.click('[data-unstage="H%d"]'%i)
 check_party(2)
 assert positions()[1]-positions()[0]==3
 t.click('#dmSetup');shot('dm')
 assert not e,e
 print('PASS join picker, creation, hero control, six seats and opposite pair after departures')
