# Cook Tonight

A "what should I cook tonight?" picker: random meal → restaurant flyer with recipe on the back → tear-off coupon opens a yellow-notepad shopping list.

## Rules
- Keep everything in ONE file: `cook-tonight.html`. No frameworks, no build step.
- It's published as a private Artifact: https://claude.ai/artifact/EXZQrzfa3KG1Huxcwx9gmR — republish after every change (capabilities: db + sample).
- The live 20 meals are in the page's notebook (`menu/current`), not the file. The cooking diary is `usage/<week>`, removed meals are `history/retired`. Every Sunday 21:00 (Kyiv) used meals are swapped for new ones written by Claude.
- Look: warm & cozy colors; real paper-like objects (flyer, legal-pad notepad).
- Buttons use iOS-style "liquid glass" (see-through, bright edge, soft blurred shine).
- Animations must feel smooth and springy, never jerky. Prefer real-feeling interactions (drag, tear, flip) over plain clicks.
- Text must be easy to read on every background, especially on the yellow notepad.
- Every meal needs: emoji, name, short description, time, ingredients, and step-by-step recipe.
- Before saying a change is done, test it in the browser (click it, drag it, check light and dark mode).
- The user is not a developer: explain changes in plain words, no jargon.
