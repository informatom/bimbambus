# Florence: walking sheets for transport nerds

This folder is **Florence's own copy** of the code: started on 2026-12-26 as a copy of `../gmunden` at commit `2c39f6e` (OSM only, one tram, a few buses, a lot of water). Nothing in it is shared with the other cities. The rules for every city and the working rules are in [../../CLAUDE.md](../../CLAUDE.md); open items are in [backlog.md](backlog.md). **Run everything from this folder.**

**Inherited:** how lines, stations, labels and the page are drawn is described in [../gmunden/CLAUDE.md](../gmunden/CLAUDE.md) and the files it names. What's written here wins for this folder. Still here but unused: the code for the U-Bahn, the S-Bahn, trolleybuses, own tracks and ships.

**Status (2026-12-26):** **all six sheets are done and approved by the user** (0, the overview, as a PDF; 1 to 5 as PDF and GPX). Not tried yet: the GPX on the watch, the sheets on paper.

## The idea (user, 2026-12-26)

Not the usual tourist map of the city, which is in the travel guide anyway, but one for the transport and walking nerd, who discovers a city **by long walks** and **by looking down on it**. The user doesn't know Florence, goes there at **Easter 2027** (28 March; the last day is 2 April) and will test the sheets on foot.

- **A4 sheets, as many as needed:** you pick the ones for the day. One sheet, one day, one walk of about **10 km**, from stop to stop.
- **On them:** the tram lines, funiculars and other uncommon transport, the walk, the viewpoints. Walks close to water are always nice (rivers, coast, lakes).
- **Contour lines** (user).
- **Day trips** are fine if public transport goes there.
- **A GPS track per walk** for the user's watch, a **COROS Pace 2**, so that they needn't check the map at every corner.
- **A short text or two** per walk, such as Leonardo on Monte Ceceri, maybe with a drawing of one of his machines: **on the web page, not on the map** (user). Check each story against a source.
- **An Italian mascot and a song**, at the end. The mascot is **Dindon**, the old tram to Fiesole (user's find), on the site since 2026-12-26; his song, "Din Don, si va!", is only on the Florence page (user).

## Sheets

Suggested by Claude, liked by the user; sheets 1 to 5 are decided in detail.

| Sheet | Walk |
|---|---|
| 0 | Overview: all tram lines, the walks, where the sheets lie |
| 1 | Along the Arno, from the Cascine through the city and upstream |
| **2** | **The southern hills (first)** |
| 3 | Bus 7 to Fiesole, Monte Ceceri, Settignano, bus 10 or 22 back |
| 4 | Montecatini Terme: the funicular of 1898, by train |
| 5 | More water: the coast or Lago di Bilancino |

**Sheet 0** (plan and colours confirmed by the user), A4 landscape at 1:60,000, no GPX: T1 and T2 with every stop, walks 1 to 3 each in its own colour (striped where two share a path) with its sheet's outline, buses 7, 10, 14 and 22 only, the railway, contour lines every 50 m, a small map of the day trips (4 and 5), and a table of all five walks instead of the profile.
- **Its own script**, `build_overview.py`, with the helpers of `build_sheet.py`; the table's figures come from `route_walk.py`, so they're the sheets' own. **If a walk changes, rebuild sheet 0 too.**
- **`assets/walks/0.json`:** a fifth and sixth value of a name, or an entry in `stops`, sets its place by hand (in mm), where the search misled: names around the Fortezza stood beside the wrong stop.
- **The legend is low and wide** so that the T1's end, Villa Costanza, stays free (a test checks the stops against both panels).
- **The small map's railway** needs main and branch lines (`region_rail`, `region_branch`): Prato – Pistoia – Montecatini is a branch line in OSM. Parallel tracks aren't joined there; the script steps over to the next track within 8 m.

**Sheet 1** (walk, lines and two sides confirmed by the user), A4 landscape on both sides at 1:20,000, west on the front, east on the back: Talenti (T1) – Isolotto – down the left bank – Ponte all'Indiano (its own path for walkers) – back along the Cascine – Ponte della Vittoria (T1 Cascine: a break, or the way out) – Ponte Vecchio – Ponte San Niccolò – Varlungo – Rovezzano station, where sheet 3 ends too. **About 14 km**, flat (the 50 m of climbing are mostly the ground under bridges and banks).
- **Close to the water:** points without a name keep the walk on the riverside paths; the shortest way runs through the middle of the Cascine.
- **Lines:** T1, T2, the railway, bus 14 and the small buses C1 to C4 of the old town (user). C1 has more branches from June to October; they're drawn too.

**Sheet 2** (walk and lines confirmed by the user), A4 portrait at about 1:15,000: Santa Maria Novella (T1, T2) – Arno – Ponte Vecchio – San Niccolò – Piazzale Michelangiolo – San Miniato – Arcetri, Pian dei Giullari – Porta Romana – Bellosguardo – Santa Rosa – Porta al Prato (T1). **13.4 km** on the real paths, about 230 m of climbing, highest point 174 m (user: 13 km is fine, with a break; no short variant).
- **Bellosguardo:** the viewpoint on Via Roti Michelozzi, beside the square (OSM node 6629576600). The other one (13156069439), east of it, is on a private path.
- **The two short detours** to viewpoints, there and back, before and after Arcetri, stay (user).
- **On the sheet** (user): the walk in purple, the height profile as a strip on the front, drinking fountains and toilets, an icon for viewpoints instead of the word.
- **Lines:** T1, T2, buses 12, 13 (up to the Piazzale) and 38 (Porta Romana – Pian dei Giullari, with its variants 38 A and 38 B). Left out: the tram lines in OSM that aren't open; the T3.2.1 to Bagno a Ripoli is expected in summer 2027 (La Nazione, 2026).

**Sheet 3** (walk and buses confirmed by the user), A4 portrait at 1:22,000: Fiesole, Piazza Mino (bus 7) – San Francesco – Monte Ceceri – Maiano – Castello di Vincigliata – Corbignano – Settignano (buses 10 and 22: a break, or the way out) – Villa Gamberaia – along the Arno – Rovezzano station (train; bus 14 close by). **12.9 km**, about 380 m of climbing, highest point 399 m, on Monte Ceceri.
- **Along the Arno:** the shortest way there follows a main road; two points without a name keep the walk on the riverside path (Via delle Mulina di Sant'Andrea, Via della Funga).
- **Lines:** buses 7, 10, 14, 22, 47, and the railway in black. No trams here.
- **For the web page, Leonardo on Monte Ceceri:** he wrote in the Codex on the Flight of Birds (1505/06) that the "great bird" would take its first flight from there; that part is documented. That Tommaso Masini (Zoroastro) really flew and crashed is a legend without a source from the time ([Wikipedia](https://en.wikipedia.org/wiki/Monte_Ceceri), [La Toscana di Leonardo](https://www.latoscanadileonardo.it/en/places/metropolitan-city-of-florence/municipality-of-fiesole/monte-ceceri.html)).

**Sheet 4** (walk confirmed by the user, plan B too), A4 landscape at 1:25,000: Montecatini Centro (train) – spa park, Terme Tettuccio – **the funicular of 1898** up to Montecatini Alto – Rocca – Falciano – Ponte di Serravalle – Rocca di Serravalle – Serravalle Pistoiese station (train). **10.9 km on foot**, about 310 m of climbing without the funicular.
- **Plan B**, if no train stops at Serravalle: a loop by Monsummano Alto back to Montecatini. Not drawn.
- **The way** follows the marked Cammino di San Jacopo between Montecatini Alto and Serravalle (`follow` in the JSON). To the station it ends on the street on the north side; the platforms are only joined to the south side in OSM, and the way there has 45 m of main road closed to walkers.
- **The funicular in 2027:** closed for maintenance until 19 March, then every 30 minutes from 9:30 ([the operator](https://www.funicolaremontecatini.com/), read on 2026-12-26); [the town's page](https://www.comune.montecatini-terme.pt.it/it/vivere/funicolare-di-montecatini) lists a break from 13:00 to 14:30 (2026). funicolare-montecatini.it, which other sites still name, now belongs to a casino page: **never link it**.
- **The evening before** (user: "it's italy"): check for strikes and for closed lines; Pistoia – Montecatini was closed on two weekends in April 2026 ([RFI](https://www.rfi.it/it/news-e-media/comunicati-stampa-e-news/2026/3/31/rfi---linea-firenze-pistoia-viareggio--lavori-per-il-completamen.html)), and the buses instead didn't stop in Serravalle.
- **The funicular in the scripts:** a point with `ride` is reached on the funicular's line; the kilometres and climb in the legend leave it out, the profile's axis and the GPX have it.

**Sheet 5** (walk and two sides confirmed by the user), A4 portrait on both sides at 1:17,500, north on the front, south on the back: Livorno Centrale (train, direct, about 1 h 20) – Fortezza Nuova – Venezia Nuova – Fortezza Vecchia – Quattro Mori – Terrazza Mascagni – Rotonda d'Ardenza – Antignano – **the funicular** up to the Santuario di Montenero. **13.4 km on foot**, about 100 m of climbing. Back: funicular and bus 2+, which runs from the lower station to Livorno Centrale. Left aside: Viareggio, the dunes of the Lecciona and Lago di Massaciuccoli (Puccini).
- **Lines:** buses 1+ (Antignano) and 2+. 2+ has several ends; only the ones to Montenero go to the funicular.
- **The sea** isn't an area in OSM: `sea()` in `build_sheet.py` makes it from the coastline (layer `coast`, water on its right). `coast` in the JSON is the box it may use, a little inside the downloaded one.
- **The funicular of Montenero** runs all year, run by Autolinee Toscane: 7:15 to 20:00, four times an hour ([intoscana](https://www.intoscana.it/it/storia-funicolare-montenero/)); at Easter 2026 only 8:30–13:30 and 16:00–19:30 ([Livorno Today](https://www.livornotoday.it/cronaca/modifiche-orari-bus-livorno-pasqua-2026.html)).

## On the site (user, 2026-12-26)

One page `florenz.md` (weight 10) with the overview, and **a subpage per walk** below it (`florenz/fiesole.md` …), all built the same way: key facts in a box, downloads (PDF and GPX), the way, one or two stories, sources at the end. `florenz` and `fiesole` came first, as the sample (user: "i like them"); then `arno`, `huegel`, `montecatini`, `livorno`. Stories (user): 1 the flood of 1966, 2 Galileo in Arcetri, 3 Leonardo, and the tram to Fiesole (Italy's first electric one, 19 September 1890; Dindon's story), 4 the funicular of 1898, 5 the canals of Venezia Nuova. The user's travel dates stay off the site; the pages say that nobody has walked the ways yet: **change that after the trip**, in all three languages.
- **Italian** (user's idea) is the site's third language, only for Florence: `florenz.it.md`, the five walks, a start page of its own (`index.it.md`, with links to the English and German pages of the other cities) and `footer.it.md`. No native speaker has read it yet. **A change to a Florence page goes into all three languages.**
- **Dates that go out of date:** the page on Montecatini says that the funicular is closed until 19 March 2027.
- **Sources that disagree:** for 1966 the pages use the Italian Civil Protection's figures (4.92 m in Via dei Neri, 35 dead); others say up to 6.7 m and up to 101 dead.

## How a sheet is made

```sh
python3 -I scripts/route_walk.py 2    # output/firenze-2.gpx, 4 s
python3 -I scripts/build_sheet.py 2   # output/firenze-2-a4.svg, 11 s
python3 -I scripts/build_overview.py  # output/firenze-0-a4.svg, 20 s
inkscape output/firenze-2-a4.svg --export-type=pdf --export-text-to-path --export-filename=output/firenze-2-a4.pdf
```

- **`assets/walks/<sheet>.json`**: the walk's points in order (those without a name only guide the route), the names beside it (a fifth value turns a name), the page's middle and scale, the lines (`trams`, `buses`, `trains`: the railway in black), the legend's corner, and the dates in the credits (typed by hand: change them when the sheet changes). A point beside the way makes a small stub there and back: look at the drawn walk.
- **`route_walk.py`** finds the way on OSM's public streets and paths, quiet ones first, and takes the heights from TINITALY. The GPX has the walk as a track and the named points as waypoints.
- **`build_sheet.py`** is new and draws only sheets, all sizes in mm on paper; of the inherited code it uses only the reading of the data (`transit/osm.py`, `transit/settings.py`). `build_map.py` and the steps aren't used here so far.
- **A sheet with two sides** (sheet 1): `pages` in its JSON, each with its own middle, legend corner and words; `landscape` turns the paper. Draw each side (`build_sheet.py 1 west`, `build_sheet.py 1 ost`), make a PDF of each and join them with `pdfunite` (poppler-utils). The profile shows the whole walk, this side's part darker.
- Numbers on the walk are the same as on the height profile. Viewpoints are an eye, small if they're off the walk; fountains and toilets are shown within 150 m of it.

## What's different here

- **Cut by the sheet, not by the city limits:** the layers are downloaded for a box per sheet (`SHEETS` in `fetch_osm.py`; the folder's name says which: `firenze-3-…`).
- **Projection:** its own, with 11.25° E in the middle, so that north is up (UTM 32 is turned by about 1.5° here).
- **The watch:** the Pace 2 follows a GPX route as a line, with an alert when you leave it; no real turn-by-turn directions, as far as a search showed. If the GPX has waypoints, it shows the distance and climb to the next one ([COROS](https://support.coros.com/hc/en-us/articles/360039841072)), so viewpoints and tricky corners should be waypoints.

## Data

Lines and background from OSM. **The user downloads:** `python3 -I scripts/fetch_osm.py $PWD/assets/osm/firenze-2-<YYYY-MM-DD> --sh` writes `work/fetch.sh`. Sheet 2's are from 2026-12-26.

**Heights:** [TINITALY 1.1](https://tinitaly.pi.ingv.it/Download_Area1_1.html) (INGV, 10 m grid), **CC BY 4.0**, to be credited: Tarquini S., I. Isola, M. Favalli, A. Battistini, G. Dotta (2023), TINITALY, a digital elevation model of Italy with a 10 meters cell size (Version 1.1), INGV, https://doi.org/10.13127/tinitaly/1.1. A whole tile is 88 MB, but its WCS sends cut-outs. `assets/dem/tinitaly-2.tif` (4 MB, EPSG:32632, 530 × 670 cells from E 678400, N 4851300; its position is in TIFF tag 34264):

```sh
curl -L -o assets/dem/tinitaly-2.tif 'https://tinitaly.pi.ingv.it/TINItaly_1_1/wcs?service=WCS&version=2.0.1&request=GetCoverage&coverageId=TINItaly_1_1__tinitaly_dem&format=image/tiff&subset=E(678400,683700)&subset=N(4844600,4851300)'
```

Sheet 3's, `tinitaly-3.tif`, the same way with `subset=E(682500,688800)&subset=N(4847400,4854700)`; sheet 1's, `tinitaly-1.tif` (6 MB), with `subset=E(675200,687300)&subset=N(4846000,4852700)`; sheet 4's, `tinitaly-4.tif`, with `subset=E(640700,649600)&subset=N(4857900,4864800)`; sheet 5's, `tinitaly-5.tif`, with `subset=E(602400,611400)&subset=N(4814500,4825400)`; sheet 0's, `tinitaly-0.tif` (12.6 MB), with `subset=E(671900,691000)&subset=N(4843400,4856100)`.

## Tests

`python3 -I -m unittest discover -s tests -t .`: all 84 passed on 2026-12-26; since then one more for the sheets (`tests/test_walk.py`, ten now, run alone) and three for the overview (`tests/test_overview.py`). No fingerprints yet.
