# ParkFind

> Which empty stall — or the smallest honest zone — should this driver go to **right now**, and how sure are we given the age of the last observation?

ParkFind gets a driver to a free parking stall in a large lot without circling. It works when the lot has live cameras **and** when the best feed is a snapshot every 5 minutes, 15 minutes, or an hour.

This is not a payment app, a curb-meter city platform, or a YOLO demo on PKLot. Occupancy is a spectrum. Unknown is not free.

---

## Why this exists

Most open parking repos stop at a green/red overlay on a camera frame.

| What those repos do well | What they leave the driver with |
| --- | --- |
| Detect cars in painted stalls from one overhead view | A map, not a destination |
| Assume a continuous video stream | Silence when the lot only updates every 15 minutes |
| Publish PKLot / CNRPark accuracy | No aisle path, no contention, no data-age clock |

Drivers do not fail because the detector was 2 points off. They fail because they were sent to a stall that is stale, contested, or unreachable from the entrance they just used.

**v1 success (one pilot lot)**

- Cut median in-lot search time by ~40%
- Recommend a free stall/bay with ≥90% daylight accuracy **when live sensing exists**
- Still give a useful, honest recommendation when the lot only updates on a timer

---

## What the driver sees

Fresh + high confidence → a specific stall, held briefly.

5–15 minutes old → a row or zone, last-seen clock visible, short or no exclusive hold.

Hour-old → “this deck is usually emptier at this hour; last count said ~20 free.” No stall pin.

Two drivers in flight + stale data → they are not sent to the same guessed stall.

```
You  →  filter constraints (ADA / EV / height / vehicle)
     →  free + confident + fresh enough
     →  score travel cost + uncertainty + contention + data age
     →  hold only when freshness supports it
     →  instant reassign on "taken"
```

---

## Quick start (about ten minutes)

**You need**

- Python 3.10 or newer (nothing to `pip install` for the demo)
- Java 17 or newer for the map page (check with `java --version`; free JDKs at [adoptium.net](https://adoptium.net))
- Git, and an internet connection for the map tiles and road directions (without it the page draws its own campus map)

**Get it and run it**

```
git clone https://github.com/Benjaminwonder/Empty_Parking_Space.git
cd Empty_Parking_Space
python run.py
```

On Windows, if `python` is not found, use `py`.

`run.py` makes a simulated day of parking data (06:30 onward, lot time), starts the data server (port 8765)
and the map page (port 8085), and opens http://localhost:8085. The terminal shows a live board: campus time
and free spots per lot. When the recorded day ends it starts again from the morning. **Ctrl+C stops everything.**
The first start takes a little longer because Java compiles the page.

| Option | What it does |
| --- | --- |
| `--speed 60` | Replay faster (default 10: ten campus minutes per real minute) |
| `--fresh` | Make a new day of data first |
| `--phone` | Also serve the page over HTTPS for a phone on the same Wi-Fi (see [On a phone](#on-a-phone)) |
| `--no-browser` | Don't open the browser |
| `--quiet` | No live board |

If it says a port is already in use, an earlier ParkFind is still running: close that window or Ctrl+C it.
The servers' own output goes to `out/logs/`.

---

## A tour of the demo

**The front door.** The page opens on the whole ParkFind network on one map. Every site has a pin you can tap
even with the whole country in view; pins that would overlap merge into one ("4 sites") that zooms in when
tapped. One search box covers every site, every Stetson lot, building and spot (try `Sage B-04`), and any place:
pick a city and the list re-sorts by the sites nearest to it. Tap Stetson University (the live site) to fly in.
**All sites** (top right) brings you back.

**Demo campuses.** Austin, Boulder, Atlanta, Pittsburgh and Seattle are Stetson's layout moved to each city and
running on Stetson's simulated day, so a demo can show ParkFind anywhere. They are labelled "Demo" everywhere and
are not real sites. Rebuild them with `python tools/demo_sites.py`.

**Inside a campus.**

- **Lots right now** (left) lists lots by room. Click one: it leads with the best spot for your car and how old
  that sighting is. Stalls show free, taken, held or unknown. Lots that only count cars (an hourly count, a gate)
  show counts row by row with their age, never a guessed stall.
- **Claim this spot** holds it so nobody else is sent there, for about as long as your drive takes (4 to 15
  minutes). If no car arrives in time, it is released and you are told.
- **Drive there (demo)** drives your dot along the route. At a camera lot the camera sees your car arrive and
  confirms you're parked; if a recorded car takes your spot on the way, you're moved to the next best spot.
- **Navigation:** a small turn card over the map (arrow, distance, street; it shrinks to just the arrow between
  far-apart turns) and a bottom bar with the trip, re-centre, zoom, voice and End.
- **The left strip:** the ⟨ button folds the left cards into a vertical icon strip; hover shows names, a click
  opens just that card. It folds by itself when a drive starts.
- **Map controls** (bottom right): layers (Map, Satellite, Terrain with English labels, or OpenStreetMap),
  ◎ back to you, + / −, Fit. You can zoom out to the whole world.
- **Sign in** (top right) is optional: an email and an 8+ character password, and ParkFind remembers your name
  and permit. Everything works signed out.
- **Filters** under the search: regular, ADA, EV, and building labels.

Two features are built but off by default: add `?features=findMyCar,permits` to the page address to try
Find my car and Parking as (permit).

### On a phone

`python run.py --phone` also serves the page over HTTPS at the laptop's Wi-Fi address (printed at start, e.g.
https://192.168.1.23:8443) with a certificate it makes once with Java's keytool. Phones give location and the
compass only to HTTPS pages. The phone warns once that the connection isn't private (our own demo certificate):
accept it. Windows may ask to let Java on private networks: allow it.

---

## Run the pieces by hand

The simulator alone:

```
python sim.py
```

One line every 30 simulated minutes, ending with `lots=9  stalls=200  arrivals=163  departures=30  events=14223`.
It writes `out/try/feed.jsonl` (the sensor reports ParkFind reads) and `out/try/truth.json` (what was really true;
tests only). A hand run never writes `out/latest`, which belongs to `run.py`.

```
python sim.py --cadence continuous --out out/quick           # every lot gets live cameras
python sim.py --cadence periodic_15min,hourly --out out/slow  # only slow feeds: same morning, far less certainty
```

The three processes `run.py` starts, in three terminals:

```
python sim.py --minutes 900
python -m parkfind.server --run out/try --speed 10
java --source 17 WebPage
```

To freeze the morning at one moment, start the server with `--now 2026-09-21T08:15:00-04:00 --speed 0`.

### Tests

```
python tests/test_stale.py
python tests/test_contention.py
python tests/test_sites.py
python tests/test_accounts.py
python tests/test_server_smoke.py
python tests/score_day.py --run out/try
```

Each test prints `ALL PASS`. `score_day.py` grades a played day against the truth, one row per lot, and exits 1 if
any lot named a spot that was really taken more than 5% of the time (without `--run` it checks `out/latest`).

### Real camera lots (optional)

Three lots can run on real photos from the PKLot dataset (a photo every 5 minutes, every space labelled by
people): Sage · Lot 33, Flagler · Lot 25 and Michigan Ave · Lot 42. Download PKLot into `data/`, install
`numpy` and `Pillow`, then `python pklot_cameras.py` and `python run.py`. Without the photos, every lot is simulated.

`vision.py` learns each stall's empty look on other days, reads the replayed day, and grades itself against the
people's labels. Two gates decide what a driver is promised: stall by stall (a stall the camera misreads reports
rows only), and camera-wide on an unseen day (the one spot guidance names must really be free at least 19 times in
20). Sage names 24 of 32 stalls (named spot taken 1.1%), Flagler 19 of 20 (0.0%); Michigan Ave fails (17.2%), so
it reports rows and counts. Each camera's days are kept apart: tuning, validation (`vision.py --validate`),
replayed, and exam (`vision.py --exam`, graded once per final model).

Drivers' confirmations become camera labels ("I've parked" agreed by the camera, "No, not me", "I've left"):
`python labels.py collect` turns them into labelled photos and `vision.py --with-labels` learns from them. Each
camera also has a health check: when drivers contradict it often enough, the lot shows a warning.

---

## Where things live

```
run.py            one command: data, both servers, browser, live board
sim.py            the simulated campus and its sensors (writes the event feed)
campus.json       the nine Stetson lots (200 stalls), each tied to a real lot (official_lot, permits)
parkfind/         the program: event.py (the update format), clock.py, lastseen.py (what every stall
                  last looked like), guidance.py (where to send a driver), claims.py (who holds which
                  spot), forecast.py, reports.py, confirmations.py, accounts.py, registry.py (sites),
                  demo.py, server.py (serves it all on port 8765)
WebPage           the map page: one Java 17 file, served at http://localhost:8085
sites/            one folder per ParkFind site (Stetson, the demo campuses, stand-ins)
vision.py         reads camera photos into stall states and grades itself
cameras/          camera calibrations for the photo lots
labels.py         driver confirmations into camera labels
tools/            demo_sites.py (rebuild the demo campuses), geo_export.py
tests/            the tests above, plus score_day.py
BRIDGES.md, handoff/   how the team splits and hands off work
```

Generated and private files stay out of git: `out/` (runs, logs, accounts), `data/` (PKLot photos), `models/`.

---

## Privacy

- **Your location stays in your browser.** Distances, "am I inside this site?", and "is that car mine?" are
  worked out in the page. The ParkFind data server learns actions (claim, release, parked), never coordinates;
  the one number it gets is the hold length in whole minutes.
- **Road directions are the exception.** To draw a route, the page server asks OSRM (a public routing service)
  for the road path from your start, rounded to about 10 m, to the lot. Address search and "what's here?" go
  to OpenStreetMap's Nominatim the same way.
- **Map tiles** come from Esri or OpenStreetMap, like any web map: the tile server sees which area is on screen
  and your IP address. The Esri layers are for development and demos; a licensed or open provider replaces them
  before a public launch.
- **Accounts:** passwords are stored only as salted hashes (PBKDF2-SHA256) in `out/accounts/accounts.json`,
  which is never committed. After five wrong passwords, that email is refused for ten minutes.
- **Cameras:** prefer edge inference and occupancy events over stored video. Do not invent legal authority to
  scrape, tap cameras, or reserve stalls we do not control.

The lots sit on real Stetson lots and every building carries its official name, from Stetson's DeLand campus map
(edition of 7 Aug 2026, stetson.edu/maps).

---

## Features

- **Honest guidance, not a fake live map.** Recommendation shrinks from stall → row → zone as the observation ages.
- **Occupancy fabric.** Sim, CCTV+YOLO, stall sensors, gate counts, partner APIs, periodic lot scrapes, and driver reports all write one canonical event.
- **Freshness as a first-class field.** Every state has `confidence`, `source`, `observed_at`, `ttl`, and `cadence_class`. Stale data becomes `unknown`.
- **Inside-lot maps.** Aisle graphs so we do not recommend a stall the driver cannot legally drive to from their current approach.
- **Claims that end on their own.** First driver to claim a spot gets it; no car within the arrival window, or the car has left, and it is released. No claims where no sensor can see the spot.
- **Driver reports as the patch between snapshots.** The live layer when cameras are not streaming.
- **ADA and EV stalls are first-class constraints**, not filters bolted on later.
- **Edge inference preferred.** Occupancy events leave the lot. Raw video does not have to.

---

## Architecture

```
adapters (sim | vision | sensors | gates | APIs | scrapes | reports)
        │
        ▼
 canonical occupancy event
        │
        ▼
 occupancy store (Postgres/PostGIS) + live snapshot / holds (Redis)
        │
        ├─► guidance engine  ─► driver app (stall or zone + age clock)
        └─► web occupancy map (operator / pilot view)
```

Adapters are swappable. The product is the event + the guidance rule, not a particular camera brand.

This is the target. Today the store and holds live in the data server's memory (Python standard library, no database), and the adapters are the simulator and `vision.py`.

### One parking update (an occupancy event)

Every sensor (today the simulator, later a camera) reports in this one shape:

```json
{"state": "free", "confidence": 0.97, "source": "sim.continuous",
 "observed_at": "2026-09-21T12:06:30Z", "ttl": "90s", "cadence_class": "continuous",
 "stall_id": "sage:B-01", "zone_id": "sage:B", "lot_id": "sage"}
```

Read it as: stall B-01 in row B of the Sage lot (Stetson's Lot 33) was seen free at 8:06:30 a.m. lot time
(12:06:30 UTC), by a live camera that is 97% sure, and that claim is good for 90 seconds.

- `state`: free · occupied · reserved · out_of_service · unknown. Unknown is never free.
- `observed_at`: when the sensor saw it, always UTC. Age = now − observed_at.
- `ttl`: how long the claim stays true. Past it, the stall becomes unknown.
- Zone reports carry `free_count` / `total_count` instead of a `stall_id`; gate reports name only the lot.

The format and its rules live in `parkfind/event.py`.

---

## Freshness model

Live is a spectrum. ParkFind must be correct at every point on it.

| Class | Typical source | What we may claim | What we must not claim |
| --- | --- | --- | --- |
| Continuous | CCTV + YOLO, in-stall sensors, streaming operator API | This stall, now | Certainty at night / occlusion without evidence |
| Near-live | 30s–2 min camera poll, fast count API | This stall or row, almost now | That nothing changed since the last poll |
| Periodic snapshot | 5–15 min lot occupancy, dashboard scrape | Zone/lot count as of T; likely emptier areas | Pin a specific stall as free |
| Slow snapshot | Hourly / a few times per day | Prior + schedule + uncertainty band | Anything that sounds live |
| Event-only | Gate ticks, one user report, hours of operation | Direction of change, not a map of stalls | A live stall inventory |

**Compromise ladder when a lot has no stall-level live video**

1. Find a real source (operator API, municipal open data, existing camera, count board, allowed scrape).
2. If only lot-level numbers exist, run zone inference + time-of-week prior.
3. If updates are every N minutes, show the last-seen clock and expand stall → row → zone as N grows.
4. If updates are hourly, treat occupancy as a forecast with a wide band and push “report what you see.”
5. Between snapshots, use driver reports and gate deltas as the live patch.
6. Never paint a stall green from an hour-old lot total.

Prediction v1 is a **bridge between snapshots**, not a replacement for a live feed.

---

## How this compares to nearby open-source work

ParkFind is a guidance product. These repos are the closest public artifacts — use them as adapters or as anti-patterns, not as the product.

| Repo | What it is | What ParkFind takes | What ParkFind refuses |
| --- | --- | --- | --- |
| [thebkht/smart-parking-system](https://github.com/thebkht/smart-parking-system) | Edge YOLO-cls → JSON → FastAPI → web/mobile map. Best README + product shape in this category. | Occupancy events over video; edge-first; shared lot layout across map and inference | PKLot-style accuracy as the north star; “find my car” before “get me a stall” |
| [lotvulture/lotvulture](https://github.com/lotvulture/lotvulture) | Existing RTSP/IP cameras → on-device occupancy maps, hysteresis, alerts | Reuse existing cameras; temporal smoothing so stalls do not flicker | Operator analytics as v1; paid-edition split |
| [DeepParking/DeepParking](https://github.com/DeepParking/DeepParking) | YOLO v3 + Redis + route driver to closest vacant spot | Closest-reachable-free as a scoring input | Kubernetes week-1; $150-garage cost theater |
| [ultralytics parking management](https://docs.ultralytics.com/guides/parking-management/) | Stall polygons + vehicle overlap on a stream | Vision v1 recipe: polygons + detection + overlap + smoothing | Treating the overlay as the product |
| CNRPark / PKLot notebooks | Research occupancy classifiers | Fine-tune later on the **pilot lot’s own images** | Leaderboard numbers as pilot accuracy |

Domain shift is the real vision problem. Do not treat PKLot scores as product accuracy.

---

## Stack (pilot default, not religion)

| Layer | Default | Why | Switch when |
| --- | --- | --- | --- |
| Simulator | 80–200 stall lot emitting the same events as production, including delayed and bursty updates | Learn the product under ugly data before cameras | A real adapter is writing the same event |
| API | Thin HTTP + occupancy + guidance + holds | Founder can run it | Need streaming fanout at multi-lot |
| Store | Postgres / PostGIS for layout + history | Stalls are geometry | — |
| Snapshot / holds | Redis | Contention and short holds | — |
| Map | Web occupancy map first | Debug freshness without a phone | Driver app exists |
| Driver app | Flutter or React Native | One codebase, later | Web-only pilot is enough |
| Vision worker | Python, same event schema | Isolated from API | First real camera is signed |

Observability: store the raw feed log (`timestamp`, `source`, payload age). A two-driver race test and a stale-data test are both mandatory.

---

## Current phase

```
Discovery → Spec → Simulator MVP → One real sensor adapter
         → Thin driver app → One-lot pilot → Multi-lot
```

**Now:** Simulator MVP done, with real-photo camera lots, a multi-site front door and a demo drive. Next: one real camera on one real lot.

---

## What this is not (v1)

- Payments, reservations marketplaces, permit wallets
- City-wide curb / meter inventory
- Drones, research-only allocation papers
- A promise to cover every lot on earth without an adapter plan
- A green stall painted from an hour-old lot total

If it does not get a driver to stop circling — or teach us how — it is not the work.

---

## Glossary

| Word | Meaning |
| --- | --- |
| Facility | The property (mall, campus, garage complex) |
| Lot | One parkable surface or structure |
| Level | A floor of a structure |
| Zone | A navigable cluster of stalls (row, bay, deck wing) |
| Stall | One painted or sensed space |
| Occupancy event | The canonical write: who, what state, how sure, when, how long that is good for |
| Hold | A short exclusive claim on a recommendation, only when freshness supports it |
| Report | A driver- or attendant-sourced observation used to patch between snapshots |
| Freshness | Age + cadence class of the last observation, shown to the driver |

---

## Data credits

Test photos come from the PKLot dataset (CC BY 4.0): P. R. L. de Almeida, L. S. Oliveira,
A. S. Britto Jr., E. J. Silva Jr. and A. L. Koerich, "PKLot – A robust dataset for parking lot
classification", Expert Systems with Applications 42(11), 2015. The photos are not stored in
this repository; each person downloads them into `data/` (ignored by git).

---

## Status

Private founding spec with a working demo (see Quick start). Not a public service yet.

Inspired in README shape by [thebkht/smart-parking-system](https://github.com/thebkht/smart-parking-system). Product question is ParkFind’s, not theirs.

## License

TBD by the founders. Do not publish adapters that imply rights we do not have.

Founders 
Dayspring Idahosa
Benjamin Nukunu Davis
Daniel Kilgore
