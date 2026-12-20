// v1.18.0 — card-review locks since v1.17.2 (user-approved, Angela's review notes):
//   (1) L1 CLASS CARDS (user 2026-12-06, cards/review/CLASS_CARDS_NOTES.md): new base stats, no class-card text (stats only; the attack rule is universal).
//   (2) NPC CARDS NPC-01..31 (user 2026-12-06..09, cards/review/NPC_L1/L2/L3_REVIEW_NOTES.md): stats, EP/QTY, sizes, attack lines ('X or Y' = pick one per turn),
//       no per-battle use limits, 'Legendary Reaction' (once per round) replaces the old Legendary pool wording, Multi-attack N.
//   (3) Hero creation is Level 1 only (CONFIG.maxLevel = 1) but the DM and the encounter builder keep EVERY NPC at every Level/EP (CONFIG.dmMaxLevel = 3).
// Loaded after caster_l1_v117.js and before app.js. Data only + the small engine hooks added in app.js (check areas, prone, pack hunter, sequence, LA extras).
(function () {
  const C = window.CONFIG, D = window.DECKS || {};
  C.v118 = { rules: 'class cards L1 + NPC L1-L3 locks (user 2026-12-06..09)', heroCreation: 'Level 1 only', dmCards: 'all NPCs, all Levels' };
  C.version = 'v1.20.0 (v1.19.1 + dev-only voice Dev Notes; v1.19 + layout: v1.18 map size/position shifted right; Crypt walls from the painted map: orange no-go hexes + red wall lines)'; C.assetVersion = '1.20.0';   // the only place the version string is set
  C.dmMaxLevel = 3;                 // the DM / encounter builder see Level 1-3 NPCs; C.maxLevel (=1) only limits hero creation
  C.ragingConditionAlwaysOn = true; // user 12/11: any card condition 'while Raging' is always met; there is no Rage toggle or state
  C.classFeatures = { layOnHands: false, skirmish: false };   // user 12/11: heroes get only the class stat line + abilities from chosen cards. Paladin Lay on Hands / Ranger Skirmish were class-card text (removed 12/6) -> off; flip to true to restore
  C.barbarianRage = false;          // the Rage line was removed from the Barbarian class card (user 12/6 'for now'); L2/L3 Raging cards come back with Level 2
  // ---------------- (1) class cards ----------------
  const CLS = {
    'WAR-CLS-01': [5, 4, 4, 1, 1, 1, 'Warrior'], 'ARC-CLS-01': [5, 4, 4, 1, 1, 1, 'Archer'], 'ASN-CLS-01': [5, 5, 4, 1, 1, 1, 'Assassin'], 'BAR-CLS-01': [6, 4, 3, 1, 1, 1, 'Barbarian'],
    'WIZ-CLS-01': [3, 3, 2, 1, 1, 1, 'Wizard'], 'DRU-CLS-01': [3, 3, 2, 1, 1, 1, 'Druid'], 'BRD-CLS-01': [3, 3, 2, 1, 1, 1, 'Bard'],
    // Hybrid classes are locked too but the Hybrid creator stays hidden in this build (see README v1.18.0)
    'PAL-CLS-01': [4, 4, 3, 1, 1, 1, 'Paladin'], 'RNG-CLS-01': [4, 5, 3, 1, 1, 1, 'Ranger'], 'CLR-CLS-01': [5, 3, 3, 1, 1, 1, 'Cleric'],
  };
  C.styleStats = C.styleStats || {};
  for (const [id, [life, speed, tough, atk, res, skill, style]] of Object.entries(CLS)) {
    C.styleStats[style] = { life, speed, tough, atk, res, skill };
    const line = `Life ${life} | Speed ${speed} | Toughness ${tough} | Attack ${atk} | Resilience ${res} | Skill ${skill}`;
    for (const c of Object.values(D).flat()) if (c && c.id === id && c.type === 'Class') { c.text = ''; c.stats = line; c.statsLine = line; c.classTextOnly = false; }
  }
  // ---------------- (2) NPC cards ----------------
  const N = window.NPC_CARDS || [], M = window.MONSTERS_L1 || [], AB = window.NPC_ABILITIES, FXN = window.NPC_FX;
  const nc = id => N.find(c => c.id === id), mon = id => M.find(m => m.card === id);
  Object.assign(AB, {
    'Blink': { auto: true, badge: 'Blink', blink: { teleport: 3, per: 'turn' }, note: 'At the start of its turn, if Engaged, it may Teleport 3 to an empty space (no per-fight limit; user 12/6). Auto DM uses it to escape melee; Human DM gets a Blink button.' },
    'Pack Hunter': { auto: true, badge: 'Pack Hunter', packHunter: 1, packDmg: 1, packKinds: ['Dire Wolf'], note: '+1 Attack and +1 Damage against a hero that is next to other Wolves.' },
    'Takedown': { auto: true, badge: 'Takedown', crit: { prone: true }, note: 'On a Critical hit, the target is knocked Prone.' },
    'Warchief': { auto: true, badge: 'Warchief (Aura 3)', aura: { radius: 3, atk: 1, kinds: ['Goblin', 'Hob-Goblin', 'Goblin Mage'] }, note: 'Aura 3: other Goblins within 3 spaces get +1 Attack.' },
    'Unyielding': { auto: true, badge: 'Unyielding', unyielding: true, note: 'The first time it would drop to 0 Life, it stays at 1 Life. (Automated: it stays at 1 Life. Its free Attack in melee range is NOT automated: the DM makes it by hand.)' },
    'Legendary Reaction': { auto: true, badge: 'Legendary Reaction', ownPool: 1, note: 'A reaction usable at any time, once per round (user 12/9). The site offers it at the end of each hero\'s turn (the existing Legendary window), once per round.' },
    'Both attacks': { auto: true, badge: 'Uses both', sequence: true, note: 'Its attacks are joined by AND: it uses them in card order every turn.' },
    'Summon Swamp Creatures': { auto: false, badge: 'Summon (by hand)', note: 'Summon 3 Medium creatures (Life 1, Speed 4, Toughness 4, Attack 1, other stats 0); on the Witch\'s turn each can move and make a melee attack. NOT automated: the DM places them by hand.' },
    'Summon Zombies': { auto: false, badge: 'Legendary Reaction: Zombies (by hand)', note: 'Legendary Reaction: summon 3 Medium Zombies (Life 2, Speed 3, Toughness 4, Attack 3, other stats 0); on the Lich\'s turn each can move and make a melee attack. NOT automated.' },
    'Central Eye': { auto: false, badge: 'Central Eye (by hand)', note: 'Heroes within 7 spaces of it get -2 to Spell Attacks. NOT automated: apply by hand.' },
    'Eye Ray effect': { auto: false, badge: 'Eye Ray effect (by hand)', note: 'Each target of an Eye Ray makes a Resilience 6 check; on a fail the DM adds an extra effect of their choice. NOT automated.' },
    'Dodge reaction': { auto: false, badge: 'Legendary Reaction: Dodge (by hand)', note: 'Legendary Reaction: when hit by a melee attack, it dodges that attack, moves up to 5 spaces and makes a Hand Crossbows attack. NOT automated.' },
    'Unyielding attack': { auto: false, badge: 'Unyielding attack (by hand)', note: 'When Unyielding triggers it makes an Attack if in melee range of a hero. NOT automated.' },
  });
  const mel = (name, o = {}) => ({ name, type: 'Melee', kind: 'melee', melee: true, spell: false, range: 1, atk: 0, area: false, dmg: 1, ...o });
  const rng = (name, o = {}) => ({ name, type: 'Ranged', kind: 'ranged', melee: false, spell: false, range: 5, atk: 0, area: false, dmg: 1, ...o });
  const spl = (name, o = {}) => ({ name, type: 'Spell Attack', kind: 'spell', melee: false, spell: true, range: 5, atk: 0, area: false, dmg: 1, ...o });
  // [id, size, ep, qty, [life,speed,tough,atk,res,skill], text, main, alt, alt2, abilities, fx]
  const S = [
    ['NPC-01', 'Small', 1, 4, [2, 3, 4, 2, 0, 0], 'Rusty Blade (melee) or Short Bow (Range 5).', mel('Rusty Blade'), rng('Short Bow'), null, [], {}],
    ['NPC-02', 'Medium', 2, 3, [3, 4, 5, 3, 1, 1], 'Spiked Club (melee) or Javelins (Range 5).', mel('Spiked Club'), rng('Javelins'), null, [], {}],
    ['NPC-03', 'Small', 3, 2, [2, 3, 3, 2, 3, 1], 'Firebolt (Spell Attack, Range 5) or Flame Thrower (Spell Attack, Range 3): 3 Space Radius area of flame, on failed Resilience Check Creatures within the area take 1 Damage.',
      spl('Firebolt'), spl('Flame Thrower', { range: 3, area: true, burst: 3 }), null, [], { alt: { area: 'burst', radius: 3, check: 'skill', fire: true } }],
    ['NPC-04', 'Small', 1, 4, [2, 5, 3, 2, 1, 1], 'Bite or Claw Melee attack.', mel('Bite or Claw'), null, null, [], {}],
    ['NPC-05', 'Medium', 2, 2, [3, 5, 4, 3, 1, 1], 'Maul (melee). Pounce: on a hit, the target gets -1 to its next Attack.', mel('Maul'), null, null, ['Pounce'], {}],
    ['NPC-06', 'Medium', 2, 4, [3, 4, 4, 3, 1, 1], 'Short Blade (melee) or Sling (Range 5, -1 Attack).', mel('Short Blade'), rng('Sling', { atk: -1 }), null, [], {}],
    ['NPC-07', 'Medium', 2, 4, [4, 4, 4, 4, 1, 2], 'Spear (melee) or Crossbow (Range 5).', mel('Spear'), rng('Crossbow'), null, [], {}],
    ['NPC-08', 'Medium', 3, 2, [3, 3, 3, 4, 4, 2], 'Arcane Bolt (Spell Attack, Range 5). Blink: at the start of its turn, if Engaged, it may Teleport 3.', spl('Arcane Bolt'), null, null, ['Blink'], {}],
    ['NPC-09', 'Medium', 3, 2, [3, 6, 4, 4, 3, 2], 'Spirit Slam: Melee Attack +1 to hit, 2 Damage on success. Flies.', mel('Spirit Slam', { atk: 1, dmg: 2 }), null, null, ['Flies'], {}],
    ['NPC-10', 'Large', 3, 4, [5, 4, 3, 3, 3, 2], 'Crushing Fist (melee) or Thrown Rock (Range 5, -1 Attack).', mel('Crushing Fist'), rng('Thrown Rock', { atk: -1 }), null, [], {}],
    ['NPC-11', 'Small', 2, 4, [3, 7, 4, 4, 2, 1], 'Talons (melee). Flies.', mel('Talons'), null, null, ['Flies'], {}],
    // ---- Level 2 ----
    ['NPC-12', 'Medium', 4, 1, [5, 4, 5, 4, 2, 2], 'Cleaver (melee, 2 Damage) or Javelins (Range 5). Multi-attack 2. Warchief: other Goblins within 3 spaces get +1 to Attack.', mel('Cleaver', { dmg: 2 }), rng('Javelins'), null, ['Multiattack 2', 'Warchief'], {}],
    ['NPC-13', 'Medium', 3, 1, [4, 4, 5, 4, 2, 2], 'Rapier (melee) or Hand Crossbow (Range 5). Multi-attack 2. Cheap Shot: +1 Damage against an Off Guard hero.', mel('Rapier'), rng('Hand Crossbow'), null, ['Multiattack 2', 'Cheap Shot'], {}],
    ['NPC-14', 'Large', 3, 3, [6, 6, 5, 4, 1, 1], 'Bite (melee). Pack Hunter: +1 Attack and +1 Damage against a hero next to other Wolves. Takedown: on a Critical hit, target knocked prone.', mel('Bite'), null, null, ['Pack Hunter', 'Takedown'], {}],
    ['NPC-15', 'Medium', 3, 3, [5, 5, 4, 3, 2, 2], 'Thorn Lash (melee) or Thorn Darts (Range 5) or Tree Slam (melee, 2 Damage). Multi-attack 2.', mel('Thorn Lash'), rng('Thorn Darts'), mel('Tree Slam', { dmg: 2 }), ['Multiattack 2'], {}],
    ['NPC-16', 'Medium', 3, 2, [4, 3, 4, 4, 4, 3], 'Arcane Bolt (Spell Attack, Range 5) or Shocking Grasp (melee Spell Attack, 2 Damage). Multi-attack 2. Blink: at the start of its turn, if Engaged, it may Teleport 3.',
      spl('Arcane Bolt'), spl('Shocking Grasp', { melee: true, kind: 'melee', range: 1, dmg: 2, type: 'Melee Spell Attack' }), null, ['Multiattack 2', 'Blink'], { alt: { melee: true } }],
    ['NPC-17', 'Large', 4, 2, [5, 5, 5, 4, 3, 2], 'Elemental Slam (melee, 2 Damage) or Elemental Bolt (Spell Attack, Range 5). Multi-attack 2. Flies.', mel('Elemental Slam', { dmg: 2 }), spl('Elemental Bolt'), null, ['Multiattack 2', 'Flies'], {}],
    ['NPC-18', 'Large', 5, 2, [6, 5, 5, 5, 2, 1], 'Club (melee, 2 Damage) or Boulder (Range 5, -1 Attack, 2 Damage). Multi-attack 2.', mel('Club', { dmg: 2 }), rng('Boulder', { atk: -1, dmg: 2 }), null, ['Multiattack 2'], {}],
    ['NPC-19', 'Medium', 4, 1, [4, 3, 4, 3, 4, 3], 'Hex Bolt (Spell Attack, Range 5, 2 Damage) or Summon Swamp Creatures: summon 3 Medium creatures (Life 1, Speed 4, Toughness 4, Attack 1, other stats 0). On the Witch\'s turn, each creature can move and make a melee attack, in any order.',
      spl('Hex Bolt', { dmg: 2 }), null, null, ['Summon Swamp Creatures'], {}],
    ['NPC-20', 'Medium', 5, 1, [6, 7, 5, 4, 3, 2], 'Bite (melee, 2 Damage) or Fire Breath (Spell Attack, every hero within 2 spaces). Multi-attack 2. Flies.', mel('Bite', { dmg: 2 }), spl('Fire Breath', { area: true, burst: 2 }), null, ['Multiattack 2', 'Flies'], { alt: { area: 'burst', radius: 2, fire: true } }],
    ['NPC-21', 'Medium', 5, 1, [7, 5, 6, 5, 3, 2], 'Greatsword (melee, 2 Damage). Multi-attack 2. Unyielding: the first time it would drop to 0 Life, it stays at 1 Life and makes an Attack if in melee range of a hero.', mel('Greatsword', { dmg: 2 }), null, null, ['Multiattack 2', 'Unyielding', 'Unyielding attack'], {}],
    // ---- Level 3 ----
    ['NPC-22', 'Large', 12, 1, [10, 7, 7, 5, 4, 3], 'Bite (melee, 2 Damage) or Fire Breath (Spell Attack, every hero within 3 spaces). Multi-attack 2. Flies. Legendary Reaction: Tail Sweep adjacent hero (melee, Push 3).', mel('Bite', { dmg: 2 }), spl('Fire Breath', { area: true, burst: 3 }), null, ['Multiattack 2', 'Flies', 'Legendary Reaction'],
      { alt: { area: 'burst', radius: 3, fire: true }, la: { name: 'Tail Sweep', kind: 'attack', melee: true, dmg: 0, push: 3, damaging: false, text: 'melee attack vs an adjacent hero; hit: Push 3' } }],
    ['NPC-23', 'Giant', 8, 2, [10, 5, 6, 5, 2, 2], 'Greatclub (melee, 2 Damage) or Boulder (Range 5, -1 Attack, 2 Damage). Multi-attack 2. Legendary Reaction: Kick (melee). On a hit, the hero takes 1 Damage, is pushed 5 spaces and knocked prone.', mel('Greatclub', { dmg: 2 }), rng('Boulder', { atk: -1, dmg: 2 }), null, ['Multiattack 2', 'Legendary Reaction'],
      { la: { name: 'Kick', kind: 'attack', melee: true, dmg: 1, push: 5, prone: true, damaging: true, text: 'melee attack; hit: 1 Damage, pushed 5 spaces and knocked prone' } }],
    ['NPC-24', 'Medium', 6, 1, [10, 5, 6, 5, 5, 4], 'Necrotic Bolt (Spell Attack, Range 5, 2 Damage) or Grave Touch (melee Spell Attack, 2 Damage, it heals 1). Multi-attack 2. Flies. Legendary Reaction: summon 3 Medium Zombies (Life 2, Speed 3, Toughness 4, Attack 3, other stats 0). On the Lich\'s turn, each Zombie can move and make a melee attack, in any order.',
      spl('Necrotic Bolt', { dmg: 2 }), spl('Grave Touch', { melee: true, kind: 'melee', range: 1, dmg: 2, type: 'Melee Spell Attack', drain: 1 }), null, ['Multiattack 2', 'Flies', 'Summon Zombies'], { alt: { melee: true, drain: 1 } }],
    ['NPC-25', 'Medium', 8, 1, [10, 5, 5, 5, 5, 4], 'Arcane Bolt (Spell Attack, Range 5, 2 Damage) AND Fireball (Range 5: the target and every hero within 3 spaces of it make a Resilience 6 check; on a fail, 2 Damage). Legendary Reaction: Teleport 5; heroes adjacent to it when it teleports take 2 Damage.',
      spl('Arcane Bolt', { dmg: 2 }), spl('Fireball', { dmg: 2, area: true }), null, ['Multiattack 2', 'Both attacks', 'Flies', 'Legendary Reaction'],
      { alt: { area: 'targetPlus', radius: 3, check: 6, fire: true }, la: { name: 'Teleport 5', kind: 'teleport', n: 5, adjDmg: 2, damaging: true, text: 'Teleport 5; heroes adjacent to it when it teleports take 2 Damage' } }],
    ['NPC-26', 'Medium', 5, 1, [10, 7, 5, 5, 3, 5], 'Poisoned Blade (melee, 2 Damage) or Hand Crossbows (Range 5, 2 Damage). Multi-attack 2. Legendary Reaction: when hit by a melee attack, it dodges that attack, moves up to 5 spaces, and makes a Hand Crossbows attack.',
      mel('Poisoned Blade', { dmg: 2 }), rng('Hand Crossbows', { dmg: 2 }), null, ['Multiattack 2', 'Dodge reaction'], {}],
    ['NPC-27', 'Large', 8, 1, [12, 7, 6, 5, 4, 3], 'Flaming Blade (melee, 2 Damage) or Hellfire (Range 5: the target and every hero adjacent to it make a Resilience 5 check; on a fail, 1 Damage). Multi-attack 2. Flies. Legendary Reaction: Brimstone. Every hero Engaged with it takes 1 Damage, with no attack roll.',
      mel('Flaming Blade', { dmg: 2 }), spl('Hellfire', { area: true }), null, ['Multiattack 2', 'Flies', 'Legendary Reaction'],
      { alt: { area: 'targetPlus', radius: 1, check: 5, fire: true }, la: { name: 'Brimstone', kind: 'brimstone', dmg: 1, damaging: true, text: 'every hero Engaged with it takes 1 Damage (not an attack, no roll)' } }],
    ['NPC-28', 'Large', 12, 1, [10, 5, 6, 5, 3, 2], 'Great Maul (melee, 2 Damage) or Lightning Bolt (Range 5: the target and one hero adjacent to it make a Resilience 6 check; on a fail, 1 Damage). Multi-attack 2. Legendary Reaction: Impeding Nature. One hero makes a Resilience 6 check; on a fail, it loses its next turn.',
      mel('Great Maul', { dmg: 2 }), spl('Lightning Bolt', { area: true }), null, ['Multiattack 2', 'Legendary Reaction'],
      { alt: { area: 'chain', radius: 1, extra: 1, check: 6 }, la: { name: 'Impeding Nature', kind: 'resCheckSkip', check: 6, damaging: false, text: 'one hero makes a Resilience 6 check; on a fail it loses its next turn' } }],
    ['NPC-29', 'Giant', 8, 3, [12, 7, 6, 5, 2, 1], 'Talons (melee, 3 Damage). Multi-attack 2. Flies. Legendary Reaction: Swoop. It moves up to 5 spaces, then one hero next to it makes a Resilience 5 check; on a fail, that hero is Grappled.', mel('Talons', { dmg: 3 }), null, null, ['Multiattack 2', 'Flies', 'Legendary Reaction'],
      { la: { name: 'Swoop', kind: 'move', n: 5, check: 5, damaging: false, text: 'move up to 5 spaces, then one hero next to it makes a Resilience 5 check; on a fail that hero is Grappled' } }],
    ['NPC-30', 'Large', 16, 1, [12, 4, 6, 5, 5, 3], 'Eye Rays (Spell Attack, Range 5, 2 Damage). Multi-attack 2. Each target of an Eye Ray makes a Resilience 6 check; on a fail, the DM adds an extra effect of their choice. Flies. Central Eye: heroes within 7 spaces of it get -2 to Spell Attacks. Legendary Reaction: It teleports up to 7 spaces and makes an extra Eye Ray attack.',
      spl('Eye Rays', { dmg: 2 }), null, null, ['Multiattack 2', 'Flies', 'Eye Ray effect', 'Central Eye', 'Legendary Reaction'],
      { la: { name: 'Teleport + Eye Ray', kind: 'teleport', n: 7, thenAttack: true, damaging: true, text: 'it teleports up to 7 spaces and makes an extra Eye Ray attack' } }],
    ['NPC-31', 'Large', 8, 1, [13, 6, 6, 5, 4, 3], 'Thunder Slam (melee, 2 Damage) or Chain Lightning (Spell Attack, Range 5, the target and one other hero within 2 spaces of it). Multi-attack 2. Flies. Legendary Reaction: Teleport 3.',
      mel('Thunder Slam', { dmg: 2 }), spl('Chain Lightning', { area: true }), null, ['Multiattack 2', 'Flies', 'Legendary Reaction'],
      { alt: { area: 'chain', radius: 2, extra: 1 }, la: { name: 'Teleport 3', kind: 'teleport', n: 3, engage: true, damaging: false, text: 'Teleport 3 next to a hero' } }],
  ];
  // sizes changed in the lock (NPC-09 Small -> Medium, user 12/6; NPC-26..31 per the L3 review); every other size stays as in the NPC sheet
  const SZ = { 'NPC-09': 'Medium', 'NPC-26': 'Medium', 'NPC-27': 'Large', 'NPC-28': 'Large', 'NPC-29': 'Giant', 'NPC-30': 'Large', 'NPC-31': 'Large' };
  const RENAME = { 'NPC-26': 'Shadowblade', 'NPC-30': 'The Watcher' };   // the sheet keys (Crime Boss / Elder Treant) stay so saved encounters keep loading; the label is new
  const stats = ['life', 'speed', 'tough', 'atk', 'res', 'skill'];
  for (const [id, size, ep, qty, st, text, main, alt, alt2, abil, fx] of S) {
    const c = nc(id), m = mon(id); if (!c || !m) { console.warn('v1.18 NPC missing', id); continue; }
    { const sz = SZ[id] || (window.NPC_SIZES && window.NPC_SIZES[id]) || c.size || size; c.size = sz; window.NPC_SIZES && (window.NPC_SIZES[id] = sz); }
    c.ep = ep; c.qty = qty; m.ep = ep; m.qty = qty;
    stats.forEach((k, i) => { c[k] = st[i]; m[k] = st[i]; });
    if (RENAME[id]) { c.display = RENAME[id]; m.display = RENAME[id]; m.renamed = true; c.name = c.name; }
    Object.assign(c, { attackName: main.name, attackType: main.type, attackKind: main.kind, range: main.melee ? 1 : main.range, attackDamage: main.dmg, atk0: main.atk || 0,
      abilities: abil, abilityText: abil.join('; '), uses: '', legendary: abil.includes('Legendary Reaction') ? (fx.la?.text || '') : '', text, status: 'LOCKED IN (user 2026-12-06..09)',
      open: 'v1.18.0: locked by the user in the NPC card review (cards/review/NPC_L*_REVIEW_NOTES.md). Abilities marked "by hand" are not automated.' });
    c.attack2 = alt ? { ...alt } : { none: true };
    if (alt2) c.attack3 = { ...alt2 }; else delete c.attack3;
    if (main.atk) { /* a main-attack modifier (rare): carried through the NPC_FX main entry */ fx.main = Object.assign({ atk: main.atk }, fx.main || {}); }
    if (main.area) fx.main = Object.assign({ area: 'burst' }, fx.main || {});
    FXN[id] = fx;
  }
  // the old per-card notes (Fire Breath uses, Javelins 2 per fight, Brimstone via 'Legendary 2' ...) are gone with the replaced entries above
  for (const k of Object.keys(FXN)) if (!S.some(r => r[0] === k)) delete FXN[k];
  if (window.NPC_META) { window.NPC_META.diffs = []; window.NPC_META.version = 'v0.7 + L3 locks (user 2026-12-09) / web v1.18.0'; }
  // tokens for the two renamed creatures
  C.creatureTokens = C.creatureTokens || {};
  C.creatureTokens['Crime Boss'] = { tag: 'SB', color: '#3a2a2a' };
  C.creatureTokens['Elder Treant'] = { tag: 'WA', color: '#1f5a5a' };
})();
