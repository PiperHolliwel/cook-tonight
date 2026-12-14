#!/bin/bash
# FORKCAST gap report: what the recipe collection has, per meal time, so a new round of recipes fills real gaps.
# Prices: Kyiv = АТБ (PRICES), Prague = Lidl (PRICES_CZ), Zurich = Migros (PRICES_CH); cost per portion counts only the amounts used (no pantry basics).
# Usage: .claude/skills/forkcast-recipe-round/gap-report.sh   (macOS: uses python3 + osascript, nothing to install)
cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../../..}" || exit 1
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
python3 -I - cook-tonight.html "$tmp/all.js" <<'PY'
import re, sys
s = open(sys.argv[1]).read()
b = lambda a, z: re.search(a + r"(.*?)" + z, s, re.S).group(1)
open(sys.argv[2], "w").write(b(r"// LABEL-RULES-START[^\n]*\n", r"// LABEL-RULES-END") + "\n" + b(r"// MEALS-START[^\n]*\n", r"// MEALS-END") + "\n" + b(r"// PRICES-START[^\n]*\n", r"// PRICES-END"))
PY
F="$tmp/all.js" osascript -l JavaScript - <<'JS'
ObjC.import("Foundation");
function run() {
  var t = $.NSString.stringWithContentsOfFileEncodingError($.NSProcessInfo.processInfo.environment.objectForKey("F").js, 4, null).js;
  var g = (0, eval)(t + "\n({ M: STARTER_MEALS, CZ: PRICES_CZ, CH: PRICES_CH, item: priceItemFor, amt: amountIn, free: FREE_INGREDIENTS, T: TYPES })");
  function cost(m, book) {
    var s = 0;
    m.ing.forEach(function (i) {
      if (g.free.indexOf(i.n.toLowerCase()) >= 0) return;
      var it = g.item(i.n); if (!it || it.pantry) return;
      var b = book && g[book][it.k], pk = b ? b.pack : it.pack, pr = b ? b.price : it.price;
      s += g.amt(it, i.q, 1) / pk * pr;
    });
    return s / 2;
  }
  var has = function (m, d) { return (m.diet || []).indexOf(d) >= 0; };
  var row = function (cells) { return cells.map(function (c, k) { var x = String(c); return k ? ("     " + x).slice(-6) : (x + "          ").slice(0, 10); }).join(" "); };
  var out = ["FORKCAST gap report — " + g.M.length + " recipes", "cheap = ≤ 40 ₴ (Kyiv, АТБ), ≤ 25 Kč (Prague, Lidl) and ≤ 3.50 CHF (Zurich, Migros) a portion; treat = ≥ 80 ₴ or ≥ 50 Kč or ≥ 8 CHF", "",
    row(["meal time", "all", "vegan", "veg", "meat", "fish", "nocook", "gas", "≤30m", "cheap", "treat", "₴ med", "Kč med", "CHF md"])];
  g.T.forEach(function (ty) {
    var ms = g.M.filter(function (m) { return m.type === ty; });
    var ua = ms.map(function (m) { return cost(m, null); }), cz = ms.map(function (m) { return cost(m, "CZ"); }), ch = ms.map(function (m) { return cost(m, "CH"); });
    var med = function (a, d) { var b = a.slice().sort(function (x, y) { return x - y; }); return (b[b.length >> 1] || 0).toFixed(d || 0); };
    out.push(row([ty, ms.length,
      ms.filter(function (m) { return has(m, "vegan"); }).length,
      ms.filter(function (m) { return has(m, "vegetarian"); }).length,
      ms.filter(function (m) { return !has(m, "pescatarian"); }).length,
      ms.filter(function (m) { return has(m, "pescatarian") && !has(m, "vegetarian"); }).length,
      ms.filter(function (m) { return !(m.tools || []).length; }).length,
      ms.filter(function (m) { return (m.tools || []).every(function (x) { return x === "hob"; }); }).length,
      ms.filter(function (m) { return m.t <= 30; }).length,
      ms.filter(function (m, k) { return ua[k] <= 40 && cz[k] <= 25 && ch[k] <= 3.5; }).length,
      ms.filter(function (m, k) { return ua[k] >= 80 || cz[k] >= 50 || ch[k] >= 8; }).length,
      med(ua), med(cz), med(ch, 1)]));
  });
  var cu = {}, co = {};
  g.M.forEach(function (m) { cu[m.cuisine || "(no label)"] = (cu[m.cuisine || "(no label)"] || 0) + 1; co[m.country || "international"] = (co[m.country || "international"] || 0) + 1; });
  out.push("", "cuisine: " + Object.keys(cu).sort().map(function (k) { return k + " " + cu[k]; }).join(", "));
  out.push("country: " + Object.keys(co).sort().map(function (k) { return k + " " + co[k]; }).join(", "));
  var use = {};
  g.M.forEach(function (m) { m.ing.forEach(function (i) { var it = g.item(i.n); if (it && !it.pantry) use[it.en] = (use[it.en] || 0) + 1; }); });
  var top = Object.keys(use).sort(function (a, b) { return use[b] - use[a]; });
  out.push("most used products: " + top.slice(0, 12).map(function (k) { return k + " " + use[k]; }).join(", "));
  out.push("used once: " + top.filter(function (k) { return use[k] === 1; }).length + " products");
  return out.join("\n");
}
JS
