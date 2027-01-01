// =====================================================================
// KEYWORD ENGINE: one block per keyword / card operation.
// Cards in effects.js list operations as ['opName', ...params]. Each op receives E (the engine API,
// set up in app.js), the context (hero h, current attack A, target t), and its params.
// REQS are the "only if..." checks a power-up can need before it can be played.
// =====================================================================
window.KW = (() => {
  const FX=window.CARD_FX, C=window.CONFIG;
  const OPS = {
    // NPC legendary actions also call this directly.
    stunFull: (E, x) => { if (E.resistStun(x.t)) return; x.t.stunned = true; E.addFx(x.t, { speedZero: true, held: true }, 'bearerEndNextTurn', x.h, 'Held'); E.log(`${x.t.name} can't move or attack on its next turn.`, 'play'); E.narrate?.('cond', { t: x.t, cond: 'held' }); },
    attackMode: (E, x, mode) => E.attackMode(x.h, mode, x.card),
    anOpening: (E, x) => E.resolveAnOpening(x.h, x.t, x.opt || {}),
    thisAttack: (E, x, mods) => { const A = x.A; Object.entries(mods).forEach(([k, v]) => { A.mods[k] = (typeof v === 'number' ? (A.mods[k] || 0) + v : v); }); A.played.push(x.card.name); E.evalAttack(); },
    hitDmg: (E, x, n) => { x.A.extraDmg.push([x.card ? x.card.name : 'Bonus', n]); E.evalAttack(); },
    target: (E, x, fx, until, label) => E.addFx(x.t, fx, until, x.h, label || x.card?.name),
    hidden: (E, x) => E.hide(x.h),
    freeMove: (E, x, n) => { x.h.freeMove = (x.h.freeMove || 0) + n; E.log(`${x.h.name} may move up to ${n} spaces now (drag the token).`); },
    cancelHit: (E, x) => { x.R.hit = false; },
    survive: (E, x) => { x.R.survive = true; },
    healT: (E, x, n) => E.healBy(x.h, x.t || x.h, n, `${x.card?.name || 'card'} (${x.h.name})`),
    autoHit: (E, x, n) => {
    const total = n || 0;
    E.log(`${x.h.name}'s ${x.card?.name || 'spell'} hits ${x.t.name} automatically: ${total} Damage (no roll).`, 'play');
    return E.dmgNoRoll(x.t, total, x.card?.name, { fire: E.isFire && E.isFire(x.card) });
  },
    heroesWithin: async (E, x, n, ops) => { for (const t of E.helpHeroes().filter(u => E.dist(u, x.h) <= n)) for (const op of ops) await run(E, { ...x, t }, op); },
    pickAlly: async (E, x, range, ops) => { const t = await E.pickAlly(x.h, range, x.card?.name); if (t) for (const op of ops) await run(E, { ...x, t }, op); },
    teleport: (E, x, n) => { x.h.freeMove = (x.h.freeMove || 0) + n; x.h.teleportMove = true; E.log(`${x.h.name} may Teleport up to ${n} spaces (drag the token; creatures don't block).`, 'play'); },
    reduceDmg: (E, x, n) => { x.R.reduce = (x.R.reduce || 0) + n; },
    shieldUp114: (E, x) => { x.R.toughBonus = (x.R.toughBonus || 0) + 2; x.R.reactionTough = true; E.log(`${x.h.name} raises a shield: +2 Toughness against this attack.`, 'play'); },
    brace114: (E, x) => { x.R.reduce = (x.R.reduce || 0) + 1; x.R.minDamage = 0; E.log(`${x.h.name} Braces: take 1 less Damage (minimum 0).`, 'play'); },
    holdTheLine114: (E, x) => {
      const m = x.m || x.t;
      if (m) { m.moveLeft = 0; m.heldTheLine = true; }
      E.log(`Hold the Line (${x.h.name}): ${m ? m.name : 'the enemy'} loses the rest of its movement (it can still act).`, 'play');
    },
    focusSpell: (E, x, n) => {
    const h = x.h, v = n || 2;
    h.focusSpell = (h.focusSpell || 0) + v;
    E.log(`${h.name} focuses: +${v} to their next Spell Attack or Spell Check.`, 'play');
  },
    spellRecall: async (E, x) => {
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
  },
    cuttingWords: (E, x, n) => {
    const parts = x.parts; if (parts) parts.push(['Cutting Words', n || -2]);
    E.log(`${x.h.name} uses Cutting Words: ${n || -2} to the attack roll.`, 'play');
  }
  };
  const REQS = {
    adjacentEnemy: (E, h) => E.liveMonsters().some(m => E.adjacent(m, h)) || 'No enemy is adjacent to you.',
    attackedThisTurn: (E, h) => h.attackedThisTurn || 'Play after you attack this turn.',
    melee: (E, h, A) => (A && A.kind === 'melee') || 'Needs a melee attack.',
    ranged: (E, h, A) => (A && A.kind === 'ranged') || 'Needs a ranged attack.',
    spell: (E, h, A) => (A && A.spell) || 'Needs a Spell Attack.',
    grab114: (E, h) => E.grabbable(h).length > 0 || 'No adjacent enemy to Grab (Giants are not affected).',
    hasShield: (E, h) => {
      const ids = (h.cards && h.cards.equipment) || [];
      return ids.some(id => FX[id] && FX[id].shield) || 'You need a shield equipped.';
    },
    rangedThisTurn: (E, h) => h.rangedThisTurn || 'Play after you have already made a ranged attack this turn.',
    meleeThisTurn: (E, h) => h.meleeThisTurn || 'Play after you have already made a melee attack this turn.'
  };
  async function run(E, x, op) {
    const [name, ...params] = op; const f = OPS[name];
    if (!f) { E.log(`(No site rule for "${name}" — apply by hand.)`, 'muted'); return; }
    await f(E, x, ...params);
  }
  return { OPS, REQS, run };
})();
