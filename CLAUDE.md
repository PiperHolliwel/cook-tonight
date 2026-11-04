# Cook Tonight

A "what should I cook tonight?" picker: choose a meal time, time limit and diet/allergy preferences → random matching meal → a bento grid of tiles (meal, time, steps, shopping list, ingredients, method) → the shopping-list tile opens a sheet where you tick what you have.

This claude.ai page is the "lab" (Phase 0). Roadmap: Phase 1 a public website + shared backend (accounts, preferences, 6 languages, recipes via the Claude API), Phase 2 an iPhone app on the same backend, Phase 3 the App Store.

## Rules
- Keep everything in ONE file: `cook-tonight.html`. No frameworks, no build step.
- It's published as a private Artifact: https://claude.ai/artifact/EXZQrzfa3KG1Huxcwx9gmR — republish after every change (capabilities: db + sample).
- The live 20 meals are in the page's notebook (`menu/current`), not the file. The cooking diary is `usage/<week>`, removed meals are `history/retired`. Every Sunday 21:00 (Kyiv) used meals are swapped for new ones written by Claude.
- Look: clean bento grid — rounded tiles (28px corners), no paper textures. 4 columns on desktop, 2 on phones.
- Colors: soft pastels, one per tile (peach, mint, lavender, butter, sky) on an off-white background; dark mode uses softly tinted dark tiles. Each pastel has its own darker "ink" color for labels.
- Buttons are soft round pills (solid dark "Pick for me!", light secondary buttons).
- Animations must feel smooth and springy, never jerky: tiles pop in one after another, steps expand smoothly, the list sheet slides up.
- This design is the blueprint for the future iPhone app (SwiftUI), so keep it simple and tile-based.
- Text must be easy to read on every tile color (contrast at least 4.5), in light and dark mode.
- Every meal needs: emoji, name, short description, time, ingredients, and step-by-step recipe.
- The menu is 28 meals: 7 each for breakfast, brunch, lunch and dinner. Every meal also has labels: `type`, `kcal` (per portion), `diet` (vegetarian / vegan / pescatarian it suits) and `contains` (gluten, dairy, nuts, eggs, fish, shellfish, soy, sesame).
- Labels must match the ingredients: `labelProblems()` (between the LABEL-RULES markers) checks them, and the finish-line gate runs it. A wrong allergy label is a safety bug, so when unsure, list the allergen.
- The Sunday swap replaces each used meal like for like (same meal time, same diets, light stays light).
- Before saying a change is done, test it in the browser (click it, check phone and desktop sizes, light and dark mode).
- The user is not a developer: explain changes in plain words, no jargon.
