/* v1.19.0 — user batch 12/12 (NEXT build). Loaded after lock_v118.js, before narrator.js / net.js / app.js. Data + small config only; the engine hooks live in app.js.
   (1) Spell Blaster boosts Vicious Mockery (Ember Wand does not)   (2) the Hybrid class deck, Level 1 (Paladin / Ranger / Cleric), locked cards only
   (3) invisible per-map walls (Crypt only for now)                 (4) click-to-target spells                (5) Arcane Shield hardening (app.js)
   Every switch below is a CONFIG flag so it can be turned back without touching the engine. */
(function () {
  const C = window.CONFIG, FX = window.CARD_FX || (window.CARD_FX = {}), D = window.DECKS || {}, P = window.CREATOR_POOLS, V = window.DECKS_V03, M = window.DECK_META || {};
  C.v119 = { rules: 'Spell Blaster -> Vicious Mockery; Hybrid L1 deck; Crypt walls; click-to-target spells (user 2026-12-12)' };

  // ---------------- (1) Vicious Mockery + Spell Blaster ----------------
  // user 12/12 (reverses the Spell Blaster half of Q105): Spell Blaster (WIZ-ABL-02) adds its Damage to Vicious Mockery. Ember Wand (WIZ-EQP-02) stays Spell Attacks only.
  // boostedBy lists the card ids that count; applySpellDmg:true would make EVERY spell-damage bonus count (the old debug switch); [] = Mockery is always a flat 1.
  C.viciousMockery = Object.assign({ range: 5 }, C.viciousMockery || {}, { applySpellDmg: false, boostedBy: ['WIZ-ABL-02'] });

  // ---------------- (4) click-to-target spells ----------------
  // Vicious Mockery and every attack / single-target spell pick the target by clicking the NPC on the map (range still checked).
  // false = the old name-list prompt. A remote player's spell prompt keeps the name list (it is routed to that player's device).
  C.spellClickTargeting = true;

  // ---------------- (3) invisible walls ----------------
  // map.walls = [[col,row],...] in the map's own hex grid. Walls are NEVER drawn. They block hero and NPC movement (paths go around, no moving into one,
  // no placing, pushing or teleporting into one). They do NOT block line of sight or range (movement only, by design). Only the Crypt is marked so far.
  C.walls = { enabled: true, blocksMovement: true, blocksSight: false, blocksRange: false, invisible: true };
  const CRYPT_WALLS = [[4,1],[4,2],[4,4],[4,6],[4,7],[4,13],[4,15],[5,1],[5,7],[5,9],[5,11],[5,17],[6,1],[6,7],[6,10],[6,12],[6,17],[7,1],[7,7],[7,9],[7,11],[7,12],[7,17],[8,1],[8,6],[8,7],[8,8],[8,10],[8,11],[8,12],[8,13],[8,15],[8,17],[9,1],[9,6],[9,7],[9,10],[9,11],[9,12],[9,14],[9,16],[10,1],[10,2],[10,3],[10,6],[10,7],[10,8],[10,9],[10,10],[10,11],[10,12],[10,13],[10,14],[10,15],[11,1],[11,3],[11,4],[11,15],[12,2],[12,4],[12,6],[12,15],[13,6],[14,15],[15,6],[15,15],[16,2],[16,4],[16,6],[16,15],[17,1],[17,2],[17,3],[17,4],[17,5],[17,6],[17,7],[17,9],[17,11],[17,13],[17,15],[18,1],[18,7],[18,8],[18,10],[18,11],[18,12],[18,14],[19,1],[19,7],[19,9],[19,10],[19,11],[19,12],[19,14],[19,16],[19,17],[20,1],[20,8],[20,10],[20,12],[20,17],[21,1],[21,7],[21,9],[21,10],[21,17],[22,1],[22,7],[22,9],[22,10],[22,11],[22,12],[22,17],[23,1],[23,7],[23,12],[23,17],[24,2],[24,4],[24,6],[24,12],[24,14],[24,16]];
  const CRYPT_HERO = [[11,10],[11,11],[12,10],[12,11],[11,9],[11,12],[12,9],[12,12],[11,8],[11,13],[12,8],[12,13],[11,7],[11,14],[12,7],[12,14]], CRYPT_MON = [[17,10],[17,12],[17,14],[16,10],[16,11],[16,9],[16,12],[16,8],[16,13],[16,7],[16,14],[15,10],[15,11],[15,9],[15,12],[15,8],[15,13],[15,14]];
  const maps = (window.MAPS_CATALOG || []);
  const crypt = maps.find(m => m.id === 'MAP-BLDG-05');
  if (crypt && !Array.isArray(crypt.walls)) crypt.walls = [];   // v1.19.1: the hand-marked 124 hexes were wrong (user 12/12); cleared until the user's painted Crypt image is converted by tools/walls_from_paint.py. Original start hexes from maps.js are used again.   // starts moved into the open central hall (the old ones sat in the rooms)

  // ---------------- (2) Hybrid L1 deck ----------------
  // Source of truth: cards/review/SET3_HYBRID_L1_NOTES.md + cards/consolidated/hybrid_deck_v0.5.xlsx ('REVIEWED v0.5 (user 2026-12-05)'): 15 Equipment, 10 Abilities, 15 Power-ups, 8 Spells.
  // Class cards (user 2026-12-06, stats only): Paladin 4/4/3, Ranger 4/5/3, Cleric 5/3/3 (Life/Speed/Toughness; Attack, Resilience, Skill 1) are set in lock_v118.js.
  C.hybridL1 = { enabled: true, spellPicks: 2, note: 'Hybrid L1 spell picks: 2 is the deck-grid assumption (Caster has 3); the user has not confirmed it.' };
  const HYB = [["WAR-EQP-04","equipment"],["WAR-EQP-08","equipment"],["WAR-EQP-01","equipment"],["WAR-EQP-05","equipment"],["WAR-EQP-02","equipment"],["RNG-EQP-03","equipment"],["ARC-EQP-01","equipment"],["WAR-EQP-11","equipment"],["WAR-EQP-13","equipment"],["WAR-EQP-14","equipment"],["WIZ-EQP-08","equipment"],["WIZ-EQP-02","equipment"],["RNG-EQP-11","equipment"],["PAL-EQP-14","equipment"],["PAL-EQP-15","equipment"],["WIZ-ABL-05","abilities"],["WIZ-ABL-04","abilities"],["DRU-ABL-01","abilities"],["DRU-ABL-08","abilities"],["WIZ-ABL-03","abilities"],["WAR-ABL-02","abilities"],["ARC-ABL-07","abilities"],["WAR-ABL-04","abilities"],["ASN-ABL-03","abilities"],["PAL-ABL-05","abilities"],["WIZ-PWR-07","powerups"],["WIZ-PWR-04","powerups"],["WIZ-PWR-01","powerups"],["DRU-PWR-08","powerups"],["DRU-PWR-05","powerups"],["DRU-PWR-14","powerups"],["WIZ-PWR-14","powerups"],["WAR-PWR-04","powerups"],["ARC-PWR-06","powerups"],["WAR-PWR-15","powerups"],["WAR-PWR-16","powerups"],["ARC-PWR-02","powerups"],["FTR-PWR-03","powerups"],["FTR-PWR-04","powerups"],["FTR-PWR-10","powerups"],["DRU-SPL-03","spells"],["WIZ-SPL-07","spells"],["DRU-SPL-01","spells"],["DRU-SPL-02","spells"],["PAL-SPL-01","spells"],["PAL-SPL-03","spells"],["RNG-SPL-01","spells"],["RNG-SPL-11","spells"]];
  const findCard = id => { for (const k of Object.keys(D)) { if (!Array.isArray(D[k])) continue; const c = D[k].find(x => x && x.id === id); if (c) return c; } return null; };
  const styleOf = id => ({ PAL: 'Paladin', RNG: 'Ranger', CLR: 'Cleric' })[id.slice(0, 3)] || null;
  // cards that exist only in the Hybrid deck (or are new / re-worded for it). Shared Fighter/Caster cards keep the text they already have.
  const OWN = {
    'RNG-EQP-11': { name: 'Tracking Arrows', type: 'Equipment', text: 'After you hit an enemy, your attacks against it get +1 Attack for the rest of the battle.', stats: 'After a hit: +1 Attack vs that enemy (rest of battle)' },
    'PAL-EQP-14': { name: 'Shield of Protection', type: 'Equipment', text: '+1 Toughness. Once per round, when an enemy misses you with a melee attack, an adjacent hero heals 1 Life.', stats: '+1 Toughness; 1/round on a melee miss: adjacent hero heals 1' },
    'PAL-EQP-15': { name: 'Mount', type: 'Equipment', text: 'A Large creature that moves 6 spaces and acts on your turn.', stats: 'Large companion; Speed 6; acts on your turn' },
    'PAL-ABL-05': { name: 'Aura of Vitality', type: 'Ability', text: 'Each Turn: hero within 2 spaces heals 1 Life.', stats: 'Each turn: hero within 2 heals 1' },
    'PAL-SPL-01': { name: 'Divine Smite', type: 'Spell', text: 'When your melee attack hits: +1 Damage.', stats: '+1 Damage on a melee hit; Flip 0', flip: 0 },
    'PAL-SPL-03': { name: 'Bless', type: 'Spell', text: 'You and each hero within 2 spaces get +1 Attack until your next turn.', stats: 'You + heroes within 2: +1 Attack until your next turn; Flip 0', flip: 0 },
    'RNG-SPL-01': { name: "Hunter's Mark", type: 'Spell', text: 'Range 5: Mark a target. Once per round, when you hit your Marked enemy: +1 Damage.', stats: 'Range 5; Mark: 1/round +1 Damage; Flip 0', flip: 0 },
    'RNG-SPL-11': { name: "Archer's Step", type: 'Spell', text: 'Teleport 4 spaces and make a Ranged Attack.', stats: 'Teleport 4; then a Ranged Attack; Flip 1', flip: 1 }
  };
  const DRAFT_ART = new Set(Object.keys(OWN).concat(['PAL-CLS-01', 'RNG-CLS-01', 'CLR-CLS-01']));   // Round 16 draft renders (art not locked yet: Broheem 12/6 + 12/9)
  for (const [id, t] of Object.entries(OWN)) {
    let c = findCard(id);
    if (!c) { const deck = styleOf(id) || 'Paladin'; (D[deck] = D[deck] || []).push(c = { id }); }
    Object.assign(c, { id, name: t.name, type: t.type, level: 1, text: t.text, stats: t.stats, flavor: c.flavor || '', textOnly: false });
    if (t.flip != null) c.flip = t.flip;
  }
  for (const id of DRAFT_ART) { const c = findCard(id); if (c) { c.img = c.imgFull = 'img/decks/r16/hybrid/' + id + '.jpg'; c.r16 = true; c.hasArt = true; c.textOnly = false; c.classTextOnly = false; } }
  // flips (locked 12/5): Cure Wounds 1, Misty Step 1, Thorn Whip 1, Entangle 2, Divine Smite 0, Bless 0, Hunter's Mark 0, Archer's Step 1
  { const T = window.SPELL_FLIP_V1165 || (window.SPELL_FLIP_V1165 = {}); Object.assign(T, { 'PAL-SPL-01': 0, 'PAL-SPL-03': 0, 'RNG-SPL-01': 0, 'RNG-SPL-11': 1 }); }
  // engine effects
  FX['RNG-EQP-11'] = { auto: true, trackingArrows: true, note: 'After you hit an enemy, your attacks against it get +1 Attack for the rest of the battle (tracked per enemy).' };
  FX['PAL-EQP-14'] = { auto: true, stats: { tough: 1 }, capStats: { tough: 1 }, shield: 'protection', shieldOfProtection: true, usesReaction: true, note: 'Reaction, once per round: when an enemy misses you with a melee attack, an adjacent hero heals 1 Life (the most hurt one).' };
  FX['PAL-EQP-15'] = { auto: true, companion: 'mount', note: 'Mount: Life 3, Toughness 3, Speed 6, Attack 1d6+1, Damage 1. A Large creature (shown as one token). It moves on your turn; you or the Mount attacks, not both.' };
  FX['PAL-ABL-05'] = { auto: true, auraHeal: 1, note: 'At the start of each of your turns, the most hurt hero within 2 spaces (you included) heals 1 Life.' };
  FX['PAL-SPL-01'] = { auto: true, spell: { kind: 'smite', do: [['hitDmg', 1]], flip: 0 } };
  FX['PAL-SPL-03'] = { auto: true, spell: { kind: 'allWithin', range: 2, do: [['target', { atk: 1 }, 'ownerNextTurn', 'Bless']], flip: 0 } };
  FX['RNG-SPL-01'] = Object.assign({ auto: true }, FX['RNG-SPL-01'] || {}, { spell: Object.assign({ kind: 'mark', range: 5 }, (FX['RNG-SPL-01'] && FX['RNG-SPL-01'].spell) || {}, { flip: 0 }) });
  FX['RNG-SPL-11'] = { auto: true, spell: { kind: 'archerStep', teleport: 4, flip: 1 } };
  // pools: the Hybrid group (hidden by decks_v03.js's Level-1 Fighter+Caster scope) comes back with ONLY these cards
  if (C.hybridL1.enabled && V && P) {
    const STY = ['Paladin', 'Ranger', 'Cleric'];
    V.groups.Hybrid = { styles: STY.slice(), ids: ['PAL-CLS-01', 'RNG-CLS-01', 'CLR-CLS-01'].concat(HYB.map(x => x[0])) };
    C.styles.Hybrid = STY.slice();
    if (!C.playableTypes.includes('Hybrid')) C.playableTypes.push('Hybrid');
    C.forceComingSoon = (C.forceComingSoon || []).filter(s => !STY.includes(s));
    for (const s of STY) M[s] = Object.assign({ style: s, file: 'hybrid_deck_v0.5.xlsx', version: 'v0.5 (Hybrid L1 locked 2026-12-05)' }, M[s] || {}, { complete: true, playable: true, missingArt: [] });
    P.cards = P.cards.filter(c => c.cls !== 'Hybrid');
    for (const [id, g] of HYB) P.cards.push({ id, cls: 'Hybrid', level: 1, type: g, style: styleOf(id) || 'Shared', action: 'LOCKED', scope: 'H' });
    P.picks.Hybrid['1'] = Object.assign({}, P.picks.Hybrid['1'], { spells: C.hybridL1.spellPicks });
    if (C.picks.Hybrid && C.picks.Hybrid[1]) C.picks.Hybrid[1].spells = C.hybridL1.spellPicks;
    P.heroOrder.Hybrid = ['Paladin', 'Cleric', 'Ranger'];
  }
})();
