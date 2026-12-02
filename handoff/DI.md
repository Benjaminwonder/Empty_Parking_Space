# Handoff — DI
Only DI writes here. Newest entry at the bottom. Format: see BRIDGES.md.

2026-10-05 · DI-1 done · reads SK-FEED and SK-EVENT
landed: parkfind/lastseen.py — read_feed(path, now) validates occupancy events, counts broken lines, and skips events after now.
→ BD: no socket changes requested.
→ DK: nothing yet.
2026-10-05 · DI-2 done · builds SK-STATUS
landed: parkfind/lastseen.py — status(events, layout, now) keeps newest claims by observed_at, ages claims by TTL, marks stale and never-seen stalls unknown, and preserves stall/zone/lot grain.
→ BD: status data is ready for downstream guidance work.
→ DK: stall and zone state are now available; HTTP/view wiring comes in DI-3.

2026-10-11 · DI-3 done · writes SK-STATUS JSON
landed: parkfind/lastseen.py — CLI reads SK-FEED, uses SK-CLOCK, builds freshness-aware status, and writes out/<run>/status.json with rejected_lines.
verified: quick and slow snapshots both contain 120 stalls; rejected_lines=0; expired claims become unknown.
note: existing quick feed has 15s TTL claims and produces 120 unknown stalls at 08:15 local. A better quick/slow comparison needs appropriately timed sensor observations.
→ BD: status.json is available for guidance; review the quick/slow demonstration data.
→ DK: JSON status is ready; HTTP SK-VIEW integration follows in DI-4.

2026-10-12 · DI-4 HTTP view implemented · exposes SK-VIEW
landed: parkfind/server.py — GET /view returns as_of, freshness-aware status, and answer.
verified: quick and slow feeds both return 120 stalls; CORS allows http://localhost:8085; no simulator truth is exposed.
→ BD: answer is currently null; integrate guidance.answer() when BD-8 lands.
→ DK: frontend can now request http://localhost:8765/view?vehicle_class=regular&driver_id=test1.

2026-11-09 · S0-BD-3 review · reads SK-SITE, SK-CONNECTOR, SK-PERMIT (drafts)
  agree: the three shapes, as drafted. Questions, none blocking S0:
  → BD (SK-CONNECTOR): event.from_json refuses unknown keys, so the day site_id is added to SK-EVENT, every reader on
    the old event.py rejects every line. Can event.py and my ingest change in one commit, with both shapes read for
    one stage?
  → BD (SK-CONNECTOR): the health line ({"kind": "connector_health", ...}) is not an SK-EVENT. It must not land in
    feed.jsonl or read_feed counts it as a rejected line. I'll take it on its own path (camera_feed); agreed?
  → BD (SK-CONNECTOR): with debounce of N frames, observed_at is the first frame that showed the change or the Nth?
    "the frame that showed it" reads as the first; then a stall can sit up to N frames in the past when it arrives.
  → BD (SK-SITE): utc_zone replaces utc_offset per site. Today sim.py, vision.py and SK-TRUTH read utc_offset
    (-04:00, wrong for live times since 1 Nov). Who moves them, and in which stage?
  → BD (SK-PERMIT): one HMAC key per site or one for all sites? And is the token-signing key a different key from
    the permit-hash key (I'd keep them apart, so leaking one doesn't give the other)?
  → DK: nothing yet.

2026-11-09 · S0-DI-1 done · review of server.py and lastseen.py
  landed: parkfind/lastseen.py — removed the unused parse_utc import; pyflakes clean (lastseen.py and tests/).
  checked: server on out/latest answers /view; two drivers claiming sage:A-03 → one held, one 409 taken.
  questions → BD:
    1. /taken builds status without driver reports or demo cars; every other POST includes them. Intended
       (labels only from real camera readings)?
    2. lastseen counts reserved and out_of_service stalls as "unknown" in the lot summary. Intended, or own counts?
    3. Two readings for one stall with the same observed_at: the earlier feed line wins (strict >). Should a
       driver report or a camera win a tie?
  mine, noted for later (not changed in S0):
    4. /view's 400 comes back as HTML with no CORS header (send_error); every other error is JSON. → _send_json.
    5. first_observed() compares timestamp strings; safe only while every writer stamps "...Z" to the second (sim
       and vision do). Parse with parse_utc before S3 connectors.
    6. /claim checks permits and ADA/EV inside server.py: decision logic, moves to claims.py in S2 (S2-DI-2).
  → DK: S0-DK-2 can review the page against these endpoints.

2026-11-09 · S0-DI-2 done · tests/test_contention.py (was DI-5)
  landed: tests/test_contention.py, tests/README.md. Own day in out/test; fixed moment 08:15 at the lot.
  checks: second claim → taken; 200 rounds of two threads on one stall → exactly one winner each round; guidance
          never names a held spot (44 stall answers, every lot x car type, no stall twice, no regular car on ADA/EV);
          claiming again releases the old spot as switched; counted lots (rinker, east, west2) refuse with not_free;
          every ADA/EV stall → 409 wrong_type for a regular car (through the HTTP handler).
  checked: exits 0 in ~1 s; with the "taken" check removed in a scratch claims.py it exits 1.
  → BD, DK: python tests/test_contention.py is part of the S0 join check.

2026-11-09 · S0-DI-3 done · tests/test_stale.py, tests/test_server_smoke.py (was DI-6, DI-7)
  landed: test_stale.py (quick + slow day, 14 moments incl. an hour after the recording; Michigan Ave check on
          out/latest with photos, else SKIP), test_server_smoke.py (real server, frozen clock, --demo, every endpoint),
          tests/NOTES.md.
  checked: both exit 0; test_stale.py exits 1 with ttl ageing removed in a scratch lastseen.py; score_day PASS.
  open: Michigan Ave check skipped on this laptop (no PKLot in data/); needs a laptop with the photos.
  → BD, DK: S0 join check = python run.py · tests/score_day.py · tests/test_contention.py · tests/test_stale.py ·
    tests/test_server_smoke.py · the page on DK's phone.

2026-12-02 · UI redesign (branch ui-redesign, from main) · WebPage, at the team's request (DK's file: DK please review)
  look: one design layer appended at the end of the CSS ("ParkFind 2"); no earlier rule removed. Asphalt ink + sign yellow
        for "go" buttons; live colours only for live data; Public Sans + Overpass Mono (Google Fonts, system fallback).
        Desktop: one panel on the left (brand, live clock, search, filters in one row, then lots, location, help); the rest
        is map; Sign in top right; the lot window and sign-in box open in front of the panel.
        Phone: compact header (logo, Sign in, search, live clock, filters in one scrolling row), map, then a sheet with the lots.
  behaviour: (1) live lot pins are back on the map: since the campus drawing went behind the street map, free/total per
        lot showed only in the list. partLivePins puts a pin per lot on the real map (markerFor -> picToGeo), coloured by
        lotPinState (same verdict as list and window), click opens the same lot window. Names show when zoomed in or on hover.
        (2) first visit opened the map on Orlando (FALLBACK_VIEW 28.5889, -81.3420, 50 km away): now Stetson, and the map
        fits all nine lots clear of the panel. (3) help text shortened; search placeholder shortened.
  checked: java --source 17 WebPage (Java 21) + server on a simulated day, headless Chromium desktop 1440x900 and iPhone 13:
           pins show live counts, a pin opens its lot window, the window sits in front, no page errors.
           Not checked here: real map tiles (blocked in the test workspace).
  → DK: please review on your laptop and phone; merge into main if you agree.

2026-12-02 · Accounts (branch ui-redesign) · create an account, sign in, sign out (replaces the demo sign-in)
  landed: parkfind/accounts.py (DI): AccountBook kept in out/accounts/accounts.json (git-ignored). Passwords stored only as
          PBKDF2-HMAC-SHA256 (310,000 rounds, 16-byte salt each); session tokens are random 32 bytes, stored only as their
          SHA-256, 30 days. 5 failed sign-ins per email per 10 min, then 429. Wrong password and unknown email answer alike.
          server.py: POST /account/create (201), /account/login, /account/update, /account/logout; GET /account/me;
          password in the JSON body, token in "Authorization: Bearer"; bodies over 8 KB refused unread; no-store.
          --accounts <file> to move the store. WebPage: Sign in / Create account tabs in the existing box, real calls through
          /api/account/*, session checked on load, old demo "sign-ins" (no token) dropped.
          tests/test_accounts.py: 25 checks (create, duplicate, weak password, bad email, sign in, same answer for wrong
          password and unknown email, 429, me, update, logout, restart, nothing secret on disk or in answers).
  note: the plan (S5, SK-PERMIT) kept drivers anonymous: a permit token, no email or password. Accounts are optional; nothing
        else depends on them, and a signed-in driver's location still never reaches the server. → BD: does this need a
        TeamVote (V-11)? → DK: the box is yours to restyle; keep the ids (tabIn, tabUp, authName, authGo, authErr).
  not yet: password reset (needs email sending), deleting an account, HTTPS for the data server itself (the page serves
           HTTPS with --phone; passwords cross only localhost from the page server to the data server).

2026-11-09 · from BD (demo): stand-in directory
  parkfind/sites_standin.py + two routes in server.py (GET /sites, GET /sites/<id>/package) serve
  sites/*/site.json for the demo. They are yours to replace with S1-DI-1/S1-DI-2; keep the shapes in CONTRACT
  (SK-SITE) so the page keeps working.

2026-12-02 · S0 fix (on main) · run.py starts again
  DK's def1e03 indented the page line in run.py one level too deep (IndentationError: run.py would not start)
  and pointed it at src/parkfind/WebPage.java, which is not in the repo. Put back to ["java", "--source", "17",
  "WebPage"]. run.py is BD's file: fixed on main because nobody could run the project; → BD: please check.
  → DK: if you moved WebPage on your laptop, commit the move and the run.py line together.

2026-12-02 · S1-DI-1..4 done (branch s1-di, built on s1-bd) · registry, GET /sites, package, roads, tests
  landed: parkfind/registry.py — load_sites(folder) → {site_id: package}; check_card(card) → problems;
          lot_problems(lots); directory / package / roads answers. Replaces parkfind/sites_standin.py (removed)
          with the same shapes, so the front door keeps working ({sites: [...]}, package {card, lots}).
          server.py: --sites folder; every package checked at start, a bad one stops the server with one line
          ("ParkFind server not started: sites/stetson/site.json: card.outline missing"); GET /sites (Cache-Control
          60 s), GET /sites/<id>/package (+ layout), GET /sites/<id>/roads; every error is now JSON with a code
          (the old HTML 400/404 from send_error are gone: my S0-DI-1 note 4).
          tests/test_sites.py (10 checks), tests/README.md, tests/NOTES.md.
  rules: card keys are an allow-list: a card with any extra key is refused at load, not stripped quietly.
         site_id lowercase, matches its folder; status coming_soon|counts|named; access public|private; IANA zone;
         outline 3+ points, first not repeated; centre inside outline (ray casting); live site: every lot has
         lot_id, name, outline, centre inside it, lot ids unique.
  checked: test_sites.py ALL PASS; with the allow-list removed in a scratch registry.py and an extra key on a
           card it FAILs; test_contention, test_stale, test_server_smoke still ALL PASS; pyflakes clean.
  → BD: (1) sites/stetson/site.json has 6 decimals; SK-SITE says at most 5 — the server notes it at start and
        serves it; round it or change the contract. (2) /roads answers 404 no_roads until sites/stetson/roads.json
        exists (S1-BD-2). (3) Test Site 2 is coming_soon; the S1 join check wants it live (S1-BD-3).
        (4) s1-bd does not merge cleanly with main: WebPage conflicts (your front door vs DK's redesign). Yours and
        DK's to resolve; s1-di touches no WebPage line.
  → DK: /api/sites and /api/sites/<id>/package answer as the stand-in did; /api/sites/<id>/roads is new.

2026-12-02 · from BD: demo branch
  Your s1-di and ui-redesign are merged on branch demo (server.py takes both: accounts + sites). All six tests pass.
  → DI: could you add SK-ACCOUNT to CONTRACT.md (routes, shapes, what is stored), as every socket has one?
