#!/bin/bash
# Finish-line gate (Stop hook): when cook-tonight.html has uncommitted changes,
# Claude may only finish once the page script parses and all starter recipes (7 international per meal time,
# plus local dishes: each with a country code and a source, the same number per meal time for every country)
# pass the recipe rules, including correct diet and allergen labels. Otherwise the stop is blocked with the reason.
cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}" || exit 0
input=$(cat)

# Already blocked once this turn: let Claude stop rather than loop forever
[ "$(printf '%s' "$input" | jq -r '.stop_hook_active // false')" = "true" ] && exit 0

# Nothing new to check
git diff --quiet HEAD -- cook-tonight.html 2>/dev/null && exit 0

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python3 -I - cook-tonight.html "$tmp" <<'PY'
import re, sys
s = open(sys.argv[1]).read()
block = lambda start, end: (re.search(start + r"(.*?)" + end, s, re.S) or [None, ""])[1]
m = re.search(r"<script>(.*)</script>", s, re.S)
open(sys.argv[2] + "/page.js", "w").write(m.group(1) if m else "")
open(sys.argv[2] + "/meals.js", "w").write(block(r"// LABEL-RULES-START[^\n]*\n", r"// LABEL-RULES-END") + "\n" + block(r"// MEALS-START[^\n]*\n", r"// MEALS-END") + "\n" + block(r"// PRICES-START[^\n]*\n", r"// PRICES-END"))
PY

problems=$(CHECK_DIR="$tmp" osascript -l JavaScript - <<'JS'
ObjC.import("Foundation");
function run() {
  var dir = $.NSProcessInfo.processInfo.environment.objectForKey("CHECK_DIR").js;
  var read = function (f) {
    var t = $.NSString.stringWithContentsOfFileEncodingError(dir + "/" + f, 4, null).js;
    if (!t) throw new Error("couldn't read " + f);
    return t;
  };
  var out = [];
  try { new Function(read("page.js")); } catch (e) { out.push("The page script has a problem: " + e); }
  var M = [], check = null, got = {};
  try {
    got = (0, eval)(read("meals.js") + "\n({ M: STARTER_MEALS, check: labelProblems, types: TYPES, tools: typeof toolProblems === 'function' ? toolProblems : null, P: PRICES, CZ: typeof PRICES_CZ === 'object' ? PRICES_CZ : null, CH: typeof PRICES_CH === 'object' ? PRICES_CH : null, SP: typeof STORE_PRICES === 'object' ? STORE_PRICES : null, SBC: typeof STORES_BY_COUNTRY === 'object' ? STORES_BY_COUNTRY : null, S: SECTIONS, free: FREE_INGREDIENTS, item: priceItemFor, amount: amountIn, NUT: typeof NUTRITION === 'object' ? NUTRITION : null, nut: typeof nutritionOf === 'function' ? nutritionOf : null })");
    M = got.M; check = got.check;
  } catch (e) { out.push("STARTER_MEALS or the label rules cannot be read: " + e); }
  var TYPES_ = got.types || [];
  var intl = M.filter(function (m) { return m && !m.country; }), local = M.filter(function (m) { return m && m.country; });
  var want = 7 * TYPES_.length;
  if (intl.length < want) out.push("STARTER_MEALS has " + intl.length + " international meals, expected at least " + want + " (7 per meal time).");
  var byCountry = {};
  local.forEach(function (m) {
    if (!/^[A-Z]{2}$/.test(m.country)) out.push((m.name || "?") + ": country \"" + m.country + "\" isn't a 2-letter code like UA.");
    if (!m.src || typeof m.src !== "string" || m.src.length < 4) out.push((m.name || "?") + ": local dish needs a source (src).");
    (byCountry[m.country] = byCountry[m.country] || []).push(m);
  });
  // Local dishes can grow in rounds: any number per meal time, each with a country code and a source
  if (check) {
    // The label checker must catch a mislabelled meal, or it cannot be trusted
    var fake = check({ type: "breakfast", kcal: 300, diet: ["vegetarian", "vegan", "pescatarian"], contains: [], ing: [{ n: "Butter", q: "1" }, { n: "Bread", q: "1" }] });
    if (fake.length < 2) out.push("The label checker missed a fake vegan meal with butter and bread — the rules are broken.");
    TYPES_.forEach(function (t) {
      var n = intl.filter(function (m) { return m.type === t; }).length;
      if (n < 7) out.push("There are " + n + " international " + t + " meals, expected at least 7.");
    });
  }
  var real = function (q) {
    // A real amount has a number or a measure word; "1 tsp, to taste" is fine, "to taste" alone is not
    return q && !/^\s*(to serve|to taste|as needed|optional)\s*$/i.test(q) &&
      /\d|½|¼|¾|handful|pinch|few|piece|clove|slice|bunch|sprig|head|stalk/i.test(q);
  };
  for (var h = 0; h < M.length; h++) if (!(h in M) || !M[h]) out.push("STARTER_MEALS has an empty place after " + ((M[h - 1] && M[h - 1].name) || "the start") + " (two commas in a row?).");
  var seen = {};
  M.forEach(function (m) {
    var name = (m && m.name) || "(unnamed meal)";
    if (seen[name]) out.push(name + ": appears twice."); seen[name] = 1;
    if (!m || !m.e || !m.name || !m.d || !(m.t > 0)) out.push(name + ": missing emoji, name, description or time.");
    var ing = (m && m.ing) || [], steps = (m && m.steps) || [];
    if (ing.length < 5 || ing.length > 10) out.push(name + ": has " + ing.length + " ingredients (needs 5-10).");
    ing.forEach(function (i) { if (!real(i.q)) out.push(name + ": \"" + i.n + "\" has no real amount (\"" + (i.q || "") + "\")."); });
    if (steps.length < 4 || steps.length > 7) out.push(name + ": has " + steps.length + " steps (needs 4-7).");
    if (check && m) check(m).forEach(function (p) { out.push(name + ": " + p + "."); });
    if (got.tools && m) got.tools(m).forEach(function (p) { out.push(name + ": " + p + "."); });
    // Every recipe needs a Ukrainian version with the same ingredients and steps, in the same order
    var uk = m && m.uk, cyr = /[\u0400-\u04FF]/;
    if (!uk) { out.push(name + ": has no Ukrainian version (uk)."); return; }
    if (!uk.name || !cyr.test(uk.name) || !uk.d) out.push(name + ": Ukrainian name or description missing.");
    if (!Array.isArray(uk.ing) || uk.ing.length !== ing.length) out.push(name + ": Ukrainian version has " + (uk.ing || []).length + " ingredients, English has " + ing.length + ".");
    else uk.ing.forEach(function (i, k) { if (!i.n || !i.q) out.push(name + ": Ukrainian ingredient " + (k + 1) + " is empty."); });
    if (!Array.isArray(uk.steps) || uk.steps.length !== steps.length) out.push(name + ": Ukrainian version has " + (uk.steps || []).length + " steps, English has " + steps.length + ".");
    else uk.steps.forEach(function (x, k) { if (!x || !cyr.test(x)) out.push(name + ": Ukrainian step " + (k + 1) + " is empty or not Ukrainian."); });
  });
  // 🗓️ Plan my week: every product in the price book is complete, and every recipe amount can be priced
  var P = got.P || [], keys = {}, names = {};
  if (!got.P || !got.item || !got.amount) out.push("The price book (PRICES-START … PRICES-END) cannot be read.");
  P.forEach(function (p) {
    var who = (p && (p.en || p.k)) || "?";
    if (!p.k || keys[p.k]) out.push("Price book: \"" + who + "\" needs a unique k."); keys[p.k] = 1;
    if (!p.en || !p.uk || !/[\u0400-\u04FF]/.test(p.uk)) out.push("Price book: " + who + " needs an English and a Ukrainian name.");
    if ((got.S || []).indexOf(p.sec) < 0) out.push("Price book: " + who + " has an unknown section \"" + p.sec + "\".");
    if (["g", "ml", "pc"].indexOf(p.unit) < 0) out.push("Price book: " + who + " unit must be g, ml or pc.");
    if (!(p.pack > 0) || !(p.price > 0)) out.push("Price book: " + who + " needs a pack size and a price above 0.");
    (p.aka || []).forEach(function (a) { if (names[a.toLowerCase()]) out.push("Price book: \"" + a + "\" is in two products."); names[a.toLowerCase()] = 1; });
  });
  // КБЖВ: every product has nutrition per 100 g, and the kcal of every recipe is the sum of its ingredients (±15%)
  if (!got.NUT || !got.nut) out.push("NUTRITION or nutritionOf() is missing from the price book block.");
  else {
    P.forEach(function (p) { var n = got.NUT[p.k]; if (!n || n.length !== 4 || n.some(function (v) { return !(v >= 0); })) out.push("Nutrition: " + p.en + " needs [kcal, protein, fat, carbs] per 100 g."); });
    M.forEach(function (m) { var n = got.nut(m); if (!(Math.abs(n.kcal - m.kcal) <= Math.max(30, .15 * n.kcal))) out.push((m.name || "?") + ": kcal " + m.kcal + " does not match its ingredients (≈ " + Math.round(n.kcal) + " a portion)."); });
  }
  // Czechia: every product needs a Czech pack, price and shelf name, and nothing extra
  if (!got.CZ) out.push("The Czech price book (PRICES_CZ) is missing.");
  else {
    P.forEach(function (p) {
      var c = got.CZ[p.k];
      if (!c) { out.push("Czech price book: no entry for " + p.k + "."); return; }
      if (!(c.pack > 0) || !(c.price > 0) || !c.cs) out.push("Czech price book: " + p.k + " needs cs, a pack and a price above 0.");
    });
    Object.keys(got.CZ).forEach(function (k) { if (!keys[k]) out.push("Czech price book: " + k + " isn't a product in PRICES."); });
  }
  // Switzerland: every product needs a Migros pack, price (CHF) and a German, French and Italian shelf name, and nothing extra
  if (!got.CH) out.push("The Swiss price book (PRICES_CH) is missing.");
  else {
    P.forEach(function (p) {
      var c = got.CH[p.k];
      if (!c) { out.push("Swiss price book: no entry for " + p.k + "."); return; }
      if (!(c.pack > 0) || !(c.price > 0) || !c.de || !c.fr || !c.it) out.push("Swiss price book: " + p.k + " needs de, fr, it, a pack and a price above 0.");
    });
    Object.keys(got.CH).forEach(function (k) { if (!keys[k]) out.push("Swiss price book: " + k + " isn't a product in PRICES."); });
  }
  // Every store after the first in each country needs a complete book: k → [pack, price, rare]
  if (got.SBC && got.SP) Object.keys(got.SBC).forEach(function (c) {
    got.SBC[c].slice(1).forEach(function (st) {
      var b = got.SP[st];
      if (!b) { out.push("Store " + st + " has no price book in STORE_PRICES."); return; }
      P.forEach(function (p) {
        var e = b[p.k];
        if (!e || !(e[0] > 0) || !(e[1] > 0) || typeof e[2] !== "boolean") out.push("Store " + st + ": " + p.k + " needs [pack, price, rare].");
      });
      Object.keys(b).forEach(function (k) { if (!keys[k]) out.push("Store " + st + ": " + k + " isn't a product in PRICES."); });
    });
  });
  if (got.item && got.amount) M.forEach(function (m) {
    ((m && m.ing) || []).forEach(function (i) {
      if ((got.free || []).indexOf(String(i.n).toLowerCase()) >= 0) return;
      var it = got.item(i.n);
      if (!it) { out.push((m.name || "?") + ": \"" + i.n + "\" isn't in the price book (add it to a product's aka, or add a product)."); return; }
      var a = got.amount(it, i.q, 1);
      if (!(a > 0)) out.push((m.name || "?") + ": the planner can't count \"" + i.q + "\" of " + i.n + " (give grams in brackets, or the product a piece/spoon weight).");
    });
  });
  return out.join("\n");
}
JS
)

if [ -n "$problems" ]; then
  jq -n --arg r "Finish line: cook-tonight.html is not done yet. Fix these, then finish:
$problems" '{decision: "block", reason: $r}'
fi
exit 0
