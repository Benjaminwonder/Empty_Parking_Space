#!/usr/bin/env python3
# box: T6 · lane: DI · read BRIDGES.md before editing
"""
S1-DI-1, S1-DI-2, S1-DI-3, S1-DI-4: the site registry and the directory endpoints.

    python tests/test_sites.py

Checks, in order:
  - every package in sites/ loads; Stetson is live, the rest as their cards say
  - check_card catches each broken field; a scratch copy with a missing outline stops the real server with
    one line naming the file and the field
  - GET /sites: 200, one card per site, short Cache-Control, and every card has exactly the SK-SITE keys
    (an allow-list: any extra key fails, whatever it is)
  - a private site's card has exactly the same keys, with access private; an extra key on a card is refused
  - nothing but cards in the directory: no stall ids, cameras, sensors or permit classes anywhere in it
  - GET /sites/<id>/package and /roads: content of the files for a live site; JSON 404 for an unknown site,
    a coming-soon site, missing roads and a path trick ("..")
Exits 1 at the first wrong answer. Scratch copies live in out/test_sites (never sites/).
"""

import copy
import json
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from parkfind import registry as sites                     # noqa: E402
from parkfind.claims import ClaimBook                      # noqa: E402
from parkfind.clock import make_clock                      # noqa: E402
from parkfind.lastseen import load_layout                  # noqa: E402
from parkfind.reports import ReportBook                    # noqa: E402
from parkfind.server import make_handler                   # noqa: E402

SITES = HERE / "sites"
SCRATCH = HERE / "out" / "test_sites"
CARD_KEYS = set(sites.CARD_KEYS)
LEAK_WORDS = ("stall", "camera", "sensor", "permit", "feed", "truth", "rows")


def fail(name: str, detail: str) -> None:
    print(f"FAIL {name}: {detail}")
    sys.exit(1)


def ok(name: str, detail: str = "") -> None:
    print(f"PASS {name}" + (f"  ({detail})" if detail else ""))


def scratch_copy(name: str) -> Path:
    folder = SCRATCH / name
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(SITES, folder)
    return folder


def edit_card(folder: Path, site_id: str, change) -> None:
    path = folder / site_id / "site.json"
    package = json.loads(path.read_text(encoding="utf-8"))
    change(package["card"])
    path.write_text(json.dumps(package), encoding="utf-8")


def serve(registry: dict):
    clock = make_clock(start="2026-09-21T12:15:00Z", speed=0)
    handler = make_handler(HERE / "out" / "latest", load_layout(), clock, ClaimBook(), ReportBook(),
                           site_registry=registry)

    class Quiet(handler):
        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def get(base: str, path: str):
    try:
        with urllib.request.urlopen(base + path, timeout=5) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers), err.read().decode("utf-8", "replace")


def check_load(registry: dict) -> None:
    if not registry:
        fail("packages load", "sites/ has no packages")
    live = [s for s, v in registry.items() if v["card"]["status"] != "coming_soon"]
    if "stetson" not in live:
        fail("packages load", f"Stetson should be live; live sites: {live}")
    for site_id, site in registry.items():
        if set(site["card"]) != CARD_KEYS:
            fail("packages load", f"{site_id}: card keys {sorted(site['card'])}")
    ok("packages load", ", ".join(f"{s} ({registry[s]['card']['status']})" for s in sorted(registry)))


def check_card_rules(registry: dict) -> None:
    good = registry["stetson"]["card"]
    if sites.check_card(good):
        fail("check_card", f"Stetson's card should be clean: {sites.check_card(good)}")
    broken = {
        "missing outline": (lambda c: c.pop("outline"), "card.outline missing"),
        "bad status": (lambda c: c.update(status="live"), "card.status"),
        "bad access": (lambda c: c.update(access="secret"), "card.access"),
        "two-point outline": (lambda c: c.update(outline=c["outline"][:2]), "card.outline needs at least 3"),
        "centre outside": (lambda c: c.update(centre={"lat": 0.0, "lng": 0.0}), "card.centre is not inside"),
        "bad site_id": (lambda c: c.update(site_id="Stetson U"), "card.site_id"),
        "bad zone": (lambda c: c.update(utc_zone="-04:00"), "card.utc_zone"),
        "extra key": (lambda c: c.update(camera_url="rtsp://x"), "card.camera_url is not an SK-SITE field"),
    }
    for what, (change, expect) in broken.items():
        card = copy.deepcopy(good)
        change(card)
        problems = sites.check_card(card)
        if not any(expect in p for p in problems):
            fail("check_card", f"{what}: expected a problem containing {expect!r}, got {problems}")
    ok("check_card", f"{len(broken)} kinds of broken card each named")


def check_refuses_to_start() -> None:
    """S1-DI-1 done-when: a copy with a missing outline stops the server with one line naming file and field."""
    folder = scratch_copy("missing_outline")
    edit_card(folder, "stetson", lambda c: c.pop("outline"))
    done = subprocess.run([sys.executable, "-m", "parkfind.server", "--run", "out/latest", "--sites", str(folder),
                           "--port", "0"], cwd=HERE, capture_output=True, text=True, timeout=30)
    message = (done.stderr or done.stdout).strip().splitlines()
    if done.returncode == 0 or not message:
        fail("bad package stops the server", f"exit {done.returncode}, output {message}")
    last = message[-1]
    if "sites/stetson/site.json" not in last or "card.outline" not in last:
        fail("bad package stops the server", f"message should name file and field: {last!r}")
    ok("bad package stops the server", last)


def check_private_and_extra() -> None:
    folder = scratch_copy("private")
    edit_card(folder, "test3", lambda c: c.update(access="private"))
    registry = sites.load_sites(folder)
    card = registry["test3"]["card"]
    if set(card) != CARD_KEYS or card["access"] != "private":
        fail("private card", f"{card}")
    ok("private card", "same keys as a public card, access private")

    folder = scratch_copy("extra_key")
    edit_card(folder, "test2", lambda c: c.update(sensors=["continuous"]))
    try:
        sites.load_sites(folder)
    except sites.RegistryError as refused:
        if "card.sensors" not in str(refused):
            fail("extra key refused", f"message does not name the key: {refused}")
        ok("extra key refused", str(refused))
        return
    fail("extra key refused", "a card with an extra key loaded")


def check_directory(registry: dict, base: str) -> None:
    code, headers, raw = get(base, "/sites")
    if code != 200:
        fail("GET /sites", f"{code} {raw[:200]}")
    body = json.loads(raw)
    if set(body) != {"sites"}:
        fail("GET /sites", f"top-level keys {sorted(body)}; expected only 'sites'")
    cards = body["sites"]
    if sorted(c["site_id"] for c in cards) != sorted(registry):
        fail("GET /sites", f"cards {[c['site_id'] for c in cards]} vs registry {sorted(registry)}")
    cache = headers.get("Cache-Control", "")
    if "max-age=" not in cache:
        fail("GET /sites", f"no short Cache-Control: {cache!r}")
    ok("GET /sites", f"{len(cards)} cards, Cache-Control: {cache}")

    for card in cards:
        if set(card) != CARD_KEYS:
            fail("allow-list", f"{card['site_id']}: keys {sorted(card)}; SK-SITE allows exactly {sorted(CARD_KEYS)}")
    ok("allow-list", "every card has exactly the 7 SK-SITE keys")

    text = raw.lower()
    leaked = [w for w in LEAK_WORDS if w in text]
    if leaked:
        fail("nothing but cards", f"the directory mentions {leaked}")
    ok("nothing but cards", "no stall, camera, sensor, permit, feed or truth anywhere in the directory")


def check_package_and_roads(registry: dict, base: str) -> None:
    code, headers, raw = get(base, "/sites/stetson/package")
    if code != 200:
        fail("GET /sites/stetson/package", f"{code} {raw[:200]}")
    body = json.loads(raw)
    on_disk = json.loads((SITES / "stetson" / "site.json").read_text(encoding="utf-8"))
    if body["layout"] != on_disk["layout"] or body["card"] != {k: on_disk["card"][k] for k in sites.CARD_KEYS}:
        fail("GET /sites/stetson/package", "content differs from sites/stetson/site.json")
    lots = body["lots"]
    if not lots or any(set(l) != set(sites.LOT_KEYS) for l in lots):
        fail("GET /sites/stetson/package", f"lots should carry {sites.LOT_KEYS}")
    ok("GET /sites/stetson/package", f"{len(lots)} lots, card and layout as in the file")

    coming = next((s for s, v in registry.items() if v["card"]["status"] == "coming_soon"), None)
    cases = [("/sites/nowhere/package", "no_site"), ("/sites/nowhere/roads", "no_site"),
             ("/sites/..%2Fstetson/package", "no_site"), ("/sites/../package", None)]
    if coming:
        cases.append((f"/sites/{coming}/package", "not_live"))
    if registry["stetson"]["roads_path"] is None:
        cases.append(("/sites/stetson/roads", "no_roads"))
    else:
        code, _, raw = get(base, "/sites/stetson/roads")
        on_disk = json.loads(registry["stetson"]["roads_path"].read_text(encoding="utf-8"))
        if code != 200 or json.loads(raw) != on_disk:
            fail("GET /sites/stetson/roads", f"{code}: not the content of roads.json")
        ok("GET /sites/stetson/roads", "content of roads.json")
    for path, want in cases:
        code, headers, raw = get(base, path)
        if code != 404 or "json" not in headers.get("Content-Type", ""):
            fail("JSON 404s", f"{path}: {code} {headers.get('Content-Type')}")
        if want and json.loads(raw).get("code") != want:
            fail("JSON 404s", f"{path}: expected code {want}, got {raw[:200]}")
    ok("JSON 404s", f"{len(cases)} cases: unknown site, path tricks, coming soon"
                    + (", no road graph yet" if registry["stetson"]["roads_path"] is None else ""))


def main() -> None:
    registry = sites.load_sites(SITES)
    check_load(registry)
    check_card_rules(registry)
    check_refuses_to_start()
    check_private_and_extra()
    server, base = serve(registry)
    try:
        check_directory(registry, base)
        check_package_and_roads(registry, base)
    finally:
        server.shutdown()
        server.server_close()
    print("ALL PASS")


if __name__ == "__main__":
    main()
