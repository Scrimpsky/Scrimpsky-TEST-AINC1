// v1.16.5 — Spell Flip (user ruling, Angela 2026-11-30) + Q101 battle-start reset (Malcom, rulebook §21).
// Stamps a `flip` field on every spell, updates Fire Bolt (WIZ-SPL-02) to Range 5 / 1 Damage / Flip 0,
// and sets C.spells.flipEnabled + C.spells.resetFaceUpAtBattleStart (default true).
// Flip symbol is a text badge placeholder until Broheem's art lands.
// Only Fire Bolt's Flip value is user-recorded (SET2_CASTER_L1_NOTES.md). Other values are defaults
// for review: Flip 0 = basic at-will 1-damage attacks / Magic Missile; Flip 2 = former once-per-fight
// spells and bigger L2/L3 bombs; Flip 1 = everything else.
(function () {
  const C = window.CONFIG || (window.CONFIG = {});
  // (version string is set once, in lock_v118.js)

  C.spells = C.spells || {};
  C.spells.flipEnabled = true;
  C.spells.resetFaceUpAtBattleStart = true; // Q101 provisional default
  C.openQuestions = C.openQuestions || {};
  C.openQuestions.resetSpellsFaceUpAtBattleStart = true; // Q101 provisional (not user-ruled); default on, flag-controlled

  const FB_TEXT = 'Range 5 Spell Attack.';
  const FB_STATS = 'Range 5; 1 Damage; Flip 0';

  // Complete review table: every spell in DECKS gets an explicit Flip.
  const FLIP = {
    'BRD-SPL-01': 1, // Vicious Mockery — check + debuff
    'DRU-SPL-01': 1, // Thorn Whip — 1 dmg + pull
    'DRU-SPL-02': 1, // Entangle — terrain
    'DRU-SPL-03': 1, // Cure Wounds — heal 2
    'DRU-SPL-04': 1, // Healing Word — reaction heal
    'DRU-SPL-05': 1, // Barkskin — toughness buff
    'DRU-SPL-06': 1, // Wasp Swarm — 1 dmg + poison
    'DRU-SPL-07': 0, // Hail Stones — basic 1 dmg check, no rider
    'DRU-SPL-08': 1, // Mud Pit — attack debuff
    'DRU-SPL-09': 1, // Faerie Fire — attack buff vs target
    'DRU-SPL-10': 1, // Tailwind — speed buff
    'DRU-SPL-11': 1, // Frostbite — 1 dmg + attack debuff
    'DRU-SPL-12': 1, // Cleansing Rain — cleanse
    'DRU-SPL-13': 1, // Thunderclap — multi-target push
    'PAL-SPL-01': 2, // Divine Smite — once per fight
    'PAL-SPL-02': 2, // Thunderous Smite — once per fight
    'PAL-SPL-03': 1, // Bless
    'PAL-SPL-04': 1, // Shield of Faith
    'PAL-SPL-05': 1, // Cure Wounds (Paladin, heal 1)
    'PAL-SPL-06': 1, // Challenge
    'RNG-SPL-01': 1, // Hunter's Mark
    'RNG-SPL-02': 1, // Ensnaring Strike
    'RNG-SPL-03': 1, // Fog Cloud
    'RNG-SPL-04': 1, // Goodberry
    'RNG-SPL-05': 1, // Zephyr Step
    'RNG-SPL-06': 1, // Snare
    'WIZ-SPL-01': 0, // Magic Missile — basic at-will 1 dmg
    'WIZ-SPL-02': 0, // Fire Bolt — USER RULED Flip 0
    'WIZ-SPL-03': 1, // Frost Ray — 1 dmg + debuff
    'WIZ-SPL-04': 1, // Shocking Grasp — 2 dmg + move
    'WIZ-SPL-05': 1, // Shield
    'WIZ-SPL-06': 1, // Mage Armor
    'WIZ-SPL-07': 1, // Misty Step
    'WIZ-SPL-08': 1, // Mend
    'WIZ-SPL-09': 1, // Daze
    'WIZ-SPL-10': 1, // Poison Spray
    'WIZ-SPL-11': 1, // Gust
    'WIZ-SPL-12': 1, // Water Whip — 1 dmg + pull/push
    'WIZ-SPL-13': 1, // Guiding Light
    'BRD-SPL-02': 2, // Song of Courage — once per fight
    'BRD-SPL-04': 2, // Shatter — area bomb
    'CLR-SPL-01': 1, // Guiding Smite
    'DRU-SPL-14': 2, // Wild Shape: Bear — once per fight
    'DRU-SPL-15': 1, // Spike Growth
    'DRU-SPL-16': 2, // Call Lightning — 2 dmg + splash
    'DRU-SPL-17': 2, // Healing Spring — once per fight
    'PAL-SPL-07': 1, // Searing Smite
    'PAL-SPL-08': 1, // Sanctuary
    'RNG-SPL-07': 2, // Lightning Arrow — once per fight
    'RNG-SPL-08': 2, // Pass without Trace — once per fight
    'WIZ-SPL-14': 2, // Fireball — once per fight / area
    'WIZ-SPL-15': 2, // Frost Nova — area dmg + debuff
    'WIZ-SPL-16': 2, // Invisibility — once per fight
    'WIZ-SPL-17': 2, // Cure — once per fight
    'BRD-SPL-03': 2, // Hypnotic Pattern — once per fight
    'BRD-SPL-05': 2, // Dirge of Ruin — 3 dmg
    'CLR-SPL-02': 2, // Mass Healing Word — once per fight
    'DRU-SPL-18': 2, // Wall of Thorns — once per fight
    'DRU-SPL-19': 2, // Insect Plague — once per fight
    'DRU-SPL-20': 2, // Sunbeam — line 2 dmg
    'PAL-SPL-09': 2, // Banishing Smite — once per fight
    'PAL-SPL-10': 2, // Crusader's Mantle — once per fight
    'RNG-SPL-09': 2, // Conjure Volley — once per fight
    'RNG-SPL-10': 2, // Grasping Vines — once per fight
    'WIZ-SPL-18': 2, // Chain Lightning — 3 attacks
    'WIZ-SPL-19': 2, // Stone Grip — once per fight
    'WIZ-SPL-20': 2, // Disintegrate — 3 dmg
    'WIZ-SPL-21': 2, // Lightning Bolt — L2 line 2 dmg
    'WIZ-SPL-22': 1, // Fire Bolt II — L2 spell attack, 2 dmg (not a basic 1-dmg cantrip)
    'WIZ-SPL-23': 2  // Ice Storm — L3 burst, once per fight
  };
  window.SPELL_FLIP_V1165 = FLIP;

  function stamp(c) {
    if (!c || typeof c !== 'object' || !c.id) return;
    const isSpell = c.type === 'Spell' || Object.prototype.hasOwnProperty.call(FLIP, c.id);
    if (!isSpell) return;
    if (FLIP[c.id] != null) c.flip = FLIP[c.id];
    else if (c.flip == null) c.flip = 1;
    if (c.id === 'WIZ-SPL-02') {
      c.text = FB_TEXT;
      c.stats = FB_STATS;
      c.flip = 0;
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

  const FX = window.CARD_FX || window.FX;
  if (FX) {
    if (FX['WIZ-SPL-02'] && FX['WIZ-SPL-02'].spell) {
      const s = FX['WIZ-SPL-02'].spell;
      s.range = 5;
      s.dmg = 1;
      delete s.atk;
      s.flip = 0;
    }
    Object.keys(FLIP).forEach(id => {
      if (FX[id] && FX[id].spell) FX[id].spell.flip = FLIP[id];
    });
  }
})();
