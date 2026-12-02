# box: U1 · lane: DI · read BRIDGES.md before editing
"""
Driver accounts: create one, sign in, sign out, and say who is signed in.

    POST /account/create   {"email", "password", "name"?, "permit"?}  -> 201 {"token", "user"}
    POST /account/login    {"email", "password"}                      -> 200 {"token", "user"}
    GET  /account/me       Authorization: Bearer <token>              -> 200 {"user"}
    POST /account/update   {"name"?, "permit"?} + Authorization        -> 200 {"user"}
    POST /account/logout   Authorization                               -> 200 {}

What is stored (out/accounts/accounts.json, git-ignored, never committed):
  users:    email -> {email, name, permit, pw, created_at}. pw is "pbkdf2_sha256$<rounds>$<salt>$<hash>":
            the password itself is never stored, logged or sent back.
  sessions: sha256(token) -> {email, expires}. The token goes to the browser once; only its hash is kept,
            so a copied accounts file cannot be used to sign in as anyone.

What is never stored here: where a driver is, which spot they claimed. Accounts know who; the claim book knows
which spot, keyed by the page's driver id, exactly as before. Accounts are optional: everything works signed out.

Standard library only (hashlib, hmac, secrets), as BRIDGES.md requires on the server.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

PERMITS = ("any", "commuter", "resident", "faculty_staff", "visitor")
ROUNDS = 310_000                  # PBKDF2-HMAC-SHA256 work factor (OWASP's figure for this hash)
MIN_PASSWORD = 8
MAX_PASSWORD = 200                 # long enough for any passphrase, short enough that hashing stays cheap
SESSION_DAYS = 30
TRIES = 5                          # failed sign-ins per email ...
TRIES_WINDOW_S = 10 * 60           # ... per 10 minutes, then 429 until the window passes
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")


class AccountRefused(Exception):
    """A request the account book will not do. status is the HTTP code; code is for the page; message for the driver."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def hash_password(password: str, salt: bytes | None = None, rounds: int = ROUNDS) -> str:
    """why: a password must never be stored as itself, or one leaked file leaks every driver's password.
    boundary: PBKDF2-HMAC-SHA256 with a random 16-byte salt per user; returns one self-describing string.
    ugly: deliberately slow (about a quarter second); that is the point, and why sign-in attempts are limited.
    """
    salt = salt if salt is not None else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
    return f"pbkdf2_sha256${rounds}${salt.hex()}${digest.hex()}"


def password_matches(password: str, stored: str) -> bool:
    """Recompute with the stored salt and rounds; compare in constant time so timing gives nothing away."""
    try:
        scheme, rounds, salt, digest = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        again = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(rounds))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(again.hex(), digest)


# a real hash to check against when the email is unknown, so "no such user" takes as long as "wrong password"
_DUMMY = hash_password("not-a-real-password", salt=b"parkfind-dummy-s")


def _token_key(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _now() -> float:
    return time.time()


def _stamp(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def public(u: dict) -> dict:
    """The only view of a user that ever leaves the server: never the password hash."""
    return {"email": u["email"], "name": u["name"], "permit": u["permit"], "created_at": u["created_at"]}


class AccountBook:
    """Every account and session, kept in one JSON file. All changes under one lock; each change saved at once."""

    def __init__(self, path: Path | None):
        self._lock = threading.Lock()
        self._path = Path(path) if path else None
        self._users: dict[str, dict] = {}
        self._sessions: dict[str, dict] = {}
        self._fails: dict[str, list[float]] = {}     # email -> times of recent failed sign-ins (memory only)
        if self._path and self._path.exists():
            data = json.loads(self._path.read_text(encoding="utf-8"))
            self._users = data.get("users", {})
            self._sessions = data.get("sessions", {})

    def _save(self) -> None:
        """why: an account made a second ago must survive a restart.
        boundary: writes the whole file to a temporary name, then renames it over the old one.
        ugly: rename is atomic, so a crash mid-write leaves the old file whole, never half a file.
        """
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"users": self._users, "sessions": self._sessions}, indent=1), encoding="utf-8")
        os.replace(tmp, self._path)
        try:
            os.chmod(self._path, 0o600)   # only this user on this machine may read it
        except OSError:
            pass

    def _new_session(self, email: str) -> str:
        token = secrets.token_urlsafe(32)
        now = _now()
        self._sessions = {k: s for k, s in self._sessions.items() if s["expires"] > now}   # drop expired ones
        self._sessions[_token_key(token)] = {"email": email, "expires": now + SESSION_DAYS * 86400}
        return token

    @staticmethod
    def _clean(body: dict) -> tuple[str, str, str, str]:
        email = str(body.get("email", "")).strip().lower()
        password = body.get("password", "")
        name = str(body.get("name", "") or "").strip()
        permit = str(body.get("permit", "") or "any")
        if not isinstance(password, str):
            password = ""
        return email, password, name, permit

    def create(self, body: dict) -> dict:
        """why: a driver makes an account once, then is signed in on any browser with email and password.
        boundary: checks email shape, password length, name length and permit; stores the hash; starts a session.
        ugly: an email already in use is refused with 409 email_taken. That does tell a stranger the email has an
              account; every sign-up form that says "already registered" has the same trade-off.
        """
        email, password, name, permit = self._clean(body)
        if not EMAIL.match(email) or len(email) > 254:
            raise AccountRefused(400, "bad_email", "Enter a valid email, like you@school.edu.")
        if len(password) < MIN_PASSWORD:
            raise AccountRefused(400, "weak_password", f"Use at least {MIN_PASSWORD} characters.")
        if len(password) > MAX_PASSWORD:
            raise AccountRefused(400, "weak_password", f"Use at most {MAX_PASSWORD} characters.")
        if password.lower() == email or password.lower() == email.split("@")[0]:
            raise AccountRefused(400, "weak_password", "Don't use your email as your password.")
        if len(name) > 60:
            raise AccountRefused(400, "bad_name", "Use a name of 60 characters or fewer.")
        if permit not in PERMITS:
            raise AccountRefused(400, "bad_permit", "Pick one of the permits shown.")
        pw = hash_password(password)                      # slow: done before taking the lock
        with self._lock:
            if email in self._users:
                raise AccountRefused(409, "email_taken", "There's already an account with that email. Sign in instead.")
            user = {"email": email, "name": name or email.split("@")[0], "permit": permit, "pw": pw,
                    "created_at": _stamp(_now())}
            self._users[email] = user
            token = self._new_session(email)
            self._save()
            return {"token": token, "user": public(user)}

    def login(self, body: dict) -> dict:
        """why: sign in from any browser with the email and password chosen at sign-up.
        boundary: one generic refusal for unknown email and wrong password alike; 5 failures per email per 10 min.
        ugly: the limit is per email and in memory: it slows guessing one account, and resets on restart.
        """
        email, password, _, _ = self._clean(body)
        now = _now()
        with self._lock:
            recent = [t for t in self._fails.get(email, []) if t > now - TRIES_WINDOW_S]
            self._fails[email] = recent
            if len(recent) >= TRIES:
                raise AccountRefused(429, "too_many", "Too many tries. Wait 10 minutes and try again.")
            stored = self._users.get(email, {}).get("pw", _DUMMY)
        good = password_matches(password, stored) and email in self._users   # slow: outside the lock
        with self._lock:
            if not good:
                self._fails.setdefault(email, []).append(now)
                raise AccountRefused(401, "bad_login", "That email and password don't match an account.")
            self._fails.pop(email, None)
            token = self._new_session(email)
            self._save()
            return {"token": token, "user": public(self._users[email])}

    def who(self, token: str) -> dict:
        """The signed-in user for a token, or 401. Expired tokens are refused, never extended silently."""
        with self._lock:
            s = self._sessions.get(_token_key(token or ""))
            if s is None or s["expires"] <= _now() or s["email"] not in self._users:
                raise AccountRefused(401, "signed_out", "Please sign in again.")
            return self._users[s["email"]]

    def me(self, token: str) -> dict:
        return {"user": public(self.who(token))}

    def update(self, token: str, body: dict) -> dict:
        """Change the display name or permit of the signed-in user (never the email or password here)."""
        user = self.who(token)
        with self._lock:
            if "name" in body:
                name = str(body.get("name") or "").strip()
                if not name or len(name) > 60:
                    raise AccountRefused(400, "bad_name", "Use a name of 1 to 60 characters.")
                user["name"] = name
            if "permit" in body:
                if body.get("permit") not in PERMITS:
                    raise AccountRefused(400, "bad_permit", "Pick one of the permits shown.")
                user["permit"] = body["permit"]
            self._save()
            return {"user": public(user)}

    def logout(self, token: str) -> dict:
        """Forget this one session (other browsers stay signed in). Signing out twice is not an error."""
        with self._lock:
            if self._sessions.pop(_token_key(token or ""), None) is not None:
                self._save()
        return {}
