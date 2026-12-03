---
name: check-cook-tonight
description: Verify the Cook Tonight app (cook-tonight.html) works end to end — looks, every interaction, and recipe quality. Run after any change to cook-tonight.html, before saying the change is done.
---

# Check Cook Tonight

Prove the app works; don't just read the code. Do NOT fix anything during this run — report problems and ask the user what to do.

## Setup
- Start the preview server `cook-tonight` (from `.claude/launch.json`) and open `http://localhost:8765/cook-tonight.html`.
- The browser pauses animations while the pane is hidden. Each screenshot draws one frame, so step through an animation with a few small screenshots (screens slide in ~0.5 s).
- If the pane is too small for readable screenshots, measure instead: no element wider than the window, and text contrast of at least 4.5 against its background.
- Ask the user not to click in the browser pane during the run — their clicks mix with the test.

## 1. Looks — desktop and mobile
Check each of these 4 views: desktop (~800px wide) and phone (375×812), each in light and dark mode.
For each: make a plan, open one of its meals, screenshot both, and confirm:
- nothing is cut off and there's no sideways scrolling
- all text is easy to read on every tile color and on the "Copied!" message (contrast at least 4.5)
- the layout is the bento design: 6 pastel tiles (meal, time, steps, shopping list, you'll need, method); 4 columns on desktop, 2 on phones

## 2. Every interaction
Each must work. Use real clicks where possible.
1. **Home is 🗓️ Plan my week** — after sign-in the planner opens, greeting the person by name; «Скласти план» fills day tiles; tapping a meal opens its recipe with «← Назад до плану».
2. **Show all steps** — the method tile expands to every numbered step; the button says "Show less".
3. **Show less** — it shrinks back to the first 2 steps.
4. **Shopping list tile** — the list sheet slides up with the meal's name and "N things to buy".
5. **Tick an ingredient** — it gets a ✓ and strike-through, moves to "Already have", the counter drops by 1, and the tile's "to buy" number drops too.
6. **Untick it** — it moves back and both numbers go up.
7. **Copy what I need** — the "Copied!" message appears and is readable.
8. **Close** with ✕ — the sheet closes and focus returns to the shopping list tile.
9. **Close** with a click outside (the dark backdrop).
10. **Close** with the Esc key.
11. **Planner form** — store chips (only АТБ can be chosen, the others say «скоро»), budget, People − n + (1–10; amounts scale), day and meal-time chips. Each "This week" chip filters every planned meal (light ≤ 500 kcal, no meat, no fish, quick ≤ 30 min); "As cheap as possible" gives the lowest total. Check them with your *own* rules over 20 plans, not `fitsWeek()`.
12. **Budget** — too small a budget shows the honest message, "Plan what fits" stays within it, "Change budget" focuses the field; 🎲 makes a new mix. Moving meals: a mouse drag of one meal onto another swaps them (the recipe doesn't open), a finger drags the ⠿ handle, and tap ⠿ then a place does the same. «Інші рецепти»: meal-time chips, cheapest extra cost first, "Show more", drag a card onto a meal or ＋ → "Put it instead of…"; an empty place's "+ Add" opens the list for that place. "As cheap as possible" may repeat a meal at most 3 times.
13. **My preferences** — the profile's diet, allergies and dislikes show on the planner; ✎ changes them (saved to the profile) and no planned meal breaks them.
14. **Shopping list** — whole packs by store section; tick = in cart, 🏠 crosses the item out in place (off the total), pantry basics start crossed out with ＋; the bottom box (whole list / in the cart / still to buy / budget) follows every tick and price fix; a fixed price is remembered; Copy gives clean text; "✓ Ready to cook" appears only when everything a meal needs is in the cart or at home.
15. **Remembered** — after a reload the plan, ticks and fixed prices are still there (per profile, on this device).

16. **Language switch** — EN / УКР changes all the interface text straight away, keeps the open meal, and is remembered after a reload. Check Ukrainian word endings (1 страва, 2 страви, 5 страв).

17. **Sign up / sign in** — each error shows a clear message (bad email, empty name, no city, email already used, no such profile). Sign-up also takes diet, allergy chips and dislikes, which then show on the planner. After signing up, the greeting uses the person's name.
18. **Two profiles** — each keeps its own diet, allergies and language after signing out and back in.
19. **Profile sheet** — change name and city; Sign out; Delete asks for a second tap and the profile is really gone.

20. **Cooked** — the rate sheet opens; stars and a private note save; "Cooked again" counts up; Remove asks twice and the meal leaves the book.
21. **📖 The book: cover and contents** — the 📖 pill shows the count; the cookbook opens at a closed cherry cover (FORKCAST, meal stickers, owner's name); "Open the book" swings it open to page 1 ("belongs to", tallies) and page 2 (contents grouped by meal time with page numbers). A new profile's contents page is friendly and its button goes back to the planner. A second profile can't see the first one's cookbook or photos.
22. **📖 Turning pages, photos and notes** — ‹ ›, ← →, the page corner, contents links and a drag (mouse or finger; a short drag springs back) turn pages in 3D, and the "pages 3–4 of 8" counter follows; two-page spreads from 900px, one page below. On a photo page: add a photo (a big picture is shrunk to ≤1400px and appears in the rounded frame; a non-image shows a friendly error), remove it with two taps; stars and the note on the sticky note save (a note with `<b>` shows as text). On a recipe page: Cooked again adds one, 🛒 opens that list, Remove takes two taps and the meal leaves the book. No sideways scrolling.
23. **Cooked moment** — ✓ Cooked makes the emoji fly into 📖, the count goes up, then the rating sheet opens.
24. **Old profiles** — a profile without a city sees «📍 У якому ти місті?» on the planner; saving a city hides it.
25. **Each screen size** — check at 1440, 1100, 768 and 375 px wide. Computer: the planner form stays in the left column while scrolling, panels slide in from the right. Phone: one column, day tiles stacked, recipe tabs switch Ingredients/Steps, the bottom bar's 🛒 count follows ticks and ✓ Cooked works. No sideways scrolling at any size.
26. **All six meal times** — breakfast, brunch, lunch, snack & lunchbox, dinner and dessert can each be planned; the book's contents groups them.
27. **Portions** — the − n + stepper (1–8) recalculates amounts on the ingredients tile, in the shopping list (and its copied text) and on book recipe pages; e.g. 50 g → 100 g at 4, ½ tsp → 1 tsp, "2 зубчики" → "5 зубчиків" at 5; a pinch stays; the choice is remembered after a reload.
28. **Theme switch** — the top-bar button cycles 🖥️ device → ☀️ light → 🌙 dark, the colours follow, and the choice is remembered; readable in both.
29. **Pixel check** — at 1440 and 375 px in both languages no button, chip or heading is cut off (scrollWidth ≤ clientWidth), top-bar controls are all 40px tall, and the page never scrolls sideways.

30. **Phone edition** — serve the folder with a plain file server (`python3 -m http.server 8770 --bind 127.0.0.1` in a Terminal tab) and open it: no email or sign-in on the welcome, «Почати» works, plan / cookbook / stars / note / photo all save and survive a reload, a non-image "photo" and an unknown city are refused, the install tip shows once, «Видалити мої дані» wipes the profile, cookbook, photos and plans. The Mac version on :8765 still has email sign-in. Stop the file server afterwards.

Use only `@example.com` test profiles and delete them when finished. Never touch Olena's own profile.

## 3. Recipes are clear
Run this in the page with the browser's JavaScript tool and report the result:
```js
(() => {
  // Treat cheese types as "cheese", and ignore filler words, so "Cheddar" matches "grate the cheese"
  const norm = s => s.toLowerCase().replace(/cheddar|mozzarella|feta|parmesan/g, "cheese");
  const SKIP = ["and", "the", "fresh", "large", "baby", "canned", "frozen", "minced", "small"];
  const used = (name, text) => norm(name).split(/[^a-z]+/)
    .filter(w => w.length > 2 && !SKIP.includes(w))
    .some(w => text.includes(w.replace(/(es|s)$/, "")));
  const check = m => {
    const issues = [];
    for (const k of ["e","name","d","t","ing","steps"]) if (!m[k] || (Array.isArray(m[k]) && !m[k].length)) issues.push(`missing ${k}`);
    if (m.steps.length < 4) issues.push(`only ${m.steps.length} steps`);
    const noAmount = m.ing.filter(i => !i.q).map(i => i.n);
    if (noAmount.length) issues.push(`no amount for: ${noAmount.join(", ")}`);
    const text = norm(m.steps.join(" "));
    const unused = m.ing.filter(i => !used(i.n, text)).map(i => i.n);
    if (unused.length) issues.push(`not used in recipe: ${unused.join(", ")}`);
    return issues;
  };
  // Self-test: the checker must catch a broken meal, or it can't be trusted
  const selfTest = check({ e: "x", name: "Fake", d: "x", t: 1, steps: ["Boil water.", "Add pasta.", "Drain.", "Serve."],
                           ing: [{ n: "Pasta", q: "100 g" }, { n: "Saffron" }] });
  return { checkerWorks: selfTest.length === 2, problems: MEALS.flatMap(m => { const i = check(m); return i.length ? [`${m.name}: ${i.join("; ")}`] : []; }) };
})()
```
`checkerWorks` must be `true` (otherwise the checker itself is broken — say so).
Also run `MEALS.flatMap(m => labelProblems(m).map(p => m.name + ": " + p))` — it must be empty, and `labelProblems` must catch a fake "vegan" meal that has butter. Before reporting a problem, open that recipe and confirm it by reading; report false alarms separately.
Then read 3 random recipes as a beginner cook: is each step a clear action with an amount, heat or time where it matters?

## 4. Weekly menu (published page only)
Use the `ArtifactData` tool on https://claude.ai/artifact/EXZQrzfa3KG1Huxcwx9gmR:
- `menu/current` has exactly 7 meals per meal time, unique `id`s, and every meal passes the section 3 checks, labels included.
- After the user picks a meal and opens all steps / opens the shopping list / ticks / copies, `usage/<weekOf>` lists that meal with those actions (stored as `flip` / `coupon` / `tick` / `copy`).
- After a swap (Sunday, or the "Swap used meals now" button): still 20 meals, the used ones are gone, new ones have `isNewSince` = the new `weekOf`, and the removed names were added to `history/retired`.
Swaps spend the user's Claude usage — only the user starts one.

## Report
Finish with a table: **Check | Result (✅ / ❌) | Notes**, then a short plain-language summary of any problems and a suggested fix for each. Ask the user before fixing.
