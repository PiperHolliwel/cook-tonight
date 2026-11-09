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
ALLOWED_HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
ALLOWED_ORIGINS = {f"http://{h}" for h in ALLOWED_HOSTS}

DIETS = {"vegetarian", "vegan", "pescatarian", "light"}
AVOIDS = {"gluten", "dairy", "nuts", "eggs"}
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
"""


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


def public(user):
    return {
        "email": user["email"], "name": user["name"], "country": user["country"], "lang": user["lang"],
        "diet": json.loads(user["diet"]), "avoid": json.loads(user["avoid"]), "other": user["other"],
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
            action = {
                ("GET", "/api/countries"): self.countries,
                ("POST", "/api/signup"): self.signup,
                ("POST", "/api/signin"): self.signin,
                ("POST", "/api/signout"): self.signout,
                ("GET", "/api/me"): self.get_me,
                ("PUT", "/api/me"): self.put_me,
                ("DELETE", "/api/me"): self.delete_me,
            }.get((method, path))
            if action is None:
                raise ApiError(404, "not_found")
            db = connect()
            try:
                with db:   # saves everything before the reply goes out; undoes it all on an error
                    reply = action(db)
            finally:
                db.close()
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

    def signup(self, db):
        data = self.read_json()
        email = clean_email(data.get("email"))
        name = clean_name(data.get("name"))
        country = clean_country(data.get("country"))
        lang = clean_lang(data.get("lang", "en"))
        try:
            cursor = db.execute(
                "INSERT INTO users (email, name, country, lang, created_at) VALUES (?, ?, ?, ?, ?)",
                (email, name, country, lang, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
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
            "name": clean_name, "country": clean_country, "lang": clean_lang,
            "diet": lambda v: clean_list(v, DIETS), "avoid": lambda v: clean_list(v, AVOIDS), "other": clean_other,
        }
        changes = {field: clean(data[field]) for field, clean in cleaners.items() if field in data}
        if changes:
            # Column names come from the fixed list above, never from the request
            columns = ", ".join(f"{field} = ?" for field in changes)
            db.execute(f"UPDATE users SET {columns} WHERE id = ?", (*changes.values(), user["id"]))
        return public(db.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()), 200

    def delete_me(self, db):
        user = self.current_user(db)
        db.execute("DELETE FROM users WHERE id = ?", (user["id"],))
        return {"ok": True}, 200, self.clear_cookie()


def main():
    connect().close()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Forkcast is running at http://localhost:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
