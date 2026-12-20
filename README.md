# Adventures Inc — game website v1.21.0

A plain static site (HTML/CSS/JS). No build step and no backend; it's ready for GitHub Pages later. **Nothing has been published or pushed.**

## Run it locally
```
cd /workspace/adventures-inc-site
python3 -m http.server 8765 --bind 127.0.0.1     # open http://127.0.0.1:8765/
```
Saved in the browser's localStorage under the key `adventuresInc.v1`. Characters made in v1 still load.

## What's new in v1.21.0 (storybook full-art cards + playtest fixes; NEXT build only)
- **All final full-art storybook card images (Angela 2026-12-19):** 49 Fighter (`600x840`), 43 Caster (`600x840`, including `WAR-PWR-09_caster.jpg`), 11 Hybrid (`750x1050`), and 31 NPC (`375x525` + `750x1050` `_full`) full-art storybook cards deployed, including the 3 updated cards (`WAR-EQP-08`, `ARC-ABL-07`, `WIZ-SPL-07`). The 7 cut/parked site files were skipped.
- **Data & engine updates (`js/lock_v121.js`):**
  - `DRU-ABL-01` Animal Companion: Wolf now makes its own melee attack (`1d6+1`, 1 Damage) every turn even if the Druid also attacks or casts a spell (dedicated `🐺 Wolf Attack` token/button).
  - `NPC-25` (Archmage): site text includes `Flies.`.
  - `NPC-26` (Crime Boss / Shadowblade): flavor updated to `"Every shadow is a door, and it knows them all."`.
  - `NPC-30` (Elder Treant / The Watcher): flavor updated to `"It has already seen you coming."`, `creatureType` set to `Aberration`.
- **Map layout:** Map is always centered horizontally inside the play area (Setup, Fighter, Caster, Hybrid, DM) with a constant left turn-panel reservation so it never shifts between turns, and ~10% larger than v1.19.1 with zero overlap across `1024x536`, `1280x720`, `1280x760`, and `1600x900`.
- **Ranger movement fix + Traveler's Boots (`WAR-EQP-08`) + Fleet-Footed (`ARC-ABL-07`):** Fixed the 13–14 hex movement bug (old Fleet-Footed passive `+2 Speed` stacking with old Traveler's Boots `doubleSpeed`). Traveler's Boots is now `+2 Speed` (Ranger 5 + 2 = 7), and Fleet-Footed is an every-other-turn **Activate** button that doubles Speed for that turn, then recharges on the next turn.
- **Power Hit (`FTR-PWR-02`) timing:** Playable immediately after rolling a hit and before clicking Apply Damage, adding `+1 Damage` right away before damage is applied (melee, Sweeping Attack, and multiplayer).
- **Misty Step (`WIZ-SPL-07`):** Can be cast on your own turn (Teleport 3, Flip 1) OR left face-up to trigger as an off-turn Reaction when an enemy moves adjacent.
- **Auto DM melee stickiness:** Once an Auto DM NPC is engaged in melee (adjacent to a hero) and has a melee attack, it stays and fights in melee instead of backing away to use a ranged attack.
- **Game log NPC attack roll math + nat 6 crit rule:** Compact red NPC log lines now include roll math (e.g. `Goblin 4 attacks Bard and hits with a 3 + 1.` or `misses with a 3 + 2 − 1 (Mana Charm).`), and natural 6 remains a Critical Hit even when Mana Charm applies `-1`.
- **NPC ranged weapons visibility:** Added weapon-range filter tabs (`All weapons`, `⚔ Melee only`, `🏹 Has Ranged / Spell`) and badges on creature tiles in the Encounter Builder, plus `/home/box/shared/adventures-inc/playtest/npc_ranged_summary.md`.
- **Draggable Dev Notes bar (`js/devnotes.js`):** Now floating (`position: fixed`) with a drag handle (`⠿`), `localStorage` position persistence, and a snap/reset button (`↺`), without shrinking the game layout or covering spell confirm buttons.
- Tests: `tests/e2e_v121.py`.

## What's new in v1.20.0 (Dev Notes, dev-only; NEXT build only)
- **Unlock:** open the dev link (`?dev=<key>`, see `DEV_LINK.txt`, not public). The worker checks the key (`/api/devnotes/check`); if it is right, the key is kept in localStorage and removed from the address bar. Players without the key never see the Dev Notes bar. The ✕ on the bar turns dev mode off again.
- **🎙 Dev Notes bar** (`js/devnotes.js`): a slim strip above the top bar, so it never covers the map, turn panel, sidebar or card tray (the table shrinks to fit; it also stays clickable above pop-up windows). 🎙 starts/stops recording with the browser Web Speech API (Edge on Windows: `webkitSpeechRecognition`), continuous with interim results; if the browser stops listening while it is on, it restarts by itself. "● RECORDING" blinks while it listens, and the live transcript shows in the strip. Each finished phrase becomes a note. Typed notes: the text box + Add (Enter).
- **Tags on every note:** Chicago time, version, map, round, whose turn, active hero and class, DM mode, last card clicked/selected, the last 5 game-log lines, and a snapshot of hero/NPC Life and positions.
- **Saving:** every note goes to localStorage at once. **Send notes** POSTs unsent notes plus the session log (full game log + that session's notes) to `/api/devnotes`; it also auto-sends after every 3 new notes and retries every 2 minutes. **Session log** downloads the session log as JSON.
- **Server:** `/api/devnotes` (POST save, GET list, GET `/api/devnotes/session/<id>`), all need the `X-Dev-Key` header = secret `DEV_NOTES_KEY`; stored in Workers KV `DEVNOTES` (free tier), bound only to `adventures-inc-next`.
- **Pull:** `sh tools/pull_devnotes.sh [--date YYYY-MM-DD] [--all]` writes `/home/box/shared/adventures-inc/playtest/devnotes/<date>.jsonl`, `<date>.md`, and `sessions/<session>.json|.md`.
- Tests: `tests/e2e_v120.py` (speech is mocked).

## What's new in v1.19.1 (user feedback on v1.19.0; NEXT build only)
- **Layout:** the v1.19 left column made the map ignore the height limit, so on short windows it ran down into the card tray. The map is back to its **v1.18 size and top position** and is only **shifted right** past the turn panel (Caster / Hybrid hero views; Fighter and DM views have no floating panel and stay as in v1.18). Size = min(v1.18 size, space between the panel column and the right sidebar), so the map never overlaps the turn panel, the sidebar or the card tray; where the window is not wide enough it gets smaller instead. At 1280x720 / 1280x760 the gap to the right of the v1.18 map is narrower than the panel, so the map is ~11-16% smaller there; a short, wide window (e.g. 1024x536) keeps the v1.18 size.
- **Walls, new model (user's painted Crypt):** RED lines = thin wall lines between hexes, ORANGE fill = no-go areas. `map.walls` = blocked hexes (centre or majority orange); `map.wallEdges` = blocked steps between two adjacent hexes (the line between their centres crosses red). A hex a red line only clips stays standable. Pathing, movement, pushes/pulls and placement respect both; range and line of sight are not affected. Walls stay invisible. Teleports may land on any open hex (they do not walk), but never on a no-go hex.
- **Tool:** `python3 tools/walls_from_paint.py PAINTED_IMAGE MAP_ID [--write] [--overlay out.png] [--starts keep|move] [--fill 0.5] [--widen 3]`. Works with PNG/JPG, full size or scaled (e.g. 1090x613). `--write` stores the result in `js/maps.js`; the overlay PNG shows the grid, blocked hexes, blocked edges and starts.
- The Crypt (MAP-BLDG-05) now uses the user's painted image: 157 no-go hexes, 75 wall-line edges. Six start hexes that fell on orange were moved to the nearest open hex.
- Tests: `tests/e2e_v1191.py` (layout vs v1.18 at 1024x576, 1024x536, 1280x720, 1280x760, 1600x900), `tests/walls_tool_test.py`.

## What's new in v1.19.0 (user batch 2026-12-12; NEXT build only, not on LIVE)
All the switches below are `CONFIG` flags, set in `js/lock_v119.js` (loaded after `lock_v118.js`).
- **Spell Blaster now boosts Vicious Mockery** (the user reversed that half of Q105). `CONFIG.viciousMockery.boostedBy = ['WIZ-ABL-02']` lists the card ids whose spell Damage counts; **Ember Wand (WIZ-EQP-02) is NOT listed, so it stays Spell Attacks only.** Put `'WIZ-EQP-02'` in the list to let it count too, `[]` for a flat 1. (`applySpellDmg: true` is the old "every bonus counts" debug switch.)
- **Hybrid class deck, Level 1** (Paladin / Ranger / Cleric): the Hybrid creator is back, locked cards only (`cards/review/SET3_HYBRID_L1_NOTES.md`, `cards/consolidated/hybrid_deck_v0.5.xlsx`, rows marked `REVIEWED v0.5`): **15 Equipment, 10 Abilities, 15 Power-ups, 8 Spells**; picks 2 / 2 / 10 / 2. No CUT card is offered. Hero = class sheet stats (Paladin 4/4/3, Ranger 4/5/3, Cleric 5/3/3) + the chosen cards; no rage toggle, no class features. Level 1 only (`C.maxLevel = 1`). `CONFIG.hybridL1.enabled = false` hides it again; `CONFIG.hybridL1.spellPicks` (default 2, an unconfirmed assumption) sets the spell picks.
  New engine support: Tracking Arrows (`+1 Attack` per enemy you have hit), Shield of Protection (melee miss -> adjacent hero heals 1, once per round, spends the Reaction), Mount (companion, Speed 6, attacks instead of you, shown as one token), Archer's Step (teleport 4, then a Ranged Attack), Divine Smite +1 / Bless until your next turn / Hunter's Mark / Flip values 0, 0, 0, 1. The 8 new Hybrid cards and the 3 class cards use Angela's Round 16 draft renders (art is not locked yet).
- **Invisible walls, per map** (`map.walls = [[col,row],...]`, `CONFIG.walls`). Walls are never drawn. They block hero and NPC **movement** (paths go around them; you cannot move, be placed, pushed or teleported into one). They do **not** block line of sight or range (movement only, by design). Only the **Crypt (MAP-BLDG-05)** is marked, 124 hexes, and its start hexes moved into the open central hall.
- **Click-to-target spells:** Vicious Mockery, Daze and every other targeted spell now pick the NPC by clicking it on the map (legal targets glow, range still checked, up to N clicks for multi-target spells, "Pick for me" button). One legal target is chosen for you. `CONFIG.spellClickTargeting = false` restores the name list. A remote player's prompt (online table) keeps the name list because it is routed to that player's device.
- **Arcane Shield (WIZ-PWR-04):** "When an enemy hits you, take no Damage and get +2 Toughness until your next turn" (a Reaction). The hit is now marked negated so nothing later in the attack can deal Damage, and the log says so. Tests cover Human DM, Auto DM (melee + spell attack) and an online table (the player's device answers the prompt).
- **Layout:** the turn panel (name / Notes / Attack / Dash / End turn) now sits in its own column beside the map instead of floating over it; the map is shifted right by that column (hex alignment and click mapping are unchanged). The column is always reserved so the map never jumps between turns.
- Tests: `tests/e2e_v119.py` (43 checks), `tests/e2e_mp119.py` (online Arcane Shield). `e2e_v114` / `e2e_v118` scope checks now expect the Hybrid deck.

## What's new in v1.18.0 (class cards + NPC L1-L3 locks, from the user's and Angela's card review 2026-12-06 to 12-09)
- **Heroes are Level 1 only.** The creator hides every Level 2/3 choice and card (data kept in `js/creator_pools.js`); older saved characters at L2/L3 load as Level 1.
  `CONFIG.maxLevel = 1` limits hero creation only; **`CONFIG.dmMaxLevel = 3`** gives the DM deck and the encounter builder ALL 31 NPC/monster cards at every EP (Level 1/2/3 tabs and pools).
- **Class cards (`js/lock_v118.js`, `cards/review/CLASS_CARDS_NOTES.md`):** stats only, no card text. Warrior 5/4/4, Archer 5/4/4, Assassin 5/5/4, Barbarian 6/4/3, Wizard/Druid/Bard 3/3/2 (Life/Speed/Toughness; Attack, Resilience, Skill 1).
  The Barbarian's Rage line was removed "for now", so there is no always-on Rage (`CONFIG.barbarianRage = false`; set it true to bring the old behaviour back). Bloodlust still works.
  Hybrid classes are locked in the data (Paladin 4/4/3, Ranger 4/5/3, Cleric 5/3/3) but the Hybrid creator stays hidden.
- **All 31 NPC cards** match the locked sheet (stats, EP, QTY, text, size, art). Elder Treant is shown as **The Watcher**, Crime Boss as **Shadowblade**; the sheet keys stay so saved encounters keep loading.
  Engine-supported mechanics are built (Legendary Reactions, Teleport, Swoop/Grappled stand-in, Impeding Nature, Brimstone, ...); text the engine cannot run is on the card for the DM to play by hand.
- **No Rage toggle, no hidden class bonuses (user 12/11):** a card condition "while Raging" counts as always met (`CONFIG.ragingConditionAlwaysOn = true`; `ragingCond(h)` in app.js). Heroes get only their class sheet stats plus the abilities of the cards they chose.
  Removed/disabled: the Barbarian class-level Rage (`barbarianRage = false`, incl. the per-turn start), the Paladin's built-in Lay on Hands use and the Ranger's built-in Skirmish move (`CONFIG.classFeatures = { layOnHands:false, skirmish:false }`; a card that grants them still works).
- Unknown card ids in an old save are skipped instead of crashing a battle.
- Tests: `tests/e2e_v118.py` (33 checks). Older suites were updated only where they pinned old values (version strings, Barbarian Rage/speed, Bard Inspiration text, DM Level 1-only).

## What's new in v1.13.0
- **Creator, hero screen (note 1):** all hero cards in one row, sized to fit (no scrolling; Warrior no longer pushed off-screen); the zoomed card is up to 90% of the screen height.
- **Whole-deck pools (note 3, THE KEY RULE):** every hero of a Class picks from the WHOLE Class deck (Equipment, Abilities, Power-Ups, Spells); only the level matters.
  The hero card supplies the character card and base stats. Spell replacement stays: Casters replace one spell at L2/L3, Hybrids never swap.
- **No style designations (note 4):** class/style tags are stripped from non-hero card text at load (`js/decks_v03.js`), and every text-only face was
  re-rendered without a style line (`python3 tools/build_text_faces_v113.py`). Art cards keep whatever Angela printed on them.
- **Hand Axe (note 5):** ranged, Range 5, a bundle of axes that never needs picking up (`js/cards_patch.js` + `js/effects.js`). Its art still shows the old text.
- **Range highlight follows the choice (notes 2, 6, 7):** selecting a weapon card switches the pending attack to it; selecting a spell shows that spell's range (purple).
  The Weapon dropdown and the Attack / Cast button stay in sync.
- **Power-up auto-redraw (note 9):** at the start of your turn, draw power-ups until you hold your in-play number (Fighter 3/4/5, Caster & Hybrid 2/3/4).
  The opening hand is full; there is no end-of-turn draw any more; an empty draw pile draws nothing and the log says so (no reshuffle).
- **Table layout (note 10):** right sidebar = Character panel at the top, the turn panel, then the Game Log at the bottom. PCs have no Initiative list (the DM screen keeps it).
- **Creator, picks screen (note 11):** the pool takes about half the screen and its cards scale to fill it; built-hand cards scale up too.
- **Weapons vs other Equipment (note 12):** selecting a weapon to attack never greys or switches off armor, shields, boots, etc. (they always apply). Covered by a test.
- **Cantrips removed (note 8, user decision 2026-10-29):** no Ranged/Touch Attack and no replacement basic attack; Casters use the spells they have (a Caster with no castable spell just moves or ends the turn). Quick Cast (WIZ-PWR-03 / DRU-PWR-03, the extra-cantrip power-up) and Wild Shape: Bear (DRU-SPL-14, it only attacked through the Touch Attack) left the pools; 'including cantrips' and other cantrip wording was trimmed from card text (art not re-rendered). Full list: `shared/adventures-inc/cards/notes/cantrip_removal_v1.13.csv`.
- Tests: `tests/e2e_v113.py`. Cache-busting `?v=1.13.0`.

## What's new in v1.12.0
- **New character creator (3 screens):** 1) pick a deck back (Fighter red / Caster blue / Hybrid green; Broheem's art in `img/decks/back_*.jpg`, CSS fallback);
  2) pick a hero card (Fighter: Warrior, Barbarian, Archer, Assassin · Caster: Wizard, Druid, Bard · Hybrid: Paladin, Cleric, Ranger), click to zoom (≤ 90% of the screen) and **Select**;
  3) Level 1/2/3 toggle with that level's cards grouped Equipment / Abilities / Power-Ups (+ a **Spells** screen for Casters and Hybrids). Cards zoom with ‹ ›; chosen cards sit
  in the main area (Hero card left, rows per type), the pool runs along the bottom and greys out once a group's picks are full. **Next Level Choices / Next Spell Level / Save Character**
  light up when the picks are done; any earlier level can be re-opened and changed. Save returns to the main page, where the character is dragged into Staging. No draw numbers in the creator.
- **Level-up = add + replace:** each level adds its picks from any reachable level and may replace older cards of that type (Wizard spells 3 → +2 −1 = 4 → +2 −1 = 5).
- **Malcom's creator rulings (2026-10-29):** spells come from ANY spell in the Class deck at a level reached (not only the Style's). Casters know 3 / 4 / 5 (+2 −1 at L2 and L3, exactly one replaced); Hybrids know 2 / 3 / 4 and never swap spells. The Hybrid deck has 94 cards.
- **Power-Ups:** deck of 10 at L1, 1 or 2 copies of a card (copies shown side by side); swaps at L2/L3 (Fighter 5/2, Caster 3/2, Hybrid 4/2), deck stays 10.
  Play / in play: Fighter 2/3, 3/4, 4/5; Caster & Hybrid 1/2, 2/3, 3/4.
- **Pools come from Malcom's v0.4 grid (DRAFT):** `rules/deck_grid_v0.4.xlsx` → `python3 tools/build_creator_pools.py` → `js/creator_pools.js` (the ONLY file with pools, pick counts, swaps and play numbers).
  When the grid changes, re-run the script; no UI code changes. The 21 NEW grid cards get text-only placeholder faces (not playable until real card text/art exists).
- **Migration:** saved characters keep every card and level; they get a level-by-level `build` so they open in the new creator.
- **Lobby / DM setup background follows the selected map**, live (also when the map is changed on another open screen).
- Tests: `tests/e2e_v112.py` (run from `tests/e2e.py`, or standalone). Cache-busting `?v=1.12.0`.

## What's new in v1.11.1
User notes of 2026-10-27 (v1.11.1 list) + the Power-up timing correction. NPC stats stay at v1.9 (no build_data.py run).
- **Maps back to the v1.10.3 grid**: every map uses the grid printed on the art (28 x 17, hex radius 40); tokens are normal size again. Large (+25%) and Giant (7 hexes) sizing kept. Per-map size is still a config value (CONFIG.mapGrids[id].hexRadius), currently empty. Map pictures with the original grid: screenshots/maps/ (30 singles + sheet-1..5-of-5). Adventure_Inc_Maps.xlsx: Current grid = original, New grid columns blank for the user.
- **Post-hit Spells (Divine Smite, Ensnaring Strike, every Smite / Strike)**: offered in the roll result after a hit (they were only in the spell bar that the v1.11 tray layout hides), and in the Spells popup ("Cast … on this hit"). After-attack Power-ups (Holy Strike etc.) light up after the hit.
- **Character creator on the consolidated v0.3 decks** (js/decks_v03_data.js, generated by tools/build_decks_v03.py from cards/notes/deck_consolidation_cutlist_v0.3.csv + DECK_CONSOLIDATION_REVIEW_v0.3.xlsx; js/decks_v03.js = runtime layer): Class (Fighter / Caster / Hybrid) → Level → character card (Style: gives the class card + base stats) → picks from the whole Class deck. Fighter 66, Caster 84 (33 spells), Hybrid 66; old IDs kept. 46 NEW cards (52 deck rows) have text-only faces in img/cards/<id>.jpg (+ full/) — overwrite the files to drop in art. 11 NEW cards map onto existing mechanics; the rest are text only (play / cast by hand). Saved characters migrate once (cut cards swapped, merged cards renamed; recorded in character.v03; lobby toast).
- **Tray groups**: Equipment, Abilities, Power-ups and Spells are separate groups with space between them and the type name centred above; cards in a group overlap slightly like the mockup.
- **Greying**: Equipment and Abilities are never greyed. Spells grey only when they can't be used now (all usable at the start of your turn; Smites count). Power-ups grey unless usable now; reaction Power-ups (Evasion, Intercept, …) stay solid while you have a play left. Each Power-up has one timing from its text — Before attack / After attack / Anytime (app.js puTiming, CONFIG.puTiming overrides) — shown as a label in the popup. List: shared/adventures-inc/cards/notes/powerup_timings_v1.11.1.csv.
- **Tints**: blue Equipment, green Abilities, amber Power-ups, purple Spells — tray groups, card edges, popups.
- Tests: tests/e2e_v1111.py (run after the v1.11 section of tests/e2e.py). Older checks build characters from the pre-v0.3 Style decks through a test-only switch (localStorage adventuresInc.legacyPool = 1); the v1.11.1 checks use the real creator.

## What's new in v1.11.0
User notes of 2026-10-27 (Thursday list) plus the new game-screen mockup (pptx_in/in.pptx). NPC stats stay at v1.9 (no build_data.py run).
- **Game screen**: the map fills the top-left; the right column holds the **Game Log** (short one-line messages, "Full log" toggle), the **Initiative Tracker** (names only; blue = current turn; bold = the viewer's own characters), the turn panel (target / roll) and the unit details; a rounded **card tray** across the bottom holds the Character Card, Equipment, Abilities, Power-ups (face-down deck + drawn cards) and, for Casters/Hybrids, Spells. Fighter (Warrior, Archer, Assassin): Name/Notes/Attack/Dash/End turn at the left of the tray. Caster (Wizard, Druid) and Hybrid (Paladin, Ranger): that panel floats over the top-left of the map. The DM view gets a tray of NPC cards; click the NPC whose turn it is (Human DM) for its Attack / Dash / Blink / abilities.
- **Card popups**: click a pile for a large, scrollable view; cards that can't be activated now are greyed (and the pile is greyed in the tray); activatable abilities have their button there; weapons/spells have "Select for Attack".
- **Piles spread** when they hold few cards (2 L1 Equipment side by side) and fan tighter as they grow; the tray shrinks its cards to fit the screen.
- **Attack after select**: pick a weapon (Equipment, or the Character Card for a Basic Attack; Casters have none) or a Spell; it rises; then Attack. Weapons stay selected between turns; a cast spell drops back and flips face down. Roll results are bold and larger in the Game Log. Dash is unchanged.
- **Name** (editable, max 50, centred, bold) and **Notes** (pops out in the centre of the screen) per character.
- **Battle Axe**: flat +1 Damage on every hit, Critical or not (Warrior deck v0.3.3; images refreshed).
- **Power-up repeats** in the builder: up to 2 / 3 / 4 copies of one card at Level 1 / 2 / 3 (CONFIG.powerupCopies); deck size unchanged.
- **Staging**: up to 6 characters (CONFIG.maxHeroes).
- **Per-map grid**: CONFIG.mapGrids[id].hexRadius; the 16 large outdoor/city maps use 11 px (~100 x 65 spaces) and draw their own grid; start spaces are converted by pixel. Table: shared/adventures-inc/Adventure_Inc_Maps.xlsx.
- **NPC sizes** (npc_sizes.csv = NPC sheet v0.5.3 Size column) and **portrait tokens** (img/tokens/npc/<card>.png, built by tools/npc_tokens.py: Broheem's portraits from assets/tokens/npc/ when present, else a circular crop of the card art) with a number badge.
- **Token sizes**: Small/Medium 1 hex; Large 1 hex drawn 25% bigger; Giant 7 hexes (centre + 6): adjacent/attackable from any of them, range from the nearest, moves by its centre with all 7 free, spawns must fit, an area touching any of its hexes hits it once (OPEN defaults until Malcom rules).
- Tests: tests/e2e_v111.py (run at the end of tests/e2e.py). Legacy checks roll directly through a test-only switch (localStorage adventuresInc.autoArm = 1); the v1.11 checks turn it off and use select-then-Attack.

## What's new in v1.10.3
- Card art: Angela's hex-wording re-renders (Assassin v0.2.3, Archer v0.2.4, Wizard v0.1.7, Druid v0.1.4, Paladin v0.1.4, Ranger v0.1.4, NPC v0.5.2; Warrior unchanged) copied in with the new `tools/refresh_card_images.py` (IMAGES ONLY: js/data.js and the NPC stats stay at v1.9). Cache-busting `?v=1.10.3`.
- The 7 Wizard L2/L3 card texts in js/cards_patch.js follow wizard_deck.xlsx v0.1.7 (hex area sizes: Burst 1 = 7, Burst 2 = 19, 6 around you).
- Rulings checked (Malcom 2026-10-21), no engine change needed: the caster is never hit by their own area spell (allies are); save spells are not Spell Attacks (no Ember Wand / Crystal Staff / Evocation / Overchannel / Spell Power / Focus), and only Skill (incl. Keen Mind) raises the save DC. e2e checks added.

## What's new in v1.10.2 (Wizard L2/L3 spells, user-approved 2026-10-21)
- Source: adventure/wizard_L2L3_spells_final_for_john.md + rules/LOCKED.md; card text and art from Angela's wizard_deck.xlsx DRAFT v0.1.5 (cards/out/wizard/).
- Upgrades keep their IDs: WIZ-SPL-14 **Fireball II** (Range 7, Burst 1, save, 2/1 Damage, hits allies, no once-per-fight), -15 **Frost Nova II** (enemies next to you, save, 2/1 Damage, fail = -1 Attack until the end of its next turn, then move 1), -18 **Chain Lightning II** (Range 8, up to 3 enemies, each within 2 of the last, a save each, 2/1 Damage, enemies only; the player clicks the links), -20 **Disintegrate II** (Range 8).
- New: WIZ-SPL-21 **Lightning Bolt** (L2, Line 7 from you, save, 2/1, hits allies), -22 **Fire Bolt II** (L2, Spell Attack Range 7, 2 Damage), -23 **Ice Storm** (L3, Range 8, Burst 2, save, 2/1, fail = -1 Attack, hits allies, once per fight).
- Builder pools: 13 / 19 / 23 Wizard spells at L1 / L2 / L3 (picks still 2/3/4). Range 7-8 is printed on the card (`ownRange` in effects.js), so the Range 5 rule leaves it alone; range boosts still stop at 9 and the Longbow (10) stays the longest.
- Hex map: Burst 1 = 7 hexes, Burst 2 = 19, "around you" = the 6 neighbours (the cards say 9 / 25 / 8 for a square grid).
- Not changed (OPEN for the user): the Fire / Lightning Scrolls still cast the OLD Fireball / Chain Lightning (kept as scroll-only WIZ-SPL-14L / -18L); the Wizard power-up pool stays 12; Far Caster / Spell Range +3 still add to the 7-8 ranges (capped at 9, Q76).
- Card data is a patch (js/cards_patch.js) on top of the generated js/data.js, and images come from tools/wizard_v1102_cards.py, so tools/build_data.py was NOT re-run (it would pull in the unapproved v0.5 NPC stats). NPC data stays v1.9.

## What's new in v1.10 (the user's final notes before the multiplayer rebuild)
- **Range rule (user).** Every ranged weapon attack and spell attack has Range 5 by default (heroes and NPCs, thrown weapons and ranged power-ups). The Longbow gives +5, for exactly 10. It is the longest range in the game; everything else is capped at 9. See `CONFIG.range`. The only clamp: Longbow + ARC-ABL-09 + Aimed Shot (14 → 10). Card texts are not edited. The conflicts for Angela are in `RANGE_CARD_CONFLICTS_v1.10.md`. Change Log row in Core Stats.
- **NPC scaling (user).** A Level 1 NPC gets a flat +1 to its attack rolls when the party level (the highest hero level) is 2 or 3. It is not +1 per level. It shows as "+1 scaled" on the stat block and "+ 1 (scaled)" in the attack log. See `CONFIG.npcScaling`. Change Log row in Core Stats.
- **EP budget (user, 2026-10-21).** Budget = PCs × (Level + 2), replacing the locked + 1. It is used by the DM setup meter, the waiting room and the random encounter builder. Change Log row in Core Stats.
- **Point of view.** A view selector in the top bar: "Follow the turn" (hot-seat: it follows the player whose turn it is; the DM view on Human-DM NPC turns), "DM view", or pin one hero. The view is per device (`store.settings.view`), never in the game state, so it carries over to multiplayer.
  - The DM view is the same as v1.9.
  - The hero view shows only that hero's panel, larger, plus a public enemy list (Life, Toughness, conditions). It hides monster stat cards and abilities, the DM's Legendary Action options, and other heroes' cards and hands. Other heroes' Life stays visible.
- **Initiative tracker** in its own bar under the top bar, in both views. The current creature is highlighted blue, and the viewer's own characters are bold.
- **Card overlay.** Click Equip / Abilities / Spells / Deck / Discard / Hand on a hero panel (or an NPC stat block in the DM view) to get a big overlay with arrow keys, ‹ › buttons, a thumbnails strip, and Esc to close. The deck is shown A–Z, so the draw order stays secret.
- **Full DM control (Human DM).** Click a green hex or drag to move an NPC; click a hero token to pick the target; choose the attack, ability, spell, Dash or Legendary Action; place Teleport/Move/Orders hexes. Undo works for all of it. The DM gets no cards. Auto DM still works.
- Card art: rebuilt from Angela's re-render (larger, bolder text). All 406 `img/cards/*.jpg` were refreshed by `tools/build_data.py`. `js/data.js` was kept at v1.9: the rebuild would also have pulled in the v0.5 NPC placeholder stats from the shared sheet, which are not approved.
- OPEN: Bloodied Call placement and pushes are still automatic. NPC area attacks are placed by choosing the target. Undoing a Legendary Action means undoing the end of the turn.

## What's new in v1.9 (from the user's playtest notes)
- **Weapon Training (and other passive cards).** The attack roll already included them; the character sheet, the ⚔ chip on the hero panel and the "Attack 1 +1" label showed only the base Attack. These now show the full total with a breakdown (Base Attack, weapon, Weapon Training, …). Riposte now uses the hero's best melee weapon.
- **Misty Step and other reaction moves.** A human player gets highlighted hexes and drags or clicks one ("Pick for me" auto-places). Computer-played heroes still auto-place (`CONFIG.spells.reactionMoveAuto: 'npcOnly'`).
- **Slower NPC turns.** `CONFIG.anim`: red flash 1.8 s, miss wobble 1.6 s, NPC tokens walk hex by hex (340 ms per hex at Normal pace), Auto DM beats ×1.5.
- **Stat growth.** +1 Life, +1 Attack, +1 Skill per level above 1 (`CONFIG.levelGrowth`), shown on the character sheet.
- **Extra attacks / actions per turn** (`CONFIG.turnActions`). Fighters 1/2/3 attacks. Hybrids L2 2 weapon attacks OR 1 spell, L3 2 weapon attacks OR weapon + spell. Full casters L1 one spell, L2 one L1 spell (+ a weapon attack, if they had a weapon card) or one L2 spell, L3 two spells of different levels (no cantrips since v1.13). The dock shows what is still left this turn. Undo restores it. Auto-play follows the same limits.
- **Minimum 1 Damage on every hit** (`CONFIG.minHitDamage`). Unbreakable now reduces a 3+ hit to 1 (it used to cancel it to 0, which is why the Troll Chieftain took no damage). Unyielding no longer saves at 1 Life. Plate Armor, hero damage reduction and DM adjustments stop at 1.
- **Area spells (rulebook §16, provisional, `CONFIG.areaSpells`).** Fireball, Sunbeam, Insect Plague, Conjure Volley and Grasping Vines: a human caster places the area (highlighted, then Confirm, "Place for me" or Cancel; cancelling costs nothing). Each creature inside, allies included, rolls 1d6 + Resilience vs DC 3 + caster Skill. A save takes half Damage rounded down (can be 0). A failed save takes full Damage plus the effects. Every roll is logged. Auto-play places the area on the most enemies and keeps allies out.

### v1.9 OPEN
- NPC "no damage" attacks (effect-only) still deal 0. Kite Shield Block and other "cancel the hit" cards still turn a hit into no Damage. "Stay at 1 Life" saves (reaction drop, World Tree) are unchanged.
- Plate Armor no longer helps against 1-Damage hits.
- Area spells hit allies (`hitsAllies: true`). Terrain spells (Spike Growth, Entangle, Wall of Thorns) do not use saves. Conjure Volley's area Damage = Base Attack + weapon Damage (placeholder). A successful save against an effect-only area spell means no effect.
- A power-up that "replaces your attack" replaces one of the attacks.
- Game data still has Troll Chieftain v0.4 (Multiattack 2, Menace 1, Unbreakable 3). The stats workbook's v0.5 row says Multiattack 3, no Menace, Unbreakable 1. This has not been synced.

## What's new in v1.8
- **20 new NPCs (NPC-12..31, Level 2 and Level 3)** from `adventure/npc_deck.xlsx` v0.4 (rerun `python3 tools/build_data.py`):
  - Every attack is a button or an Auto DM choice: melee/ranged/spell, area (burst, engaged, target+radius, chain), Recharge (d6 at the start of its turn), Uses-per-battle, Multiattack, Poison, Push, Drain, no-Damage attacks.
  - Abilities: Menace, Unbreakable, Hardened, Regenerate (stopped for a turn by a Critical or fire), Bloodied (e.g. Elder Treant calls Woodland Creatures), Unstoppable, Unyielding, Pack Hunter, Cheap Shot, Takedown, Riposte, Predator, Fog Cloud, Warchief aura, Blink, Flies.
  - **Legendary Actions:** offered at the end of every hero's turn. Shared pool: 1 per round for 1–2 heroes, 2 for 3+ (`CONFIG.legendary`). At most 1 damaging LA per round. Auto DM uses them itself; the Human DM gets a prompt (LA buttons + Skip).
  - **Tactics:** Charger (moves in and melees) and Skirmisher (shoots from range, steps away when Engaged, does not step away twice in a row).
  - **DM picker:** Level 1/2/3 tabs, Level / Role / Tactic / ⚡LA badges, EP priced with Malcom's rule (a lower-level NPC costs +1 EP per level below the party), warnings (above the party level, encounter-level rule, solo hero, two Level 3 elites). New random pools: Any Level 1/2/3 creature, Any creature up to the party level (priced).
- **Healing (user rule): no healing without a card, spell or ability.** Every heal is logged with its source ("heals 2 (4/5) — source: Second Wind (ASN-PWR-10)"). A life audit flags any unexplained Life increase with "⚠ Life audit" in the log (none found in testing).
- **Critical = +1 Damage** for heroes and NPCs (user-approved, `CONFIG.combat.critBonusDamage`). It stacks with Brutal and with hero cards that add crit Damage (OPEN). Dirty Blade adds Poison only.
- **Dying (heroes only, user rule, `CONFIG.dying`):** at 0 Life a hero is Down (badge "Down: 2 rounds / 1 of 3 hits"). Any heal brings them back with that much Life. 3 rounds without a heal, or 3 enemy hits (a Critical counts as 1), kills them: dead heroes leave the map. Defeat when every hero is dead or Down. The Auto DM attacks Down heroes only when no standing hero can be reached (OPEN).
- **Dash (user rule):** an NPC with no hero in reach of any attack Dashes at 2 × Speed (Auto DM); the Human DM has a 🏃 Dash button.
- **Card browser:** strip cards are about 380 px wide (as tall as the window allows); the close-up uses the full height.
- **Maps:** all 30 Basic maps (`img/maps`, `js/maps.js`, built by `tools/build_maps.py`), grouped by environment in the dropdown, each with hero and monster start areas. The 3 old maps stay. No walls yet.

## v1.7
- **Attack animation and pacing:**
  - Every attack (hero or monster) is animated. Melee is a short lunge plus a slash at the target. Ranged attacks fire an arrow and spells a fireball, travelling the real distance.
  - **Red flash only when the target really takes Damage**, for about 1 second. A miss shows a small "Miss" puff. A hit for 0 Damage gets no red.
  - Auto DM and NPC-hero actions are paced so each one is readable. Change the speed in **⚙ Settings**:
    - Slow 1.9 s, Normal 1.35 s, Fast 0.65 s per action (`CONFIG.pace`).
    - Each action also waits for the narrator's line, up to `CONFIG.narrator.maxWaitMs` (6 s).
  - Undo still works: it also stops the narrator and clears the effects.
- **NPC second (ranged) attack:**
  - Read from David's `adventure/npc_deck.xlsx` (v0.1.3+), columns *Ranged Attack Name / Type / Range / Modifier*. The sheet always wins over the OPEN placeholder `CONFIG.npcRangedDraft`.
  - Now: Goblin Short Bow R3, Hob-Goblin Javelins R3, Bandit Sling R4 (−1), Soldier/Mercenary Crossbow R4, Troll Thrown Rock R2 (−1). The Beast, Woodland Creature and Birds of Prey have none. Casters keep their Spell Attacks.
  - Auto DM: melee if adjacent / Engaged, otherwise ranged if in range. A Goblin 3 spaces away stays put and shoots.
  - Close Quarters (−1) applies to a ranged NPC attack while Engaged (`CONFIG.npc.rangedCloseQuarters`). NPC thrown weapons need no pickup.
  - Human DM gets both buttons (⚔ melee and 🏹 ranged); a button refuses an out-of-range target with a reason.
- **Narrator ("a cool old storyteller"):**
  - Speaks every attack result, plus conditions (−1 Attack, poisoned, held, knocked back), Down, victory and defeat. Every line is also shown as an on-screen caption.
  - Excited for hero successes and monster failures; serious and disappointed for monster successes and hero failures. Each case has a pool of several phrasings plus its own rate, pitch and volume (`js/narrator.js`).
  - Lines queue and never overlap.
  - Uses the browser's `speechSynthesis` and picks the most narrator-like male English voice (Daniel, Google UK English Male, Microsoft George/Guy/Ryan; on Linux the espeak-ng "English (Great Britain)+Mr_Serious" voice).
  - ⚙ Settings has: Narrator on/off, a voice picker, volume, and "Test the narrator".
  - **On the box:** Chrome on Linux only lists voices when it is started with `--enable-speech-dispatcher`. speech-dispatcher + espeak-ng are installed. The box has no sound card, so `~/.config/speech-dispatcher/speechd.conf` sends the audio to libao's null driver: speech is generated but cannot be heard on the box itself.
- **Pinned is removed from the game (user decision, 2026-10-18; `CONFIG.pinned = false`):**
  - Movement is blocked only by creatures in the way. A surrounded hero moves its full Speed through any empty hex.
  - Malcom's Pin-free decks (Archer v0.2.2, Wizard v0.1.3, Druid v0.1.2, Ranger v0.1.2) turn the old Pins into "−1 Attack until the end of its next turn" (new keyword `weakenT`, no stacking; Cleansing Rain removes it) or a push.
  - Renames: Crippling Shot, Staggering Shot, Driving Volley, Driving Shot. Saved characters store card IDs, so heroes holding renamed cards load unchanged.
  - Beast **Pounce** (David v0.1.3, OPEN): a hit gives the target −1 Attack until the end of its next turn.

## v1.6
- **Active hero box:** keeps the yellow edge and now has a blue tinge across the whole box.
- **Double move (Dash) — USER-APPROVED rule (2026-10-17), `CONFIG.dash = { enabled, multiplier: 2, userApproved: true }`:**
  - Use it on your turn, before you attack. You give up your attack and can move up to 2 × Speed.
  - After a Dash: no attack, no spell, and nothing that makes or replaces an attack (Extra Attack, attack items and similar). Other power-ups, Lay on Hands and reactions are still allowed, as the rulebook says. Speed is doubled after other modifiers (Slow first, then × 2).
  - Pin and Speed 0 still apply (2 × 0 = 0). The button is disabled and shows the reason.
  - NPC heroes Dash when no enemy is in reach this turn.
- **Undo (Ctrl+Z / Cmd+Z, or the ↶ Undo button in the top bar):**
  - The full game state is saved before every user action: moves, attack rolls, damage, card plays, spells, smites, activations, manual Life, DM actions and End turn. Undo restores it, dice rolls included.
  - It never goes back past the start of the battle (`CONFIG.undoLimit` = 150 steps).
  - Computer turns (Auto DM monsters, NPC heroes) are never snapshots. One undo after End turn rewinds through all of them to your last action.
  - Undo is unavailable while the computer is mid-action or a pop-up is open.
- **Playtest bug: "my Assassin was surrounded by a Beast and Goblins and couldn't move."**
  - Cause: the Beast's **Pounce**. Every Beast hit Pins the target (Speed 0) until the end of its next turn, and a Beast standing next to you re-Pins on every hit. The site applied it silently. The drag just did nothing, with no message.
  - Being surrounded was not the cause: a surrounded, un-Pinned hero can always leave through any empty neighbouring hex, and the tests check every exit.
  - Pin is kept, but it is now very visible:
    - the hero gets a "⚓ Pinned: can't move until end of your next turn" badge;
    - the log names who Pinned whom;
    - the dock shows "🚫 Can't move: <reason>";
    - a refused drag shows a reason toast;
    - Dash shows "2 × 0 = 0".
  - Any time movement is blocked, a reason is shown: Pinned, Speed 0, not your turn, movement used, or no free hex.
- **Hero list:** all player characters are in one vertical list on the left.
  - Each hero is collapsed to its top line: name, class, Life and status badges.
  - The active hero is expanded. Click any hero's header to expand or collapse it.
- **Card browser:** "🔍 Browse cards" in the hand header opens a large, scrollable strip of the active hero's power-ups and spells.
  - Scroll with ‹ › or the arrow keys.
  - Click a card for a full-size close-up. `tools/build_data.py` now also writes 750×1050 images to `img/cards/full/`.
  - Gold-edged cards can be played or cast right from the strip.
- **Ranged attacks come from Equipment only (user lock, 2026-10-17).** Malcom's new cards are in the decks: Warrior v0.3.1 **WAR-EQP-11 Javelins** and Paladin v0.1.2 **PAL-EQP-11 Sun-Blessed Javelins**.
  - Ranged, Range 3, one-handed. You carry 2, and each throw uses one.
  - A thrown Javelin lands in the target's space, hit or miss, and is drawn on the map. Move into or next to that space to pick it up; the log counts how many you carry.
  - With both thrown, the weapon list shows "all thrown, pick one up first".
  - Close Quarters applies while you are Engaged. Smites never apply to a throw (they need a melee hit).
  - Undo also takes back a throw.
  - The two cards use the text-card fallback until Angela renders their PNGs. Rerun `tools/build_data.py` after that.
- Non-caster class cards already had only the melee Basic Attack, so nothing else changed.

## v1.5: Character Catalog, Staging Area, all 7 classes
**Playtest bug: "I made an Assassin, hit Finish, and it wasn't on the main page."**
- *Cause:* the page you had open was still the v1.3 waiting room (the server log shows that browser last loaded `app.js` before the v1.4 roster was written). That screen only showed new characters inside a small "Your characters" drop-down, filtered by player name. They didn't appear as a tile until you took a seat, and seats were capped at 3. So the save worked, but the character looked like it had vanished. Browsers also keep old JS/CSS in their cache.
- *Fix:*
  - The new **Character Catalog** always shows every saved character. The one you just saved is highlighted, with a toast: "X added to the Character Catalog."
  - `index.html` now loads every file with `?v=1.5.0` (cache-busting), so a normal reload picks up new versions. Bump that number on each release.
- *Casters and hybrids greyed out:* `CONFIG.playableTypes` was Fighter-only and their decks had no art. Both are fixed.
- *Warrior:* we could not reproduce a Warrior that couldn't be finished. A script created every Level 1 Warrior/Assassin/Archer combination and none was blocked by the stat cap. The builder flow for all 7 classes is now in the test. If it happens again, note which step's **Next** stays grey and what the red message says.

**Lobby = three panels:**
- **Character Catalog:** every saved character (any player name, including legacy ones such as Gorham).
  - Each tile has **✎ Edit** (opens the builder prefilled and saves in place) and **🗑 Delete** (asks to confirm).
  - A **＋ Create character** tile. New characters land here.
- **Staging Area:**
  - **Drag** a catalog tile in, or press **Stage →**.
  - Drag a staged hero back to the catalog, or press **✕**, to unstage.
  - Each staged hero has **🎮 Run by me / 🤖 NPC**.
  - Staging is saved in this browser, so it survives a reload.
- **DM panel:** map, Random vs DM's encounter, monster pool, DM setup, Auto DM / Human DM, and the single **⚔ Join table** button. It brings in every staged hero plus the DM. EP budget = staged heroes × (highest Level + 2; user decision 2026-10-21, was + 1).
- The old Ready, "Everyone to the table" and "Join the table" lobby buttons are gone. (The sign-in page still uses "Join the table" to pick your player name.)

**Wizard, Druid, Paladin, Ranger are playable:**
- **Builder:** casters and hybrids get a **Spells** step. Picks per level follow Malcom's numbers in `CONFIG.picks`: caster L1 1 Equipment / 1 Ability / 2 Spells / 6 power-ups; hybrid L1 2 / 2 / 1 / 8.
- **Card art:** Angela rendered all 60 caster/hybrid power-ups. After re-running `tools/build_data.py`, all 7 decks are complete, with real PNGs and no text cards.
  - The **text-card fallback** stays in `build_data.py`. If a PNG is ever missing, it draws a plain parchment card from the spreadsheet text, footed "text card (art pending)". Dropping in the PNG and re-running replaces it.
- **At the table:**
  - **Spell bar:** click a spell to cast it.
    - Greyed-out spells show why on hover: face down, once per fight, out of range, action used, and so on.
    - Cast spells flip face down and flip back up at the start of your next turn. "Once per fight" spells stay down.
    - Smites/Strikes appear as **⚡ … on this hit** right after a hit.
    - Reaction spells fire by themselves on their trigger: Shield, Misty Step, Healing Word, Zephyr Step, Vine Snare and similar.
  - **Other features:**
    - Casters have no cantrips or basic attack (v1.13): they attack with spells.
    - The Paladin gets **🙏 Lay on Hands**.
    - **Druid Wolf / Ranger Hawk** companions get tokens of their own.
    - Overgrowth, Thorns, Fog and Snares are drawn on the map.
- **NPC heroes:** casters/hybrids pick spells by a simple score: damage vs reachable enemies, heals when someone is hurt, buffs early. They smite on hits, use Lay on Hands when hurt, and move companions.

**Caster/hybrid readings: all OPEN and placeholders in `CONFIG.spells`, waiting for Malcom/the user:**
- Casting a spell **uses your action** (instead of your attack), and only **one spell per turn**. Mana Potion, Mana Surge and Spellblade give one more.
- **Spell Check** = d6 + Skill (+ bonuses) ≥ 3 + target Resilience.
- A ranged Spell Attack while Engaged: Close Quarters −1 (`CONFIG.spells.spellCloseQuarters`).
- Hybrids use the Fighter Basic Attack (there are no cantrips any more).
- **Smite/Strike:**
  - One per hit, free.
  - Divine Smite and the other smites need a *melee* hit; Strikes need a *weapon* hit.
- "Choose a space" spells are centred on a chosen creature. **Wall of Thorns** is a straight row of 5.
- Overgrowth/Thorns slow and hurt **enemies only** (Q31). Fliers ignore them.
- Reaction moves (Misty Step, Zephyr Step, Blink Reflex, Sidestep) go to the safest space automatically.
- **Companions:**
  - The Druid Wolf attacks instead of the Druid. The Hawk never attacks.
  - The Auto DM can attack companions (Q29).
- **Paladin:** Challenge gives −2 Attack against other heroes. Aura radius comes from the card ("Aura 1/2"). Oath of Devotion boosts every heal the Paladin gives.
- **Partial:**
  - Tracker / Scout Ahead pre-battle moves.
  - Focus applies to attacks only.
  - Pass without Trace = Hidden.

## v1.4: one person, many heroes
- **Waiting room = hero roster.** It lists **every character saved in this browser** (any player name, including ones made by older versions of the site, such as Gorham) plus **+ Create new character**. There is no cap on how many you make or bring.
- **Each hero has two toggles:**
  - **Ready to join / ✔ Ready.** Click again to un-ready. The right-hand panel lists everyone who is ready.
  - **🎮 Run by me** (you play its turns, the default) or **🤖 NPC** (the computer plays it). The choice is saved with the character.
- **⚔ Everyone to the table** is enabled once at least one hero is ready. It starts the table with **every ready hero plus the DM** (Auto DM / Human DM, random or DM's encounter as before). Heroes that aren't ready stay saved and stay home.
- **EP budget = number of ready heroes × (highest Level + 2; user decision 2026-10-21, was + 1)**, both in the waiting room and in DM setup. Tested with parties of 1, 4 and 6.
- **At the table:**
  - Initiative is unchanged (LOCKED 1d6 + Speed for everyone). The top bar shows whose turn it is: **🎮 "X's turn — your move"**, **🤖 "X (NPC hero) is acting"**, or **🐉** for a monster. NPC heroes are marked 🤖 in the turn order.
  - **Run-by-me heroes are hot-seat:** you play each of their turns on this device.
  - **NPC heroes act by themselves.** Each hero panel has a **🎮 Me / 🤖 NPC** button to switch mid-battle. Switching a hero to NPC on its own turn hands that turn to the computer; switching back to 🎮 Me takes effect on its next turn.
  - With more than 4 heroes, inactive hero panels hide their card rows to save space.
- **NPC hero AI (simple placeholder, OPEN; see `CONFIG.heroAI`):**
  - **Targets:** an enemy on 1 Life first, then the lowest Life, then Off Guard (or its Quarry), then the nearest.
  - **Movement:** melee heroes move next to the target, staying within Speed. Heroes with a ranged weapon move to a hex in range that isn't next to a monster (no Close Quarters), and step away after attacking if they are Engaged. Movement, Range and Engaged rules are enforced exactly as for you.
  - **Attacking:** the best-Attack weapon that reaches.
  - **Power-ups:** attack and buff power-ups when an enemy is in reach. Heals only when missing 2+ Life, Rally only for a hurt adjacent ally, Speed cards only when nothing is reachable, and Hidden/Taunt only in sensible spots. Before-roll cards are always played. "d6 counts as 6" and Feint are used only on a miss. On-hit and on-Critical cards are played on a hit.
  - **Prompts:** reactions offered to an NPC hero (Smoke Bomb, Dodge, Evasion, Endurance, Riposte, Tumble, Quick Reflexes…) are always accepted. Choices pick the weakest, then nearest, enemy. Free moves step away from monsters.

## v1.3: David's NPC cards
- **Source.** `tools/build_data.py` reads `adventure/npc_deck.xlsx` (NPC Deck tab, v0.1.2) and `cards/out/npc/NPC-##.png`. Each NPC's attack comes from the card's *Attack Type* column (Melee, or Spell Attack with Range N). Its ability comes from the *Ability* column and is matched by name to `NPC_ABILITIES` in `js/effects.js`.
- **Stats.** EP, QTY and the six stats are checked against the Core Stats sheet. Where they disagree, the NPC deck wins and the difference is listed in `NPC_META.diffs` (shown in DM setup). Today there are **no differences**.
- **Card images.** The 11 NPC cards appear on the DM setup tiles (click to zoom), in the DM area at the table (click to zoom), and on creature tokens: hover shows the card, click zooms it. The exception is when a hero is aiming: clicking a creature then picks it as the target, and clicking it again zooms.
- **Badges** in the DM area: Spell R3, Brutal, Pounce, Dirty Blade, Regenerate, Blink (and "Blink used"), Flies, Forest-born (greyed: no terrain yet), Engaged.

| NPC | On the site |
|---|---|
| Goblin | Rusty Blade, melee. No ability. |
| Hob-Goblin | Spiked Club, melee. **Brutal**: a Critical (d6 6 that hits) deals 2 Damage. |
| Goblin Mage | **Firebolt**: Spell Attack, Range 3, Close Quarters −1 while Engaged. |
| Woodland Creature | Bite and Claw, melee. **Forest-born**: shown, but no effect (there is no Overgrowth or Thorns terrain on the site yet). |
| Beast | Maul, melee. **Pounce**: every hit Pins the target (Speed 0 until the end of its next turn). |
| Bandit | Short Blade, melee. **Dirty Blade**: a Critical Poisons the target 2. |
| Soldier/Mercenary | Spear, melee. No ability. |
| Mage | **Arcane Bolt**: Spell Attack, Range 3, Close Quarters −1. **Blink**: once per fight, at the start of its turn, if Engaged, Teleport 3 to an empty space. Auto DM uses it to escape melee. Human DM gets a ✨ Blink button and drags the token to the purple hexes. |
| Elemental Spirit | **Elemental Bolt**: Spell Attack, Range 3, Close Quarters −1. **Flies**: moves through other creatures. |
| Troll | Crushing Fist, melee. **Regenerate**: at the start of its turn (after poison), if at 1+ Life, heals 1, never above 5 and never from 0. |
| Birds of Prey | Talons, melee. **Flies**. |

- **Auto DM targeting** (Malcom placeholder): the nearest hero it can reach and attack this turn. Ties go to the lowest Life, then the lowest Toughness, then random. Taunt still wins, and Hidden heroes can't be targeted.
- **Auto DM casters** move to a hex in Range that isn't next to any hero (so no Close Quarters), as far from the heroes as possible, then cast. Moving away is free.
- **Human DM.** The attack button names the card's attack (e.g. "🔥 Firebolt (Range 3)"). The target list shows Range and adjacency, red hexes show the caster's range, and a Close Quarters warning appears when Engaged. There's a Blink button when it can be used. Brutal, Pounce, Dirty Blade and Regenerate apply automatically and are logged.
- **Hero cards vs Spell Attacks.** Melee-only hero cards (Dodge, Buckler Riposte, Tumble) don't trigger on Spell Attacks. Ranger's Cloak (−1 to ranged attacks against you while not Engaged) now works against NPC spells.

## v1.2: DM setup
- **DM setup screen.** Open it from the waiting room ("🐉 DM setup: pick creatures"), or from the table before Start Battle or after a battle.
  - **Creature roster.** The 11 Level 1 creatures come from the Core Stats sheet (`Level 1 NPCs` tab), generated by `tools/build_data.py`, so sheet edits flow in on the next build. Each tile shows EP, Life, Speed, Toughness, Attack, Resilience and Skill, with **+ / −** buttons capped at the creature's QTY.
  - **Typo fixes are display-only.** *Woodland Creature* and *Soldier/Mercenary* are fixed in a `display` field. The sheet itself is never modified, and its spelling is still shown under the name.
  - **Live EP meter**: spent vs budget (PCs × (Level + 2)). Going over budget turns the meter red and shows a warning, but it doesn't block, so the DM can build harder fights.
  - **Buttons**: **Random encounter** (the old auto-build, using the chosen pool) and **Clear**.
  - **Named saved encounters** (localStorage): **Save encounter**, then **Load** or **Delete**. If the sheet later shrinks a creature's QTY or drops a creature, loading trims the encounter and says so.
  - **Optional rename** per creature (e.g. "Grak the Troll"). The token keeps the type tag (TR1).
  - **Starting area**: East side (default), North edge, South edge, or Surround the heroes. At the table, in Setup, the DM can drag any creature to an exact hex before Start Battle.
- **Waiting room** has a *Random / DM's encounter* toggle with a summary of the DM's picks. Random mode works exactly as before.
- **Rematch** reuses the DM's encounter ("Rematch (same encounter)"). It works in Auto DM and Human DM.
- **Creature tokens**: a distinct colour and 2-letter tag per creature type (GB Goblin, HG Hob-Goblin, GM Goblin Mage, WC Woodland Creature, BE Beast, BA Bandit, SM Soldier/Mercenary, MG Mage, ES Elemental Spirit, TR Troll, BP Birds of Prey), plus a copy number. Set in `config.creatureTokens`. A new creature added to the sheet gets initials and a generated colour automatically. No new art.

## v1.1
- **Playable Styles: Warrior, Assassin, Archer.** Wizard, Druid, Paladin and Ranger show "coming soon". A Style becomes playable automatically when every card in its deck has art and its Type is listed in `config.playableTypes`. Caster and Hybrid need a spell row, which isn't built yet.
- **Data-driven decks.** `tools/build_data.py` picks up every `cards/<style>_deck.xlsx` together with `cards/out/<style>/*.png`.
- **Hex grid, snapped and enforced.** Tokens snap to the maps' printed hex grid: pointy-top, radius 40px on the 1920x1080 maps, odd rows shifted. On your turn, green hexes show where you can move and red hexes show your attack range (the outer ring is the range edge). Too-far moves and out-of-range targets are refused with a message. The **🔒 Rules: move & range** button in the top bar switches to **🔓 Free move ON**, which turns the rules off so you can drag anything anywhere.
- **Initiative (LOCKED).** Every PC and NPC rolls 1d6 + Speed. Highest goes first and the order holds every round. After the opening draw, the game pauses so cards like **Quick Reflexes** can be played before the order is fixed.
- **New keywords (rulebook §12):** Critical, Off Guard, Hidden, Poisoned N, plus Engaged, Range N, Speed, Close Quarters, Pinned and Stunned. Units show status badges.
- **Changed from v1:** Warrior attack power-ups (Shield Bash, Sweeping Strike, Charge, Hurl Weapon) now *replace* your normal attack (rulebook Q18 placeholder). Turn this off with `attackPowerups.warriorReplace`. Spear throw, Hurl Weapon and weapon pick-up are now automatic.

## Grid rules (Malcom, OPEN)
- Range is counted in map spaces (hexes). Every neighbouring hex is 1 space, so "diagonals count 1". Range N means within N spaces.
- Engaged = adjacent to an enemy. Speed = spaces moved per turn.
- Enemies block movement (Winged Boots let you pass). Allies can be passed through. You can't end on an occupied hex.
- Moving away from an adjacent enemy is a **free move**: there's no attack of opportunity and you are never locked in place by adjacency. It still uses normal movement (1 Speed per hex). You can leave through any empty neighbouring hex. Only Speed 0 (e.g. Held) stops you, and the site always says why. Pinned no longer exists (v1.7).
- Close Quarters: -1 Attack on a ranged attack while Engaged.

## Adding or updating a deck (e.g. the v0.2.1 wording patch)
1. Drop the new `cards/<style>_deck.xlsx` and re-rendered PNGs into `cards/out/<style>/` in the shared folder. Class card looks go in `<ID>b.png`, `<ID>c.png` and so on.
2. Run `python3 tools/build_data.py`. It rebuilds `js/data.js` and `img/cards/`. It is safe to re-run. Use `--stats` for a per-deck summary. Files named like `*_v0.2.xlsx` are ignored as old copies.
3. If card *names or rules* changed, update that deck's section in `js/effects.js`. Effects are keyed by card ID. A new keyword goes in `KEYWORDS` (effects.js) and gets an op/req in `js/keywords.js`. Wording-only changes need nothing; the site shows the card text and image straight from the sheet.
4. Run the test (below).

## Files
- `js/config.js`: every number and placeholder. That covers picks per Type+Level from `rules/website_numbers.md`, slots, draw/play, initiative, grid, keyword placeholders, maps and monster pools. OPEN items are marked.
- `js/data.js`: generated. Holds DECK_META (version, completeness), DECKS and MONSTERS_L1 (sheet `name`, `display` name, EP, QTY and stats; columns found by header).
- `js/effects.js`: keyword glossary, plus each card's effect grouped by deck (WARRIOR / ASSASSIN / ARCHER / WIZARD / DRUID / PALADIN / RANGER). Spells use a `spell: {kind, ...}` entry.
- `js/keywords.js`: the keyword engine (ops and requirement checks the cards use).
- `js/app.js`: screens and the game engine (hex math, movement, attacks, reactions, Auto DM).
- `tests/e2e.py`: headless Chrome test. It covers hero play (Warrior/Assassin/Archer, both DM modes), keyword cases, and DM setup (custom 1 Troll + 2 Bandits, rename, QTY cap, EP meter, save/clear/reload, placement, Auto + Human DM battles), NPC cards (card images, hover and zoom, badges, forced-dice checks of every NPC ability, and a 9-creature specials encounter in both DM modes), and the v1.5 lobby: all 7 classes built through the builder and shown in the catalog, edit, delete with confirm, drag-and-drop and Stage→ / ✕ staging, staging kept after a reload, Join with 1 / 4 / 7 staged, battles in both DM modes with spells, smites and strikes, a cast of every castable spell, and a check that the 4 new decks use real art with no text cards, plus v1.6: the blue tint, the hero list collapse/expand, a surrounded Assassin escaping through every empty hex, a forced Pounce Pin with its badge, log, reason and refused drag, Dash (2 × Speed, attacks/attack power-ups/spells blocked while other power-ups stay allowed, only before attacking, NPC Dash), Javelins (Range 3, 2 carried, landing, pickup, undo, Close Quarters, no Smite, real art), plus v1.7: attack animation (slash, projectile), red flash only on real Damage (not on a miss or a 0-Damage hit), NPC ranged choice in both DM modes (adjacent = melee, distance = ranged, Close Quarters, Human DM buttons), the narrator with a mocked speechSynthesis (4 mood cases, queue, voice pick, captions, conditions/Down/victory), settings, undo with animations, no Pinned condition, the Pin-free cards and renamed cards loading from a saved hero, Undo by button and Ctrl+Z (move, attack roll + damage, card play, manual Life, spell, End turn through Auto DM turns, stop at battle start), and the card browser (strip, scroll, full-size zoom, play from the strip). Run it with `/workspace/.pwvenv/bin/python tests/e2e.py http://127.0.0.1:8766/` against a spare server (`python3 -m http.server 8766`).
- `tests/e2e_v111.py`: the v1.11.0 checks (layout, popups, piles, tracker, Game Log, select-then-Attack, name/notes, Battle Axe, power-up repeats, 6 heroes, fine-grid map + Adventure_Inc_Maps.xlsx, NPC sizes, portraits, Large/Giant tokens). Runs at the end of tests/e2e.py, or alone: `/workspace/.pwvenv/bin/python tests/e2e_v111.py http://127.0.0.1:8766/`.
- `tools/npc_tokens.py`: builds the circular NPC portrait tokens in `img/tokens/npc/`.
- `screenshots/`: refreshed by the test.

## Automatic vs manual
**Assassin: all automatic.**
- Weapons: Twin Daggers (Critical +1 Damage), Rapier +1, Throwing Knives (range 3, can't be picked up).
- Gear: Leather Armor; Shadow Cloak (start Hidden); Boots; Winged Boots (move through enemies).
- Activated items (buttons): Poison Vial (once per fight on a melee hit → Poisoned 2), Invisibility Potion.
- Abilities: Shadow Blade, Quick Feet, Dagger Training, Dodge, Sneak Attack (once per round vs Off Guard/Hidden), Shadow Step (asks; once per fight), Fade, Alert (wins initiative ties vs enemies), Feint (button), Slip Away, Killing Edge.
- All 24 power-ups. Reactions such as Smoke Bomb, Evasion, Endurance, Exploit Opening and Quick Reflexes are offered as prompts.

**Archer: automatic.**
- Weapons: range, Close Quarters, Slow.
- Gear and abilities: Bracers, Barbed Arrows, Heartseeker, Sharpshooter, Steady Aim, Quarry (Critical 5+ vs your Quarry), Hobbling Shot (Pinned), Quick Draw, Fleet-Footed, Hardy, Deadeye, Eagle Eye +2 range.
- All power-ups (Volley, Aimed Shot, Ricochet, Pinning Shot and the rest).

**Archer: partial.**
- Ranger's Cloak: monsters have no ranged attacks yet.
- Light Step and the Disengage parts: moot because moving away is free.
- Eagle Eye ignoring cover/stealth: no cover rules yet.

**Warrior: manual (use token drag, Life +/- or the damage adjuster).** Warhammer push, Heavy Lift, Intercept, Bodyguard, Momentum, Steel Vambraces (no Skill checks), Iron Grip "can't be moved", Charge's straight-line requirement. Everything else is automatic.

## Placeholders / OPEN rules (not user-decided)
- **v1.8 OPEN:**
  - Brutal stacks with the Critical +1 (Hob-Goblin crit = 3 Damage). Hero cards that add crit Damage (Barbed Arrows, Steady Aim, Twin Daggers, Deep Cut, Potent Spells) also stack. `CONFIG.npc.brutalStacksWithCrit`.
  - Cheap Shot uses "the hero hasn't acted yet this round" as Off Guard.
  - The Auto DM attacks a Down hero only when no standing hero can be reached (`CONFIG.dying.autoDmTargetsDown = 'lastResort'`). Area attacks skip Down heroes (`CONFIG.npc.areaHitsDown`). A Down hero's space still can't be ended on.
  - Area attacks get no Close Quarters penalty. Legendary Action moves are auto-placed.
  - EP pricing (a lower-level NPC costs +1 EP per level below the party, `CONFIG.npcPricing`) and the random builder ignore Roles. Level 3 fights are often lost by 4 Level 3 NPC heroes: balance is untested.
  - Map start areas are guesses from the pictures; there are no walls or blocked hexes yet.
- Initiative tie-break: higher Speed, then PCs before NPCs, then random. Alert wins ties vs enemies.
- Moving away from an adjacent enemy is a free move (Malcom-confirmed placeholder).
- Close Quarters = -1 Attack (alternative: roll 2d6 and take the lower).
- Off Guard = an enemy that hasn't acted yet *this round*, every round (alternative: first round only).
- If every hero a monster could attack is Hidden, it makes no attack (no search roll).
- Cards that say "replaces your normal attack" replace it. Warrior attack power-ups follow suit (Q18).
- Thrown weapons land on the target's hex and are picked up automatically when you move next to or onto them.
- No reshuffle of the power-up discard during a battle. Reaction power-ups count toward plays per round.
- At 0 Life a character is out for the rest of the fight.
- Stat cap is enforced only at Level 1. Bonuses stack.
- Warrior L3 takes all 20 power-ups (the deck has exactly 20). Assassin and Archer have 24 to choose from.
- **Hero roster (user decision, 2026-10-17):** there is no party cap (`CONFIG.maxHeroes: null`). OPEN: the NPC hero tactics in `CONFIG.heroAI` are a placeholder.
- **NPC card readings (OPEN, in `CONFIG.npc`)** follow Malcom's working rulings, which are all awaiting the user's lock:
  - Critical = d6 shows 6 and hits.
  - Spell Attacks: Range 3 by hex distance, with **no line of sight** (no walls on the site).
  - Regenerate runs **after** a poison tick (Mattrim's Q2). It doesn't heal at full Life and never revives.
  - Blink: the Mage **still moves and attacks normally** afterwards. Blink must come before it moves or attacks, and only when it is Engaged.
  - Flies passes through creatures, but **Warrior Hold the Line still stops it**.
  - Auto DM casters keep their distance (the Auto DM's tactic, not a rule).
  - Forest-born does nothing until there's terrain.
  - NPC Resilience and Skill do nothing (rulebook Q1/Q23).
  - Troll QTY 4 is kept as in the sheet (still an open question).
- DM setup: going over the EP budget is allowed, with a warning only. The starting areas (East/North/South/Surround) are placeholders in `config.monsterAreas`.
- Random encounters are auto-built from the chosen pool within the EP budget (PCs x (Level + 2)), randomly within each creature's QTY.

## Known gaps
- No walls or cover. There's no line of sight. Overgrowth/Thorns exist only when a spell creates them.
- Battle state isn't saved across a page refresh (characters are kept).
- No DM card deck. Terrain is spell-made only (no map walls or line of sight).
- Hot-seat on one device only. The player "account" is just a name in this browser; anyone can stage, edit or delete any saved hero.
- NPC heroes don't coordinate: no body-blocking or protecting the caster. They don't plan Hidden/Assassinate combos, and they never use Warrior Charge's straight-line or other manual cards.

## Online tables (multiplayer, M1 + M2 — local only, not deployed)

The DM's browser runs the rules; players' browsers show the DM's game (hero view) and send their actions to the DM.
Hot-seat play is unchanged: `js/net.js` stays inactive unless the site is served by the room server.

* **Try it locally:** `sh tools/mp_build.sh` then `cd worker && npx wrangler dev --port 8787 --ip 127.0.0.1`, open
  http://127.0.0.1:8787/ → sign in → DM panel → **🌐 Host an online table**. Open the join link (`?room=CODE`) in other
  browser windows/profiles, pick a nickname, build and stage heroes; the DM presses **Join table**.
* **Test:** `tests/e2e_mp.py` (DM + 2 players against port 8787). `tests/e2e_m1.py` runs inside the main suite.
* **Server:** `worker/` — a Cloudflare Worker + one Durable Object per table (free tier, `*.workers.dev`). Tables are
  wiped after 24 h idle; up to 12 people per table.
* **Going live (needs the user):** a free Cloudflare account, then `npx wrangler login` and `npx wrangler deploy` from
  `worker/`. Nothing has been signed up for or deployed.
* **M3 (done):** the DM's animations (attack lunge/projectile, red flash, Miss, NPC walks) and narrator lines replay
  on every player's device; players pick their own map spots (reaction moves, area spells, anything that uses a hex pick)
  — the DM sees "Waiting for … / Pick for them", and an offline player's pick falls back to the DM's screen; the map and
  encounter are shared live (anyone may change them unless the host unticks "Players may change the map and encounter");
  Auto / Human DM and starting the battle stay with the host. Anyone can host a table.
* **Not yet:** the initiative pre-play question stays on the DM's screen; monster cards are hidden in the player view
  but `js/data.js` is public; players' setup choices overwrite their own saved map/encounter preference in that browser.

## v1.14.0 — stand-alone Fighter + Caster, Level 1 (test build at https://adventures-inc-next.scrimpsky-ainc.workers.dev)

* **Separate Worker:** `worker/wrangler.toml` name = `adventures-inc-next` (its own Durable Objects). Never deploy this copy
  under the name `adventures-inc` (that is the live game).
* **Scope (user, 2026-11-01):** only the Fighter and Caster decks; the Hybrid deck (Paladin, Ranger) and every Level 2 / 3
  card, creator option and creature are gone. All of this is one switch at the end of `js/decks_v03.js` (`CONFIG.maxLevel = 1`); the
  data stays in the files, unused. Saved characters above Level 1 load as Level 1 with their Level 1 cards (up to the Level 1 picks).
* **Narrator voice on/off for each person:** the 🔊/🔇 button (bottom left) in the lobby, at the table and in the player view; saved in
  that browser. Captions always show.
* **Tests:** `tests/e2e_v114.py` checks the shipped scope. The older suite (`tests/e2e.py` and its sections) sets
  `window.__FULLSCOPE` so its Level 2-3 / Hybrid fixtures keep testing the shared engine.
