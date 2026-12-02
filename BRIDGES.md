# BRIDGES — read first

ParkFind sends a driver to a free stall, or the smallest honest zone,
and says how old the information is.

## Before you change anything
1. Read handoff/CONTRACT.md. Socket names and shapes are fixed; your lane's atoms are listed there.
2. Read the other lanes' handoff files for entries addressed to your lane.
3. Work only in your lane's files. Needing a change in someone else's
   socket is a request in your handoff file, not an edit.

## Lanes
BD   run.py · sim.py · vision.py · labels.py · pklot_cameras.py · cameras/ · campus.json · parkfind/event.py · parkfind/clock.py · parkfind/guidance.py · parkfind/claims.py · parkfind/reports.py · parkfind/demo.py · parkfind/forecast.py · parkfind/confirmations.py · Useful.docx · tools/geo_export.py · sites/
DI   parkfind/lastseen.py · parkfind/server.py · parkfind/registry.py (replaced BD's sites_standin.py, 2026-12-02) · parkfind/accounts.py · tests/
DK   WebPage.java

Logic vs wiring (agreed 2026-10-19): BD writes the logic (a function in a BD module that decides,
e.g. claims.py says "taken"). DI writes the HTTP endpoint in server.py that calls it, and the test
in tests/ that proves the rule. DK shows the result. Nobody edits another lane's file to save a day:
a needed change is a request in your handoff file.

## Progress (agreed 2026-10-31)
- handoff/STATUS.md: one line per lane (stage, last milestone done, now). Read it before any work; say first if a
  lane is 2+ milestones behind. Each lane writes only its own line.
- progress/ (git-ignored): your own working notes and your copy of your milestone doc.

## Rules that do not bend
- Every code file's first lines carry its tag:  # box: T2 · lane: DI · read BRIDGES.md before editing
  (Java uses //).
- One event shape (SK-EVENT). No second shape.
- Unknown is not free. A claim past its ttl becomes unknown.
- Nothing in parkfind/ imports sim.py. Simulator truth never reaches the page.
- The page invents nothing: every colour, count and age comes from SK-VIEW.
- Python standard library only on the event path. The one exception is vision.py (the image adapter),
  which may use Pillow and NumPy. Nothing in parkfind/ imports them.

## Before you commit
- New methods carry a docstring with three lines: why:, boundary:, ugly:.
- Commit message starts with the atom ID:  DI-1: read_feed skips future lines
- Append one entry to handoff/<your lane>.md

## Entry format
2026-09-29 · BD-2 done · writes SK-EVENT
  landed: parkfind/event.py — OccupancyEvent, from_json(d), ttl_seconds()
  → DI: DI-1 and DI-2 can import it now. Do not add fields; ask BD.
  → DK: nothing yet.
