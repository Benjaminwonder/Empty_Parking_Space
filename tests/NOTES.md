# tests: notes (DI-7)

2026-11-09 · Tried: removed the "already taken" check in a scratch copy of claims.py -> test_contention.py FAILs at once ("driver-b was also given sage:C-08"). Removed ttl ageing in a scratch copy of lastseen.py -> test_stale.py FAILs ("rinker:A-01 is 3600s old (ttl 90s) but reads free"). Both tests pass on the real code.
2026-11-09 · Happened: in the morning the quick and slow days never age a reading past its ttl (the sim re-reports in time), so "unknown is not free" is only really exercised by the moment an hour after the recording ends; that moment is in the test on purpose.
2026-11-09 · Open: the ADA/EV claim rule lives in server.py, so test_contention checks it through the HTTP handler; when it moves to claims.py (S2-DI-2) the check can call ClaimBook directly. This laptop has no PKLot download, so the Michigan Ave check SKIPs here; it must run on a laptop with data/ before the join check counts it.
2026-12-02 · S1: test_sites.py checks the directory with an allow-list (exactly the 7 SK-SITE keys), not a block-list. Tried: removed the allow-list from a scratch registry.py and put admin_email on a card -> FAIL at once.
2026-12-02 · Known gap (S5): a private site's package is still served in S1; permits and unlock tokens arrive in S5 (S5-DI-2). Today every site is public.
2026-12-02 · Open: /sites/<id>/roads answers 404 no_roads until BD writes sites/stetson/roads.json (S1-BD-2). Stetson's card has 6 decimals; SK-SITE asks for 5, so the server prints a note at start and serves it anyway.
