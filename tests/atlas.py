"""Open each catalog entry in setup and verify the game grid and default placement."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox'])
    t=b.new_page(viewport={'width':1740,'height':990})
    errors=[]
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.goto((root/'index.html').as_uri())
    names=t.evaluate("""()=>{
      const s=__AI.mp.store()
      s.current='Host';s.settings.narrator=false
      s.characters=['Warrior','Paladin','Wizard','Ranger','Archer','Barbarian'].map((style,i)=>({
        ...QUICK_PLAY.heroes.find(h=>h.style===style),style,id:'hero'+i,owner:'Host',control:'user',
        level:1,classCard:['WAR','PAL','WIZ','RNG','ARC','BAR'][i]+'-CLS-01'}))
      s.seats=s.characters.map(c=>c.id)
      s.encMode='custom'
      s.custom={area:'east',items:['Skeleton Archer','Skeleton Warrior','Skeleton Mage','Skeleton Champion'].map(kind=>({kind}))}
      return MAPS_CATALOG.map(m=>m.name)
    }""")
    assert len(set(names))==30
    for i,name in enumerate(names):
        result=t.evaluate("""async i=>{
          const a=__AI.mp,m=MAPS_CATALOG[i]
          a.store().mapId=m.id
          a.startTable()
          const g=__AI.G,el=document.querySelector('#map')
          const im=new Image()
          im.src=getComputedStyle(el).backgroundImage.split('"')[1]
          await im.decode()
          const mesh=el.querySelector('#hex-mesh')
          const spots=[...m.heroStart,...m.monStart]
          const u=[...g.heroes,...g.monsters]
          return [g.map.name,im.naturalWidth,im.naturalHeight,!!mesh,
            new Set(spots.map(String)).size,spots.every(([x,y])=>__AI.t.inMap(x,y)),u.length,
            u.every(o=>{const p=el.querySelector('[data-tok="'+o.id+'"]')
              return p && Math.abs(parseFloat(p.style.left)*19.2-(o.c+.5*(o.r%2))*Math.sqrt(3)*40)<.1 &&
                Math.abs(parseFloat(p.style.top)*10.8-o.r*60)<.1})]
        }""",i)
        assert result==[name,1920,1080,True,32,True,10,True],result
        if os.getenv('ATLAS_PREVIEW'):
            t.screenshot(path=f'/tmp/bm/setup{i}.jpg',quality=90)
    assert not errors,errors
    print('PASS all 30 maps including hex centers and legal default starts')
