// Loaded after the historical card locks. Retain save IDs and existing image paths.
(() => {
  const fx = window.CARD_FX;
  // Saved heroes can still carry cards from the earlier decks.
  const restored = {
    'WAR-PWR-10': {when:'turn',do:[]},
    'WAR-PWR-21': {when:'turn',req:['hasShield'],do:[]},
    'SHF-EQP-02': {might:true},
    'SHF-ABL-01': {weaponCrit:true},
    'SHF-ABL-02': {battleRhythm:true},
    'SHH-ABL-01': {warriorPriest:true},
    'BAR-EQP-02': {weapon:{kind:'melee',hands:2,atk:1}},
    'BAR-ABL-03': {undyingRage:true},
    'PAL-ABL-12': {stats:{res:1},poisonImmune:true},
    'CLR-ABL-02': {activate:{phase:'turn',per:'fight',label:'Channel Divinity',do:[]}}
  };
  for (const [id,rule] of Object.entries(restored)) fx[id]={auto:true,...rule};
  for (const card of Object.values(window.DECKS).flat()) {
    if (restored[card.id]) delete card.textOnly;
  }
  const texts = {
    'WAR-PWR-15': 'Before attacking, replace your normal attack with melee attacks against up to 3 different adjacent enemies. Roll separately for each.',
    'WIZ-SPL-07': 'Teleport up to 4 hexes as an action or as a reaction when an enemy moves next to you. Flip 1.',
    'BRD-PWR-01': 'Reaction before an enemy within 5 rolls an attack against any hero. Apply −2 Attack to that roll.'
  };
  fx['WAR-PWR-15'] = { auto:true, when:'turn', req:['adjacentEnemy'], do:[['attackMode',
    {label:'Sweeping Strike',kind:'melee',count:3,sweep:true,distinct:true}]] };
  window.CONFIG.puTiming = {...window.CONFIG.puTiming,'WAR-PWR-15':'before'};
  fx['WIZ-SPL-07'].spell.move=4;
  for (const card of Object.values(window.DECKS).flat()) {
    if (texts[card.id]) {
      card.text = card.stats = card.statsLine = fx[card.id].note = texts[card.id];
    }
  }
  // Existing art mappings win. New faces live outside the artist-maintained directory.
  const faces={};
  for(const [code,id] of window.STUDIO_CARDS)
    faces[id]=code.startsWith('L1X-')?'cards/Level-1-Expansion/Cards/'+code+'.png':'img/level1-v23/'+code+'.webp';
  for(const id of ['ASN-ABL-11','DRU-EQP-05','DRU-ABL-01','WAR-ABL-01','FTR-PWR-11','WIZ-EQP-04','WIZ-EQP-06','WIZ-ABL-03','WIZ-ABL-04','WIZ-EQP-11','WIZ-ABL-11','WIZ-SPL-24','FTR-PWR-07','PAL-EQP-15'])
    faces[id]='img/level1-v23/'+id+'.webp';
  for (const id of ["L1X-013","WAR-ABL-01","DRU-EQP-05","WIZ-EQP-04"]) faces[id]="img/studio-art-01/"+id+".webp";
  // Version 02 covers the remaining small expansion images and older faces.
  // Bramble Snare already has a full-size original. Keep the four v01 faces.
  for (const [code,id] of window.STUDIO_CARDS) {
    if (/^L1X-0(0[1-9]|[1-3][0-9]|4[0-5])$/.test(code) && !['L1X-013','L1X-038'].includes(code))
      faces[id]='img/studio-art-02/'+code+'.webp';
  }
  for (const id of ['ASN-ABL-11','DRU-ABL-01','FTR-PWR-07','FTR-PWR-11','PAL-EQP-15',
                    'WIZ-ABL-03','WIZ-ABL-04','WIZ-ABL-11','WIZ-EQP-06','WIZ-EQP-11','WIZ-SPL-24'])
    faces[id]='img/studio-art-02/'+id+'.webp';
  window.STUDIO_FACES=Object.freeze({...faces,...window.STUDIO_FACES});
  const pool=window.CREATOR_POOLS, kinds={Equipment:'equipment',Ability:'abilities','Power-up':'powerups',Spell:'spells'};
  const byId=new Map(Object.values(window.DECKS).flat().map(x=>[x.id,x]));
  // Access is printed on the face. IDs are stable save keys, not class names.
  const legacyAccess={
    "FTR-PWR-11": "Fighter",
    "WAR-ABL-01": "Fighter",
    "ASN-ABL-11": "Fighter",
    "WIZ-EQP-06": "Caster",
    "WIZ-EQP-04": "Caster",
    "DRU-EQP-05": "Caster",
    "WIZ-ABL-04": "Caster",
    "WIZ-EQP-11": "Caster",
    "WIZ-ABL-11": "Caster",
    "WIZ-SPL-24": "Caster",
    "WIZ-ABL-03": "Caster",
    "DRU-ABL-01": "Caster"
  };
  const levelTwo=new Set(['D2-SET-EQP-01','D2-SET-EQP-02','D2-SET-EQP-03']);
  function offer(id,type,scope,level) {
    const labels=scope.split(' / ');
    for(const [cls,styles] of Object.entries(pool.heroOrder)){
      if(type==='spells' && cls==='Fighter')continue;
      const shared=labels.some(label=>label===cls || label==='Universal' ||
        (label==='Spellcasters' && cls!=='Fighter'));
      for(const style of shared?['Shared']:styles.filter(s=>labels.includes(s)))
        pool.cards.push({id,cls,style,type,level,scope});
    }
  }
  const legacyRows=pool.cards.filter(r=>r.level===1 && Object.hasOwn(legacyAccess,r.id));
  pool.cards=pool.cards.filter(r=>!legacyRows.includes(r));
  for(const [id,type] of new Map(legacyRows.map(r=>[r.id,r.type])))
    offer(id,type,legacyAccess[id],1);
  const replaced=new Set(window.STUDIO_CARDS.map(r=>r[1]).concat(['FTR-PWR-07','PAL-EQP-15']));
  pool.cards=pool.cards.filter(x=>!replaced.has(x.id));
  const slots=window.DECKS.Studio=[];
  // The expansion has no printed flip numbers. Use the normal 1-turn default.

  for(const [code,id,name,type,scope,description,effect,flavor] of window.STUDIO_CARDS) {
    const old=byId.get(id), ext=code.startsWith('L1X-');
    const img=ext?'cards/Level-1-Expansion/Cards/'+code+'.png':window.STUDIO_FACES?.[id]||'img/level1-v23/'+code+'.webp';
    const text=texts[id]||description;
    const level=levelTwo.has(id)?2:1;
    const card={...old,id,name,type,school:old?.school,level,studio:code,text,flavor,stats:text,statsLine:text,img,imgFull:img,hasArt:true};
    delete card.imgCaster;
    const entry=fx[id] ||= {};
    entry.note=text;
    if(type==='Spell'){
      card.flip=ext?1:Number(effect.split(' ')[1]);
      if(entry.spell)entry.spell.flip=card.flip;
    }
    slots.push(card);
    offer(id,kinds[type],scope,level);
  }
  const effects={
    'RNG-EQP-03':{weapon:{kind:'melee',throwRange:4,ownThrowRange:true,noPickup:true}},
    'WAR-EQP-04':{stats:{tough:1,speed:-1}},'WAR-EQP-05':{shield:'kiteAura',kiteAura:true},
    'WAR-EQP-06':{shield:'buckler',usesReaction:true,reactWhen:'reactBeforeDamage',adjacentOnly:true,do:[['reduceDmg',1]]},
    'WAR-EQP-02':{weapon:{kind:'melee'}},'WAR-EQP-14':{weapon:{kind:'melee',reach:2}},
    'ARC-EQP-01':{weapon:{kind:'ranged',range:10,closeQuarters:true}},
    'ARC-EQP-02':{weapon:{kind:'ranged',range:5,atk:1,bonusNeedsSpace:true}},'WAR-EQP-15':{},
    'ASN-EQP-01':{weapon:{kind:'melee',twice:true}},'ASN-EQP-03':{weapon:{kind:'ranged',range:5,noPickup:true,twice:true}},
    'WIZ-EQP-02':{},'DRU-EQP-02':{},'RNG-EQP-11':{weapon:{kind:'ranged',range:6,ownRange:true}},
    'PAL-EQP-14':{shield:'protection'},'WIZ-EQP-08':{lifeward:true,usesReaction:true,range:3},
    'WIZ-ABL-01':{stats:{skill:1}},'WIZ-ABL-02':{},'ARC-ABL-01':{mods:{ignoreCloseQuarters:1}},
    'WAR-ABL-04':{},'PAL-ABL-05':{},'DRU-ABL-08':{},'ARC-ABL-07':{},
    'D2-UNI-EQP-04':{weapon:{kind:'melee',reach:2}},'WAR-EQP-08':{stats:{speed:2}},
    'D2-UNI-ABL-03':{stats:{speed:1}},'D2-UNI-ABL-04':{stats:{res:1}},'D2-ASN-ABL-03':{mods:{moveThroughEnemies:1}},
    'D2-BAR-EQP-03':{weapon:{kind:'ranged',range:4,ownRange:true,noPickup:true}},
    'D2-ARC-EQP-02':{weapon:{kind:'ranged',range:5,dmg:1,slow:true}},
    'D2-SET-EQP-01':{stats:{tough:2}},'D2-SET-EQP-02':{stats:{tough:1,speed:1}},'D2-SET-EQP-03':{stats:{tough:1,res:1}},
    'D2-PAL-ABL-03':{stats:{speed:2}},'L1X-003':{stats:{life:1,res:1}},'L1X-004':{mods:{spellRange:2}},
    'L1X-005':{weapon:{kind:'melee'}},
    'WIZ-PWR-04':{when:'reactHit',usesReaction:true,do:[['cancelHit']]},
    'DRU-PWR-08':{when:'reactAllyHit',usesReaction:true,range:3,do:[['reduceDmg',2]]},
    'L1X-019':{when:'reactAllyHit',usesReaction:true,range:4,do:[['reduceDmg',1]]},
    'D2-UNI-PWR-08':{when:'reactAllyHit',usesReaction:true,range:1,do:[['reduceDmg',1]]},
    'D2-PAL-PWR-03':{when:'reactAllyDrop',usesReaction:true,range:1,do:[['survive']]},
    'D2-BAR-PWR-03':{when:'beforeRoll',req:['melee'],do:[['thisAttack',{atk:-1,dmg:2}]]},
    'L1X-022':{when:'onHit',do:[['hitDmg',1]]},
    'D2-ASN-PWR-05':{when:'onHit',do:[['hitDmg',1]]},
    'ASN-PWR-05':{when:'turn',req:['attackedThisTurn'],do:[['hidden'],['freeMove',2]]},
    'BRD-PWR-03':{when:'turn',do:[['pickAlly',4,[['healT',1],['target',{tough:1},'ownerNextTurn','Encouraging Verse']]]]}
  };
  for(const id of ['D2-WAR-EQP-03','D2-DRU-EQP-02','D2-BRD-EQP-03','D2-PAL-EQP-02','D2-PAL-EQP-03','D2-CLR-EQP-01'])
    effects[id]={weapon:{kind:'melee',reach:['D2-DRU-EQP-02','D2-PAL-EQP-03'].includes(id)?2:1}};
  for(const [id,value] of Object.entries(effects))fx[id]={...value,auto:true,note:slots.find(c=>c.id===id)?.text};
  for(const id of ['D2-UNI-EQP-12','L1X-007','BRD-EQP-01'])
    fx[id].activate={phase:'turn',label:'Use',per:'fight',usesAction:id==='L1X-007',do:[]};
  const attacks={'D2-UNI-SPL-01':[4,1],'D2-CLR-SPL-03':[5,1],'L1X-027':[5,1],'L1X-028':[4,1],'L1X-033':[4,1],'L1X-044':[3,1]};
  for(const card of slots){
    const id=card.id, f=fx[id];
    if(card.type==='Power-up' && !f.when) f.when='turn';
    if(card.type==='Spell'){
      if(attacks[id]) f.spell={kind:'attack',range:attacks[id][0],dmg:attacks[id][1],ownRange:true};
      if(!f.spell || ['DRU-SPL-02','WIZ-SPL-09','RNG-SPL-01','PAL-SPL-01','DRU-SPL-03'].includes(id))
        f.spell={kind:'studio',range:Number((card.text+' '+window.STUDIO_CARDS.find(r=>r[1]===id)[6]).match(/(?:within|Range) (\d+)/i)?.[1]||0)};
      if(id==='L1X-035')f.spell={kind:'reaction',on:'guard'};
      f.spell.flip=card.flip;
    }
  }
  for (const id of ['L1X-015','D2-UNI-PWR-10']) fx[id].when='afterRoll';
  for (const id of ['L1X-024','D2-ARC-PWR-03','D2-ARC-PWR-04']) fx[id].when='onHit';
  fx['D2-UNI-SPL-03'].spell={kind:'mistyStep',move:2,flip:1};
  for (const id of ['L1X-039','L1X-041']) fx[id].spell={kind:'attack',weaponAttack:true,range:id==='L1X-039'?7:5,count:id==='L1X-039'?1:2,ownRange:true,flip:1};
  for (const c of slots) {
    const f=fx[c.id];
    if(f.weapon?.range) f.weapon.ownRange=true;
    if(f.spell?.kind==='attack') f.spell.ownRange=true;
  }
  fx['WIZ-SPL-02'].spell.dmg=2;
  fx['DRU-SPL-01'].spell={kind:'attack',range:6,noDamage:true,ownRange:true,flip:0};
  fx['BRD-SPL-01'].spell={kind:'studio',range:5,flip:0};
  fx['RNG-SPL-11'].spell.teleport=3;
  fx['WIZ-ABL-12']={auto:true};
  fx['D2-UNI-PWR-08'].notSelf=true;
  fx['D2-UNI-PWR-08'].usesReaction=true;
  fx['D2-PAL-PWR-03'].notSelf=true;
  Object.assign(fx['D2-CLR-PWR-05'],{when:'studioCrit',range:3});
  Object.assign(fx['D2-PAL-PWR-05'],{when:'studioJudgment',range:1});
  Object.assign(fx['D2-CLR-PWR-04'],{when:'studioSave',range:4});
  Object.assign(fx['D2-BRD-PWR-05'],{when:'studioMiss',range:4,notSelf:true});
  for(const [id,label,per] of [['D2-UNI-ABL-03','Stand for free','fight'],['D2-BRD-ABL-03','Dance Partner','turn']])
    fx[id].activate={phase:'turn',label,per,do:[]};
  fx['L1X-007'].activate.label='Field Medic';
  fx['D2-UNI-EQP-12'].activate.label='Healing Flask';
  fx['FTR-PWR-06'].do=[['reduceDmg',1]];
})();
