// v1.16.6 — user-locked via Angela: Magic Missile Flip 1 (auto-hit, no roll);
// Thorn Whip text + Range 6 pull 0–3 (Flip still pending, placeholder 1);
// Entangle locked text (Range 7, Burst 3 Overgrown + Resilience stick; Flip pending, placeholder 1).
// Q101 remains the default, flag-controlled, but is provisional (not user-ruled).
(function () {
  const C = window.CONFIG || (window.CONFIG = {});
  // (version string is set once, in lock_v118.js)

  C.spells = C.spells || {};
  if (C.spells.resetFaceUpAtBattleStart == null) C.spells.resetFaceUpAtBattleStart = true;
  C.openQuestions = C.openQuestions || {};
  if (C.openQuestions.resetSpellsFaceUpAtBattleStart == null) C.openQuestions.resetSpellsFaceUpAtBattleStart = true;

  const MM_TEXT = 'Range 3. One enemy takes 1 Damage, no roll.';
  const MM_STATS = 'Range 3; 1 Damage, no roll; Flip 1';
  const TW_TEXT = 'Range 6 Spell Attack. Hit: pull the target up to 3 spaces toward you.';
  const TW_STATS = 'Range 6 Spell Attack; pull 3; Flip 1 (pending)';
  const EN_TEXT = 'Spell Range 7: 3 Space Radius area is overgrown, on a failed Resilience check, targets within the area lose movement until they pass a Resilience check.';
  const EN_STATS = 'Range 7; Burst 3 Overgrown; Flip 1 (pending)';

  function stamp(c) {
    if (!c || typeof c !== 'object' || !c.id) return;
    if (c.id === 'WIZ-SPL-01') {
      c.text = MM_TEXT;
      c.stats = MM_STATS;
      c.flip = 1;
    }
    if (c.id === 'DRU-SPL-01') {
      c.text = TW_TEXT;
      c.stats = TW_STATS;
      if (c.flip == null) c.flip = 1; // placeholder; Flip still pending
    }
    if (c.id === 'DRU-SPL-02') {
      c.text = EN_TEXT;
      c.stats = EN_STATS;
      if (c.flip == null) c.flip = 1; // pending, placeholder
    }
  }
  function walk(x) {
    if (!x) return;
    if (Array.isArray(x)) { x.forEach(walk); return; }
    if (typeof x !== 'object') return;
    if (x.id && (x.type || x.name || x.text)) { stamp(x); return; }
    Object.values(x).forEach(walk);
  }
  walk(window.DECKS);
  walk(window.DECKS_V03);
  walk(window.CREATOR_POOLS && window.CREATOR_POOLS.cards);
  if (window.CARD) walk(window.CARD);

  if (window.SPELL_FLIP_V1165) {
    window.SPELL_FLIP_V1165['WIZ-SPL-01'] = 1; // user-ruled Flip 1
    window.SPELL_FLIP_V1165['DRU-SPL-01'] = 1; // pending, placeholder
    window.SPELL_FLIP_V1165['DRU-SPL-02'] = 1; // pending, placeholder
  }

  const FX = window.CARD_FX || window.FX;
  if (FX) {
    FX['WIZ-SPL-01'] = { auto: true, spell: { kind: 'enemy', range: 3, do: [['autoHit', 1]], flip: 1 } };
    FX['DRU-SPL-01'] = { auto: true, spell: { kind: 'attack', range: 6, ownRange: true, noDamage: true, onHit: [['pullT', 3, true]], flip: 1 } };
    FX['DRU-SPL-02'] = { auto: true, spell: { kind: 'entangle', range: 7, ownRange: true, terrain: 'overgrowth', radius: 3, until: 'ownerNextTurn', flip: 1 } };
  }
})();
