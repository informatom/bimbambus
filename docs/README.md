# Pictures for the websites

This folder holds the pictures that describe the project on its two websites. The pages themselves aren't here: they live on the sites, and the sites are their source.

- **[maps.mittenin.at](https://maps.mittenin.at/)**: the maps' own website (BimBamBus), in German and English, in `/daten/DATA/rust/sites/maps.mittenin.at`. Its `CLAUDE.md` says how to work on it.
- **[ki.mittenin.at](https://ki.mittenin.at/)**: one project page about the maps (`pages/projekte/oeffi-karten.md`), in `/daten/DATA/rust/sites/ki.mittenin.at`. Claude changes it only after asking.

The first drafts of both were written in this folder and moved to the sites on 2026-12-16. They were deleted here on 2026-12-20; they're in the git history before that date.

## `media/`

- **Close-ups of the maps**, made from the maps in `cities/wien/output/` and `cities/graz/output/` with `cities/<city>/scripts/tools/crop.py` (run from the city's folder). The before-and-after pictures come from older maps in the git history, and the two raw-data pictures (`daten-roh.png`, `daten-karte.png`) from a one-off script that drew the OSM tracks and GTFS shapes in the A1 poster's frame. Each one is on maps.mittenin.at under the same name, as an identical copy: a new version goes into both places (on the site through its qed server, `import_file`).
- **`projekt-oeffi-karten.png`**: the project's picture on ki.mittenin.at; the site tilts it with its own `assets/tilt.sh`, like its other project pictures.
- **The mascot Bimbam**:
  - `mascot.jpg`: the first version, kept for a T-shirt or so.
  - `mascot2.jpg`: made from it with Google Gemini (Nano Banana).
  - `mascot2.png`: cut out from that, transparent and trimmed. It's at the top of the README, and at the top of the site's start page as `bimbam.png`.
- **Favicon**: `favicon.ico` (16 to 256 px; the site's tab icon) and `favicon.png` (512 px, the source): Bimbam's face, cut from `mascot2.png`, with rounded corners.

## `todo/`

Pictures for a bigger "Der Teufel steckt im Detail" section on maps.mittenin.at (see `backlog.md`). They come from the rebuilds of 2026-12-20, when Vienna's maps were built with the rules found on the Graz maps, and show what went wrong at places such as Schottentor, Hütteldorf, Karlsplatz and the hubs at Heiligenstadt, Kagran, Liesing and Reumannplatz. Delete each one once it's on the site or no longer needed.
