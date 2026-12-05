# Outside libraries, kept inside the project (owner: B)

The pages used to load these from other websites (unpkg, jsDelivr, Google Fonts). If one of those
was slow or blocked (school Wi-Fi, a firewall), the map did not load, icons vanished and the pixel
fonts fell back to plain ones. Now StepQuest serves them itself. Same versions as before.

| Folder | What | Version | Where it came from | Licence |
|---|---|---|---|---|
| `leaflet/` | the map | 1.9.4 | the official release zip on github.com/Leaflet/Leaflet (banner `1.9.4+v1.d15112c`, the v1.9.4 tag) | BSD-2-Clause (`leaflet/LICENSE`) |
| `pixelarticons/` | the small pixel icons (only the ones we use) | 1.8.1 | github.com/halfmage/pixelarticons, tag v1.8.1 | MIT (`pixelarticons/LICENSE`) |
| `fonts/` | Press Start 2P and VT323 | Google Fonts | github.com/google/fonts (`ofl/pressstart2p`, `ofl/vt323`) | SIL Open Font License (`fonts/OFL-*.txt`) |
| `fonts/InterVariable.woff2` | Inter, the interface font (design.css) | 4.2 | github.com/rsms/inter (`docs/font-files/`, commit 353b61b) | SIL Open Font License (`fonts/OFL-Inter.txt`) |
| `lucide/` | the line icons (only the ones we use) | 1.88.0 | github.com/lucide-icons/lucide (`icons/`, tag 1.88.0) | ISC (`lucide/LICENSE`) |
| `jsqr/` | reads QR codes on the Scan page | 1.4.0 | github.com/cozmo/jsQR (`dist/jsQR.js`) | Apache-2.0 (`jsqr/LICENSE`) |
| `model-viewer/` | shows the 3D trophies | 3.5.0 | the same file the pages loaded before: cdn.jsdelivr.net/npm/@google/model-viewer@3.5.0/dist/model-viewer.min.js | Apache-2.0 |

`tests/test_vendor.py` checks that no page loads these from another website again, and that every
file a page asks for is really here.

To update one: download the new version into its folder, change the version in this table, and run the tests.
