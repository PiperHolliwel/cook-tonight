#!/bin/bash
# Finish-line gate (Stop hook): when cook-tonight.html has uncommitted changes,
# Claude may only finish once the page script parses and all starter recipes (7 per meal time)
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
open(sys.argv[2] + "/meals.js", "w").write(block(r"// LABEL-RULES-START[^\n]*\n", r"// LABEL-RULES-END") + "\n" + block(r"// MEALS-START[^\n]*\n", r"// MEALS-END"))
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
    got = (0, eval)(read("meals.js") + "\n({ M: STARTER_MEALS, check: labelProblems, types: TYPES })");
    M = got.M; check = got.check;
  } catch (e) { out.push("STARTER_MEALS or the label rules cannot be read: " + e); }
  var TYPES_ = got.types || []; var want = 7 * TYPES_.length;
  if (M.length !== want) out.push("STARTER_MEALS has " + M.length + " meals, expected " + want + " (7 per meal time).");
  if (check) {
    // The label checker must catch a mislabelled meal, or it cannot be trusted
    var fake = check({ type: "breakfast", kcal: 300, diet: ["vegetarian", "vegan", "pescatarian"], contains: [], ing: [{ n: "Butter", q: "1" }, { n: "Bread", q: "1" }] });
    if (fake.length < 2) out.push("The label checker missed a fake vegan meal with butter and bread — the rules are broken.");
    TYPES_.forEach(function (t) {
      var n = M.filter(function (m) { return m && m.type === t; }).length;
      if (n !== 7) out.push("There are " + n + " " + t + " meals, expected 7.");
    });
  }
  var real = function (q) {
    // A real amount has a number or a measure word; "1 tsp, to taste" is fine, "to taste" alone is not
    return q && !/^\s*(to serve|to taste|as needed|optional)\s*$/i.test(q) &&
      /\d|½|¼|¾|handful|pinch|few|piece|clove|slice|bunch|sprig|head|stalk/i.test(q);
  };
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
    // Every recipe needs a Ukrainian version with the same ingredients and steps, in the same order
    var uk = m && m.uk, cyr = /[\u0400-\u04FF]/;
    if (!uk) { out.push(name + ": has no Ukrainian version (uk)."); return; }
    if (!uk.name || !cyr.test(uk.name) || !uk.d) out.push(name + ": Ukrainian name or description missing.");
    if (!Array.isArray(uk.ing) || uk.ing.length !== ing.length) out.push(name + ": Ukrainian version has " + (uk.ing || []).length + " ingredients, English has " + ing.length + ".");
    else uk.ing.forEach(function (i, k) { if (!i.n || !i.q) out.push(name + ": Ukrainian ingredient " + (k + 1) + " is empty."); });
    if (!Array.isArray(uk.steps) || uk.steps.length !== steps.length) out.push(name + ": Ukrainian version has " + (uk.steps || []).length + " steps, English has " + steps.length + ".");
    else uk.steps.forEach(function (x, k) { if (!x || !cyr.test(x)) out.push(name + ": Ukrainian step " + (k + 1) + " is empty or not Ukrainian."); });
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
