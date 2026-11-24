# Forkcast

(The folder and file are still called `cook-tonight`; only the visible name changed.)

A "what should I cook tonight?" picker: choose a meal time, time limit and diet/allergy preferences → random matching meal → a bento grid of tiles (meal, time, steps, shopping list, ingredients, method) → the shopping-list tile opens a sheet where you tick what you have.

This is a personal learning project, built alongside Anthropic Academy courses. It runs locally on Olena's Mac at http://localhost:8765: no new accounts, no paid plans. The iPhone app is parked. Phase 1 steps: (1) Forkcast name + English/Ukrainian, (2) local brain with Python + SQLite and practice sign-up, (3) Cooked, My cookbook, stars and private notes, (4) 15 meals per meal time with UA/UK/EU local dishes, (5) the weekly mix via a New week button using `claude -p`.

Later (needs outside services, so planned separately — no new accounts or paid plans without Olena's OK): nearby supermarkets and markets for the shopping list, with sales, depending on the person's country.

## Rules
- The page is ONE file, `cook-tonight.html`, and the local "brain" is ONE file, `server.py` (Python standard library only). No frameworks, no build step, nothing to install.
- Run it with the preview server `cook-tonight`, or `python3 server.py`. Profiles live in `forkcast.db`, which git ignores and the server never serves.
- Sign-up is a practice version with no password. It's safe only because `server.py` answers this computer alone (127.0.0.1); it must get real sign-in before ever going online.
- Every profile field is checked in `server.py`, and always passed to SQL as values, never pasted in. Anything a person typed goes into the page as text, never as HTML.
- My cookbook: tapping "Cooked" saves a copy of the recipe in the `cookbook` table with stars (1–5), a private note and optionally the person's own photo (`photos` table, one per entry). Cooked meals never come up in that person's picker again; removing one from the cookbook puts it back (and deletes its photo). Every cookbook and photo query is limited to the signed-in person's own rows. Notes and photos are private (`visibility` is always 'private' for now).
- Photos: the page shrinks them to at most 1400px JPEG before sending; `server.py` accepts only JPEG/PNG/WebP whose first bytes match, up to 4 MB, and serves them only to their owner with `nosniff`.
- An older version is published as a private Artifact: https://claude.ai/artifact/EXZQrzfa3KG1Huxcwx9gmR (capabilities: db + sample). Only republish when Olena asks; work is local first.
- On the Artifact, the live 28 meals are in the page's notebook (`menu/current`), not the file. The cooking diary is `usage/<week>`, removed meals are `history/retired`. Every Sunday 21:00 (Kyiv) used meals are swapped like for like (same meal time, same diets, light stays light) for new ones written by Claude.
- Look: "Market Day, calm" shapes with the Ukrainian Folk palette (Olena's choice, 2026-11-23): linen background, ink 2px outlines, cherry red for main buttons and accents, tiles in rose, leaf green, cornflower blue, sunflower and wheat. Rounded tiles (24px). Bold but calm: normal capitals (only small labels in caps), no wobbling or flashing, the little offset "pop-out" shadow only on things you can press. The name is always written FORKCAST, in capitals.
- Layout is designed per screen, not stretched: a sticky top bar (FORKCAST, 📖, theme 🖥️/☀️/🌙, 👤, EN/УКР — one language button on phones) on every signed-in screen. Computer (1024px+): filters in a sticky left column (meal times in an even 2-column grid), the deck in the main space, pop-up panels slide in from the right. Tablet (641–1023px): one column. Phone (≤640px): app-like — only meal-time chips on screen (time is in the ✎ Edit panel), ✕ 🎲 ♥ in a bottom bar, recipes with Ingredients/Steps tabs and a bottom bar with 🛒 and ✓ Cooked.
- Type: Onest for everything (bold, has Ukrainian letters); Playfair Display italic in cherry only for accent words (the greeting's "dinner, Olena?") and the book's headings; Caveat handwriting only for private notes (on the sticky note).
- Colours are tokens in the `:root` blocks. Text on any coloured tile is always dark ink (`--on-color`). Night ("Ink Blue"): navy background and frames only — the coloured tiles keep exactly their day colours. Small round "stickers" (emoji, time, pills) sit on `--paper`.
- Buttons press into their shadow: cherry main buttons (text colour `--on-accent`) ("Let's cook", "Surprise me", Save), outlined secondary buttons, mustard for the chosen chip.
- Picking happens in a card deck: matching meals are shuffled into a stack; swipe right / ♥ / → opens the recipe, swipe left / ✕ / ← shows the next card. "🎲 Surprise me" still spins to a random pick. A slow dish ticker runs along the top tile (pauses on hover).
- 📖 The cookbook is a nod to a real cookbook, in FORKCAST's own clean style (Olena, 2026-11-24: "too much" realism → smooth and modern): a cherry tile cover with meal stickers that swings open, a "belongs to" page with number tiles, a contents page, then for every meal a photo page (rounded photo frame, stars, the private note on a sunflower sticky note in handwriting) and a recipe page. Pages are tiles (our surface, outline, rounded outer corners) and follow light/dark like the rest. No paper grain, tape, ruled lines or ribbons. Two-page spreads from 900px, one page below; smooth 3D page turns (drag, corner, ‹ ›, ← →, contents).
- Screens switch with a smooth slide (view transitions where the browser has them). Animations must never block anything: wait with `settle()`, never on `.finished` alone, and always respect reduced motion.
- Animations must feel smooth and springy, never jerky: tiles pop in one after another, steps expand smoothly, the list sheet slides up.
- This design is the blueprint for the future iPhone app (SwiftUI), so keep it simple and tile-based.
- Text must be easy to read on every tile color (contrast at least 4.5), in light and dark mode.
- All interface text goes through the `I18N` table, in both English and Ukrainian (informal "ти").
- The allergy box matches Ukrainian words by their stem (гриби, грибів, грибами all hide mushrooms). Matching too much is safer than too little.
- Recipes (the 42-meal menu: 7 for each of breakfast, brunch, lunch, snack & lunchbox, dinner and dessert; writing, translating, diet and allergy labels): follow the `forkcast-recipes` skill. A wrong allergy label is a safety bug; the finish-line gate checks every label and translation.
- Before saying a change is done, test it in the browser (click it, check phone and desktop sizes, light and dark mode).
- The user is not a developer: explain changes in plain words, no jargon.
- Portions: recipes are written for 2; a − n + stepper (1–8, remembered on the device) on the ingredients tile, the shopping list and the book recalculates every amount with `scaleQty()` (grams/ml rounded nicely, ≥1000 → kg/l, spoons to ½/¼, counted things whole, English plurals and Ukrainian 1/2–4/5+ forms; a pinch or "to taste" stays).
- Theme: 🖥️ follows the device, ☀️ light, 🌙 dark — a button in the top bar, remembered on the device (`data-theme` on the page).
