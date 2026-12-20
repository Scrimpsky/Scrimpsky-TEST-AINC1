/* v1.17.2 (version string now set in config.js) — Q101 / Q104–Q106 FINAL; Flip timing locked. Next build only.
   Loaded after spell_rules_v1166.js. Patches CARD / FX / creator pools / flags / Flip values. */
(function () {
  const C = window.CONFIG || (window.CONFIG = {});
  const FX = window.CARD_FX || (window.CARD_FX = {});
  const D = window.DECKS;
  const P = window.CREATOR_POOLS, V = window.DECKS_V03;
  // Engine ops live on window.KW (keywords.js). window.KEYWORDS is the effects.js docs object — do not mutate it.
  const KW = window.KW || (window.KW = { OPS: {}, REQS: {} });
  if (!KW.OPS) KW.OPS = {};
  if (!KW.REQS) KW.REQS = {};

  C.v117 = { rules: '§21 Caster L1 reviewed pool (2026-11-30)' };

  C.openQuestions = Object.assign({}, C.openQuestions, {
    // Q101 FINAL (user 2026-12-05): all spells reset face up at the start of each battle.
    resetSpellsFaceUpAtBattleStart: true
  });
  C.spells = C.spells || {};
  C.spells.resetFaceUpAtBattleStart = true;
  if (C.spells.flipCountdownOffset == null) C.spells.flipCountdownOffset = 0; // FINAL default 0: Flip N sits out N of the caster's own turns
  if (C.spells.flipMax == null) C.spells.flipMax = 3;

  // Entangle / Daze / Endurance: FINAL (user 2026-12-02). Values below are the ruled defaults.
  C.entangle = Object.assign({
    range: 7, radius: 3, until: 'ownerNextTurn',
    recheckAtTurnStart: true, affectsAllies: true, affectsCaster: false, checkOnEnter: true
  }, C.entangle || {});
  C.daze = Object.assign({ maxTurns: 2, recheckAtTurnStart: true, range: 5, targets: 2 }, C.daze || {});
  C.companion = Object.assign({ placeRange: 3, attacksInstead: true, noReactions: true }, C.companion || {});
  // Q104 / Q105 FINAL (user 2026-12-02): range 5; Ember Wand / Spell Blaster boost Spell Attacks only (Mockery toggle off).
  C.viciousMockery = Object.assign({ range: 5, applySpellDmg: false }, C.viciousMockery || {});
  C.viciousMockery.range = 5;
  C.viciousMockery.applySpellDmg = false;
  C.cuttingWords = Object.assign({ range: 5 }, C.cuttingWords || {});
  // Q106 FINAL (user 2026-12-02): off-turn reaction after a hero within 5 (wielder included) takes Damage.
  C.lifeward = Object.assign({ range: 5, heal: 1, includeSelf: true, autoNpcWhenWounded: true }, C.lifeward || {});
  C.naturalMovement = Object.assign({ move: 5, dmg: 1, noAtkBonus: true, usesAttack: false }, C.naturalMovement || {});
  C.enduranceUsesReaction = C.enduranceUsesReaction != null ? C.enduranceUsesReaction : true; // FINAL: Caster copy is a Reaction

  const TEXT = {
    'WIZ-EQP-01': { name: 'Crystal Staff', text: 'Two-handed. Your Spell Attacks get +1 Attack.', stats: '+1 Attack (Spell Attacks)' },
    'WIZ-EQP-06': { name: 'Warded Cape', text: '+2 Toughness.', stats: '+2 Toughness' },
    'WIZ-EQP-04': { name: 'Ruby Ring', text: '+2 Life.', stats: '+2 Life' },
    'DRU-EQP-05': { name: 'Boots of Flight', text: '+2 Speed and Flying.', stats: '+2 Speed and Flying' },
    'WIZ-EQP-02': { name: 'Ember Wand', text: '+1 to Spell Damage.', stats: '+1 Spell Damage' },
    'WIZ-EQP-08': { name: 'Lifeward Pendant', text: 'Once per round, heal a hero within 5 spaces 1 Life.', stats: 'Reaction: after a hero within 5 takes Damage, heal that hero 1' },
    'DRU-EQP-02': { name: 'Mistletoe Sprig', text: 'When a spell of yours heals a creature, it heals +2.', stats: 'Heal +2' },
    'BRD-EQP-01': { name: 'Silver Flute', text: 'Teleport up to 5 spaces, once every other turn.', stats: 'Teleport 5; every other turn' },
    'WIZ-EQP-03': { name: 'Bone Wand', text: '-1 Resilience to Targets of your Spell.', stats: '-1 Resilience to spell targets' },
    'WIZ-EQP-11': { name: 'Mana Charm', text: 'When an enemy casts a spell, it gets -1 to its roll.', stats: '-1 to an enemy spell roll', type: 'Equipment', level: 1, flavor: '' },
    'WIZ-ABL-05': { name: 'Vitality', text: '+1 Life.', stats: '+1 Life' },
    'WIZ-ABL-04': { name: 'Arcane Ward', text: '+1 Toughness.', stats: '+1 Toughness' },
    'WIZ-ABL-01': { name: 'Arcane Focus', text: 'Your Spell Attacks get +1 Attack.', stats: '+1 Attack (Spell Attacks)' },
    'WIZ-ABL-02': { name: 'Spell Blaster', text: '+1 Damage to your Spells.', stats: '+1 Damage to your Spells' },
    'DRU-ABL-01': { name: 'Animal Companion', text: 'At the start of each fight, place your Wolf up to 3 spaces from you.', stats: 'Wolf: Life 2, Toughness 3, Speed 3, Attack 1d6+1, Damage 1' },
    'DRU-ABL-08': { name: "Healer's Touch", text: '+1 to healing spells.\nTarget also gets +1 Toughness until the start of your next turn.', stats: '+1 healing; target +1 Toughness' },
    'BRD-ABL-01': { name: 'Countercharm', text: '-1 to Enemy Spell Attacks to you and +1 Resilience to you and any hero within 3 spaces of you.', stats: '-1 enemy Spell Attacks vs you; +1 Resilience (you and heroes within 3)' },
    'WIZ-ABL-03': { name: 'Keen Mind', text: '+1 Skill.', stats: '+1 Skill' },
    'WIZ-ABL-11': { name: 'Mage Sight', text: 'You can see Invisible and hidden enemies.', stats: 'See Invisible and hidden enemies', type: 'Ability', level: 1, flavor: '' },
    'WIZ-ABL-12': { name: 'Battle Mage', text: '+1 Toughness while you are within 1 space of an enemy.', stats: '+1 Toughness while within 1 of an enemy', type: 'Ability', level: 1, flavor: '' },
    'WAR-PWR-09': { name: 'Endurance', text: 'Play when you would drop to 0 Life: you stay at 1 Life instead. (Reaction.)', stats: 'Reaction: survive at 1 Life' },
    'WIZ-PWR-07': { name: 'Focus', text: '+2 to your next Spell Attack or Spell Check.', stats: '+2 to next Spell Attack or Spell Check' },
    'WIZ-PWR-04': { name: 'Arcane Shield', text: 'When an enemy hits you, take no Damage and get +2 Toughness until your next turn.', stats: 'Reaction: no Damage; +2 Toughness' },
    'WIZ-PWR-01': { name: 'Spell Power', text: 'Play when your Spell Attack hits: +2 Damage.', stats: '+2 Damage (one spell hit)' },
    'DRU-PWR-08': { name: 'Ironbark', text: 'When an enemy hits you or a hero within 3 spaces, that hit deals no Damage.', stats: 'Reaction: cancel 1 hit (you or hero in 3)' },
    'DRU-PWR-05': { name: "Nature's Blessing", text: 'You and each hero within 2 spaces heal 1 Life.', stats: 'You + heroes within 2: heal 1' },
    'BRD-PWR-01': { name: 'Cutting Words', text: 'Impose -2 to an attack roll.', stats: 'Reaction: -2 to an attack roll (Range 5)' },
    'BRD-PWR-03': { name: 'Encouraging Verse', text: 'A hero within 4 spaces heals 2 Life and gets +1 Toughness until your next turn.', stats: 'Range 4; heal 2; +1 Toughness' },
    'DRU-PWR-14': { name: 'Natural Movement', text: 'Use Nature to move up to 5 spaces and make a base 1d6 Attack with Nature itself.', stats: 'Move 5; Nature 1d6 Attack', type: 'Power-up', level: 1, flavor: '' },
    'WIZ-PWR-14': { name: 'Spell Recall', text: 'Flip one used Magic card face up.', stats: 'Flip one Magic card face up', type: 'Power-up', level: 1, flavor: '' },
    'DRU-SPL-03': { name: 'Cure Wounds', text: 'You or an adjacent hero heals 2 Life.', stats: 'Adjacent; heal 2; Flip 1', flip: 1 },
    'WIZ-SPL-07': { name: 'Misty Step', text: 'When an enemy moves next to you, Teleport 3.', stats: 'Reaction: Teleport 3 when approached; Flip 1', flip: 1 },
    'WIZ-SPL-02': { name: 'Fire Bolt', text: 'Range 5 Spell Attack: +1 Damage.', stats: 'Range 5 Spell Attack; +1 Damage; Flip 0', flip: 0 },
    'WIZ-SPL-01': { name: 'Magic Missile', text: 'Range 3. One enemy takes 1 Damage, no roll.', stats: 'Range 3; 1 Damage, no roll; Flip 1', flip: 1 },
    'DRU-SPL-01': { name: 'Thorn Whip', text: 'Range 6 Spell Attack. Hit: pull the target up to 3 spaces toward you.', stats: 'Range 6 Spell Attack; pull 3; Flip 1', flip: 1 },
    'DRU-SPL-02': { name: 'Entangle', text: 'Spell Range 7: 3 Space Radius area is overgrown, on a failed Resilience check, targets within the area lose movement until they pass a Resilience check.', stats: 'Range 7; Burst 3 Overgrown; Flip 2', flip: 2 },
    'BRD-SPL-01': { name: 'Vicious Mockery', text: 'Target makes a Resilience check. On a success, it takes 1 Damage. On a fail, it takes 1 Damage and -1 to its next Attack.', stats: 'Resilience check; 1 Damage; fail: also -1 Attack; Flip 0', flip: 0 },
    'WIZ-SPL-09': { name: 'Daze', text: 'Range 5: Up to 2 targets make Resilience checks. On a fail, they lose their turns until they pass the check.', stats: 'Range 5; up to 2 targets; lose turns until they pass; Flip 2', flip: 2 },
    'DRU-SPL-21': { name: 'Floating Mote', text: 'Range 5 Spell Attack: +1 Attack.', stats: 'Range 5 Spell Attack; +1 Attack; Flip 0', type: 'Spell', level: 1, flip: 0, flavor: '' },
    'WIZ-SPL-24': { name: 'Arcane Bolt', text: 'Range 5 Spell Attack: +1 Attack. Hit: 2 Damage.', stats: 'Range 5 Spell Attack; +1 Attack; 2 Damage; Flip 1', type: 'Spell', level: 1, flip: 1, flavor: '' },
    'BRD-EQP-04': { name: 'Silver Lute', text: 'Instrument, one-handed. Once per round, when you cast a spell that targets one hero other than you, it also targets a second hero within its range.', stats: 'Parked for L2', type: 'Equipment', level: 2, flavor: '' }
  };

  function deckNameFor(id) {
    if (id.startsWith('DRU-')) return 'Druid';
    if (id.startsWith('BRD-')) return 'Bard';
    if (id.startsWith('WAR-')) return 'Warrior';
    return 'Wizard';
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
    Object.assign(prev, {
      id: id,
      name: t.name,
      text: t.text,
      stats: t.stats,
      flavor: t.flavor != null ? t.flavor : (prev.flavor || ''),
      type: t.type || prev.type || 'Equipment',
      level: t.level != null ? t.level : (prev.level || 1)
    });
    if (t.flip != null) prev.flip = t.flip;
  }
  Object.keys(TEXT).forEach(id => ensureCard(id, TEXT[id]));

  const R16 = [
    'BRD-ABL-01','BRD-EQP-01','BRD-EQP-04','BRD-PWR-01','BRD-PWR-03','BRD-SPL-01',
    'DRU-ABL-01','DRU-ABL-08','DRU-EQP-02','DRU-EQP-05','DRU-PWR-05','DRU-PWR-08','DRU-PWR-14',
    'DRU-SPL-01','DRU-SPL-02','DRU-SPL-03','DRU-SPL-21',
    'WIZ-ABL-01','WIZ-ABL-02','WIZ-ABL-03','WIZ-ABL-04','WIZ-ABL-05','WIZ-ABL-11','WIZ-ABL-12',
    'WIZ-EQP-01','WIZ-EQP-02','WIZ-EQP-03','WIZ-EQP-04','WIZ-EQP-06','WIZ-EQP-08','WIZ-EQP-11',
    'WIZ-PWR-01','WIZ-PWR-04','WIZ-PWR-07','WIZ-PWR-14',
    'WIZ-SPL-01','WIZ-SPL-02','WIZ-SPL-07','WIZ-SPL-09','WIZ-SPL-24',
    'WAR-PWR-09'
  ];
  R16.forEach(id => {
    const c = findCard(id); if (!c) return;
    // Shared Endurance: keep the Fighter face as img, Caster face as imgCaster (rules_v114 already set this).
    if (id === 'WAR-PWR-09' && c.img && /r16\/fighter/.test(c.img)) {
      c.imgCaster = 'img/decks/r16/caster/' + id + '.jpg';
      c.r16 = true; c.hasArt = true; c.textOnly = false;
      return;
    }
    c.img = c.imgFull = 'img/decks/r16/caster/' + id + '.jpg';
    c.r16 = true; c.hasArt = true; c.textOnly = false;
  });

  const FLIPS = {
    'DRU-SPL-03': 1, 'WIZ-SPL-07': 1, 'WIZ-SPL-02': 0, 'WIZ-SPL-01': 1,
    'DRU-SPL-01': 1, 'DRU-SPL-02': 2, 'BRD-SPL-01': 0, 'WIZ-SPL-09': 2,
    'DRU-SPL-21': 0, 'WIZ-SPL-24': 1
  };
  const TABLE = window.SPELL_FLIP_V1165 || (window.SPELL_FLIP_V1165 = {});
  Object.assign(TABLE, FLIPS);
  delete TABLE['DRU-SPL-14']; // Wild Shape: Bear was removed in v1.13
  Object.keys(FLIPS).forEach(id => { const c = findCard(id); if (c) c.flip = FLIPS[id]; });
  // Keep a flip on the leftover Bear card if it is still in data, so "every spell has a flip" still holds.
  const bear = findCard('DRU-SPL-14');
  if (bear && bear.flip == null) bear.flip = 2;

  // --- FX ---
  FX['WIZ-EQP-01'] = { auto: true, mods: { spellAtk: 1 }, capStats: { atk: 1 } };
  FX['WIZ-EQP-06'] = { auto: true, stats: { tough: 2 }, capExempt: { tough: true } };
  FX['WIZ-EQP-04'] = { auto: true, stats: { life: 2 }, capExempt: { life: true } };
  FX['DRU-EQP-05'] = { auto: true, stats: { speed: 2 }, flying: true };
  FX['WIZ-EQP-02'] = { auto: true, mods: { spellDmg: 1 } };
  FX['WIZ-EQP-08'] = { auto: true, usesReaction: true, reactWhen: 'reactAfterDamage', lifeward: true, range: 5, note: 'Reaction: after a hero within 5 (you included) takes Damage, heal that hero 1. Spends your reaction.' };
  FX['DRU-EQP-02'] = { auto: true, mods: { healSpell: 2 } };
  // Silver Flute FX is owned by silver_flute_v1161.js — leave it.
  FX['WIZ-EQP-03'] = { auto: true, boneWand: true, note: "-1 Resilience to this spell's targets only (no lasting effect)." };
  FX['WIZ-EQP-11'] = { auto: true, usesReaction: true, reactWhen: 'reactEnemySpell', manaCharm: true, note: 'Reaction: when an enemy casts a spell, it gets -1 to that spell\'s roll.' };

  FX['WIZ-ABL-05'] = { auto: true, stats: { life: 1 } };
  FX['WIZ-ABL-04'] = { auto: true, stats: { tough: 1 } };
  FX['WIZ-ABL-01'] = { auto: true, mods: { spellAtk: 1 }, capStats: { atk: 1 } };
  FX['WIZ-ABL-02'] = { auto: true, mods: { spellDmg: 1 } };
  FX['DRU-ABL-01'] = { auto: true, companion: 'wolf', note: 'Wolf: Life 2, Toughness 3, Speed 3, Attack 1d6+1, Damage 1. Place within 3 at the start of each fight. It moves on your turn; you or the Wolf attacks, not both.' };
  FX['DRU-ABL-08'] = { auto: true, mods: { healSpell: 1, healTough: 1 } };
  // Countercharm FX is owned by countercharm_v1163.js — leave flags, refresh note.
  if (FX['BRD-ABL-01']) FX['BRD-ABL-01'].countercharm = true;
  else FX['BRD-ABL-01'] = { auto: true, countercharm: true };
  FX['WIZ-ABL-03'] = { auto: true, stats: { skill: 1 } };
  FX['WIZ-ABL-11'] = { auto: true, mageSight: true };
  FX['WIZ-ABL-12'] = { auto: true, battleMage: true };

  FX['WAR-PWR-09'] = { when: 'reactDrop', auto: true, usesReaction: !!C.enduranceUsesReaction, do: [['survive']], note: 'Reaction: play when you would drop to 0 Life: you stay at 1 Life instead.' };
  FX['WIZ-PWR-07'] = { when: 'turn', auto: true, do: [['focusSpell', 2]], note: '+2 to your next Spell Attack or Spell Check.' };
  FX['WIZ-PWR-04'] = { when: 'reactHit', auto: true, usesReaction: true, do: [['cancelHit'], ['self', { tough: 2 }, 'ownerNextTurn', 'Arcane Shield']] };
  FX['WIZ-PWR-01'] = { when: 'onHit', auto: true, req: ['spell'], do: [['hitDmg', 2]] };
  FX['DRU-PWR-08'] = { when: 'reactAllyHit', range: 3, auto: true, usesReaction: true, do: [['cancelHit']] };
  FX['DRU-PWR-05'] = { when: 'turn', auto: true, do: [['heroesWithin', 2, [['healT', 1]]]] };
  FX['BRD-PWR-01'] = { when: 'reactAttackRoll', auto: true, usesReaction: true, range: 5, do: [['cuttingWords', -2]], note: 'Reaction: impose -2 on an enemy attack roll, before the hit is checked. Range 5 (§21).' };
  FX['BRD-PWR-03'] = { when: 'turn', auto: true, do: [['pickAlly', 4, [['healT', 2], ['target', { tough: 1 }, 'ownerNextTurn', 'Encouraging Verse']]]] };
  FX['DRU-PWR-14'] = { when: 'turn', auto: true, do: [['naturalMove']], note: 'Move up to 5, then a Nature attack: 1d6 with no Attack bonuses, 1 Damage (crit on a natural 6).' };
  FX['WIZ-PWR-14'] = { when: 'turn', auto: true, do: [['spellRecall']], note: 'Flip one face-down spell face up now. The Flip countdown is cancelled. The one-spell-per-round limit still applies.' };

  FX['DRU-SPL-03'] = { auto: true, spell: { kind: 'ally', range: 'adj', do: [['healT', 2]], flip: 1 } };
  FX['WIZ-SPL-07'] = { auto: true, usesReaction: true, spell: { kind: 'reaction', on: 'adjacent', move: 3, teleport: true, flip: 1, usesReaction: true } };
  FX['WIZ-SPL-02'] = { auto: true, spell: { kind: 'attack', range: 5, dmg: 1, dmgBonus: 1, flip: 0 } };
  FX['WIZ-SPL-01'] = { auto: true, spell: { kind: 'enemy', range: 3, do: [['autoHit', 1]], flip: 1 } };
  FX['DRU-SPL-01'] = { auto: true, spell: { kind: 'attack', range: 6, ownRange: true, noDamage: true, onHit: [['pullT', 3, true]], flip: 1 } };
  FX['DRU-SPL-02'] = { auto: true, spell: { kind: 'entangle', range: 7, ownRange: true, terrain: 'overgrowth', radius: 3, until: 'ownerNextTurn', flip: 2 } };
  FX['BRD-SPL-01'] = { auto: true, spell: { kind: 'save', range: C.viciousMockery.range, ownRange: true, always: [['dmgT', 1]], fail: [['target', { atk: -1 }, 'nextAttack', 'Vicious Mockery']], flip: 0 } };
  FX['WIZ-SPL-09'] = { auto: true, spell: { kind: 'save', range: 5, ownRange: true, maxTargets: 2, fail: [['dazeT']], flip: 2 } };
  FX['DRU-SPL-21'] = { auto: true, spell: { kind: 'attack', range: 5, atk: 1, dmg: 1, flip: 0 } };
  FX['WIZ-SPL-24'] = { auto: true, spell: { kind: 'attack', range: 5, atk: 1, dmg: 2, flip: 1 } };

  // --- keyword ops used by the new / changed cards ---
  const O = KW.OPS;
  O.focusSpell = (E, x, n) => {
    const h = x.h, v = n || 2;
    h.focusSpell = (h.focusSpell || 0) + v;
    E.log(`${h.name} focuses: +${v} to their next Spell Attack or Spell Check.`, 'play');
  };
  O.spellRecall = async (E, x) => {
    const h = x.h;
    const down = (h.spells || []).filter(id => h.spellDown && h.spellDown.has(id));
    if (!down.length) { E.log('Spell Recall: no face-down Magic card.', 'muted'); return; }
    let id = down[0];
    if (down.length > 1 && h.control !== 'npc' && !x.opts?.auto && typeof E.ask === 'function') {
      const opts = down.map(i => ({ label: (window.CARD && window.CARD[i] && window.CARD[i].name) || i, value: i, cls: 'primary' }));
      id = await E.ask('Spell Recall', '<p>Flip which Magic card face up?</p>', opts) || down[0];
    }
    if (typeof E.flipOneUp === 'function') E.flipOneUp(h, id);
    else {
      h.spellDown.delete(id);
      if (h.spellFlip) delete h.spellFlip[id];
    }
    E.log(`${h.name} uses Spell Recall: ${(window.CARD && window.CARD[id] && window.CARD[id].name) || id} flips face up (countdown cancelled).`, 'play');
  };
  O.dazeT = (E, x) => { if (typeof E.dazeApply === 'function') E.dazeApply(x.h, x.t, x.opts); };
  O.naturalMove = async (E, x) => {
    const h = x.h, n = (C.naturalMovement && C.naturalMovement.move) || 5;
    h.freeMove = (h.freeMove || 0) + n;
    E.log(`${h.name} uses Natural Movement: may move up to ${n} spaces, then make a Nature attack (1d6, no Attack bonuses, 1 Damage).`, 'play');
    if (typeof E.addAttackToken === 'function') {
      E.addAttackToken(h, { kind: 'extra', label: 'Nature', mode: { label: 'Nature', kind: 'melee', nature: true, noWeaponBonus: true, noAtkStat: true, dmg: (C.naturalMovement && C.naturalMovement.dmg) || 1 } });
    } else {
      (h.attacks = h.attacks || []).unshift({ uid: (E.uid && E.uid()) || ('nm' + Date.now()), kind: 'extra', label: 'Nature', mode: { label: 'Nature', kind: 'melee', nature: true, noWeaponBonus: true, noAtkStat: true, dmg: 1 } });
    }
  };
  O.cuttingWords = (E, x, n) => {
    const parts = x.parts; if (parts) parts.push(['Cutting Words', n || -2]);
    E.log(`${x.h.name} uses Cutting Words: ${n || -2} to the attack roll.`, 'play');
  };

  // Q105 FINAL: Ember Wand / Spell Blaster boost Spell Attacks only, not auto-hit or save damage.
  // Magic Missile (auto-hit) and Vicious Mockery (save) stay at printed Damage. The Mockery toggle stays configurable.
  const prevAuto = O.autoHit;
  O.autoHit = (E, x, n) => {
    const total = n || 0;
    E.log(`${x.h.name}'s ${x.card?.name || 'spell'} hits ${x.t.name} automatically: ${total} Damage (no roll).`, 'play');
    return E.dmgNoRoll(x.t, total, x.card?.name, { fire: E.isFire && E.isFire(x.card) });
  };
  const prevDmgT = O.dmgT;
  O.dmgT = (E, x, n) => {
    let bonus = 0;
    const mockery = x.card && (x.card.id === 'BRD-SPL-01' || x.card.name === 'Vicious Mockery');
    // Default off: Mockery is a flat 1. If the toggle is turned on, bonuses may apply (debug / alternate rule).
    const vm = C.viciousMockery || {};
    if (mockery && vm.applySpellDmg) bonus = (E.spellDmgBonus && E.spellDmgBonus(x.h)) || 0;
    // v1.19 (user 12/12): Spell Blaster (and only the cards in viciousMockery.boostedBy) adds its Damage to Vicious Mockery; Ember Wand stays Spell Attacks only.
    else if (mockery && E.spellDmgParts) bonus = E.spellDmgParts(x.h).filter(p => (vm.boostedBy || []).includes(p[2])).reduce((a, p) => a + p[1], 0);
    return (prevDmgT || ((E2, x2, n2) => E2.dmgNoRoll(x2.t, n2, x2.card?.name)))(E, x, (n || 0) + bonus);
  };

  // --- pools: Caster L1 is 10 Equipment, 10 Abilities, 10 Power-Ups, 10 Spells ---
  const CUT = new Set(['DRU-EQP-03', 'WAR-PWR-11', 'WIZ-PWR-03']);
  const ADD = [
    { id: 'WIZ-EQP-11', cls: 'Caster', level: 1, type: 'equipment', style: 'Wizard', action: 'NEW', scope: 'C' },
    { id: 'WIZ-ABL-11', cls: 'Caster', level: 1, type: 'abilities', style: 'Wizard', action: 'NEW', scope: 'C' },
    { id: 'WIZ-ABL-12', cls: 'Caster', level: 1, type: 'abilities', style: 'Wizard', action: 'NEW', scope: 'C' },
    { id: 'DRU-PWR-14', cls: 'Caster', level: 1, type: 'powerups', style: 'Druid', action: 'NEW', scope: 'C' },
    { id: 'WIZ-PWR-14', cls: 'Caster', level: 1, type: 'powerups', style: 'Wizard', action: 'NEW', scope: 'C' },
    { id: 'DRU-SPL-21', cls: 'Caster', level: 1, type: 'spells', style: 'Druid', action: 'NEW', scope: 'C' },
    { id: 'WIZ-SPL-24', cls: 'Caster', level: 1, type: 'spells', style: 'Wizard', action: 'NEW', scope: 'C' }
  ];
  if (P && P.cards) {
    P.cards = P.cards.filter(c => !(c.cls === 'Caster' && CUT.has(c.id)));
    ADD.forEach(c => { if (!P.cards.some(x => x.cls === 'Caster' && x.id === c.id)) P.cards.push(c); });
  }
  if (V && V.groups && V.groups.Caster) {
    V.groups.Caster.ids = V.groups.Caster.ids.filter(id => !CUT.has(id));
    ADD.forEach(c => { if (!V.groups.Caster.ids.includes(c.id)) V.groups.Caster.ids.push(c.id); });
    // Silver Lute is parked at L2: do not add it to the playable L1 pool.
  }
})();
