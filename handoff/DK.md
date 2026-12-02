# Handoff — DK
Only DK writes here. Newest entry at the bottom. Format: see BRIDGES.md.

9-30-26 DK1 
Created the initial ParkFind webpage in Java with a campus parking interface, search bar, parking filters, parking lot markers, ADA/EV options, and navigation screen. The page runs through a local HTTP server. The initial prototype used sample parking data and a local “Last updated” time. →DK-2: replace the hard-coded parking layout with SK-LAYOUT from lot_commuter_north.json.


10-5-26 DK2
Updated the Java webpage to use the shared parking layout file instead of maintaining a separate list of parking stalls in Java. The layout defines the lot ID, zones, rows, stalls per row, and ADA/EV stall designations. Fixed the StringBuilder concatenation issue encountered during development. → DK-3: use SK-VIEW as the source of parking status instead of relying on sample occupancy values.


10-12-26 DK3
Set up and ran the Python backend using server.py and the parkfind package, organizing clock.py, lastseen.py, and event.py so the required imports work correctly. Created a test feed at runs/feed.jsonl and confirmed that the SK-VIEW endpoint at http://localhost:8765/view returns valid parking-status JSON with HTTP 200 responses. Connected the Java webpage to SK-VIEW using the endpoint URL in WebPage.java and implemented JavaScript fetch() requests with an approximately five-second refresh interval. Tested the parking-status display and confirmed that N1-01 and N1-02 display their expected taken/free states during testing, while all other stalls remain unknown when no valid status reports are available. Changed the test feed for N1-01 to occupied and observed that the webpage displayed it as taken, providing evidence that the updated status was reflected on the page. The basic backend connection and status-display test are working. Still need to complete verification that the status change occurs automatically without manually refreshing the webpage, and confirm that timestamps, claim ages, and zone-level counts consistently come from the backend but from the crude testing i've done so far,it seems like it consistently but more needs to be done.→ Complete the remaining SK-VIEW integration checks before proceeding to DK-4.

2026-11-09 · from BD (demo, while DK was away): the front door in WebPage
  New: Leaflet head tags, the #disc overlay (HTML + CSS + the "front door" script block before the boot
  lines), an "All sites" button in the top bar, one line in onFix (discoveryFix), a discOpen gate in
  maybeOpenNearest, and a re-render in onGeoError. Nothing else in the page changed. Please review it as
  your own S1-DK-2/3/4 and change anything you would have done differently.
  Merged onto DK's 11-23 redesign (2026-11-30): the front door wears the new logo; on desktop "All sites" is
  its own bubble bottom-left (the see-through header let the search bubble cover it); on phones it stays in
  the header row. Toast sits above the front door. Sign-in untouched.

11-23-26
Redid the layout of the website itself with a nonboardered map as the background with the buttons being bubbles above it. Also added a sign in button, It summons a box that asks for an email and password. Under that it has an optional parking permit question with box's saying vistor, commuter, resident, or fauctly staff. With also an option below to continue as guest. 

11-30-26
added the interactive map with address tracking to anywhere in the United States, an flexiable outline is created and covered over the map making it interactive allowing you to click any building and it finds out what is the closest parking lot and takes you to it.

12-1-26
Removing the outline feature over the map because of it not being optimal, removed it with making the map interactive itself and allowing any click to be a pin and it uses that pin address to instantly search of nearby parking lots. Fixed routing itself to follow roads and actually be used to navigate someone. Updated Run.py to call for the current updated version of WebPage.

2026-12-02 · from BD: front door merged onto your real-map page (branch demo)
  It uses your loadLeaflet (no second Leaflet copy). One question for us all before a pilot: /geo/route and
  /geo/reverse send a driver's position to public OSRM and Nominatim through the page server. Our rule so far is
  that location never leaves the phone; options: start routes from the lot entrance side, round the start to a
  coarse grid, or keep routing on the phone. Let's decide together.

2026-12-02 · from BD: changes to your page on branch demo (please review)
  - .zoom, .map-legend, .closeup get z-index 10: they were under the street map layer, so nobody saw them.
  - + / - / Fit now zoom the street map (streetZoom); new ◎ button (goToMe); your blue dot is tappable (goToMe).
  - the demo car and the road ahead are drawn on the street map (demoCarOnMap); the map follows it until dragged.
  - filters wrap instead of scrolling sideways; .side-col's top follows the header (placePanels).
  - demo campuses: SITE_SHIFT in picToGeo/geoToPic; moveCampusTo moves live pins and frames the new place.
  - the front door and the demo code now live in partSites (part3 had passed Java's 64 KB limit for one string).
