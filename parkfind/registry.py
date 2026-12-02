# box: R1 · lane: DI · read BRIDGES.md before editing
"""
The site registry: every site ParkFind knows, loaded once when the server starts.

    sites/<site_id>/site.json   {"card": SK-SITE card, "layout": the site's lots (live sites only)}
    sites/<site_id>/roads.json  the site's road graph (S1-BD-2), served as written

load_sites(folder) reads every site.json, checks its card against SK-SITE (handoff/CONTRACT.md) and its
lots, and raises RegistryError naming the file and the field at the first bad package. The server turns
that into a one-line refusal to start: a broken site must never reach a driver's screen half-drawn.

Replaces parkfind/sites_standin.py (BD's stand-in for the demo; same shapes, so the page keeps working).
campus.json keeps feeding /view until S2.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

CARD_KEYS = ("site_id", "name", "centre", "outline", "status", "access", "utc_zone")
STATUSES = ("coming_soon", "counts", "named")
ACCESS = ("public", "private")
SITE_ID = re.compile(r"^[a-z0-9-]{1,40}$")
ZONE = re.compile(r"^[A-Za-z_]+(/[A-Za-z0-9_+-]+)+$")
LOT_KEYS = ("lot_id", "name", "outline", "centre")   # what the open map needs from each lot


class RegistryError(ValueError):
    """A site package the server will not serve. The message names the file and the field."""


def _decimals(x: float) -> int:
    text = repr(float(x))
    return len(text.split(".")[1].rstrip("0")) if "." in text and "e" not in text else 0


def _point_problems(where: str, p) -> list[str]:
    if (not isinstance(p, (list, tuple)) or len(p) != 2
            or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in p)):
        return [f"{where} must be [lat, lng] numbers"]
    lat, lng = p
    if not -90 <= lat <= 90 or not -180 <= lng <= 180:
        return [f"{where} [{lat}, {lng}] is not on Earth (lat -90..90, lng -180..180)"]
    return []


def _outline_problems(where: str, outline) -> list[str]:
    if not isinstance(outline, list) or len(outline) < 3:
        return [f"{where} needs at least 3 [lat, lng] points"]
    problems = []
    for i, p in enumerate(outline):
        problems += _point_problems(f"{where}[{i}]", p)
    if not problems and list(outline[0]) == list(outline[-1]):
        problems.append(f"{where}: first point repeated at the end (SK-SITE: the polygon closes itself)")
    return problems


def _centre(where: str, centre) -> tuple[list[str], tuple[float, float] | None]:
    if not isinstance(centre, dict) or set(centre) != {"lat", "lng"}:
        return [f"{where} must be {{\"lat\": .., \"lng\": ..}}"], None
    problems = _point_problems(where, [centre["lat"], centre["lng"]])
    return problems, None if problems else (centre["lat"], centre["lng"])


def inside(point: tuple[float, float], outline: list) -> bool:
    """why: "is this point inside this outline?" for a centre and its site or lot.
    boundary: ray casting on [lat, lng] as flat x/y; fine for areas a few km across.
    ugly: a point exactly on an edge may count either way; centres are never on an edge.
    """
    y, x = point
    hit = False
    for (y1, x1), (y2, x2) in zip(outline, outline[1:] + outline[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def check_card(card) -> list[str]:
    """why: the card is the one thing every driver's phone downloads; it must be exactly SK-SITE, nothing more.
    boundary: checks one card's own fields; whether its site_id matches its folder is load_sites' job.
    ugly: an extra key is a problem, not ignored: an allow-list is the only way a camera address or stall state
          can never slip into the public directory one field at a time.
    """
    if not isinstance(card, dict):
        return ["card must be a JSON object"]
    problems = [f"card.{k} missing" for k in CARD_KEYS if k not in card]
    problems += [f"card.{k} is not an SK-SITE field (allowed: {', '.join(CARD_KEYS)})"
                 for k in card if k not in CARD_KEYS]
    if problems:
        return problems
    if not isinstance(card["site_id"], str) or not SITE_ID.match(card["site_id"]):
        problems.append(f"card.site_id {card['site_id']!r} must be lowercase a-z, 0-9 and '-'")
    if not isinstance(card["name"], str) or not card["name"].strip():
        problems.append("card.name must be a non-empty string")
    if card["status"] not in STATUSES:
        problems.append(f"card.status {card['status']!r} must be one of {', '.join(STATUSES)}")
    if card["access"] not in ACCESS:
        problems.append(f"card.access {card['access']!r} must be public or private")
    if not isinstance(card["utc_zone"], str) or not ZONE.match(card["utc_zone"]):
        problems.append(f"card.utc_zone {card['utc_zone']!r} must be an IANA zone name like America/New_York")
    outline_problems = _outline_problems("card.outline", card["outline"])
    centre_problems, centre = _centre("card.centre", card["centre"])
    problems += outline_problems + centre_problems
    if not outline_problems and centre and not inside(centre, card["outline"]):
        problems.append("card.centre is not inside card.outline")
    return problems


def lot_problems(lots) -> list[str]:
    """why: a live site's map draws every lot from its outline and centre; a lot without them breaks Parkview.
    boundary: the lots list of one layout; stalls and sensors are SK-LAYOUT's business (sim.py and lastseen read them).
    ugly: lot ids must be unique, or two lots would answer to one name on the page.
    """
    if not isinstance(lots, list) or not lots:
        return ["layout.lots missing or empty (a live site needs its lots)"]
    problems, seen = [], set()
    for i, lot in enumerate(lots):
        name = lot.get("lot_id", f"#{i}") if isinstance(lot, dict) else f"#{i}"
        where = f"layout.lots[{name}]"
        if not isinstance(lot, dict):
            problems.append(f"{where} must be a JSON object")
            continue
        problems += [f"{where}.{k} missing" for k in LOT_KEYS if k not in lot]
        if any(k not in lot for k in LOT_KEYS):
            continue
        if lot["lot_id"] in seen:
            problems.append(f"{where}: lot_id used twice")
        seen.add(lot["lot_id"])
        outline_problems = _outline_problems(f"{where}.outline", lot["outline"])
        centre_problems, centre = _centre(f"{where}.centre", lot["centre"])
        problems += outline_problems + centre_problems
        if not outline_problems and centre and not inside(centre, lot["outline"]):
            problems.append(f"{where}.centre is not inside its outline")
    return problems


def precision_notes(card: dict) -> list[str]:
    """SK-SITE asks for at most 5 decimals (about 1 m). More is not wrong for the map, so it is a note, not a refusal."""
    values = [card["centre"]["lat"], card["centre"]["lng"]] + [v for p in card["outline"] for v in p]
    worst = max(_decimals(v) for v in values)
    return [f"card coordinates carry {worst} decimals; SK-SITE asks for at most 5"] if worst > 5 else []


def load_sites(folder: Path) -> dict[str, dict]:
    """why: the server knows sites, not one campus: this builds site_id -> package once, at start.
    boundary: reads sites/*/site.json (and notes roads.json beside it); writes nothing; no folder = no sites.
    ugly: the first bad package stops everything with RegistryError("<file>: <field> ..."), because a page that
          silently shows a broken site is worse than a server that will not start.
    """
    folder = Path(folder)
    registry = {}
    for path in sorted(folder.glob("*/site.json")):
        shown = f"sites/{path.parent.name}/site.json"
        try:
            package = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            raise RegistryError(f"{shown}: not readable JSON ({err})") from None
        if not isinstance(package, dict) or "card" not in package:
            raise RegistryError(f"{shown}: card missing")
        problems = check_card(package["card"])
        if not problems and package["card"]["site_id"] != path.parent.name:
            problems.append(f"card.site_id {package['card']['site_id']!r} must match its folder {path.parent.name!r}")
        if not problems and package["card"]["status"] != "coming_soon":
            problems += lot_problems((package.get("layout") or {}).get("lots"))
        if problems:
            raise RegistryError(f"{shown}: {problems[0]}")
        roads = path.parent / "roads.json"
        registry[path.parent.name] = {"card": {k: package["card"][k] for k in CARD_KEYS},
                                      "layout": package.get("layout"),
                                      "roads_path": roads if roads.exists() else None,
                                      "notes": precision_notes(package["card"])}
    return registry


def directory(registry: dict) -> dict:
    """GET /sites: every card, in site_id order; the phone sorts by distance itself (the server never learns where it is)."""
    return {"sites": [registry[s]["card"] for s in sorted(registry)]}


def package(registry: dict, site_id: str) -> tuple[int, dict]:
    """why: the open map draws one live site's lots; the page fetches the site she opened, not every site.
    boundary: returns (http code, body); a site_id from a URL is matched against the registry, never used as a path.
    ugly: a coming_soon site has nothing to draw, so it answers 404 not_live, not an empty package.
          A private site's package is still served in S1 (permits arrive in S5; tests/NOTES.md).
    """
    site = registry.get(site_id)
    if site is None:
        return 404, {"code": "no_site", "message": f"No site called {site_id!r}."}
    if site["card"]["status"] == "coming_soon" or not site["layout"]:
        return 404, {"code": "not_live", "message": f"{site['card']['name']} is not live yet."}
    layout = site["layout"]
    return 200, {"card": site["card"],
                 "lots": [{k: lot[k] for k in LOT_KEYS} for lot in layout["lots"]],
                 "layout": layout}


def roads(registry: dict, site_id: str) -> tuple[int, dict]:
    """GET /sites/<id>/roads: the site's road graph exactly as BD wrote it, or a 404 saying why there is none."""
    site = registry.get(site_id)
    if site is None:
        return 404, {"code": "no_site", "message": f"No site called {site_id!r}."}
    if site["roads_path"] is None:
        return 404, {"code": "no_roads", "message": f"{site['card']['name']} has no road graph yet."}
    try:
        return 200, json.loads(site["roads_path"].read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 404, {"code": "no_roads", "message": f"{site['card']['name']}'s road graph could not be read."}
