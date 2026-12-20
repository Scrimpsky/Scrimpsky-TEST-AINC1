/* v1.16.1 — Silver Flute (BRD-EQP-01, was Silver Lute). Next build only.
   Loaded after fighter_l1_v116.js, before app.js. Patches DECKS name/text and FX.
   Engine (Activate, teleport, cooldown) lives in app.js. */
(function () {
  const FX = window.CARD_FX, D = window.DECKS;
  const C = window.CONFIG;
  C.v1161 = { silverFlute: true, fluteRange: 5 };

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

  const flute = findCard('BRD-EQP-01');
  if (flute) {
    flute.name = 'Silver Flute';
    flute.text = 'Teleport up to 5 spaces, once every other turn.';
    flute.stats = 'Teleport up to 5, once every other turn';
    flute.textOnly = false;
    // r16 caster art (v1.16.2: Angela re-render, "Silver Flute"; lute art is a placeholder until Broheem paints a flute).
    if (!flute.img || /cards\/BRD-EQP-01/.test(flute.img)) {
      flute.img = flute.imgFull = 'img/decks/r16/caster/BRD-EQP-01.jpg';
    }
    flute.r16 = true;
    flute.hasArt = true;
  }

  FX['BRD-EQP-01'] = {
    auto: true,
    activate: { phase: 'turn', label: 'Activate', per: 'fight', usesAction: false, do: [] },
    note: 'Free: teleport up to 5 spaces (ignore pathing). Once every other turn; the next round after a use is a recharge.'
  };

  // Angela is dropping QTY-3 from the Hand Axe; do not display it even if an earlier TEXT table still has it.
  const axe = findCard('RNG-EQP-03');
  if (axe) {
    if (axe.text) axe.text = axe.text.replace(/\s*\(QTY-3\)/gi, '').replace(/;\s*QTY-3/gi, '').replace(/QTY-3;\s*/gi, '');
    if (axe.stats) axe.stats = axe.stats.replace(/;\s*QTY-3/gi, '').replace(/QTY-3;\s*/gi, '').replace(/\s*\(QTY-3\)/gi, '');
    if (/QTY/i.test(axe.text || '') || /QTY/i.test(axe.stats || '')) {
      axe.text = 'Weapon, Range 5. +1 Damage. You carry a bundle: thrown axes never need to be picked up.';
      axe.stats = 'Range 5; +1 Damage; no pickup';
    }
  }
})();
