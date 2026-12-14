#!/usr/bin/env python3
"""Forkcast's local "brain": serves the page and remembers profiles in forkcast.db.

Practice version: signing in only needs an email, with no password. That is safe
only because this server answers this computer alone (127.0.0.1). It must get
real sign-in before it ever goes online.

Run it with:  python3 server.py
"""
import base64
import hashlib
import json
import re
import secrets
import sqlite3
import time
import urllib.error
import urllib.request
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

HOST = "127.0.0.1"
PORT = 8765
HERE = Path(__file__).resolve().parent
PAGE = HERE / "cook-tonight.html"
DB_PATH = HERE / "forkcast.db"
COOKIE = "forkcast_session"
# Small files beside the page for the phone edition (a fixed list: nothing else in the folder is ever served)
STATIC_FILES = {
    "/about.html": ("about.html", "text/html; charset=utf-8"),   # the Pick Meal story page
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/icon-192.png": ("icon-192.png", "image/png"),
    "/icon-512.png": ("icon-512.png", "image/png"),
    "/apple-touch-icon.png": ("apple-touch-icon.png", "image/png"),
}
MAX_BODY = 16 * 1024
MAX_PHOTO = 4 * 1024 * 1024   # the page shrinks photos first, so real ones are far smaller
# A photo must really be the kind of picture it says it is (checked by its first bytes)
PHOTO_TYPES = {
    "image/jpeg": lambda b: b[:3] == b"\xff\xd8\xff",
    "image/png": lambda b: b[:8] == b"\x89PNG\r\n\x1a\n",
    "image/webp": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP",
}
ALLOWED_HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
ALLOWED_ORIGINS = {f"http://{h}" for h in ALLOWED_HOSTS}

DIETS = {"vegetarian", "vegan", "pescatarian"}
AVOIDS = {"gluten", "dairy", "nuts", "eggs", "fish", "shellfish", "soy", "sesame"}
# My kitchen: what the person can cook with. Empty means "not told yet" (the planner then assumes everything).
KITCHEN = {"gas", "electric", "oven", "blender", "mixer", "microwave"}
# Cities live in the page (between CITIES-START and CITIES-END), so the phone edition has them too and there is one list.
# Each row: [id, Ukrainian, English, country, Swiss shelf language]. The city decides the country (and so the prices and currency).
def read_cities():
    text = PAGE.read_text(encoding="utf-8")
    block = re.search(r"// CITIES-START.*?const CITY_LIST = (\[.*?\n\]);", text, re.S)
    return json.loads(block.group(1))


CITY_ROWS = read_cities()
CITY_COUNTRY = {row[0]: row[3] for row in CITY_ROWS}
CITY_IDS = set(CITY_COUNTRY)
LANGS = {"en", "uk"}
COUNTRIES = """AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT
BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ
FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS
IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN
MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW
PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN
TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW""".split()
COUNTRY_SET = set(COUNTRIES)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  country TEXT NOT NULL,
  lang TEXT NOT NULL DEFAULT 'en',
  diet TEXT NOT NULL DEFAULT '[]',
  avoid TEXT NOT NULL DEFAULT '[]',
  other TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS cookbook (
  id INTEGER PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  recipe_id TEXT NOT NULL,
  recipe TEXT NOT NULL,
  first_cooked TEXT NOT NULL,
  last_cooked TEXT NOT NULL,
  times INTEGER NOT NULL DEFAULT 1,
  stars INTEGER CHECK (stars BETWEEN 1 AND 5),
  note TEXT NOT NULL DEFAULT '',
  visibility TEXT NOT NULL DEFAULT 'private',
  UNIQUE (user_id, recipe_id)
);
-- 🛒 Сільпо test (Olena, 2026-12-14): the key Сільпо gives after the person signs in on Сільпо's own page.
-- Kept only here (Сільпо's rule: tokens stay on the server), never sent to the page.
CREATE TABLE IF NOT EXISTS silpo_tokens (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  access TEXT NOT NULL,
  refresh TEXT NOT NULL DEFAULT '',
  expires REAL NOT NULL DEFAULT 0,
  connected_at TEXT NOT NULL
);
-- A sign-in that has started: the random state ties Сільпо's answer to the person who asked, for 10 minutes
CREATE TABLE IF NOT EXISTS silpo_pending (
  state TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  verifier TEXT NOT NULL,
  started REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS silpo_client (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  client_id TEXT NOT NULL,
  redirect TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS photos (
  user_id INTEGER NOT NULL,
  recipe_id TEXT NOT NULL,
  type TEXT NOT NULL,
  data BLOB NOT NULL,
  updated TEXT NOT NULL,
  PRIMARY KEY (user_id, recipe_id),
  FOREIGN KEY (user_id, recipe_id) REFERENCES cookbook (user_id, recipe_id) ON DELETE CASCADE
);
"""
# Cookbook rows with the time their photo was last changed (empty when there is none)
COOKBOOK_ROWS = """SELECT cookbook.*, photos.updated AS photo_at FROM cookbook
  LEFT JOIN photos ON photos.user_id = cookbook.user_id AND photos.recipe_id = cookbook.recipe_id"""
RECIPE_ID = re.compile(r"[a-z0-9-]{1,80}")


class ApiError(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)   # on every connection, so an emptied or replaced file can't break sign-up
    # Profiles made before cities existed get an empty city; they're asked for it on the planner
    columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
    if "city" not in columns:
        db.execute("ALTER TABLE users ADD COLUMN city TEXT NOT NULL DEFAULT ''")
    if "kitchen" not in columns:   # older profiles: "not told yet"
        db.execute("ALTER TABLE users ADD COLUMN kitchen TEXT NOT NULL DEFAULT ''")
    return db


def clean_email(value):
    email = value.strip().lower() if isinstance(value, str) else ""
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ApiError(400, "bad_email")
    return email


def clean_name(value):
    name = value.strip() if isinstance(value, str) else ""
    if not 1 <= len(name) <= 60 or any(ord(c) < 32 for c in name):
        raise ApiError(400, "bad_name")
    return name


def clean_country(value):
    if value not in COUNTRY_SET:
        raise ApiError(400, "bad_country")
    return value


def clean_city(value):
    if value not in CITY_IDS:
        raise ApiError(400, "bad_city")
    return value


def clean_lang(value):
    if value not in LANGS:
        raise ApiError(400, "bad_request")
    return value


def clean_list(value, allowed):
    if not isinstance(value, list) or not all(isinstance(x, str) and x in allowed for x in value):
        raise ApiError(400, "bad_request")
    return json.dumps(sorted(set(value)))


def clean_other(value):
    if not isinstance(value, str) or len(value) > 200:
        raise ApiError(400, "bad_request")
    return value


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def slug(text):
    # Same rule as the page's slug(), so a recipe's id always matches its English name
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def clean_recipe_id(value):
    if not isinstance(value, str) or not RECIPE_ID.fullmatch(value):
        raise ApiError(404, "not_found")
    return value


def clean_recipe(value):
    if not isinstance(value, dict):
        raise ApiError(400, "bad_request")
    name = value.get("name")
    if not isinstance(name, str) or not 1 <= len(name) <= 120:
        raise ApiError(400, "bad_request")
    recipe_id = value.get("id")
    if recipe_id != slug(name) or not RECIPE_ID.fullmatch(recipe_id):
        raise ApiError(400, "bad_request")
    if not isinstance(value.get("ing"), list) or not isinstance(value.get("steps"), list):
        raise ApiError(400, "bad_request")
    return recipe_id, json.dumps(value, ensure_ascii=False)


def clean_stars(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
        raise ApiError(400, "bad_request")
    return value


def clean_note(value):
    if not isinstance(value, str) or len(value) > 1000:
        raise ApiError(400, "bad_request")
    return value


def public_entry(row):
    return {
        "recipeId": row["recipe_id"], "recipe": json.loads(row["recipe"]), "firstCooked": row["first_cooked"],
        "lastCooked": row["last_cooked"], "times": row["times"], "stars": row["stars"], "note": row["note"],
        "visibility": row["visibility"], "photo": row["photo_at"] if "photo_at" in row.keys() else None,
    }


def public(user):
    return {
        "email": user["email"], "name": user["name"], "country": user["country"], "city": user["city"], "lang": user["lang"],
        "diet": [d for d in json.loads(user["diet"]) if d in DIETS], "avoid": [a for a in json.loads(user["avoid"]) if a in AVOIDS],
        "other": user["other"],
        "kitchen": [k for k in json.loads(user["kitchen"]) if k in KITCHEN] if user["kitchen"] else None,
    }


# ---------- 🛒 Сільпо test connection (Olena, 2026-12-14; this Mac only) ----------
# Сільпо's official door for apps (MCP, https://ai-factory.silpo.ua/). The person signs in on Сільпо's own page
# (phone + SMS code); we never see their password. The key stays in forkcast.db. Pick Meal only searches products
# and fills the cart: it never orders, pays, or reads orders, profile or bonuses. Сільпо's rules: act only for the
# person who signed in, no price comparison between shops, no bulk collection of prices.
SILPO = "https://mcp.silpo.ua"
SILPO_MCP = SILPO + "/mcp"
SILPO_REDIRECT = f"http://localhost:{PORT}/api/silpo/callback"
SILPO_UA = "PickMeal-local-test/0.1"


def silpo_http(url, data=None, headers=None, form=False):
    """One HTTPS call to mcp.silpo.ua only. Returns (status, headers, body text)."""
    if not url.startswith(SILPO + "/"):
        raise ApiError(400, "bad_request")
    h = {"User-Agent": SILPO_UA, **(headers or {})}
    body = None
    if data is not None:
        body = urlencode(data).encode() if form else json.dumps(data).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded" if form else "application/json"
    req = urllib.request.Request(url, data=body, headers=h, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, r.headers, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ApiError(502, "silpo_unreachable")


def silpo_client_id(db):
    row = db.execute("SELECT * FROM silpo_client WHERE id = 1").fetchone()
    if row and row["redirect"] == SILPO_REDIRECT:
        return row["client_id"]
    status, _, text = silpo_http(SILPO + "/register", {
        "client_name": "Pick Meal (local test)", "redirect_uris": [SILPO_REDIRECT],
        "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
        "token_endpoint_auth_method": "none"})
    try:
        client_id = json.loads(text)["client_id"]
    except (ValueError, KeyError, TypeError):
        print(f"Сільпо register failed: {status} {text[:300]}", flush=True)
        raise ApiError(502, "silpo_register")
    db.execute("INSERT OR REPLACE INTO silpo_client (id, client_id, redirect) VALUES (1, ?, ?)", (client_id, SILPO_REDIRECT))
    return client_id


def silpo_save_tokens(db, user_id, t):
    if not isinstance(t, dict) or not t.get("access_token"):
        raise ApiError(502, "silpo_token")
    db.execute("""INSERT OR REPLACE INTO silpo_tokens (user_id, access, refresh, expires, connected_at)
                  VALUES (?, ?, ?, ?, COALESCE((SELECT connected_at FROM silpo_tokens WHERE user_id = ?), ?))""",
               (user_id, t["access_token"], t.get("refresh_token") or "", time.time() + float(t.get("expires_in") or 3600) - 60, user_id, now()))


def silpo_access(db, user_id, force=False):
    row = db.execute("SELECT * FROM silpo_tokens WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        raise ApiError(409, "silpo_not_connected")
    if not force and row["expires"] > time.time():
        return row["access"]
    if not row["refresh"]:
        raise ApiError(409, "silpo_not_connected")
    status, _, text = silpo_http(SILPO + "/token", {"grant_type": "refresh_token", "refresh_token": row["refresh"],
                                                    "client_id": silpo_client_id(db), "resource": SILPO_MCP}, form=True)
    if status != 200:
        db.execute("DELETE FROM silpo_tokens WHERE user_id = ?", (user_id,))
        raise ApiError(409, "silpo_not_connected")
    silpo_save_tokens(db, user_id, json.loads(text))
    return db.execute("SELECT access FROM silpo_tokens WHERE user_id = ?", (user_id,)).fetchone()["access"]


def clean_silpo_items(value):
    """The shopping list the page sends: at most 60 products, each a name, how many packs, and the pack size."""
    if not isinstance(value, list) or not 1 <= len(value) <= 60:
        raise ApiError(400, "bad_request")
    out = []
    for it in value:
        if not isinstance(it, dict):
            raise ApiError(400, "bad_request")
        q, packs, size, unit = it.get("q"), it.get("packs"), it.get("size"), it.get("unit")
        if not isinstance(q, str) or not 1 <= len(q.strip()) <= 80 or re.search(r"[\x00-\x1f]", q):
            raise ApiError(400, "bad_request")
        if not isinstance(packs, int) or isinstance(packs, bool) or not 1 <= packs <= 20:
            raise ApiError(400, "bad_request")
        if not isinstance(size, (int, float)) or isinstance(size, bool) or not 0 < size <= 100000 or unit not in ("g", "ml", "pcs"):
            raise ApiError(400, "bad_request")
        out.append({"q": q.strip(), "packs": packs, "size": float(size), "unit": unit})
    return out


RATIO = re.compile(r"(\d+(?:[.,]\d+)?)\s*(кг|г|мл|л|шт)", re.I)


def silpo_pack(text):
    """'870г' → (870, 'g'), '1,5л' → (1500, 'ml'), '10шт' → (10, 'pcs'); None if it can't be read."""
    m = RATIO.search(text or "")
    if not m:
        return None
    n, u = float(m.group(1).replace(",", ".")), m.group(2).lower()
    return {"кг": (n * 1000, "g"), "г": (n, "g"), "л": (n * 1000, "ml"), "мл": (n, "ml"), "шт": (n, "pcs")}[u]


def silpo_pick(item, found):
    """From Сільпо's own search results (its order = how well they match), choose the product that covers the
    amount we need for the least money. Only Сільпо's own products are compared with each other."""
    need = item["packs"] * item["size"]
    stem = item["q"].split()[0].lower()[:4]
    best = None
    for rank, p in enumerate(found[:6]):
        if not isinstance(p, dict) or not p.get("id") or p.get("available") is False or (p.get("stock") is not None and p.get("stock") <= 0):
            continue
        if rank > 0 and stem not in str(p.get("name", "")).lower():
            continue   # beyond the top result, only products whose name starts like ours
        price = float(p.get("displayPrice") or p.get("price") or 0)
        if p.get("weighted"):   # sold by weight: quantity in kg, rounded up to Сільпо's step
            step = float(p.get("step") or 0.1)
            if item["unit"] != "g":
                continue
            qty = max(step, -(-need / 1000 // step) * step)
            cost = qty * float(p.get("price") or 0)
        else:
            pack = silpo_pack(p.get("displayRatio") or p.get("name"))
            if pack and pack[1] == item["unit"] and pack[0] > 0:
                qty = max(1, int(-(-need // pack[0])))
            else:
                qty = item["packs"]
            cost = qty * price
        cand = (cost + rank * 0.01, {"productId": p["id"], "companyId": p.get("companyId"), "branchId": p.get("branchId"), "quantity": round(qty, 3)}, p.get("name"))
        if best is None or cand[0] < best[0]:
            best = cand
    return best


def silpo_fill_cart(sess, items):
    names = {t.get("name") for t in (sess.rpc("tools/list", {}) or {}).get("tools", [])}
    mine = sess.tool("silpo_get_my_shopping_cart", {})
    if not mine.get("exists") or not mine.get("shoppingCartId"):
        raise ApiError(409, "silpo_no_cart")   # the person sets an address and delivery in the Сільпо app first
    cart_id = mine["shoppingCartId"]
    cart = (sess.tool("silpo_get_shopping_cart_by_id", {"shoppingCartId": cart_id}) or {}).get("cart") or {}
    ships = cart.get("shipments") or []
    branch = (ships[0].get("branchId") if ships else None) or cart.get("branchId")
    dtype = cart.get("deliveryType")
    if not branch or not dtype:
        print("Сільпо cart without branch/delivery:", sorted(cart.keys()), flush=True)
        raise ApiError(409, "silpo_no_cart")
    slot = cart.get("timeslot") or {}
    try:   # a fresh delivery slot just for searching (the cart's own slot is left as the person set it)
        slots = sess.tool("silpo_get_time_slots", {"branchId": branch, "deliveryTypes": [dtype],
                                                   "start": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "limit": 10}).get("slots") or []
        slot = next((x for x in slots if x.get("available")), slot)
    except ApiError:
        pass
    picks, missing = [], []
    for i in range(0, len(items), 30):
        part = items[i:i + 30]
        res = sess.tool("silpo_find_products_batch", {"branchId": branch, "deliveryType": dtype, "timeslotStart": slot.get("start"),
                                                      "timeslotEnd": slot.get("end"), "products": [x["q"] for x in part], "limit": 6})
        by_q = {q.get("query"): q.get("products") or [] for q in res.get("queries") or [] if isinstance(q, dict)}
        for x in part:
            best = silpo_pick(x, by_q.get(x["q"], []))
            if best:
                picks.append((x["q"], best[1]))
            else:
                missing.append(x["q"])
    if picks:
        products = [dict(p, companyId=p["companyId"] or (ships[0].get("companyId") if ships else None), branchId=p["branchId"] or branch) for _, p in picks]
        if "silpo_add_cart_products" in names:
            sess.tool("silpo_add_cart_products", {"shoppingCartId": cart_id, "products": products})
        else:
            sess.tool("silpo_add_or_update_cart_products", {"shoppingCartId": cart_id, "products": products, "addQuantity": False})
    # Re-read the cart: say only what really went in
    after = sess.tool("silpo_get_shopping_cart_by_id", {"shoppingCartId": cart_id}) or {}
    in_cart = {str(p.get("productId")) for s_ in (after.get("cart") or {}).get("shipments") or [] for p in s_.get("products") or []}
    added = [q for q, p in picks if str(p["productId"]) in in_cart]
    missing += [q for q, p in picks if str(p["productId"]) not in in_cart]
    link = after.get("checkoutWebLink") or "https://silpo.ua/"
    if not str(link).startswith("https://"):
        link = "https://silpo.ua/"
    return {"added": added, "missing": missing, "link": link}


class SilpoSession:
    """A short MCP conversation with Сільпо for one person: initialize once, then call tools."""
    def __init__(self, db, user_id):
        self.db, self.user_id, self.sid, self.n = db, user_id, None, 0
        self.access = silpo_access(db, user_id)
        self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "pick-meal-local", "version": "0.1"}})
        self.rpc("notifications/initialized", None, note=True)

    def rpc(self, method, params, note=False, retried=False):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if not note:
            self.n += 1
            msg["id"] = self.n
        h = {"Authorization": "Bearer " + self.access, "Accept": "application/json, text/event-stream",
             "MCP-Protocol-Version": "2025-06-18"}
        if self.sid:
            h["Mcp-Session-Id"] = self.sid
        for attempt in range(3):
            status, headers, text = silpo_http(SILPO_MCP, msg, h)
            if status != 429:
                break
            time.sleep(1.5 * (attempt + 1))   # Сільпо asks for a gentle back-off
        if status == 401 and not retried:
            self.access = silpo_access(self.db, self.user_id, force=True)
            return self.rpc(method, params, note, retried=True)
        if status == 401:
            raise ApiError(409, "silpo_not_connected")
        if headers and headers.get("Mcp-Session-Id"):
            self.sid = headers.get("Mcp-Session-Id")
        if note:
            return None
        if status >= 400:
            print(f"Сільпо {method}: {status} {text[:300]}", flush=True)
            raise ApiError(502, "silpo_error")
        reply = None
        if "text/event-stream" in (headers.get("Content-Type") or ""):
            for line in text.splitlines():
                if line.startswith("data:"):
                    try:
                        m = json.loads(line[5:].strip())
                    except ValueError:
                        continue
                    if isinstance(m, dict) and m.get("id") == msg["id"]:
                        reply = m
        else:
            try:
                reply = json.loads(text)
            except ValueError:
                reply = None
        if not isinstance(reply, dict):
            raise ApiError(502, "silpo_error")
        if "error" in reply:
            print(f"Сільпо {method}: {reply['error']}", flush=True)
            raise ApiError(502, "silpo_error")
        return reply.get("result")

    def tool(self, name, args):
        """Call one Сільпо tool; returns its JSON answer (structured or parsed from text)."""
        result = self.rpc("tools/call", {"name": name, "arguments": args}) or {}
        if result.get("isError"):
            text = " ".join(c.get("text", "") for c in result.get("content", []) if isinstance(c, dict))
            print(f"Сільпо tool {name} said: {text[:400]}", flush=True)
            raise ApiError(502, "silpo_error")
        if result.get("structuredContent") is not None:
            return result["structuredContent"]
        texts = [c.get("text", "") for c in result.get("content", []) if isinstance(c, dict) and c.get("type") == "text"]
        for t in texts:
            try:
                return json.loads(t)
            except ValueError:
                pass
        return {"text": "\n".join(texts)}


class Handler(BaseHTTPRequestHandler):
    server_version = "Forkcast"
    sys_version = ""

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_PUT(self):
        self.route("PUT")

    def do_DELETE(self):
        self.route("DELETE")

    def route(self, method):
        path = urlsplit(self.path).path
        try:
            # Only pages opened from this computer's own address may talk to the brain
            if self.headers.get("Host") not in ALLOWED_HOSTS:
                raise ApiError(403, "forbidden")
            if method == "GET" and path in ("/", "/cook-tonight.html"):
                return self.send_page()
            if method == "GET" and path in STATIC_FILES:   # the phone-edition icon and manifest
                return self.send_static(path)
            if not path.startswith("/api/"):
                raise ApiError(404, "not_found")
            origin = self.headers.get("Origin")
            if origin is not None and origin not in ALLOWED_ORIGINS:
                raise ApiError(403, "forbidden")
            key, arg = path, None
            if path.startswith("/api/cookbook/"):
                key, arg = "/api/cookbook/*", path[len("/api/cookbook/"):]
                if arg.endswith("/photo"):
                    key, arg = "/api/cookbook/*/photo", arg[:-len("/photo")]
            action = {
                ("GET", "/api/countries"): self.countries,
                ("GET", "/api/cities"): self.cities,
                ("POST", "/api/signup"): self.signup,
                ("POST", "/api/signin"): self.signin,
                ("POST", "/api/signout"): self.signout,
                ("GET", "/api/me"): self.get_me,
                ("PUT", "/api/me"): self.put_me,
                ("DELETE", "/api/me"): self.delete_me,
                ("GET", "/api/cookbook"): self.list_cookbook,
                ("POST", "/api/cookbook"): self.add_cookbook,
                ("PUT", "/api/cookbook/*"): self.update_cookbook,
                ("DELETE", "/api/cookbook/*"): self.remove_cookbook,
                ("GET", "/api/cookbook/*/photo"): self.get_photo,
                ("PUT", "/api/cookbook/*/photo"): self.put_photo,
                ("DELETE", "/api/cookbook/*/photo"): self.remove_photo,
                ("GET", "/api/silpo"): self.silpo_status,
                ("POST", "/api/silpo/connect"): self.silpo_connect,
                ("GET", "/api/silpo/callback"): self.silpo_callback,
                ("POST", "/api/silpo/fill"): self.silpo_fill,
                ("DELETE", "/api/silpo"): self.silpo_disconnect,
            }.get((method, key))
            if action is None:
                raise ApiError(404, "not_found")
            db = connect()
            try:
                with db:   # saves everything before the reply goes out; undoes it all on an error
                    reply = action(db) if arg is None else action(db, arg)
            finally:
                db.close()
            if isinstance(reply, tuple) and reply[0] == "done":   # the little "you can close this tab" page after Сільпо sign-in
                ok = reply[1]
                body = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Pick Meal</title>"
                        "<body style='font:600 18px system-ui;background:#fdf6ec;color:#1c1a17;display:grid;place-items:center;min-height:90vh;text-align:center;padding:24px'>"
                        + ("<div><p style='font-size:48px;margin:0'>✅</p><p>Сільпо підключено до Pick Meal.<br>Можеш закрити цю вкладку й повернутися до списку.</p>"
                           "<p style='font-weight:400'>Silpo is connected. You can close this tab.</p></div>" if ok else
                           "<div><p style='font-size:48px;margin:0'>⚠️</p><p>Не вдалося підключити Сільпо. Закрий вкладку й спробуй ще раз.</p>"
                           "<p style='font-weight:400'>Couldn’t connect Silpo. Close this tab and try again.</p></div>")
                        + "<script>try{window.opener&&window.opener.postMessage('silpo-done',location.origin)}catch(e){}</script></body>").encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if isinstance(reply, bytes) or (isinstance(reply, tuple) and isinstance(reply[0], bytes)):
                return self.send_photo(*reply)
            self.send_json(*reply)
        except ApiError as e:
            self.send_json({"error": e.code}, e.status)
        except sqlite3.Error as e:
            self.log_error("database error: %s", e)
            self.send_json({"error": "server"}, 500)

    def send_static(self, path):
        name, content_type = STATIC_FILES[path]
        body = (HERE / name).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def send_page(self):
        body = PAGE.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status=200, cookie=None):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def send_photo(self, body, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "private, no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def read_photo(self):
        content_type = self.headers.get_content_type()
        if content_type not in PHOTO_TYPES:
            raise ApiError(415, "bad_photo")
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise ApiError(400, "bad_request")
        if length <= 0 or length > MAX_PHOTO:
            self.close_connection = True
            raise ApiError(413, "too_large")
        data = self.rfile.read(length)
        if len(data) != length or not PHOTO_TYPES[content_type](data):
            raise ApiError(400, "bad_photo")
        return content_type, data

    def read_json(self):
        if self.headers.get_content_type() != "application/json":
            raise ApiError(415, "bad_request")
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise ApiError(400, "bad_request")
        if length < 0 or length > MAX_BODY:
            self.close_connection = True
            raise ApiError(413, "too_large")
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except ValueError:
            raise ApiError(400, "bad_request")
        if not isinstance(data, dict):
            raise ApiError(400, "bad_request")
        return data

    def token(self):
        morsel = SimpleCookie(self.headers.get("Cookie", "")).get(COOKIE)
        return morsel.value if morsel else None

    def current_user(self, db):
        user = db.execute(
            "SELECT users.* FROM users JOIN sessions ON sessions.user_id = users.id WHERE sessions.token = ?",
            (self.token(),),
        ).fetchone()
        if user is None:
            raise ApiError(401, "signed_out")
        return user

    def start_session(self, db, user):
        token = secrets.token_urlsafe(32)
        db.execute("INSERT INTO sessions (token, user_id) VALUES (?, ?)", (token, user["id"]))
        cookie = f"{COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000"
        return public(user), 200, cookie

    def clear_cookie(self):
        return f"{COOKIE}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"

    def countries(self, db):
        return {"countries": COUNTRIES}, 200

    def cities(self, db):
        return {"cities": [{"id": r[0], "uk": r[1], "en": r[2], "country": r[3], "shelf": r[4] if len(r) > 4 else None} for r in CITY_ROWS]}, 200

    def signup(self, db):
        data = self.read_json()
        email = clean_email(data.get("email"))
        name = clean_name(data.get("name"))
        city = clean_city(data.get("city"))
        country = CITY_COUNTRY[city]   # the city decides the country (Ukraine or Czechia)
        lang = clean_lang(data.get("lang", "en"))
        diet = clean_list(data.get("diet", []), DIETS)
        avoid = clean_list(data.get("avoid", []), AVOIDS)
        other = clean_other(data.get("other", ""))
        kitchen = clean_list(data["kitchen"], KITCHEN) if "kitchen" in data else ""
        try:
            cursor = db.execute(
                "INSERT INTO users (email, name, country, city, lang, diet, avoid, other, kitchen, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (email, name, country, city, lang, diet, avoid, other, kitchen, now()),
            )
        except sqlite3.IntegrityError:
            raise ApiError(409, "email_taken")
        user = db.execute("SELECT * FROM users WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return self.start_session(db, user)

    def signin(self, db):
        email = clean_email(self.read_json().get("email"))
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user is None:
            raise ApiError(404, "no_profile")
        return self.start_session(db, user)

    def signout(self, db):
        db.execute("DELETE FROM sessions WHERE token = ?", (self.token(),))
        return {"ok": True}, 200, self.clear_cookie()

    def get_me(self, db):
        return public(self.current_user(db)), 200

    def put_me(self, db):
        user = self.current_user(db)
        data = self.read_json()
        cleaners = {
            "name": clean_name, "country": clean_country, "city": clean_city, "lang": clean_lang,
            "diet": lambda v: clean_list(v, DIETS), "avoid": lambda v: clean_list(v, AVOIDS), "other": clean_other,
            "kitchen": lambda v: clean_list(v, KITCHEN),
        }
        changes = {field: clean(data[field]) for field, clean in cleaners.items() if field in data}
        if "city" in changes:   # moving to a city in another country changes the prices and currency too
            changes["country"] = CITY_COUNTRY[changes["city"]]
        if changes:
            # Column names come from the fixed list above, never from the request
            columns = ", ".join(f"{field} = ?" for field in changes)
            db.execute(f"UPDATE users SET {columns} WHERE id = ?", (*changes.values(), user["id"]))
        return public(db.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()), 200

    def delete_me(self, db):
        user = self.current_user(db)
        db.execute("DELETE FROM users WHERE id = ?", (user["id"],))
        return {"ok": True}, 200, self.clear_cookie()

    # ---------- My cookbook: every query is limited to the signed-in person's own rows ----------
    def entry(self, db, user, recipe_id):
        row = db.execute(COOKBOOK_ROWS + " WHERE cookbook.user_id = ? AND cookbook.recipe_id = ?", (user["id"], recipe_id)).fetchone()
        if row is None:
            raise ApiError(404, "not_found")
        return row

    def list_cookbook(self, db):
        user = self.current_user(db)
        rows = db.execute(COOKBOOK_ROWS + " WHERE cookbook.user_id = ? ORDER BY cookbook.last_cooked DESC, cookbook.id DESC", (user["id"],))
        return {"entries": [public_entry(r) for r in rows]}, 200

    def add_cookbook(self, db):
        user = self.current_user(db)
        recipe_id, recipe = clean_recipe(self.read_json().get("recipe"))
        stamp = now()
        # Cooking it again counts once more and refreshes the date and the saved copy of the recipe
        db.execute(
            """INSERT INTO cookbook (user_id, recipe_id, recipe, first_cooked, last_cooked) VALUES (?, ?, ?, ?, ?)
               ON CONFLICT (user_id, recipe_id) DO UPDATE SET times = times + 1, last_cooked = excluded.last_cooked, recipe = excluded.recipe""",
            (user["id"], recipe_id, recipe, stamp, stamp),
        )
        return public_entry(self.entry(db, user, recipe_id)), 200

    def update_cookbook(self, db, recipe_id):
        user = self.current_user(db)
        recipe_id = clean_recipe_id(recipe_id)
        self.entry(db, user, recipe_id)
        data = self.read_json()
        cleaners = {"stars": clean_stars, "note": clean_note}
        changes = {field: clean(data[field]) for field, clean in cleaners.items() if field in data}
        if changes:
            # Column names come from the fixed list above, never from the request
            columns = ", ".join(f"{field} = ?" for field in changes)
            db.execute(f"UPDATE cookbook SET {columns} WHERE user_id = ? AND recipe_id = ?", (*changes.values(), user["id"], recipe_id))
        return public_entry(self.entry(db, user, recipe_id)), 200

    def remove_cookbook(self, db, recipe_id):
        user = self.current_user(db)
        recipe_id = clean_recipe_id(recipe_id)
        if db.execute("DELETE FROM cookbook WHERE user_id = ? AND recipe_id = ?", (user["id"], recipe_id)).rowcount == 0:
            raise ApiError(404, "not_found")
        return {"ok": True}, 200

    # ---------- Photos of cooked dishes: one per cookbook entry, only for its owner ----------
    def get_photo(self, db, recipe_id):
        user = self.current_user(db)
        recipe_id = clean_recipe_id(recipe_id)
        row = db.execute("SELECT type, data FROM photos WHERE user_id = ? AND recipe_id = ?", (user["id"], recipe_id)).fetchone()
        if row is None:
            raise ApiError(404, "not_found")
        return bytes(row["data"]), row["type"]

    def put_photo(self, db, recipe_id):
        user = self.current_user(db)
        recipe_id = clean_recipe_id(recipe_id)
        self.entry(db, user, recipe_id)   # only for a meal in this person's own cookbook
        content_type, data = self.read_photo()
        db.execute(
            """INSERT INTO photos (user_id, recipe_id, type, data, updated) VALUES (?, ?, ?, ?, ?)
               ON CONFLICT (user_id, recipe_id) DO UPDATE SET type = excluded.type, data = excluded.data, updated = excluded.updated""",
            (user["id"], recipe_id, content_type, data, now() + "." + secrets.token_hex(2)),
        )
        return public_entry(self.entry(db, user, recipe_id)), 200

    def remove_photo(self, db, recipe_id):
        user = self.current_user(db)
        recipe_id = clean_recipe_id(recipe_id)
        db.execute("DELETE FROM photos WHERE user_id = ? AND recipe_id = ?", (user["id"], recipe_id))
        return public_entry(self.entry(db, user, recipe_id)), 200

    # ---------- 🛒 Сільпо test (this Mac only) ----------
    def silpo_status(self, db):
        user = self.current_user(db)
        row = db.execute("SELECT connected_at FROM silpo_tokens WHERE user_id = ?", (user["id"],)).fetchone()
        return {"connected": row is not None, "since": row["connected_at"] if row else None}, 200

    def silpo_connect(self, db):
        user = self.current_user(db)
        self.read_json()
        db.execute("DELETE FROM silpo_pending WHERE started < ?", (time.time() - 600,))
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = secrets.token_urlsafe(24)
        client_id = silpo_client_id(db)
        db.execute("INSERT INTO silpo_pending (state, user_id, verifier, started) VALUES (?, ?, ?, ?)", (state, user["id"], verifier, time.time()))
        url = SILPO + "/authorize?" + urlencode({"response_type": "code", "client_id": client_id, "redirect_uri": SILPO_REDIRECT,
                                                 "state": state, "code_challenge": challenge, "code_challenge_method": "S256", "resource": SILPO_MCP})
        return {"url": url}, 200

    def silpo_callback(self, db):
        # Сільпо sends the browser back here after sign-in. No cookie arrives on this hop, so the random state
        # (made a moment ago for one person, valid 10 minutes, used once) says whose key this is.
        q = parse_qs(urlsplit(self.path).query)
        state, code = (q.get("state") or [""])[0], (q.get("code") or [""])[0]
        row = db.execute("SELECT * FROM silpo_pending WHERE state = ? AND started > ?", (state, time.time() - 600)).fetchone() if state else None
        if row is not None:
            db.execute("DELETE FROM silpo_pending WHERE state = ?", (state,))
        if row is None or not code:
            return ("done", False)
        status, _, text = silpo_http(SILPO + "/token", {"grant_type": "authorization_code", "code": code, "redirect_uri": SILPO_REDIRECT,
                                                        "client_id": silpo_client_id(db), "code_verifier": row["verifier"], "resource": SILPO_MCP}, form=True)
        if status != 200:
            print(f"Сільпо token failed: {status} {text[:300]}", flush=True)
            return ("done", False)
        silpo_save_tokens(db, row["user_id"], json.loads(text))
        try:   # for the test: list Сільпо's tools in the server window, so we can see what they expect
            tools = SilpoSession(db, row["user_id"]).rpc("tools/list", {}) or {}
            for t in tools.get("tools", []):
                if any(w in t.get("name", "") for w in ("cart", "find_products", "branch", "delivery")):
                    print("Сільпо tool", t.get("name"), json.dumps(t.get("inputSchema"), ensure_ascii=False)[:1500], flush=True)
        except ApiError:
            pass
        return ("done", True)

    def silpo_disconnect(self, db):
        user = self.current_user(db)
        row = db.execute("SELECT * FROM silpo_tokens WHERE user_id = ?", (user["id"],)).fetchone()
        if row is not None:
            try:   # tell Сільпо to cancel the key too
                silpo_http(SILPO + "/token", {"token": row["refresh"] or row["access"], "client_id": silpo_client_id(db)}, form=True)
            except ApiError:
                pass
            db.execute("DELETE FROM silpo_tokens WHERE user_id = ?", (user["id"],))
        return {"connected": False}, 200

    def silpo_fill(self, db):
        user = self.current_user(db)
        items = clean_silpo_items(self.read_json().get("items"))
        return silpo_fill_cart(SilpoSession(db, user["id"]), items), 200


def main():
    connect().close()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Forkcast is running at http://localhost:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
