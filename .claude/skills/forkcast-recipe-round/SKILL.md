---
name: forkcast-recipe-round
description: Grow FORKCAST's recipe collection by one checked round (about 36 recipes). Use when Olena asks for more recipes, "the next round", or to fill gaps (cheap, vegan, no-cook, quick, Czech dishes, treat dishes). Runs the gap report, writer and checker subagents, the finish-line gate and Olena's taste check.
---

# A round of new FORKCAST recipes

Recipes are a fixed, checked list in `cook-tonight.html` (between `MEALS-START` and `MEALS-END`). Nothing is written by AI at the moment someone uses the app. A round adds about 36 recipes, safely. Follow the `forkcast-recipes` skill for the shape, labels and Ukrainian.

## 1. Measure
Run the gap report and show Olena the table in plain words:
```bash
.claude/skills/forkcast-recipe-round/gap-report.sh
```
It counts, per meal time: vegan, vegetarian, meat, fish, no-cook, gas-hob-only, ≤ 30 min, **cheap** (≤ 40 ₴ a portion at АТБ *and* ≤ 25 Kč at Lidl), **treat** (≥ 80 ₴ or ≥ 50 Kč), the median cost, cuisines, countries and the most-used products.

## 2. Decide the round's targets
Use the agreed rounds (plan of 2026-12-04) unless Olena changes them:

| Round | Meal times | Must include |
|---|---|---|
| 1 | 18 dinners, 18 lunches | ≥ 12 cheap, ≥ 10 quick, ≥ 8 vegan, ≥ 4 no-cook dinners, ≥ 8 gas-hob-only, ~12 meat or fish; ~half Ukrainian everyday, the rest Georgian, Italian, Asian, Turkish/Middle Eastern, Mexican home food |
| 2 | 10 breakfasts, 10 brunches, 8 desserts, 8 snacks | ≥ 4 savoury breakfasts with meat or eggs, ≥ 4 vegan desserts, ≥ 4 no-cook snacks, 8 Czech classics (`country: "CZ"`) |
| 3 | ~24 treat dishes + ~12 more cuisines | treat = dearer in both countries (salmon, duck, risotto, steak, cheesecake…); French, Spanish, Japanese, Indian, Greek |

## 3. Write (3 writer subagents in parallel, 12 recipes each)
Give each writer:
- its share of the targets;
- the rules files: `forkcast-recipes/SKILL.md`, `labels.md`, `ukrainian.md`;
- a list of existing meal names, so there are no duplicates;
- the price book's product names (export from `PRICES`).

They write **only to scratch files**, never to the page.

**Writer rules:**
- **Reuse existing products** (exact English names from the price book). A new product is a last resort and needs an entry for **all 22 stores** (`PRICES`, `PRICES_CZ`, `PRICES_CH`, and every store in `STORE_PRICES`). Ask a separate price helper for those, and the gate checks them.
- **Every recipe has** `type`, `tools` (`[]` = no cooking), `cuisine`, honest `kcal` and `t`, and `diet`/`contains` per `labels.md`.
- **Local dishes** add `country` and `src`; give a `url` only if confirmed. Everyday home meals use `src: "Ukrainian home cooking"` (or "Czech home cooking").
- **Meal times must feel right** to a local (deruny = dinner; porridge, eggs, сирники = breakfast).
- **"Cheap" means cheap in Kyiv and Prague.** Check with the gap numbers after adding.

## 4. Check (1 checker subagent; it only reports)
It reads every new recipe as a careful local home cook and allergy-aware editor:
- SAFETY labels;
- meal-time fit;
- amounts, times and heat;
- natural Ukrainian with «ти»;
- duplicates.

I apply its fixes. **Every SAFETY item must be fixed.**

## 5. Add and prove
1. Add the recipes before `];` / `// MEALS-END`, under a dated comment for the round.
2. Run the finish-line gate (it must print nothing), then the gap report again. Show before and after.
3. In the browser, with an `@example.com` test profile, make plans with vegan / no-cook / 💸 Економно / 🥂 Святково in Kyiv and Prague. Places should fill, with fewer repeats than before. Delete the test profile.

## 6. Olena tastes
Show Olena 5 recipes (in Ukrainian), including at least one local dish and one cheap one. Apply her changes.

## 7. Save
Commit on a branch named `recipes-round-N`. Olena publishes it, merges it in GitHub Desktop, and the live link updates. Note the round and its numbers in memory.
