/* v1.16.3 — Countercharm (BRD-ABL-01). Next build only.
   Loaded after silver_flute_v1161.js, before app.js. Patches DECKS name/text and FX.
   Engine (passive -1 spell-attack / +1 save Resilience) lives in app.js. */
(function () {
  const FX = window.CARD_FX, D = window.DECKS, C = window.CONFIG;
  C.v1163 = { countercharm: true, aura: 3 };
  function findCard(id) {
    if (!D) return null;
    for (const k of Object.keys(D)) {
      const arr = D[k];
      if (!Array.isArray(arr)) continue;
      const c = arr.find(x => x && x.id === id);
      if (c) return c;
    }
    return null;
  }
  const c = findCard('BRD-ABL-01');
  if (c) {
    c.name = 'Countercharm';
    c.text = '-1 to Enemy Spell Attacks to you and +1 Resilience to you and any hero within 3 spaces of you.';
    c.stats = '-1 enemy Spell Attacks vs you; +1 Resilience (you and heroes within 3) vs effect-spell saves';
    c.textOnly = false;
    if (!c.img || /cards\/BRD-ABL-01/.test(c.img)) {
      c.img = c.imgFull = 'img/decks/r16/caster/BRD-ABL-01.jpg';
    }
    c.r16 = true;
    c.hasArt = true;
  }
  FX['BRD-ABL-01'] = {
    auto: true,
    countercharm: true,
    note: 'Passive: enemy Spell Attacks that target you get -1 to hit. You and heroes within 3 get +1 Resilience on saves against effect spells (does not stack with another Countercharm).'
  };
})();
