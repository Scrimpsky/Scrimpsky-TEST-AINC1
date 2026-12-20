# Adventures Incorporated — v1.21.0 (LIVE Web Game)

Welcome! This repo holds the full source code of the **Adventures Incorporated v1.21.0 LIVE web game** — play it live at [adventures-inc.scrimpsky-ainc.workers.dev](https://adventures-inc.scrimpsky-ainc.workers.dev) (or on [GitHub Pages](https://scrimpsky.github.io/Scrimpsky-TEST-AINC1/)). It's a plain HTML/CSS/JavaScript game, so you can open it, play it, and change it on your own computer without installing anything special.

Thanks for helping fine-tune it!

---

## 1. Run it in about 10 seconds

You only need Python 3, which comes preinstalled on macOS and most Linux machines. On Windows, install it from python.org (or use `py -m http.server 8000`).

1. Clone or download this repo (`git clone https://github.com/Scrimpsky/Scrimpsky-TEST-AINC1.git`).
2. Open a terminal in the repo folder (the one that contains `index.html`).
3. Start a tiny local web server:

   ```
   python3 -m http.server 8000
   ```

4. Open **http://localhost:8000** in your browser.

**Single-player works right out of the box, with zero installs.** Please don't open `index.html` by double-clicking it, because browsers block some game files when a page is opened straight from disk. Always go through `http://localhost:8000`.

**Multiplayer (optional):** online tables need the small server in `worker/` (a Cloudflare Worker). To run it locally you need Node.js:

```
sh tools/mp_build.sh          # copies the site into worker/dist
cd worker
npm install                   # installs wrangler (one time)
npx wrangler dev --port 8787  # then open http://127.0.0.1:8787/
```

---

## 2. What's in the repo

| Path | What it is |
|---|---|
| `START_HERE_FOR_FRIENDS.md` | This guide |
| `index.html` | The page that loads everything. It lists every JS file in load order. |
| `css/style.css` | All layout, colors, fonts, and sizing |
| `js/` | All game code and card data (see the map below) |
| `img/` | Card art (`img/decks/r16/` holds the live full-art storybook cards), card backs, maps (`img/maps/`), and NPC tokens (`img/tokens/`) |
| `worker/` | The multiplayer server: `worker/src/index.js`, `worker/package.json`, `worker/wrangler.toml` |
| `tools/` | Helper scripts that build card data, maps, and tokens, plus the multiplayer build script |
| `tests/` | Automated browser tests (Playwright, Python), one per release, e.g. `tests/e2e_v121.py` |
| `CHANGELOG.md` | The full developer changelog for every version |
| `RANGE_CARD_CONFLICTS_v1.10.md` | Old design notes about card range conflicts (kept for history) |
| `api/ping` | A small health-check file used by the server |

---

## 3. File map: where to look

Later files override earlier ones, so **the newest patch file usually wins**. If a card or rule doesn't seem to match what you see in an older file, check the later `lock_*` and `*_v1xx` files.

**Cards (stats, names, text)**
- `js/data.js`: the base card and NPC data
- `js/cards_patch.js`, `js/decks_v03_data.js`, `js/decks_v03.js`, `js/creator_pools.js`: deck lists and character-creator card pools
- `js/fighter_l1_v116.js`: Level 1 Fighter card updates
- `js/caster_l1_v117.js`: Level 1 Caster card updates
- `js/lock_v118.js`, `js/lock_v119.js`, `js/lock_v121.js`: locked card data and fixes. `lock_v121.js` is the newest and holds the v1.21.0 card updates (Wolf companion attack, NPC-25/26/30 text, Traveler's Boots, Fleet-Footed).

**Spell Flip numbers**
- `js/spell_flip_v1165.js`: Flip values for spells
- `js/caster_l1_v117.js`: Level 1 Caster spell data, including Flip values
- `js/spell_rules_v1166.js`: spell rules such as reactions and flipping

**Game rules and engine**
- `js/app.js`: the main game engine (turns, movement, attacks, damage, UI, Auto DM)
- `js/effects.js`: what each card actually does when played
- `js/keywords.js`: keyword rules (Brutal, Unbreakable, and so on)
- `js/rules_v114.js`, `js/silver_flute_v1161.js`, `js/countercharm_v1163.js`: later rule updates
- `js/narrator.js`: narrator captions

**Map and walls**
- `js/maps.js`: map layouts, hex grid, and walls / no-go hexes

**Multiplayer and Dev Notes**
- `js/net.js`: online table connection
- `js/config.js`: settings
- `js/devnotes.js`: the hidden Dev Notes bar (only unlocks with the private dev key, which is not included)

**Layout and styles**
- `css/style.css`

**Card art**
- `img/` (the live storybook card faces are in `img/decks/r16/`)

---

## 4. How to suggest or test tweaks

1. Make a copy of the folder first, so you always have the original to compare against.
2. Edit the JS or CSS file you want to change in any text editor (VS Code is free and works well).
3. Save, then **refresh the browser** (Ctrl+R, or Cmd+R on Mac). If you don't see the change, do a hard refresh (Ctrl+Shift+R / Cmd+Shift+R).
4. Play a battle and check that your change works and nothing else broke.
5. Optional: run the automated tests. They need Python Playwright:

   ```
   pip install playwright
   python3 -m playwright install chromium
   python3 -m http.server 8794        # in the game folder, in another terminal
   python3 tests/e2e_v121.py http://127.0.0.1:8794/
   ```

   Most tests take the site URL as their first argument. The multiplayer and Dev Notes tests (`e2e_mp*.py`, `e2e_v120.py`, `e2e_v121.py` dev checks) need the worker running with `npx wrangler dev`. Some older tests and tools contain file paths from the original build computer, so you may need to point those at your own folder.

**Sending changes back:** the easiest way is to note the file name, the card ID or rule, what you changed, and why (a screenshot helps). Or send back the changed file, or a zip of your copy.

Have fun, and thank you!
