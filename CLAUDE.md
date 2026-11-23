# Forkcast

(The folder and file are still called `cook-tonight`; only the visible name changed.)

A "what should I cook tonight?" picker: choose a meal time, time limit and diet/allergy preferences → random matching meal → a bento grid of tiles (meal, time, steps, shopping list, ingredients, method) → the shopping-list tile opens a sheet where you tick what you have.

This is a personal learning project, built alongside Anthropic Academy courses. It runs locally on Olena's Mac at http://localhost:8765: no new accounts, no paid plans. The iPhone app is parked. Phase 1 steps: (1) Forkcast name + English/Ukrainian, (2) local brain with Python + SQLite and practice sign-up, (3) Cooked, My cookbook, stars and private notes, (4) 15 meals per meal time with UA/UK/EU local dishes, (5) the weekly mix via a New week button using `claude -p`.

## Rules
- The page is ONE file, `cook-tonight.html`, and the local "brain" is ONE file, `server.py` (Python standard library only). No frameworks, no build step, nothing to install.
- Run it with the preview server `cook-tonight`, or `python3 server.py`. Profiles live in `forkcast.db`, which git ignores and the server never serves.
- Sign-up is a practice version with no password. It's safe only because `server.py` answers this computer alone (127.0.0.1); it must get real sign-in before ever going online.
- Every profile field is checked in `server.py`, and always passed to SQL as values, never pasted in. Anything a person typed goes into the page as text, never as HTML.
- My cookbook: tapping "Cooked" saves a copy of the recipe in the `cookbook` table with stars (1–5) and a private note. Cooked meals never come up in that person's picker again; removing one from the cookbook puts it back. Every cookbook query is limited to the signed-in person's own rows. Notes are private (`visibility` is always 'private' for now).
- An older version is published as a private Artifact: https://claude.ai/artifact/EXZQrzfa3KG1Huxcwx9gmR (capabilities: db + sample). Only republish when Olena asks; work is local first.
- On the Artifact, the live 28 meals are in the page's notebook (`menu/current`), not the file. The cooking diary is `usage/<week>`, removed meals are `history/retired`. Every Sunday 21:00 (Kyiv) used meals are swapped like for like (same meal time, same diets, light stays light) for new ones written by Claude.
- Look: clean bento grid — rounded tiles (28px corners), no paper textures. 4 columns on desktop, 2 on phones.
- The cookbook is its own screen, not a sheet: a shelf of pastel cards (colour by meal time: breakfast butter, brunch peach, lunch mint, dinner lavender; a red ribbon on 5★ meals) and recipe pages you turn with ‹ ›, ← → or a swipe. Its warm touches are the only exception to the plain style: Playfair Display for titles, Caveat handwriting for private notes, and the ribbon. Still no paper textures or images.
- Screens switch with a smooth slide (view transitions where the browser has them). Animations must never block anything: wait with `settle()`, never on `.finished` alone, and always respect reduced motion.
- Colors: soft pastels, one per tile (peach, mint, lavender, butter, sky) on an off-white background; dark mode uses softly tinted dark tiles. Each pastel has its own darker "ink" color for labels.
- Buttons are soft round pills (solid dark "Pick for me!", light secondary buttons).
- Animations must feel smooth and springy, never jerky: tiles pop in one after another, steps expand smoothly, the list sheet slides up.
- This design is the blueprint for the future iPhone app (SwiftUI), so keep it simple and tile-based.
- Text must be easy to read on every tile color (contrast at least 4.5), in light and dark mode.
- All interface text goes through the `I18N` table, in both English and Ukrainian (informal "ти").
- The allergy box matches Ukrainian words by their stem (гриби, грибів, грибами all hide mushrooms). Matching too much is safer than too little.
- Recipes (the 28-meal menu, writing, translating, diet and allergy labels): follow the `forkcast-recipes` skill. A wrong allergy label is a safety bug; the finish-line gate checks every label and translation.
- Before saying a change is done, test it in the browser (click it, check phone and desktop sizes, light and dark mode).
- The user is not a developer: explain changes in plain words, no jargon.
