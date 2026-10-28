#!/bin/bash
# Finish-line gate (Stop hook): when cook-tonight.html has uncommitted changes,
# Claude may only finish once the page script parses and every starter recipe
# passes the recipe rules. Otherwise the stop is blocked with the reason.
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
m = re.search(r"<script>(.*)</script>", s, re.S)
open(sys.argv[2] + "/page.js", "w").write(m.group(1) if m else "")
a = re.search(r"const STARTER_MEALS = (\[.*?\n\]);", s, re.S)
open(sys.argv[2] + "/meals.js", "w").write(a.group(1) if a else "[]")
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
  var M = [];
  try { M = (0, eval)("(" + read("meals.js") + ")"); } catch (e) { out.push("STARTER_MEALS can't be read: " + e); }
  if (M.length !== 20) out.push("STARTER_MEALS has " + M.length + " meals, expected 20.");
  var real = function (q) {
    // A real amount has a number or a measure word; "1 tsp, to taste" is fine, "to taste" alone is not
    return q && !/^\s*(to serve|to taste|as needed|optional)\s*$/i.test(q) &&
      /\d|½|¼|¾|handful|pinch|few|piece|clove|slice|bunch|sprig|head|stalk/i.test(q);
  };
  M.forEach(function (m) {
    var name = (m && m.name) || "(unnamed meal)";
    if (!m || !m.e || !m.name || !m.d || !(m.t > 0)) out.push(name + ": missing emoji, name, description or time.");
    var ing = (m && m.ing) || [], steps = (m && m.steps) || [];
    if (ing.length < 5 || ing.length > 10) out.push(name + ": has " + ing.length + " ingredients (needs 5-10).");
    ing.forEach(function (i) { if (!real(i.q)) out.push(name + ": \"" + i.n + "\" has no real amount (\"" + (i.q || "") + "\")."); });
    if (steps.length < 4 || steps.length > 7) out.push(name + ": has " + steps.length + " steps (needs 4-7).");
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
