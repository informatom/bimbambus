"""Print PDF of a map whose page isn't paper-shaped (the A3 map, cropped to its lines).

    python3 -I scripts/tools/fit_pdf.py output/u-s-wien-a3.svg A3 output/u-s-wien-a3.pdf

Puts the map on the paper (landscape, as large as it fits, centred), fills the rest in the
colour of the map's own background (its first rect), and converts all text to shapes, so
the print shop doesn't need Ubuntu Sans. The posters are paper-shaped already: for them,
Inkscape alone does it (see CLAUDE.md, Files). Uses Inkscape; a temporary SVG goes to work/."""
import os
import re
import subprocess
import sys

PAPER = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841)}

svg, paper, out = sys.argv[1:4]
pw, ph = PAPER[paper]
s = open(svg, encoding="utf-8").read()
head = re.match(r"<svg[^>]*>", s)[0]
x, y, w, h = map(float, re.search(r'viewBox="([^"]+)"', head)[1].split())
fill = re.search(r'<rect[^>]*fill="(#[0-9a-fA-F]+)"', s)[1]
scale = max(w / pw, h / ph)  # map units per mm
nw, nh = pw * scale, ph * scale
nx, ny = x - (nw - w) / 2, y - (nh - h) / 2
new_head = re.sub(r'width="[^"]*" height="[^"]*" viewBox="[^"]*"',
                  f'width="{pw}mm" height="{ph}mm" viewBox="{nx:.1f} {ny:.1f} {nw:.1f} {nh:.1f}"', head)
body = s[len(head):]
tmp = os.path.join("work", "fit_pdf.svg")
with open(tmp, "w", encoding="utf-8") as f:
    f.write(new_head + f'\n<rect x="{nx:.1f}" y="{ny:.1f}" width="{nw:.1f}" height="{nh:.1f}" fill="{fill}"/>' + body)
subprocess.run(["inkscape", tmp, "--export-type=pdf", "--export-text-to-path", f"--export-filename={out}"],
               check=True, stderr=subprocess.DEVNULL)
os.remove(tmp)
print(f"{out}: {paper} ({pw} x {ph} mm), map {w / scale:.0f} x {h / scale:.0f} mm")
