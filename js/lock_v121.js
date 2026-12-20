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

  // 5. WIZ-SPL-07 Misty Step: castable on your turn OR off-turn Reaction when an enemy moves next to you
  patchCard('WIZ-SPL-07', {
    text: 'On your turn, or when an enemy moves next to you: Teleport 3.',
    stats: 'On your turn or Reaction: Teleport 3',
  });
  FX['WIZ-SPL-07'] = {
    auto: true,
    usesReaction: true,
    spell: { kind: 'mistyStep', on: 'adjacent', move: 3, teleport: true, flip: 1, usesReaction: true },
    note: 'On your turn (Flip 1), or Reaction when an enemy moves next to you (Flip 1): Teleport up to 3 spaces.',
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
