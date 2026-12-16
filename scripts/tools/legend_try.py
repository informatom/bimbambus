"""Try changes to the legend in seconds: put full_legend() into a finished map and render its corner.

    python3 -I scripts/tools/legend_try.py MAP OUT.png      (MAP: schnell, oeffis or bus)

The legend keeps the map's own transform (its place on the cropped page and its size), so the
picture is what the build would give. Only for trying; the build does this for real. The colour
poster isn't supported (its colour groups come from the build)."""
import re
import subprocess
from pathlib import Path
import sys

sys.path.insert(0, "scripts")
import build_map as bm
from transit import settings as S  # the settings that differ between maps
from transit.page import full_legend

kind, out = sys.argv[1], sys.argv[2]
svg = {"schnell": "output/schnellverbindungen-wien.svg", "oeffis": "output/oeffis-wien.svg",
       "bus": "output/oeffis-bus-wien.svg"}[kind]
if kind == "schnell":
    S.SHORT_GASSE = S.SHORT_PLATZ = True
    S.TRAM_W, S.TRAM_CASING_W = bm.RAPID_BB_W, bm.RAPID_BB_CASING_W
else:
    S.TRAM_END_SIZE, S.TRAM_NAME_SIZE, S.TRAM_NUMBER_SIZE = bm.POSTER_TRAM_SIZES
    S.SHORT_GASSE = True
rows = [("U1", "#E3000F", bm.CASING["U1"], "U1  Oberlaa – Leopoldau"),
        ("U2", "#A862A4", bm.CASING["U2"], "U2  Seestadt – Karlsplatz"),
        ("U3", "#EF7C00", bm.CASING["U3"], "U3  Ottakring – Simmering"),
        ("U4", "#319F49", bm.CASING["U4"], "U4  Hütteldorf – Heiligenstadt"),
        ("U6", "#9D6830", bm.CASING["U6"], "U6  Siebenhirten – Floridsdorf")]
title = {"schnell": "U-Bahn, S-Bahn und Badner Bahn", "oeffis": "U-Bahn, S-Bahn, Straßenbahn und Badner Bahn",
         "bus": "U-Bahn, S-Bahn, Straßenbahn, Bus und Badner Bahn"}[kind]
args = {"schnell": dict(rapid=True, caps=False, short="g. = gasse, pl. = platz,\nbf. = bahnhof, str. = straße"),
        "oeffis": dict(trams=sum(t != "BB" for t in bm.FINAL_TRAMS), hints=True),
        "bus": dict(trams=sum(t != "BB" for t in bm.FINAL_TRAMS), buses=118, hints=True)}[kind]
body, w, h = full_legend(title, rows, bm.LEGEND_STAND, **args)
s = open(svg).read()
i, j = s.index('<g id="legend"'), s.index('<g id="scale"')
tag = re.match(r'<g id="legend"[^>]*>', s[i:])[0]
s = s[:i] + f"{tag}{body}</g>\n" + s[j:]
ox, oy = (float(v) for v in re.search(r'viewBox="([-\d.]+) ([-\d.]+)', s).groups())
m = re.search(r"scale\(([\d.]+)\)", tag)
k = float(m[1]) if m else 1
tmp = "work/_legend_try.svg"
open(tmp, "w").write(s)
try:
    subprocess.run(["python3", "-I", "scripts/tools/crop.py", tmp, out, str(ox), str(oy),
                    str(ox + k * (w + 600)), str(oy + k * (h + 400)), "1400"], check=True)
finally:
    Path(tmp).unlink()
print(f"panel {w} x {h} legend units")
