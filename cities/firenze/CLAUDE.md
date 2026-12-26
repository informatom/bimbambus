# Florence: walking sheets for transport nerds

This folder is **Florence's own copy** of the code: started on 2026-12-26 as a copy of `../gmunden` at commit `2c39f6e` (OSM only, one tram, a few buses, a lot of water). Nothing in it is shared with the other cities. The rules for every city and the working rules are in [../../CLAUDE.md](../../CLAUDE.md); open items are in [backlog.md](backlog.md). **Run everything from this folder.**

**Inherited:** how lines, stations, labels and the page are drawn is described in [../gmunden/CLAUDE.md](../gmunden/CLAUDE.md) and the files it names. What's written here wins for this folder. Still here but unused: the code for the U-Bahn, the S-Bahn, trolleybuses, own tracks and ships.

**Status (2026-12-26):** sheet 2 has its data (ten OSM layers, heights) and a routed walk, seen by the user on a rough sketch (`work/sketch.png`, not in git). No sheet yet.

## The idea (user, 2026-12-26)

Not the usual tourist map of the city, which is in the travel guide anyway, but one for the transport and walking nerd, who discovers a city **by long walks** and **by looking down on it**. The user doesn't know Florence, goes there at **Easter 2027** (28 March; the last day is 2 April) and will test the sheets on foot.

- **A4 sheets, as many as needed:** you pick the ones for the day. One sheet, one day, one walk of about **10 km**, from stop to stop.
- **On them:** the tram lines, funiculars and other uncommon transport, the walk, the viewpoints. Walks close to water are always nice (rivers, coast, lakes).
- **Contour lines** (user).
- **Day trips** are fine if public transport goes there.
- **A GPS track per walk** for the user's watch, a **COROS Pace 2**, so that they needn't check the map at every corner.
- **A short text or two** per walk, such as Leonardo on Monte Ceceri, maybe with a drawing of one of his machines: **on the web page, not on the map** (user). Check each story against a source.
- **An Italian mascot and a song**, at the end.

## Sheets

Suggested by Claude, liked by the user; only sheet 2 is decided in detail.

| Sheet | Walk |
|---|---|
| 0 | Overview: all tram lines, where the sheets lie |
| 1 | Along the Arno, from the Cascine through the city and upstream |
| **2** | **The southern hills (first)** |
| 3 | Bus 7 to Fiesole, Monte Ceceri, Settignano, bus 22 back |
| 4 | Montecatini Terme: the funicular of 1898, by train |
| 5 | More water: the coast or Lago di Bilancino |

**Sheet 2** (walk and lines confirmed by the user), A4 portrait at about 1:15,000: Santa Maria Novella (T1, T2) – Arno – Ponte Vecchio – San Niccolò – Piazzale Michelangiolo – San Miniato – Arcetri, Pian dei Giullari – Porta Romana – Bellosguardo – Santa Rosa – Porta al Prato (T1). **13.1 km** on the real paths, about 220 m of climbing, highest point 174 m (user: 13 km is fine, with a break; no short variant). Routed through the points in `assets/walks/2-via.json`, on public ways only (`work/walk.py`, not in git yet).
- **Bellosguardo:** the viewpoint on Via Roti Michelozzi, beside the square (OSM node 6629576600). The other one (13156069439), east of it, is on a private path.
- **Start and end** still have to go to the tram stops themselves.
- **On the sheet** (user): the walk in purple, the height profile as a strip on the front, drinking fountains and toilets, an icon for viewpoints instead of the word.
- **Lines:** T1, T2, buses 12, 13 (up to the Piazzale) and 38 (Porta Romana – Pian dei Giullari, with its variants 38 A and 38 B). Left out: the tram lines in OSM that aren't open; the T3.2.1 to Bagno a Ripoli is expected in summer 2027 (La Nazione, 2026).

## What's different here

- **Cut by the sheet, not by the city limits:** the layers are downloaded for a box per sheet (`BOXES` in `fetch_osm.py`). `setup()` in `steps/base.py` still wants a boundary.
- **Projection:** its own, with 11.25° E in the middle, so that north is up (UTM 32 is turned by about 1.5° here).
- **The watch:** the Pace 2 follows a GPX route as a line, with an alert when you leave it; no real turn-by-turn directions, as far as a search showed. If the GPX has waypoints, it shows the distance and climb to the next one ([COROS](https://support.coros.com/hc/en-us/articles/360039841072)), so viewpoints and tricky corners should be waypoints.

## Data

Lines and background from OSM. **The user downloads:** `python3 -I scripts/fetch_osm.py $PWD/assets/osm/firenze-2-<YYYY-MM-DD> --sh` writes `work/fetch.sh`. Sheet 2's are from 2026-12-26.

**Heights:** [TINITALY 1.1](https://tinitaly.pi.ingv.it/Download_Area1_1.html) (INGV, 10 m grid), **CC BY 4.0**, to be credited: Tarquini S., I. Isola, M. Favalli, A. Battistini, G. Dotta (2023), TINITALY, a digital elevation model of Italy with a 10 meters cell size (Version 1.1), INGV, https://doi.org/10.13127/tinitaly/1.1. A whole tile is 88 MB, but its WCS sends cut-outs. `assets/dem/tinitaly-2.tif` (4 MB, EPSG:32632, 530 × 670 cells from E 678400, N 4851300; its position is in TIFF tag 34264):

```sh
curl -L -o assets/dem/tinitaly-2.tif 'https://tinitaly.pi.ingv.it/TINItaly_1_1/wcs?service=WCS&version=2.0.1&request=GetCoverage&coverageId=TINItaly_1_1__tinitaly_dem&format=image/tiff&subset=E(678400,683700)&subset=N(4844600,4851300)'
```

## Tests

`python3 -I -m unittest discover -s tests -t .`: all 79 pass (2026-12-26). No quick maps and no fingerprints yet.
