"""Render part of a map as a PNG, for previews.

    python3 -I scripts/tools/crop.py SVG OUT.png X0 Y0 X1 Y1 WIDTH

X0 Y0 X1 Y1 are map units (the SVG's viewBox, which on cropped maps doesn't start at 0 0),
WIDTH is the PNG's width in pixels. The background is filled: without it, close-ups far
into the page were partly transparent, and the transparent part looked black."""
import os
import re
import subprocess
import sys

svg, out, x0, y0, x1, y1, w = sys.argv[1], sys.argv[2], *map(float, sys.argv[3:8])
s = open(svg).read()
h = w * (y1 - y0) / (x1 - x0)
head = re.match(r'<svg[^>]*>', s)[0]
new = re.sub(r'width="[^"]*" height="[^"]*" viewBox="[^"]*"',
             f'width="{w:.0f}" height="{h:.0f}" viewBox="{x0} {y0} {x1 - x0} {y1 - y0}"', head, count=1)
assert new != head, "no width, height and viewBox in the SVG's first tag"
tmp = f"work/_crop_{os.getpid()}.svg"
open(tmp, "w").write(s.replace(head, new, 1))
try:
    subprocess.run(["inkscape", tmp, "--export-type=png", "--export-area-page", "--export-background=#fafafa",
                    "--export-background-opacity=1", f"--export-filename={out}"],
                   check=True, timeout=300, capture_output=True)
finally:
    os.remove(tmp)
