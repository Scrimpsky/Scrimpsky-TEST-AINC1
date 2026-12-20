/* v1.16.0 — reviewed Fighter L1 pool (§20 items 5–35). Next build only.
   Loaded after rules_v114.js. Patches CARD / FX / creator pools / open flags. */
(function () {
  const C = window.CONFIG, FX = window.CARD_FX, D = window.DECKS;
  const P = window.CREATOR_POOLS, V = window.DECKS_V03, KW = window.KEYWORDS || window.KW;
  C.v116 = { rules: '§20 Fighter L1 reviewed pool (2026-11-29)' };
  C.openQuestions = Object.assign({}, C.openQuestions, {
    // Q95 DECIDED: thrown weapons are unlimited; no QTY tracking.
    thrownQtyUnlimited: true,
    // Q96 DECIDED: Shield Up and Brace may go over the L1 +2 always-on Toughness cap.
    reactionIgnoresToughCap: true,
    // Q97 DECIDED: Shortbow, Bracers, and Focused Aim stack with no cap (null = no cap).
    shortbowRangedCap: null,
    // Q99 DECIDED: thrown weapons are exempt from Close Quarters.
    thrownIgnoreCloseQuarters: true
  });
  // Q100 FINAL (user 2026-11-29): Buckler Riposte and Glaive DO count as the one reaction.
  C.reaction = Object.assign({}, C.reaction, {
    onePerHeroUntilOwnTurn: true,
    equipmentUsesReaction: true, // FINAL
    equipmentUsesReactionFinal: true
  });

  const unlimited = () => !!(C.openQuestions && C.openQuestions.thrownQtyUnlimited);

  const TEXT = {
    'WAR-EQP-08': { name: "Traveler's Boots", text: 'Double Speed.', stats: 'Double Speed' },
    'WAR-EQP-05': { name: 'Kite Shield', text: '+1 Toughness to You and an Adjacent Hero.', stats: '+1 Toughness (you and an adjacent hero)' },
    'WAR-EQP-06': { name: 'Buckler', text: 'Shield. +1 Toughness. Riposte: once per round, when an adjacent enemy attacks you and misses, you may make a Basic Attack against it right away.', stats: '+1 Toughness; Riposte on adjacent miss, 1/round (counts as your reaction)' },
    'RNG-EQP-03': { name: 'Hand Axe', text: 'Weapon, Range 5. +1 Damage. You carry a bundle: thrown axes never need to be picked up.', stats: 'Range 5; +1 Damage; no pickup' },
    'ARC-EQP-02': { name: 'Shortbow', text: 'Weapon, Range 5. +2 to Attack. Close Quarters: -1 Attack while you are Engaged.', stats: 'Range 5; +2 Attack; Close Quarters' },
    'ASN-EQP-01': { name: 'Twin Daggers', text: 'Weapon, Melee/Range 4. You may attack with both; the second attack gets -1 Attack.', stats: 'Melee or Range 4; 2nd attack -1 Attack' },
    'WAR-EQP-11': { name: 'Javelin', text: 'Weapon, Range 5. Impose: on a hit, roll a flat d6 (no modifiers). On a 4, 5 or 6, the target is knocked Prone or pushed 3 spaces away from you (your choice). Giant creatures are not affected.', stats: 'Range 5; Impose 4-6: Prone or Push 3' },
    'WAR-EQP-13': { name: 'Helm', text: '+1 Life.', stats: '+1 Life', type: 'Equipment', level: 1, flavor: '', hasArt: false },
    'WAR-EQP-14': { name: 'Glaive', text: 'Weapon, Melee, Range 2. Once per round, when an enemy enters your range, you may make 1 attack against it.', stats: 'Melee Range 2; 1/round attack when an enemy enters your range (counts as your reaction)', type: 'Equipment', level: 1, flavor: '', hasArt: false },
    'WAR-EQP-15': { name: 'Flickerguard Bracers', text: '+1 to ranged attacks.', stats: '+1 Attack (ranged)', type: 'Equipment', level: 1, flavor: '', hasArt: false },
    'ARC-ABL-03': { name: "Hunter's Instinct", text: 'Your ranged attacks deal +1 Damage against an enemy that is alone (no other creature is adjacent to it).', stats: '+1 Damage (ranged, vs an alone enemy)' },
    'ASN-ABL-11': { name: 'Opportunist', text: '+1 Damage vs an enemy that is adjacent to another hero.', stats: '+1 Damage vs an enemy adjacent to another hero', type: 'Ability', level: 1, flavor: '', hasArt: false },
    'WAR-ABL-11': { name: 'Unshakable', text: "You can't be knocked Prone or pushed. Grab still works on you.", stats: 'Immune to Prone and push (Grab still works)', type: 'Ability', level: 1, flavor: '', hasArt: false },
    'WAR-PWR-09': { name: 'Endurance', text: 'Play when you would drop to 0 Life: you stay at 1 Life instead. (Reaction.)', stats: 'Reaction: survive at 1 Life' },
    'WAR-PWR-07': { name: 'Iron Grip', text: "Play on your turn: Grab an adjacent enemy. Until the start of your next turn it can't move; Grab ends if you are no longer adjacent. Giants are not affected. You may make one extra melee attack against it.", stats: "Grab: target can't move; extra melee attack" },
    'ARC-PWR-01': { name: 'Ranged Flurry', text: 'Play on your turn after you have already made a ranged attack: make an additional ranged attack.', stats: 'Additional ranged attack (after you already made one this turn)' },
    'ASN-PWR-04': { name: 'An Opening', text: 'When an enemy within your melee range misses a melee attack against you or another hero, make a melee attack against that enemy.', stats: 'Reaction: melee attack when an enemy in your melee range misses you or another hero' },
    'FTR-PWR-02': { name: 'Power Hit', text: 'Play after you hit, before Damage: that hit deals +1 Damage.', stats: '+1 Damage (after a hit, before Damage)', type: 'Power-up', level: 1, flavor: '', hasArt: false },
    'FTR-PWR-03': { name: 'Shield Up', text: 'Play when you are targeted by an attack, before the roll, if you have a shield equipped: +2 Toughness against that attack. (Reaction.)', stats: 'Reaction: +2 Toughness vs one attack (requires a shield)', type: 'Power-up', level: 1, flavor: '', hasArt: false },
    'FTR-PWR-04': { name: 'Shove', text: 'Play on your turn: Push an adjacent enemy 3 spaces or knock it Prone. Unshakable creatures are not affected.', stats: 'Push 3 or Prone (Unshakable immune)', type: 'Power-up', level: 1, flavor: '', hasArt: false },
    'FTR-PWR-05': { name: 'Taunt', text: 'Play on your turn: until the start of your next turn, enemies within 3 spaces must attack you if able. You get +1 Toughness against those enemies.', stats: 'Enemies within 3 must attack you if able; +1 Toughness vs them until your next turn', type: 'Power-up', level: 1, flavor: '', hasArt: false },
    'FTR-PWR-06': { name: 'Sidestep', text: 'Play after a hit, before Damage: take no Damage and move 1 space. That move cannot trigger Glaive, Hold the Line, or similar reactions. (Reaction.)', stats: 'Reaction: take no Damage, move 1 (that move does not trigger move reactions)', type: 'Power-up', level: 1, flavor: '', hasArt: false },
    'FTR-PWR-07': { name: 'Cleave', text: 'Play when you defeat an enemy with a melee attack: make a melee attack against a different adjacent enemy.', stats: 'On a melee kill: melee attack vs a different adjacent enemy', type: 'Power-up', level: 1, flavor: '', hasArt: false },
    'FTR-PWR-08': { name: 'Brace', text: 'Play after a hit, before Damage: take 1 less Damage (minimum 0). (Reaction.)', stats: 'Reaction: take 1 less Damage (min 0)', type: 'Power-up', level: 1, flavor: '', hasArt: false },
    'FTR-PWR-09': { name: 'Battle Cry', text: 'Play on your turn: you and other heroes within 3 spaces get +1 Attack until the end of the round.', stats: '+1 Attack to heroes within 3 (including you) until end of round', type: 'Power-up', level: 1, flavor: '', hasArt: false },
    'FTR-PWR-10': { name: 'Second Strike', text: 'Play on your turn after you have already made a melee attack: make an additional melee attack.', stats: 'Additional melee attack (after you already made one this turn)', type: 'Power-up', level: 1, flavor: '', hasArt: false },
    'FTR-PWR-11': { name: 'Hold the Line', text: 'Play when an enemy moves into a space adjacent to you: it loses the rest of its movement (it can still act). (Reaction.)', stats: 'Reaction: an enemy that enters a space next to you loses remaining movement', type: 'Power-up', level: 1, flavor: '', hasArt: false }
  };

  function deckNameFor(id) {
    if (id.startsWith('ARC-')) return 'Archer';
    if (id.startsWith('ASN-')) return 'Assassin';
    if (id.startsWith('BAR-')) return 'Barbarian';
    if (id.startsWith('RNG-')) return 'Ranger';
    return 'Warrior'; // WAR-*, FTR-*
  }
  function findCard(id) {
    if (!D) return null;
    for (const k of Object.keys(D)) {
      if (!Array.isArray(D[k])) continue;
      const c = D[k].find(x => x && x.id === id);
      if (c) return c;
    }
    return null;
  }
  function ensureCard(id, t) {
    let prev = findCard(id);
    if (!prev) {
      const deck = deckNameFor(id);
      if (!D[deck]) D[deck] = [];
      prev = { id: id };
      D[deck].push(prev);
    }
    const img = prev.img || ('img/cards/' + id + '.jpg');
    Object.assign(prev, {
      id: id,
      name: t.name,
      text: t.text,
      stats: t.stats,
      flavor: t.flavor != null ? t.flavor : (prev.flavor || ''),
      type: t.type || prev.type || 'Equipment',
      level: t.level != null ? t.level : (prev.level || 1),
      img: img
    });
  }
  Object.keys(TEXT).forEach(id => ensureCard(id, TEXT[id]));
  // Broheem Set 1 art (art_r16, 2026-11-29): 15 new cards + Hunter's Instinct and An Opening reworks.
  const R16_SET1 = ['WAR-EQP-13','WAR-EQP-14','WAR-EQP-15','ASN-ABL-11','WAR-ABL-11',
    'FTR-PWR-02','FTR-PWR-03','FTR-PWR-04','FTR-PWR-05','FTR-PWR-06','FTR-PWR-07',
    'FTR-PWR-08','FTR-PWR-09','FTR-PWR-10','FTR-PWR-11','ARC-ABL-03','ASN-PWR-04'];
  R16_SET1.forEach(id => {
    const c = findCard(id); if (!c) return;
    c.img = c.imgFull = 'img/decks/r16/fighter/' + id + '.jpg';
    c.r16 = true;
    c.hasArt = true;
  });
  // Q98 DECIDED: remove L3 Ability Cleave (WAR-ABL-10). Keep L1 Power-Up Cleave (FTR-PWR-07).
  if (D) for (const k of Object.keys(D)) {
    if (Array.isArray(D[k])) D[k] = D[k].filter(c => !c || c.id !== 'WAR-ABL-10');
  }
  delete FX['WAR-ABL-10'];
  // An Opening: keep the precise §20 / v1.15.5 wording (sheet text is shorter).
  const opening = findCard('ASN-PWR-04');
  if (opening) {
    opening.text = 'When an enemy within your melee range misses a melee attack against you or another hero, make a melee attack against that enemy.';
    opening.stats = 'Reaction: melee attack when an enemy in your melee range misses you or another hero';
  }

  // --- FX ---
  FX['WAR-EQP-05'] = { auto: true, shield: 'kiteAura', kiteAura: true, stats: { tough: 1 }, capStats: { tough: 1 } };
  FX['WAR-EQP-06'] = { auto: true, shield: 'buckler', riposte: true, usesReaction: true, stats: { tough: 1 }, capStats: { tough: 1 } };
  FX['RNG-EQP-03'] = { auto: true, weapon: { hands: 1, kind: 'ranged', range: 5, dmg: 1, thrown: true, noPickup: true, closeQuarters: false } };
  FX['ARC-EQP-02'] = { auto: true, weapon: { hands: 2, kind: 'ranged', range: 5, atk: 2, closeQuarters: true } };
  FX['ASN-EQP-01'] = { auto: true, weapon: Object.assign({ kind: 'melee', throwRange: 4, ownThrowRange: true, twice: true, thrown: true }, unlimited() ? { noPickup: true } : { carry: 2 }) };
  FX['WAR-EQP-11'] = { auto: true, weapon: Object.assign({ kind: 'ranged', range: 5, thrown: true, impose: true, closeQuarters: false }, unlimited() ? { noPickup: true } : { carry: 3 }) };
  FX['WAR-EQP-13'] = { auto: true, stats: { life: 1 }, capStats: { life: 1 } };
  FX['WAR-EQP-14'] = { auto: true, weapon: { hands: 2, kind: 'melee', atk: 0, reach: 2, range: 2 }, glaive: true, usesReaction: true };
  FX['WAR-EQP-15'] = { auto: true, mods: { rangedAtk: 1 } };
  FX['ARC-ABL-03'] = { auto: true, huntersInstinct: true }; // was quarry; no longer crit-on-5
  FX['ASN-ABL-11'] = { auto: true, opportunist: true };
  FX['WAR-ABL-11'] = { auto: true, unshakable: true };
  FX['WAR-PWR-09'] = { when: 'reactDrop', auto: true, usesReaction: true, do: [['survive']], note: 'Play when you would drop to 0 Life: you stay at 1 Life instead.' };
  FX['WAR-PWR-07'] = { when: 'turn', auto: true, req: ['grab114'], do: [['grab114']] };
  FX['ARC-PWR-01'] = { when: 'turn', auto: true, req: ['rangedThisTurn'], do: [['flurry114']], note: 'Play after you have already made a ranged attack this turn: make an additional ranged attack.' };
  FX['ASN-PWR-04'] = { when: 'reactMissed', auto: true, meleeOnly: true, anyHeroMissed: true, usesReaction: true, do: [['anOpening']], note: 'An Opening: when an enemy in your melee range misses a melee attack against you or another hero, make a melee attack against that enemy.' };
  FX['FTR-PWR-02'] = { when: 'onHit', auto: true, do: [['thisAttack', { dmgOnHit: 1 }]], note: 'Play after you hit, before Damage: +1 Damage.' };
  FX['FTR-PWR-03'] = { when: 'reactTargeted', auto: true, req: ['hasShield'], usesReaction: true, reactTough: 2, do: [['shieldUp114']], note: 'Reaction: +2 Toughness against one attack (requires a shield).' };
  FX['FTR-PWR-04'] = { when: 'turn', auto: true, req: ['adjacentEnemy'], do: [['shove114']] };
  FX['FTR-PWR-05'] = { when: 'turn', auto: true, do: [['taunt114']] };
  FX['FTR-PWR-06'] = { when: 'reactBeforeDamage', auto: true, usesReaction: true, do: [['sidestep114']], note: 'Reaction: take no Damage and move 1 (that move does not trigger move reactions).' };
  FX['FTR-PWR-07'] = { when: 'onKill', auto: true, do: [['cleavePu114']], note: 'On a melee kill: melee attack vs a different adjacent enemy.' };
  FX['FTR-PWR-08'] = { when: 'reactBeforeDamage', auto: true, usesReaction: true, do: [['brace114']], note: 'Reaction: take 1 less Damage (minimum 0).' };
  FX['FTR-PWR-09'] = { when: 'turn', auto: true, do: [['battleCry114']] };
  FX['FTR-PWR-10'] = { when: 'turn', auto: true, req: ['meleeThisTurn'], do: [['secondStrike114']], note: 'Play after you have already made a melee attack this turn: make an additional melee attack.' };
  FX['FTR-PWR-11'] = { when: 'reactEnterAdjacent', auto: true, usesReaction: true, do: [['holdTheLine114']], note: 'Reaction: an enemy that enters a space next to you loses remaining movement.' };

  if (C.v114) { C.v114.imposeOn = 4; C.v114.imposePush = 3; }
  // R1 / §19: no hand rules — every piece of equipment is active; each attack picks its weapon
  for (const f of Object.values(FX)) if (f && f.weapon) { delete f.weapon.hands; delete f.weapon.paired; }

  // --- keywords ---
  const K = window.KW || { OPS: {}, REQS: {} };
  if (!K.OPS) K.OPS = {};
  if (!K.REQS) K.REQS = {};
  if (!window.KW) window.KW = K;
  {
    const O = K.OPS, R = K.REQS;
    R.hasShield = (E, h) => {
      const ids = (h.cards && h.cards.equipment) || [];
      return ids.some(id => FX[id] && FX[id].shield) || 'You need a shield equipped.';
    };
    R.rangedThisTurn = (E, h) => h.rangedThisTurn || 'Play after you have already made a ranged attack this turn.';
    R.meleeThisTurn = (E, h) => h.meleeThisTurn || 'Play after you have already made a melee attack this turn.';
    R.adjacentEnemy = R.adjacentEnemy || ((E, h) => (E.liveMonsters().some(m => E.adjacent(h, m)) || 'No adjacent enemy.'));
    O.shieldUp114 = (E, x) => { x.R.toughBonus = (x.R.toughBonus || 0) + 2; x.R.reactionTough = true; E.log(`${x.h.name} raises a shield: +2 Toughness against this attack.`, 'play'); };
    O.shove114 = async (E, x) => {
      const h = x.h, list = E.liveMonsters().filter(m => E.adjacent(h, m));
      const t = await E.pickUnit(`${x.card.name}: who?`, list); if (!t) return;
      if (typeof E.isUnshakable === 'function' ? E.isUnshakable(t) : ((t.cards && (t.cards.abilities || []).includes('WAR-ABL-11')) || (window.CARD_FX && (t.cards || {}).abilities && false))) {
        // engine isUnshakable is preferred
      }
      if (E.isUnshakable && E.isUnshakable(t)) { E.log(`${t.name} is Unshakable: Shove has no effect.`, 'muted'); return; }
      const pick = h.control === 'npc' ? 'prone' : await E.ask(`${x.card.name}`, `<p>Choose one for ${t.name}:</p>`, [{ label: 'Prone', value: 'prone', cls: 'primary' }, { label: 'Push 3', value: 'push', cls: 'primary' }]);
      if (pick === 'push') { E.log(`${h.name} Shoves ${t.name} (Push 3).`, 'play'); E.push(h, t, 3, 1); }
      else { E.log(`${h.name} Shoves ${t.name} (Prone).`, 'play'); E.applyProne(t, h); }
    };
    O.taunt114 = (E, x) => {
      const h = x.h;
      E.addFx(h, { taunt: true, tauntRange: 3, toughVsTaunted: 1 }, 'ownerNextTurn', h, 'Taunt');
      E.log(`${h.name} Taunts: enemies within 3 must attack ${h.name} if able, and ${h.name} gets +1 Toughness against them, until the start of ${h.name}'s next turn.`, 'play');
    };
    O.sidestep114 = async (E, x) => {
      x.R.hit = false; x.R.noDamage = true; x.R.cancelHit = true;
      E.log(`${x.h.name} Sidesteps: takes no Damage and may move 1 space (this move does not trigger Glaive or Hold the Line).`, 'play');
      const g = E.G; const prev = g.noMoveReactions; g.noMoveReactions = true;
      try { await E.reactMove(x.h, 1, false, 'Sidestep'); } finally { g.noMoveReactions = prev; }
    };
    O.brace114 = (E, x) => { x.R.reduce = (x.R.reduce || 0) + 1; x.R.minDamage = 0; E.log(`${x.h.name} Braces: take 1 less Damage (minimum 0).`, 'play'); };
    O.cleavePu114 = (E, x) => {
      const h = x.h, t = x.t;
      const more = E.liveMonsters().filter(mm => mm !== t && E.adjacent(h, mm));
      if (!more.length) { E.log('Cleave: no other adjacent enemy.', 'muted'); return; }
      E.addAttackToken(h, { kind: 'extra', label: 'Cleave', mode: { kind: 'melee' }, adjacentOnly: true, exclude: t ? [t.id] : [] });
      E.log(`Cleave: ${h.name} may make a melee attack against a different adjacent enemy.`, 'play');
    };
    O.battleCry114 = (E, x) => {
      const h = x.h;
      E.liveHeroes().filter(u => !u.comp && E.dist(u, h) <= 3).forEach(u => {
        E.addFx(u, { atk: 1, battleCry: true }, 'endRound', h, 'Battle Cry');
      });
      E.log(`${h.name} looses a Battle Cry: heroes within 3 (including ${h.name}) get +1 Attack until the end of the round.`, 'play');
    };
    O.flurry114 = (E, x) => {
      E.addAttackToken(x.h, { kind: 'extra', label: 'Ranged Flurry', mode: { kind: 'ranged' } });
      E.log(`${x.h.name} uses Ranged Flurry: an additional ranged attack.`, 'play');
    };
    O.secondStrike114 = (E, x) => {
      E.addAttackToken(x.h, { kind: 'extra', label: 'Second Strike', mode: { kind: 'melee' } });
      E.log(`${x.h.name} uses Second Strike: an additional melee attack.`, 'play');
    };
    O.holdTheLine114 = (E, x) => {
      const m = x.m || x.t;
      if (m) { m.moveLeft = 0; m.heldTheLine = true; }
      E.log(`Hold the Line (${x.h.name}): ${m ? m.name : 'the enemy'} loses the rest of its movement (it can still act).`, 'play');
    };
  }

  // --- pools: Fighter L1 is 15 Equipment, 10 Abilities, 20 Power-Ups. CUT/RESERVE stay off the game. ---
  const CUT = new Set(['BAR-ABL-01', 'ASN-ABL-04', 'WAR-PWR-11', 'BAR-PWR-01', 'ASN-EQP-07', 'WAR-ABL-10']);
  const ADD = [
    { id: 'WAR-EQP-11', cls: 'Fighter', level: 1, type: 'equipment', style: 'Shared', action: 'KEEP', scope: 'F' },
    { id: 'WAR-EQP-13', cls: 'Fighter', level: 1, type: 'equipment', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'WAR-EQP-14', cls: 'Fighter', level: 1, type: 'equipment', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'WAR-EQP-15', cls: 'Fighter', level: 1, type: 'equipment', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'ASN-ABL-11', cls: 'Fighter', level: 1, type: 'abilities', style: 'Assassin', action: 'NEW', scope: 'F' },
    { id: 'WAR-ABL-11', cls: 'Fighter', level: 1, type: 'abilities', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'FTR-PWR-02', cls: 'Fighter', level: 1, type: 'powerups', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'FTR-PWR-03', cls: 'Fighter', level: 1, type: 'powerups', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'FTR-PWR-04', cls: 'Fighter', level: 1, type: 'powerups', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'FTR-PWR-05', cls: 'Fighter', level: 1, type: 'powerups', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'FTR-PWR-06', cls: 'Fighter', level: 1, type: 'powerups', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'FTR-PWR-07', cls: 'Fighter', level: 1, type: 'powerups', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'FTR-PWR-08', cls: 'Fighter', level: 1, type: 'powerups', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'FTR-PWR-09', cls: 'Fighter', level: 1, type: 'powerups', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'FTR-PWR-10', cls: 'Fighter', level: 1, type: 'powerups', style: 'Shared', action: 'NEW', scope: 'F' },
    { id: 'FTR-PWR-11', cls: 'Fighter', level: 1, type: 'powerups', style: 'Shared', action: 'NEW', scope: 'F' }
  ];
  if (P && P.cards) {
    P.cards = P.cards.filter(c => !(c.cls === 'Fighter' && CUT.has(c.id)));
    ADD.forEach(c => { if (!P.cards.some(x => x.cls === 'Fighter' && x.id === c.id)) P.cards.push(c); });
  }
  if (V && V.groups && V.groups.Fighter) {
    V.groups.Fighter.ids = V.groups.Fighter.ids.filter(id => !CUT.has(id));
    ADD.forEach(c => { if (!V.groups.Fighter.ids.includes(c.id)) V.groups.Fighter.ids.push(c.id); });
  }
})();
