#!/usr/bin/env python3
# box: T7 · lane: DI · read BRIDGES.md before editing
"""
Driver accounts (parkfind/accounts.py) through the real HTTP handler.

    python tests/test_accounts.py

Uses a scratch accounts file in out/test_accounts (never out/accounts). Checks: create, duplicate email,
weak password, bad email, sign in, wrong password and unknown email give the same answer, 5 failures then 429,
/account/me with and without a token, update permit, sign out ends that session only, an account survives a
restart, the file holds no password and no token, no response ever carries the password hash, and an
oversized body is refused unread. Exits 1 at the first wrong answer.
"""

import json
import shutil
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from parkfind.accounts import AccountBook                 # noqa: E402
from parkfind.claims import ClaimBook                     # noqa: E402
from parkfind.clock import make_clock                     # noqa: E402
from parkfind.lastseen import load_layout                 # noqa: E402
from parkfind.reports import ReportBook                   # noqa: E402
from parkfind.server import make_handler                  # noqa: E402

SCRATCH = HERE / "out" / "test_accounts"
STORE = SCRATCH / "accounts.json"
PASSWORD = "correct horse battery"
seen = []


def fail(name, detail):
    print(f"FAIL {name}: {detail}")
    sys.exit(1)


def ok(name, detail=""):
    print(f"PASS {name}" + (f"  ({detail})" if detail else ""))


def serve(book):
    handler = make_handler(HERE / "out" / "latest", load_layout(), make_clock(start="2026-09-21T12:15:00Z", speed=0),
                           ClaimBook(), ReportBook(), accounts=book)

    class Quiet(handler):
        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def call(base, path, body=None, token=None, raw=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    req = urllib.request.Request(base + "/account" + path, data=data, headers=headers,
                                 method="GET" if data is None else "POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            code, text = r.status, r.read().decode()
    except urllib.error.HTTPError as err:
        code, text = err.code, err.read().decode()
    seen.append(text)
    return code, json.loads(text) if text else {}


def expect(name, got, code, field=None):
    status, body = got
    if status != code or (field and body.get("code") != field):
        fail(name, f"expected {code} {field or ''}, got {status} {body}")
    ok(name, f"{code}" + (f" {field}" if field else ""))
    return body


def main():
    shutil.rmtree(SCRATCH, ignore_errors=True)
    server, base = serve(AccountBook(STORE))
    try:
        made = expect("create account", call(base, "/create", {"email": "Day@Stetson.edu", "password": PASSWORD,
                                                               "name": "Day", "permit": "commuter"}), 201)
        if made["user"] != {"email": "day@stetson.edu", "name": "Day", "permit": "commuter",
                            "created_at": made["user"]["created_at"]} or len(made["token"]) < 40:
            fail("create account", f"unexpected answer {made}")
        expect("same email again (any case)", call(base, "/create", {"email": "DAY@stetson.edu", "password": PASSWORD}),
               409, "email_taken")
        expect("short password", call(base, "/create", {"email": "a@b.edu", "password": "short"}), 400, "weak_password")
        expect("email as password", call(base, "/create", {"email": "abc@b.edu", "password": "abc@b.edu"}), 400,
               "weak_password")
        expect("bad email", call(base, "/create", {"email": "not-an-email", "password": PASSWORD}), 400, "bad_email")
        expect("bad permit", call(base, "/create", {"email": "c@b.edu", "password": PASSWORD, "permit": "vip"}), 400,
               "bad_permit")

        signed = expect("sign in", call(base, "/login", {"email": "day@stetson.edu", "password": PASSWORD}), 200)
        token = signed["token"]
        wrong = expect("wrong password", call(base, "/login", {"email": "day@stetson.edu", "password": "nope-nope"}),
                       401, "bad_login")
        unknown = expect("unknown email", call(base, "/login", {"email": "who@stetson.edu", "password": PASSWORD}),
                         401, "bad_login")
        if wrong["message"] != unknown["message"]:
            fail("same answer", "wrong password and unknown email must read the same")
        ok("same answer", "wrong password and unknown email cannot be told apart")

        for _ in range(4):
            call(base, "/login", {"email": "day@stetson.edu", "password": "nope-nope"})
        expect("too many tries", call(base, "/login", {"email": "day@stetson.edu", "password": PASSWORD}), 429, "too_many")

        me = expect("who am I", call(base, "/me", token=token), 200)
        if me["user"]["email"] != "day@stetson.edu":
            fail("who am I", f"{me}")
        expect("no token", call(base, "/me"), 401, "signed_out")
        expect("made-up token", call(base, "/me", token="x" * 43), 401, "signed_out")
        upd = expect("change permit", call(base, "/update", {"permit": "resident"}, token=token), 200)
        if upd["user"]["permit"] != "resident":
            fail("change permit", f"{upd}")
        expect("bad permit change", call(base, "/update", {"permit": "vip"}, token=token), 400, "bad_permit")
        expect("too big", call(base, "/login", raw=b"{" + b" " * 9000 + b"}"), 413, "too_big")
        expect("not JSON", call(base, "/login", raw=b"email=a&password=b"), 400, "bad_json")

        first = made["token"]
        expect("sign out", call(base, "/logout", {}, token=token), 200)
        expect("signed out token", call(base, "/me", token=token), 401, "signed_out")
        expect("other session still in", call(base, "/me", token=first), 200)
    finally:
        server.shutdown()
        server.server_close()

    stored = STORE.read_text()
    if PASSWORD in stored or token in stored or first in stored:
        fail("nothing secret on disk", "the accounts file holds a password or a token")
    if "pbkdf2_sha256$" not in stored:
        fail("nothing secret on disk", "no password hash in the file")
    ok("nothing secret on disk", "only salted PBKDF2 hashes and hashed tokens")
    if any("pbkdf2" in s or '"pw"' in s for s in seen):
        fail("no hash in answers", "a response carried the password hash")
    ok("no hash in answers", f"{len(seen)} responses checked")

    server, base = serve(AccountBook(STORE))   # a restart: same file, fresh server
    try:
        expect("survives restart: session", call(base, "/me", token=first), 200)
        expect("survives restart: sign in", call(base, "/login", {"email": "day@stetson.edu", "password": PASSWORD}), 200)
    finally:
        server.shutdown()
        server.server_close()
    print("ALL PASS")


if __name__ == "__main__":
    main()
