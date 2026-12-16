# Documentation drafts

Drafts of the two places where the project is described, written here first so that Stefan can check them, then moved over.

**Readers** (Stefan, 2026-12-16): people who like maps and are interested in them, not particularly technical; maybe young people who want to learn about map making. So: plain words, one picture per idea, technical terms only where they help, and explained the first time.

- `ki.mittenin.at/`: the short project page for https://ki.mittenin.at/projekte/ (German `oeffi-karten.md` and English `oeffi-karten.en.md`), in the pattern of the other project pages there (`mercator.md`), plus `zeitleiste-dezember.md`, a suggestion for the timeline. Moving them needs Stefan's go-ahead, as that site isn't this project's. They go to `pages/projekte/` of `/daten/DATA/rust/sites/ki.mittenin.at`, the picture `media/projekt-karten.png` to its `media/`, written through the site's qed MCP server, not as files.
- `maps.mittenin.at/`: **moved to the site on 2026-12-16**, with English versions, a footer and small changes (the A3/A1/A0 maps as subheadings, two pictures instead of a gallery); from now on the site is the source, these files are only the first drafts. It was the longer site of its own, a qed site like ki.mittenin.at, for `/daten/DATA/rust/sites/maps.mittenin.at`. `site.toml` (the maps' own colours and font) and five pages in German: `index` (the maps, with downloads), `entstehung` (how they're made), `aussehen` (the design story), `schwierig` (what was hard) and `mit-ki` (working with AI).
- `media/`: the pictures, rendered from the maps in `output/` and, for the before/after pictures, from older maps in git (`scripts/tools/crop.py`). On the site, pictures are in `media/` and the maps to download in `assets/`.

Not decided yet:
- the GitHub repository's name (the drafts use `informatom/vienna-transit-maps`, as suggested);
- the project card's position on ki.mittenin.at (`weight = 45`, between q.e.d. and Another Game Of Life);
- the A3 map has no print PDF yet, and its SVG shows its text right only where Ubuntu Sans is installed, so the download should be a PDF made like the posters' (`index.md` offers the SVG for now).
