# Cook Tonight

A "what should I cook tonight?" picker: random meal → a bento grid of tiles (meal, time, steps, shopping list, ingredients, method) → the shopping-list tile opens a sheet where you tick what you have.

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
- Before saying a change is done, test it in the browser (click it, check phone and desktop sizes, light and dark mode).
- The user is not a developer: explain changes in plain words, no jargon.
