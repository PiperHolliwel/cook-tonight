#!/usr/bin/env python3
"""Forkcast's local "brain": serves the page and remembers profiles in forkcast.db.

Practice version: signing in only needs an email, with no password. That is safe
only because this server answers this computer alone (127.0.0.1). It must get
real sign-in before it ever goes online.

Run it with:  python3 server.py
"""
import json
import re
import secrets
import sqlite3
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HOST = "127.0.0.1"
PORT = 8765
HERE = Path(__file__).resolve().parent
PAGE = HERE / "cook-tonight.html"
DB_PATH = HERE / "forkcast.db"
COOKIE = "forkcast_session"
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
# Cities where FORKCAST has a price book: Ukraine (АТБ, Сільпо, Фора, Novus…) and Czechia (Lidl, Albert, Penny…),
# each with "other". The city decides the country (and so the prices and currency). (id, Ukrainian, English)
CITIES = [
    ("kyiv", "Київ", "Kyiv"), ("lviv", "Львів", "Lviv"), ("dnipro", "Дніпро", "Dnipro"), ("odesa", "Одеса", "Odesa"),
    ("kharkiv", "Харків", "Kharkiv"), ("zaporizhzhia", "Запоріжжя", "Zaporizhzhia"), ("vinnytsia", "Вінниця", "Vinnytsia"),
    ("poltava", "Полтава", "Poltava"), ("chernihiv", "Чернігів", "Chernihiv"), ("sumy", "Суми", "Sumy"),
    ("zhytomyr", "Житомир", "Zhytomyr"), ("cherkasy", "Черкаси", "Cherkasy"), ("khmelnytskyi", "Хмельницький", "Khmelnytskyi"),
    ("rivne", "Рівне", "Rivne"), ("lutsk", "Луцьк", "Lutsk"), ("ternopil", "Тернопіль", "Ternopil"),
    ("ivano-frankivsk", "Івано-Франківськ", "Ivano-Frankivsk"), ("uzhhorod", "Ужгород", "Uzhhorod"),
    ("chernivtsi", "Чернівці", "Chernivtsi"), ("kropyvnytskyi", "Кропивницький", "Kropyvnytskyi"),
    ("mykolaiv", "Миколаїв", "Mykolaiv"), ("kherson", "Херсон", "Kherson"), ("kryvyi-rih", "Кривий Ріг", "Kryvyi Rih"),
    ("bila-tserkva", "Біла Церква", "Bila Tserkva"), ("kremenchuk", "Кременчук", "Kremenchuk"),
    ("kamianske", "Кам’янське", "Kamianske"), ("brovary", "Бровари", "Brovary"), ("irpin", "Ірпінь", "Irpin"),
    ("boryspil", "Бориспіль", "Boryspil"), ("bucha", "Буча", "Bucha"), ("uman", "Умань", "Uman"),
    ("mukachevo", "Мукачево", "Mukachevo"), ("drohobych", "Дрогобич", "Drohobych"), ("kolomyia", "Коломия", "Kolomyia"),
    ("kovel", "Ковель", "Kovel"), ("pavlohrad", "Павлоград", "Pavlohrad"), ("nikopol", "Нікополь", "Nikopol"),
    ("oleksandriia", "Олександрія", "Oleksandriia"), ("kamianets-podilskyi", "Кам’янець-Подільський", "Kamianets-Podilskyi"),
    ("berdychiv", "Бердичів", "Berdychiv"), ("izmail", "Ізмаїл", "Izmail"), ("chornomorsk", "Чорноморськ", "Chornomorsk"),
    ("smila", "Сміла", "Smila"), ("konotop", "Конотоп", "Konotop"), ("shostka", "Шостка", "Shostka"), ("stryi", "Стрий", "Stryi"),
    ("kramatorsk", "Краматорськ", "Kramatorsk"), ("sloviansk", "Слов’янськ", "Sloviansk"), ("fastiv", "Фастів", "Fastiv"),
    ("vyshhorod", "Вишгород", "Vyshhorod"), ("other", "Інше місто в Україні", "Other city in Ukraine"),
]
CZ_CITIES = [
    ("praha", "Прага", "Prague"), ("brno", "Брно", "Brno"), ("ostrava", "Острава", "Ostrava"), ("plzen", "Пльзень", "Plzeň"),
    ("liberec", "Ліберець", "Liberec"), ("olomouc", "Оломоуць", "Olomouc"), ("ceske-budejovice", "Чеські Будейовиці", "České Budějovice"),
    ("hradec-kralove", "Градець-Кралове", "Hradec Králové"), ("usti-nad-labem", "Усті-над-Лабем", "Ústí nad Labem"),
    ("pardubice", "Пардубіце", "Pardubice"), ("zlin", "Злін", "Zlín"), ("kladno", "Кладно", "Kladno"), ("most", "Мост", "Most"),
    ("opava", "Опава", "Opava"), ("karvina", "Карвіна", "Karviná"), ("frydek-mistek", "Фрідек-Містек", "Frýdek-Místek"),
    ("jihlava", "Їглава", "Jihlava"), ("teplice", "Тепліце", "Teplice"), ("karlovy-vary", "Карлові Вари", "Karlovy Vary"),
    ("chomutov", "Хомутов", "Chomutov"), ("decin", "Дечин", "Děčín"), ("mlada-boleslav", "Млада-Болеслав", "Mladá Boleslav"),
    ("jablonec", "Яблонець-над-Нисою", "Jablonec nad Nisou"), ("prostejov", "Простейов", "Prostějov"), ("prerov", "Пршеров", "Přerov"),
    ("tabor", "Табор", "Tábor"), ("znojmo", "Зноймо", "Znojmo"), ("kolin", "Колін", "Kolín"), ("pribram", "Пршибрам", "Příbram"),
    ("cheb", "Хеб", "Cheb"), ("trutnov", "Трутнов", "Trutnov"), ("pisek", "Пісек", "Písek"), ("kromeriz", "Кромержиж", "Kroměříž"),
    ("other-cz", "Інше місто в Чехії", "Other city in Czechia"),
]
CITY_COUNTRY = {c[0]: "UA" for c in CITIES} | {c[0]: "CZ" for c in CZ_CITIES}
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
            }.get((method, key))
            if action is None:
                raise ApiError(404, "not_found")
            db = connect()
            try:
                with db:   # saves everything before the reply goes out; undoes it all on an error
                    reply = action(db) if arg is None else action(db, arg)
            finally:
                db.close()
            if isinstance(reply, bytes) or (isinstance(reply, tuple) and isinstance(reply[0], bytes)):
                return self.send_photo(*reply)
            self.send_json(*reply)
        except ApiError as e:
            self.send_json({"error": e.code}, e.status)
        except sqlite3.Error as e:
            self.log_error("database error: %s", e)
            self.send_json({"error": "server"}, 500)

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
        rows = [(c, "UA") for c in CITIES] + [(c, "CZ") for c in CZ_CITIES]
        return {"cities": [{"id": c[0], "uk": c[1], "en": c[2], "country": country} for c, country in rows]}, 200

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


def main():
    connect().close()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Forkcast is running at http://localhost:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
