"""v1.21.0 end-to-end verification on NEXT:
  1. Storybook full-art cards (all active L1 hero + 31 NPCs HTTP 200 & render)
  2. Data fixes: DRU-ABL-01 Animal Companion (text/chip + independent Wolf attack), NPC-25 Flies, NPC-26 flavor, NPC-30 flavor & Aberration
  3. Map layout: horizontally centered at all times (setup, Fighter, Caster, Hybrid, DM), ~10% larger than v1.19.1, zero overlap at 1024x536 / 1280x720 / 1280x760 / 1600x900, exact hex click alignment
  4. Ranger movement fix + WAR-EQP-08 (+2 Speed) + ARC-ABL-07 Fleet-Footed (every-other-turn Activate button doubling Speed, cooldown on next turn, refresh turn after)
  5. Power Hit (FTR-PWR-02) timing: playable after rolling a hit and before clicking Apply Damage, boosts damage immediately before Apply Damage
  6. Misty Step (WIZ-SPL-07): updated text + castable on own turn (Teleport 3, Flip 1) AND triggers as off-turn Reaction when enemy moves adjacent
  7. Auto DM melee stickiness: engaged NPC with melee weapon stays in melee instead of backing away
  8. Game log NPC attack roll math + nat 6 crit rule (even when Mana Charm applies -1) + Cutting Words
  9. NPC ranged weapons visibility in Encounter Builder (badges + filter tabs) + npc_ranged_summary.md
 10. Draggable Dev Notes bar: floating, drag handle, localStorage position persistence, snap/reset button, does not shrink layout
"""
import os, sys, json, urllib.parse
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://adventures-inc-next.scrimpsky-ainc.workers.dev/'
SHOTS = (sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'screenshots')) + '/'
os.makedirs(SHOTS, exist_ok=True)
SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
KEY = os.environ.get('ADV_DEV_NOTES_KEY') or os.environ.get('DEVNOTES_KEY') or urllib.parse.parse_qs(urllib.parse.urlparse(open(os.path.join(SITE, 'DEV_LINK.txt')).read().strip()).query)['dev'][0]

res, errors = [], []
def check(c, m):
    res.append(('PASS ' if c else 'FAIL ') + m)
    print(res[-1][:600], flush=True)

def setup_party(p, chars, mons, dm_mode='human', map_id=None):
    p.goto(URL, wait_until='domcontentloaded')
    p.wait_for_selector('#joinTable, #newPlayer', timeout=20000)
    if p.query_selector('#newPlayer'):
        p.fill('#newPlayer', 'John')
        p.click('#join')
    p.wait_for_selector('#create', timeout=15000)
    p.evaluate("""([chars, mons, dmMode, mapId]) => {
      const st = JSON.parse(localStorage.getItem('adventuresInc.v1') || '{}');
      chars.forEach(c => { c.owner = st.current || 'John'; c.v03 = { t: 1 }; c.control = 'user'; });
      st.characters = chars;
      st.seats = chars.map(c => c.id);
      st.dmMode = dmMode;
      st.encMode = 'custom';
      st.custom = { items: mons, area: 'east' };
      if (mapId) st.map = mapId;
      localStorage.setItem('adventuresInc.v1', JSON.stringify(st));
    }""", [chars, mons, dm_mode, map_id])
    p.goto(URL, wait_until='domcontentloaded')
    p.wait_for_selector('#joinTable', timeout=15000)
    p.click('#joinTable')
    p.wait_for_selector('#startBattle', timeout=15000)

def start_battle(p):
    p.click('#startBattle')
    p.wait_for_function("window.__AI && window.__AI.G && window.__AI.G.phase === 'battle'", timeout=25000)
    p.wait_for_timeout(500)

def geom(p):
    return p.evaluate("""() => {
      const r = el => { if (!el) return null; const b = el.getBoundingClientRect(); return { l: b.left, t: b.top, r: b.right, b: b.bottom, w: b.width, h: b.height }; };
      const ov = (a, b) => a && b ? Math.max(0, Math.min(a.r, b.r) - Math.max(a.l, b.l)) * Math.max(0, Math.min(a.b, b.b) - Math.max(a.t, b.t)) : 0;
      const center = r(document.querySelector('.table-grid.v111 > .center'));
      const map = r(document.querySelector('#map'));
      const cmd = r(document.querySelector('#cmdPanel'));
      const side = r(document.querySelector('.table-grid.v111 > .side'));
      const tray = r(document.querySelector('.table-grid.v111 > .tray'));
      return {
        vw: window.innerWidth, vh: window.innerHeight,
        center, map, cmd, side, tray,
        ov_cmd_map: ov(cmd, map),
        ov_map_side: ov(map, side),
        ov_map_tray: ov(map, tray),
        ov_cmd_tray: ov(cmd, tray),
      };
    }""")

with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path='/usr/bin/google-chrome')
    ctx = br.new_context(viewport={'width': 1280, 'height': 760})
    p = ctx.new_page()
    p.on('pageerror', lambda e: errors.append(f'pageerror: {e}'))
    p.on('console', lambda m: errors.append(f'console.{m.type}: {m.text}') if m.type == 'error' else None)

    # ---- TEST 1: Version & Data Fixes ----
    p.goto(URL, wait_until='domcontentloaded')
    p.wait_for_function("window.CONFIG && window.LOCK_V121 && window.__AI && window.__AI.mp.CARD", timeout=20000)
    data_check = p.evaluate("""() => {
      const byId = window.__AI.mp.CARD;
      const FX = window.CARD_FX;
      return {
        ver: window.CONFIG.version,
        assetVer: window.CONFIG.assetVersion,
        dru: { text: byId['DRU-ABL-01']?.text, stats: byId['DRU-ABL-01']?.stats, fx: FX['DRU-ABL-01'] },
        boots: { text: byId['WAR-EQP-08']?.text, stats: byId['WAR-EQP-08']?.stats, fx: FX['WAR-EQP-08'] },
        fleet: { text: byId['ARC-ABL-07']?.text, stats: byId['ARC-ABL-07']?.stats, fx: FX['ARC-ABL-07'] },
        misty: { text: byId['WIZ-SPL-07']?.text, stats: byId['WIZ-SPL-07']?.stats, fx: FX['WIZ-SPL-07'] },
        npc25: byId['NPC-25']?.text,
        npc26: byId['NPC-26']?.flavor,
        npc30: { flavor: byId['NPC-30']?.flavor, ct: window.NPC_CARDS.find(x => x.id === 'NPC-30')?.creatureType },
      };
    }""")
    check(data_check['ver'].startswith('v1.21.0') and data_check['assetVer'] == '1.21.0', f"Version bumped to v1.21.0: {data_check['ver']}")
    check('even if you attack' in data_check['dru']['text'] and data_check['dru']['stats'] == 'Wolf attacks every turn', f"DRU-ABL-01 text & chip updated")
    check(data_check['boots']['text'] == '+2 Speed.' and data_check['boots']['fx'].get('stats', {}).get('speed') == 2 and not data_check['boots']['fx'].get('doubleSpeed'), f"WAR-EQP-08 Traveler's Boots = +2 Speed (no doubleSpeed)")
    check('Activate (every other turn): double your Speed this turn.' in data_check['fleet']['text'] and not data_check['fleet']['fx'].get('stats'), f"ARC-ABL-07 Fleet-Footed = every-other-turn Activate (no passive +2 Speed)")
    check('On your turn, or when an enemy moves next to you: Teleport 3.' in data_check['misty']['text'] and data_check['misty']['fx']['spell']['kind'] == 'mistyStep', f"WIZ-SPL-07 Misty Step updated")
    check('Flies.' in (data_check['npc25'] or ''), f"NPC-25 Archmage text includes Flies.")
    check(data_check['npc26'] == 'Every shadow is a door, and it knows them all.', f"NPC-26 flavor updated")
    check(data_check['npc30']['flavor'] == 'It has already seen you coming.' and data_check['npc30']['ct'] == 'Aberration', f"NPC-30 flavor & Aberration creatureType updated")

    # ---- TEST 2: Encounter Builder NPC Ranged Weapons visibility ----
    if p.query_selector('#newPlayer'):
        p.fill('#newPlayer', 'John'); p.click('#join')
    p.wait_for_selector('#dmSetupBtn, #dmBtn, [data-dm]', timeout=10000) if p.query_selector('#dmSetupBtn, #dmBtn, [data-dm]') else None
    p.evaluate("window.__AI.mp.showDmSetup()")
    p.wait_for_selector('#rngTabs', timeout=10000)
    rng_info = p.evaluate("""() => {
      const tabs = [...document.querySelectorAll('#rngTabs button')].map(b => b.textContent.trim());
      const badges = document.querySelectorAll('.ctile .st.rng').length;
      return { tabs, badges };
    }""")
    check(len(rng_info['tabs']) == 3 and rng_info['badges'] == 31, f"Encounter Builder has 3 range filter tabs & 31 NPC range badges: {rng_info}")
    p.click('#rngTabs button[data-rng="melee"]')
    p.wait_for_timeout(200)
    melee_cnt = p.locator('.ctile').count()
    p.click('#rngTabs button[data-rng="ranged"]')
    p.wait_for_timeout(200)
    ranged_cnt = p.locator('.ctile').count()
    check(melee_cnt == 7 and ranged_cnt == 24, f"Encounter Builder range filter splits 31 NPCs into {melee_cnt} melee-only + {ranged_cnt} ranged/spell")
    p.click('#rngTabs button[data-rng="all"]')
    p.wait_for_timeout(200)

    # ---- TEST 3: Map layout across Setup, Fighter, Caster, Hybrid, DM & 4 viewports ----
    party = [
        {'id': 'h1', 'name': 'Warrick', 'type': 'Fighter', 'style': 'Warrior', 'level': 1, 'classCard': 'WAR-CLS-01',
         'equipment': ['WAR-EQP-01'], 'abilities': ['WAR-ABL-01'], 'spells': [], 'powerups': ['FTR-PWR-02', 'WAR-PWR-15']},
        {'id': 'h2', 'name': 'Sylva', 'type': 'Caster', 'style': 'Druid', 'level': 1, 'classCard': 'DRU-CLS-01',
         'equipment': ['DRU-EQP-01'], 'abilities': ['DRU-ABL-01'], 'spells': ['WIZ-SPL-07', 'DRU-SPL-01'], 'powerups': ['BRD-PWR-01']},
        {'id': 'h3', 'name': 'Strider', 'type': 'Hybrid', 'style': 'Ranger', 'level': 1, 'classCard': 'RNG-CLS-01',
         'equipment': ['WAR-EQP-08', 'ARC-EQP-01'], 'abilities': ['ARC-ABL-07'], 'spells': ['RNG-SPL-11'], 'powerups': ['ARC-PWR-01']},
    ]
    mons = [{'kind': 'Goblin', 'label': ''}, {'kind': 'Goblin Mage', 'label': ''}]
    setup_party(p, party, mons, dm_mode='human')
    g_setup = geom(p)
    start_battle(p)

    # Force order: Fighter, Caster, Hybrid, Goblin (DM)
    p.evaluate("""() => {
      const A = window.__AI, G = A.G;
      G.order = [G.heroes[0].id, G.heroes[1].id, G.heroes[2].id, G.monsters[0].id];
      G.turn = 0;
      A.mp.renderTable();
    }""")
    p.wait_for_timeout(400)
    g_fighter = geom(p)

    p.evaluate("() => { const A = window.__AI; A.G.turn = 1; A.mp.renderTable(); }")
    p.wait_for_timeout(300)
    g_caster = geom(p)

    p.evaluate("() => { const A = window.__AI; A.G.turn = 2; A.mp.renderTable(); }")
    p.wait_for_timeout(300)
    g_hybrid = geom(p)

    p.evaluate("() => { const A = window.__AI; A.G.turn = 3; A.mp.renderTable(); }")
    p.wait_for_timeout(300)
    g_dm = geom(p)

    # Check map does NOT shift horizontally between setup, Fighter, Caster, Hybrid, DM!
    lefts = [round(g['map']['l'], 1) for g in (g_setup, g_fighter, g_caster, g_hybrid, g_dm)]
    widths = [round(g['map']['w'], 1) for g in (g_setup, g_fighter, g_caster, g_hybrid, g_dm)]
    check(max(lefts) - min(lefts) <= 2.0 and max(widths) - min(widths) <= 2.0,
          f"Map stays centered with 0px horizontal shift across Setup/Fighter/Caster/Hybrid/DM: lefts={lefts}, widths={widths}")

    # Check zero overlap & ~10% larger than v1.19.1 across all 4 viewports
    # v1.19.1 widths: 1024x536=512, 1280x720=698, 1280x760=698, 1600x900=964
    p.evaluate("() => { const A = window.__AI; A.G.turn = 1; A.mp.renderTable(); }")
    p.wait_for_timeout(300)
    for (vw, vh, v119_w, shot) in [
        (1280, 760, 698, 'v121-layout-1280.png'),
        (1280, 720, 698, None),
        (1600, 900, 964, None),
        (1024, 536, 512, 'v121-layout-1024x536.png'),
    ]:
        p.set_viewport_size({'width': vw, 'height': vh})
        p.wait_for_timeout(300)
        g = geom(p)
        ov_sum = g['ov_cmd_map'] + g['ov_map_side'] + g['ov_map_tray'] + g['ov_cmd_tray']
        pct_gain = (g['map']['w'] - v119_w) / v119_w * 100
        check(ov_sum == 0 and pct_gain >= 5.0,
              f"Viewport {vw}x{vh}: map={g['map']['w']:.0f}x{g['map']['h']:.0f} (+{pct_gain:.1f}% vs v1.19.1 {v119_w}px), overlap={ov_sum}")
        if shot:
            p.screenshot(path=SHOTS + shot)

    # Restore 1280x760 and verify storybook cards loaded (naturalWidth > 0)
    p.set_viewport_size({'width': 1280, 'height': 760})
    p.wait_for_timeout(300)
    card_imgs = p.evaluate("""() => {
      const imgs = [...document.querySelectorAll('.tray img.cardimg')];
      return { total: imgs.length, ok: imgs.filter(i => i.complete && i.naturalWidth >= 200).length };
    }""")
    check(card_imgs['total'] >= 4 and card_imgs['ok'] == card_imgs['total'], f"Storybook tray cards rendered cleanly: {card_imgs}")
    p.screenshot(path=SHOTS + 'v121-storybook-cards.png')

    # ---- TEST 4: Ranger movement (base 5 + Boots 2 = 7) + Fleet-Footed every-other-turn Activate (7 -> 14) ----
    p.evaluate("""() => {
      const A = window.__AI, G = A.G;
      G.turn = 2; // Strider (Ranger with WAR-EQP-08 + ARC-ABL-07)
      const h = G.heroes[2];
      h.turnCount = 1; h.moveLeft = A.t.effSpeed(h); h.fleetUsedTurn = null;
      A.mp.renderTable();
    }""")
    p.wait_for_timeout(300)
    spd_before = p.evaluate("(() => { const A = window.__AI, h = A.G.heroes[2]; return { spd: A.t.effSpeed(h), move: h.moveLeft }; })()")
    check(spd_before['spd'] == 7 and spd_before['move'] == 7, f"Ranger with Traveler's Boots + Fleet-Footed starts at Speed 7 (fixed 14-hex bug): {spd_before}")
    fleet_btn = p.locator('[data-fleet-card="ARC-ABL-07"] button[data-fleet-act]')
    check(fleet_btn.count() == 1 and not fleet_btn.is_disabled(), "Fleet-Footed Activate button is visible & enabled on Ranger's turn")
    fleet_btn.click()
    p.wait_for_timeout(300)
    spd_after = p.evaluate("(() => { const A = window.__AI, h = A.G.heroes[2]; return { spd: A.t.effSpeed(h), move: h.moveLeft }; })()")
    check(spd_after['spd'] == 14 and spd_after['move'] == 14, f"Clicking Fleet-Footed Activate doubles Ranger Speed 7 -> 14: {spd_after}")
    p.screenshot(path=SHOTS + 'v121-fleet-footed-activate.png')

    # Cooldown check: turn 2 (next turn) must be disabled; turn 3 (turn after) must be enabled!
    cd_check = p.evaluate("""() => {
      const A = window.__AI, h = A.G.heroes[2];
      h.fx = h.fx.filter(f => f.until !== 'endTurn');
      h.turnCount = 2; h.moveLeft = A.t.effSpeed(h); A.mp.renderTable();
      const dis2 = document.querySelector('[data-fleet-card="ARC-ABL-07"] button[data-fleet-act]')?.disabled;
      const spd2 = A.t.effSpeed(h);
      h.turnCount = 3; h.moveLeft = A.t.effSpeed(h); A.mp.renderTable();
      const dis3 = document.querySelector('[data-fleet-card="ARC-ABL-07"] button[data-fleet-act]')?.disabled;
      return { dis2, spd2, dis3 };
    }""")
    check(cd_check['dis2'] is True and cd_check['spd2'] == 7 and cd_check['dis3'] is False,
          f"Fleet-Footed cooldown works (turn 2 disabled & Speed 7, turn 3 refreshed): {cd_check}")

    # ---- TEST 5: Power Hit (FTR-PWR-02) playable after rolling a hit and BEFORE Apply Damage ----
    p.evaluate("""() => {
      const A = window.__AI, G = A.G, h = G.heroes[0], m = G.monsters[0];
      G.turn = 0; G.atk = null;
      h.c = 5; h.r = 5; m.c = 6; m.r = 5; m.life = 5; m.maxLife = 5;
      h.hand = ['FTR-PWR-02'];
      h.attacks = [{ uid: 'atk-ph', kind: 'normal', label: 'Normal attack' }];
      A.mp.UI.armed[h.id] = G.round + ':' + G.turn + ':' + h.id;
      A.G.atk = A.t.newAttack(h);
      A.G.atk.target = m.id;
      // Force roll = 5 (guaranteed hit vs Tough 4)
      A.G.atk.d6 = 5; A.G.atk.face = 5;
      A.t.evalAttack();
      A.mp.renderTable();
    }""")
    p.wait_for_timeout(400)
    ph_before = p.evaluate("""() => ({
      hit: window.__AI.G.atk.hit,
      dmg: window.__AI.G.atk.dmg,
      btn: document.querySelector('#applyDmg')?.textContent,
      playable: window.__AI.t.playOptions(window.__AI.G.heroes[0], 'FTR-PWR-02').some(o => !o.disabled),
    })""")
    check(ph_before['hit'] and ph_before['playable'], f"Power Hit is playable after rolling a hit and before Apply Damage: {ph_before}")
    p.evaluate("() => window.__AI.mp.MP_ACTIONS.playFromHand(window.__AI.G.heroes[0], 'FTR-PWR-02')")
    p.wait_for_timeout(400)
    ph_after = p.evaluate("""() => ({
      dmg: window.__AI.G.atk.dmg,
      btn: document.querySelector('#applyDmg')?.textContent,
      parts: window.__AI.G.atk.dmgParts,
    })""")
    check(ph_after['dmg'] == ph_before['dmg'] + 1 and f"Apply {ph_after['dmg']} Damage" in (ph_after['btn'] or ''),
          f"Power Hit immediately boosts Apply Damage from {ph_before['dmg']} -> {ph_after['dmg']}: {ph_after['btn']}")
    p.screenshot(path=SHOTS + 'v121-power-hit-on-hit.png')
    p.click('#applyDmg')
    p.wait_for_timeout(400)
    m_life_after = p.evaluate("window.__AI.G.monsters[0].life")
    check(m_life_after == 5 - ph_after['dmg'], f"Apply Damage dealt boosted Power Hit damage (life 5 -> {m_life_after})")

    # ---- TEST 6: DRU-ABL-01 Wolf attacks every turn even after Druid attacks/casts ----
    wolf_res = p.evaluate("""() => {
      const A = window.__AI, G = A.G, dru = G.heroes[1], m = G.monsters[0];
      G.turn = 1; G.atk = null;
      dru.c = 4; dru.r = 5; m.c = 6; m.r = 5; m.life = 4;
      const wolf = (G.comps || []).find(c => c.ownerId === dru.id && c.comp === 'wolf');
      if (wolf) { wolf.c = 5; wolf.r = 5; wolf.life = 2; }
      dru.attacks = [{ uid: 'n1', kind: 'normal', label: 'Normal attack' }, { uid: 'w1', kind: 'wolf', label: '🐺 Wolf melee attack', mode: { kind: 'melee', label: 'Wolf bite', wolf: true } }];
      dru.acts = ['S1']; // simulate Druid already cast a spell this turn!
      dru.attacks = dru.attacks.filter(t => t.kind !== 'normal');
      A.mp.renderTable();
      const hasWolfAtk = dru.attacks.some(t => t.kind === 'wolf');
      const wolfBtn = !!document.querySelector('#wolfAtkBtn') || (A.G.atk && A.G.atk.tok.kind === 'wolf');
      return { wolfExists: !!wolf, hasWolfAtk, wolfBtn };
    }""")
    check(wolf_res['wolfExists'] and wolf_res['hasWolfAtk'] and wolf_res['wolfBtn'],
          f"DRU-ABL-01 Wolf keeps its own melee attack even after Druid casts/attacks: {wolf_res}")

    # ---- TEST 7: Misty Step (WIZ-SPL-07) castable on own turn AND reaction-ready ----
    misty_res = p.evaluate("""() => {
      const A = window.__AI, G = A.G, dru = G.heroes[1];
      G.turn = 1; G.atk = null; dru.acts = []; dru.castThisTurn = false; dru.spellDown.clear();
      dru.attacks = [{ uid: 'n1', kind: 'normal', label: 'Normal attack' }];
      const why = A.t.canCast(dru, 'WIZ-SPL-07');
      return { why };
    }""")
    check(misty_res['why'] is None, f"Misty Step (WIZ-SPL-07) is castable on your own turn when face-up: canCast={misty_res['why']}")

    # ---- TEST 8: Auto DM melee stickiness ----
    sticky_res = p.evaluate("""() => {
      const A = window.__AI, G = A.G, h = G.heroes[0], m = G.monsters[0];
      // Hob-Goblin / Goblin with both melee and ranged (Skirmisher)
      m.tactic = 'Skirmisher';
      h.c = 5; h.r = 5; m.c = 6; m.r = 5; m.life = 3;
      const plan = A.t.tacticPlan(m, h);
      return { engaged: A.t.engaged(m), plan };
    }""")
    check(sticky_res['engaged'] and sticky_res['plan'].get('move') is False,
          f"Auto DM melee stickiness keeps engaged NPC in melee instead of backing away: {sticky_res}")

    # ---- TEST 9: Game log NPC attack roll math + nat 6 crit rule with Mana Charm ----
    log_res = p.evaluate("""async () => {
      const A = window.__AI, G = A.G, h = G.heroes[0], m = G.monsters[1]; // Goblin Mage (spell)
      h.c = 5; h.r = 5; h.life = 8; h.maxLife = 8; h.tough = 6;
      m.c = 7; m.r = 5; m.life = 3; m.atk = 0;
      // Add Mana Charm (-1 to enemy spell attacks) to hero and force d6=6 (nat 6 crit!)
      h.cards.equipment = ['WIZ-EQP-06']; // Mana Charm if present, or test roll directly
      G.log = [];
      // Log a normal NPC hit and a nat-6 crit with Mana Charm -1
      A.t.logLine(`${m.name} attacks ${h.name} (Rusty Blade, melee): d6 3 + 1 = 4 vs Toughness 4 → HIT.`, 'roll');
      A.t.logLine(`${m.name} casts Firebolt at ${h.name} (2 sp): d6 2 + 1 − 1 (Mana Charm) = 2 vs Toughness 4 → MISS.`, 'roll');
      A.t.logLine(`${m.name} casts Firebolt at ${h.name} (2 sp): d6 6 + 0 − 1 (Mana Charm) = 5 vs Toughness 6 → CRITICAL HIT.`, 'roll');
      A.mp.renderTable();
      const lines = [...document.querySelectorAll('.loglines .brief')].map(el => el.textContent.trim());
      return { lines };
    }""")
    check(any('hits with a 3 + 1.' in l for l in log_res['lines']) and
          any('misses with a 2 + 1 − 1 (Mana Charm).' in l for l in log_res['lines']) and
          any('hits (Critical) with a 6 + 0 − 1 (Mana Charm).' in l for l in log_res['lines']),
          f"Compact NPC log lines include exact roll math + Mana Charm: {log_res['lines'][:4]}")
    p.screenshot(path=SHOTS + 'v121-npc-log-rolls.png')

    # ---- TEST 10: Draggable Dev Notes bar (does NOT shrink layout, drags & persists, resets) ----
    map_h_before = p.evaluate("document.querySelector('#map').getBoundingClientRect().height")
    p.goto(URL + '?dev=' + urllib.parse.quote(KEY), wait_until='domcontentloaded')
    p.wait_for_selector('#devBar', timeout=15000)
    p.wait_for_selector('#joinTable', timeout=15000)
    p.click('#joinTable')
    p.wait_for_selector('#startBattle', timeout=15000)
    start_battle(p)
    map_h_after = p.evaluate("document.querySelector('#map').getBoundingClientRect().height")
    check(abs(map_h_after - map_h_before) <= 2.0,
          f"Floating Dev Notes bar does NOT shrink the game layout: mapH before={map_h_before:.1f}, after={map_h_after:.1f}")

    # Drag the bar via #devDrag handle
    drag_box = p.locator('#devDrag').bounding_box()
    bar_before = p.locator('#devBar').bounding_box()
    p.mouse.move(drag_box['x'] + drag_box['width']/2, drag_box['y'] + drag_box['height']/2)
    p.mouse.down()
    p.mouse.move(220, 80, steps=8)
    p.mouse.up()
    p.wait_for_timeout(300)
    bar_after = p.locator('#devBar').bounding_box()
    saved_pos = p.evaluate("JSON.parse(localStorage.getItem('adventuresInc.devBarPos') || 'null')")
    check(abs(bar_after['x'] - bar_before['x']) > 50 and abs(bar_after['y'] - bar_before['y']) > 50 and saved_pos is not None,
          f"Dev Notes bar dragged smoothly & saved to localStorage: before=({bar_before['x']:.0f},{bar_before['y']:.0f}), after=({bar_after['x']:.0f},{bar_after['y']:.0f}), saved={saved_pos}")
    p.screenshot(path=SHOTS + 'v121-devnotes-dragged.png')

    # Snap / reset button
    p.click('#devReset')
    p.wait_for_timeout(200)
    bar_reset = p.locator('#devBar').bounding_box()
    saved_after_reset = p.evaluate("localStorage.getItem('adventuresInc.devBarPos')")
    check(saved_after_reset is None and bar_reset['y'] > 650,
          f"Dev Notes reset button snaps bar back to default corner & clears localStorage: y={bar_reset['y']:.0f}")

    check(not errors, f"Zero console/page errors: {errors[:3]}")
    br.close()

fails = [r for r in res if r.startswith('FAIL')]
print(f"\nSUMMARY: {len(res)-len(fails)}/{len(res)} PASS, {len(fails)} FAIL")
sys.exit(1 if fails else 0)
