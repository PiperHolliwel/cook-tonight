---
name: forkcast-recipes
description: Write, translate or review Forkcast recipes — the meals in cook-tonight.html (STARTER_MEALS) and new recipes for the weekly menu. Use whenever a recipe is added, changed, checked, or translated into Ukrainian, so every recipe has real amounts, correct diet and allergy labels, and natural Ukrainian.
---

# Forkcast recipes

Every Forkcast recipe serves 2 and lives in `cook-tonight.html`, between the `// MEALS-START` and `// MEALS-END` markers.

## The menu
- At least 7 international meals for each meal time (breakfast, brunch, lunch, snack (snack & lunchbox, kid-friendly), dinner, dessert), plus **local dishes** (see "Local dishes" below). The collection grows in rounds: see the `forkcast-recipe-round` skill.
- Every recipe has a `cuisine` label (ukrainian, czech, italian, asian, indian, mexican, middle-eastern, georgian, french, greek, spanish, american, british, mediterranean, international…).
- Every meal needs an emoji, name, short description, time, ingredients and step-by-step recipe, plus the labels `type`, `kcal`, `diet` and `contains`.
- `labelProblems()` (between the `LABEL-RULES` markers) compares labels with ingredients, and the finish-line gate runs it.
- The page shows the recipe in the chosen language through `loc(m)`. Shopping-list ticks are keyed by the English ingredient name, so never change an English `n` just to fix wording, or people lose their ticks.

## Shape of a recipe
```js
{ e: "🥗", name: "Greek Salad & Pita", d: "Fresh, salty and bright.", t: 15,
  type: "lunch", kcal: 480, diet: VEGGIE, contains: ["gluten", "dairy"],
  ing: [{ n: "Feta", q: "150 g" }, …],          // 5–10 ingredients, each with a real amount
  steps: ["Cut the cucumber …", …],              // 4–7 steps, one clear action each
  uk: { name: "Грецький салат з пітою", d: "…", ing: [{ n: "Фета", q: "150 г" }, …], steps: ["Наріж огірок …", …] } }
```
- `tools` lists what the recipe needs, from hob, oven, blender, mixer, microwave (`[]` = no cooking). Write it right after `type`. The gate checks the steps against it; an optional tool ("mash or blend") isn't listed.
- `t` is total minutes. `kcal` is an honest estimate per portion.
- `type` is breakfast, brunch, lunch, snack, dinner or dessert.
- An amount is concrete ("200 g", "2 cloves", "1 can (400 g)"). Never just "to taste" or "to serve".
- Write amounts as "number unit" (a space between), so the portions stepper can recalculate them.
- Steps include heat and time where it matters.

## Local dishes (Olena, 2026-11-24)
A local dish adds two fields after `type`:
```js
  type: "dinner", country: "UA", src: "Based on Ievgen Klopotenko's borscht (klopotenko.com)",
```
- `country` is the 2-letter code of the profile's country (UA, GB, PL…). The 🇺🇦 Local chip shows only these.
- `src` names the well-known source the recipe is based on (a famous cook, cookbook or trusted food site). Write our own wording; never copy a source's text.
- Each country's set mixes its **famous dishes** with **everyday home meals**.
- Every ingredient must be easy to buy in that country's ordinary supermarkets and markets (for Ukraine: АТБ, Сільпо, Novus, a bazaar), in season most of the year. No hard-to-find imports.
- The name and wording follow that country's own kitchen: for Ukraine, the Ukrainian name is the real one (Вареники з картоплею), and the English name explains it ("Varenyky (Potato Dumplings)").
- Don't repeat a dish that's already in the menu (check the names first).
- Everyday home meals that aren't based on one famous cook use `src: "Ukrainian home cooking"` with no `url`. Add `cuisine: "ukrainian"` (or the dish's cuisine) to every new recipe; a cuisine filter will use it later.
- Meal times must feel right to a local: for Ukraine, porridge, eggs, сирники and sandwiches are breakfast; deruny are dinner.

## Prices (🗓️ Plan my week)
Every ingredient's English `n` must appear in exactly one product's `aka` in the price book (`PRICES-START` … `PRICES-END`). For a new ingredient, add its name to the right product's `aka` or add a new product (typical АТБ pack and an approximate ₴ price, `piece` and `spoon` weights). Amounts the planner can't count (like "some") are rejected by the gate: give grams in brackets, e.g. "2 (250 g)".

## Writing or changing a recipe
1. Write the English version following the shape above.
2. Set `diet` and `contains` using [labels.md](labels.md). **A wrong allergy label is a safety bug: when unsure, list the allergen.**
3. Add the `uk` version (see below).

## Translating into Ukrainian
Follow [ukrainian.md](ukrainian.md). The `uk` block must have:
- the **same number of ingredients and steps, in the same order**, as the English;
- every amount converted to Ukrainian units;
- nothing added or removed. A swap suggestion goes in brackets inside an ingredient name and must keep the recipe's labels (see labels.md, "Swaps").

## Checking your work
Run the finish-line gate. It also checks that every recipe has a `uk` version with matching counts, and that local dishes have a country and a source. It must print nothing:
```bash
echo '{}' | CLAUDE_PROJECT_DIR="$PWD" .claude/hooks/finish-line.sh
```
Then reread 3 translated recipes as a Ukrainian home cook would. Is each step a natural sentence with the right amount, heat and time?
