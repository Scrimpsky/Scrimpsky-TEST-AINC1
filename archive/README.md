# Hero progression

The game loads 227 Level 1 player cards. Hero portraits and NPCs have separate records.
The offline JSON contains 59 Level 2 and 57 Level 3 definitions, plus the two scroll-only spells.
Each entry keeps its runtime ID, resolved card, available rule data, creator offers, Studio row and face path.
The three equipment sets originally consumed two pick slots each. Restore that rule if reintroducing them.

The dependency audit used Jacob/combat-table at 53dabe3. No active rule referenced a retired ID.
The older creator, obsolete overrides, saved-hero-only batch and separate Cleave power-up were removed.
The Barbarian Cleave ability remains. Shared NPC actions, including legendary stun, stay in the game.
See that commit for original operation implementations and historical artwork mappings.
Before restoring a card, reconcile its effect with the current card text and test its action cost, targets and duration.
Never load this entire archive into the live page.

On first migration, affected characters retain a retiredBuild snapshot and a reminder to edit the deck.
Only active IDs stay in playable slots. No replacement is selected automatically.
