// v1.21.0 lock — Angela's 2026-12-15 & 2026-12-19 card updates + user's 12/15-12/19 playtest fixes.
// Runs right after js/lock_v119.js.
(function () {
  const D = window.DECKS || {};
  const FX = window.CARD_FX || (window.CARD_FX = {});
  const C = window.CONFIG || {};
  const N = window.NPC_CARDS || [];
  const M = window.MONSTERS_L1 || [];
  C.version = 'v1.21.0 (storybook full-art cards, centered map, Fleet-Footed, Power Hit, Misty Step, Auto DM melee)';
  C.assetVersion = '1.21.0';

  const allDeckCards = [];
  for (const list of Object.values(D)) {
    if (Array.isArray(list)) allDeckCards.push(...list);
  }
  function patchCard(id, patch) {
    for (const c of allDeckCards) if (c && c.id === id) Object.assign(c, patch);
    for (const n of N) if (n && n.id === id) Object.assign(n, patch);
  }

  // 1. DRU-ABL-01 Animal Companion (Angela 12/15 handoff)
  patchCard('DRU-ABL-01', {
    text: 'At the start of each fight, place your Wolf up to 3 spaces from you. Each turn, the Wolf can make a melee attack, even if you attack.',
    stats: 'Wolf attacks every turn',
  });
  FX['DRU-ABL-01'] = {
    auto: true,
    companion: 'wolf',
    wolfIndependent: true,
    note: 'Wolf: Life 2, Toughness 3, Speed 3, Attack 1d6+1, Damage 1. Place up to 3 spaces from you at start of fight. Each turn, the Wolf can make a melee attack, even if you attack.',
  };

  // 2. WAR-EQP-08 Traveler's Boots: +2 Speed (fixes Ranger 13-14 hex movement bug)
  patchCard('WAR-EQP-08', {
    text: '+2 Speed.',
    stats: '+2 Speed',
  });
  FX['WAR-EQP-08'] = {
    auto: true,
    stats: { speed: 2 },
    note: '+2 Speed.',
  };

  // 3. ARC-ABL-07 Fleet-Footed: every-other-turn Activate button to double Speed this turn
  patchCard('ARC-ABL-07', {
    text: 'Activate (every other turn): double your Speed this turn.',
    stats: 'Every other turn: double Speed',
  });
  FX['ARC-ABL-07'] = {
    auto: true,
    fleetFooted: true,
    note: 'Activate (every other turn): double your Speed this turn.',
  };

  // 4. FTR-PWR-02 Power Hit: immediate +1 Damage when played on hit before Apply Damage
  FX['FTR-PWR-02'] = {
    when: 'onHit',
    auto: true,
    do: [['hitDmg', 1]],
    note: 'Play after you hit, before Apply Damage: +1 Damage.',
  };

  // Keep legacy IDs for saved characters and use the Studio v23 description.
  function studioRule(id,text,fx) {
    patchCard(id,{text,stats:text});
    FX[id]={auto:true,...fx};
  }
  studioRule('ARC-EQP-01',"Range 10. −1 Attack if an enemy is adjacent to you.",{weapon:{kind:'ranged',range:10,closeQuarters:true}});
  studioRule('ARC-EQP-02',"Range 5. +1 Attack unless an enemy is adjacent to you.",{weapon:{kind:'ranged',range:5,atk:1,bonusNeedsSpace:true}});
  studioRule('ARC-ABL-01',"Ignore penalties for shooting with an enemy adjacent to you.",{mods:{ignoreCloseQuarters:true}});
  studioRule('WAR-EQP-04',"Armor. +1 Toughness. −1 Speed.",{stats:{tough:1,speed:-1}});
  studioRule('WAR-EQP-05',"Shield. Adjacent allies gain +1 Toughness.",{shield:'kiteAura',kiteAura:true});
  studioRule('WIZ-ABL-01',"+1 Skill.",{stats:{skill:1}});
  studioRule('WIZ-PWR-04',"Reaction when hit. Prevent that hit’s damage.",{when:'reactHit',usesReaction:true,do:[['cancelHit']]});
  studioRule('ASN-PWR-05',"After attacking, become hidden and move up to 2 hexes.",{when:'turn',req:['attackedThisTurn'],do:[['hidden'],['freeMove',2]]});
  studioRule('BRD-PWR-03',"An ally within 4 heals 1 Life and gains +1 Toughness until your next turn.",{when:'turn',do:[['pickAlly',4,[['healT',1],['target',{tough:1},'ownerNextTurn','Encouraging Verse']]]]});

  // Studio v23 combat overrides, keyed by the existing save/deck IDs.
  patchCard('WAR-PWR-15', {
    text: 'Instead of your normal attack, make a melee attack against up to 3 adjacent enemies. Roll separately.',
    stats: 'Play before attacking · up to 3 different adjacent enemies',
  });
  FX['WAR-PWR-15'] = {
    when: 'turn', auto: true, req: ['adjacentEnemy'],
    do: [['attackMode', { label: 'Sweeping Strike', kind: 'melee', count: 'adjacentEnemies', maxTargets: 3, distinct: true, adjacentOnly: true }]],
  };
  patchCard('BRD-PWR-01', {
    text: 'Reaction before an enemy within 5 rolls an attack. It gets −2 Attack.',
    stats: 'Reaction: −2 Attack before the roll · Range 5',
  });
  FX['BRD-PWR-01'].note = 'Reaction: −2 Attack before an enemy within 5 rolls.';
  patchCard('NPC-22', {
    attackName: 'Claw',
    text: 'Claw (melee, 2 Damage) or Fire Breath (Spell Attack, 3-hex cone toward target, Flip 4). Multi-attack 2. Flies. Legendary Reaction: Tail Sweep adjacent hero (melee, Push 3).',
    uses: 'Fire Breath: Flip 4',
  });
  const dragon = N.find(n => n.id === 'NPC-22');
  if (dragon?.attack2) {
    delete dragon.attack2.burst;
    Object.assign(dragon.attack2, { range: 3, flip: 4 });
    window.NPC_FX['NPC-22'].alt = { area: 'cone', range: 3, fire: true, uses: { flip: 4 } };
  }

  // 5. WIZ-SPL-07 Misty Step: castable on your turn OR off-turn Reaction when an enemy moves next to you
  patchCard('WIZ-SPL-07', {
    text: 'On your turn, or when an enemy moves next to you: Teleport 4.',
    stats: 'On your turn or Reaction: Teleport 4',
  });
  FX['WIZ-SPL-07'] = {
    auto: true,
    usesReaction: true,
    spell: { kind: 'mistyStep', on: 'adjacent', move: 4, teleport: true, flip: 1, usesReaction: true },
    note: 'On your turn (Flip 1), or Reaction when an enemy moves next to you (Flip 1): Teleport up to 4 hexes.',
  };

  // 6. NPC updates from Angela's 12/15 handoff
  const arch = N.find(x => x.id === 'NPC-25' || x.name === 'Archmage');
  if (arch) {
    if (!/\bFlies\b/i.test(arch.text || '')) arch.text = (arch.text || '').replace(/\.\s*$/, '') + '. Flies.';
    if (Array.isArray(arch.abilities) && !arch.abilities.some(a => /flies/i.test(a))) arch.abilities.push('Flies');
  }
  patchCard('NPC-26', {
    flavor: 'Every shadow is a door, and it knows them all.',
  });
  patchCard('NPC-30', {
    flavor: 'It has already seen you coming.',
    creatureType: 'Aberration',
  });
  const treant = M.find(m => m.card === 'NPC-30' || m.name === 'Elder Treant');
  if (treant) treant.creatureType = 'Aberration';

  // Ensure assetVersion cache-busting updates img URLs for all cards
  const ver = C.assetVersion || '1.21.0';
  for (const c of [...allDeckCards, ...N]) {
    if (c && c.img && !c.img.includes('?v=')) c.img = c.img + '?v=' + ver;
    if (c && c.imgFull && !c.imgFull.includes('?v=')) c.imgFull = c.imgFull + '?v=' + ver;
  }

  window.LOCK_V121 = {
    version: '1.21.0',
    updates: ['storybook-cards', 'spell-flip-badges-14', 'DRU-ABL-01', 'WAR-EQP-08', 'ARC-ABL-07', 'FTR-PWR-02', 'WIZ-SPL-07', 'NPC-25', 'NPC-26', 'NPC-30'],
  };
})();
