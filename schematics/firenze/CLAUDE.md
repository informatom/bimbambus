# Florence: a tram diagram with parallel lines

Started on 2026-12-27 (user: "yes, start with the florence trams", as an easier step before Vienna), as a copy of `../gmunden/` at `b94ed08`. Read [../graz/CLAUDE.md](../graz/CLAUDE.md) for the idea, how it works and what the Deutschlandkarte 2027 taught, and the `CLAUDE.md` of the other diagrams for what each added; here is only what's different. No code is shared.

**Status:** a first version on A4 landscape, `output/tram-firenze-schema-a4.svg` and `.pdf`: T1 and T2, 43 stops. Approved by the user (2026-12-27). On the site since then, on the Florence page in all three languages (`florenz.md`, with `docs/media/florenz-schema-gesamt.png`): when the diagram changes, import the PDF and the picture there again.

## Files

As in `../gmunden/`, without the lake and the ships. `assets/lines/`: from sheet 0's OSM extract of 2026-12-26, made in `../../cities/firenze` with `python3 -I scripts/extract_osm_routes.py assets/osm/firenze-0-2026-12-26 work/lines tram` and copied from its `work/lines/`.

```sh
../../.venv/bin/python -I scripts/build.py                          # under 1 s
../../.venv/bin/python -I -m unittest discover -s tests -t tests
inkscape output/tram-firenze-schema-a4.svg --export-type=pdf --export-text-to-path --export-filename=output/tram-firenze-schema-a4.pdf
```

## New in the code

- OSM's names in two parts ("Strozzi - Fallaci") are drawn on two lines.
- The legend leaves out what doesn't occur here (stops where only one of two lines stops, stops one way only).

## Decisions so far (Claude's unless marked)

- **Trams only** (user). Lines that OSM has but that aren't open yet are left out, as on the walking sheets.
- **A4 landscape**, like the walking sheets. German, like sheet 0.
- **Colours:** blue for T1 and purple for T2, as in OSM, but lighter and further apart: OSM's two are both very dark. Sheets 0 to 2 draw both lines in red.
- **OSM's full names**, without what it adds in brackets, such as "Cascine (Olmi - Carlo Monni)"; sheet 0 has shorter ones.
- **One hub, Fortezza**, where the lines part. T1 goes straight through, so that T2 crosses it squarely.
- **Two one-way loops**, with arrows: T1 by Poggetto and Vittorio Emanuele II towards Careggi, back by Dalmazia and Pisacane; T2 by Cavour to San Marco, back by La Marmora.
- The Arno is drawn for orientation, its course by eye; T1 crosses it between Cascine and Paolo Uccello.
