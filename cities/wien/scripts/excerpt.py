#!/usr/bin/env python3
"""Cut an A4 excerpt out of a finished poster, at true size (1 mm on the A4 is 1 mm on the
poster's print), centred on a U-Bahn station, and save it as a PDF (user, 2026-12-14).

  python3 -I scripts/excerpt.py output/u-s-tram-wien-a1.svg Schwedenplatz output/u-s-tram-wien-a1-schwedenplatz-a4.pdf [portrait]

The poster's credit line is repeated at the bottom of the page (OSM and GTFS licences), in
lines that fit. Needs Inkscape and the font Ubuntu Sans, like the posters.
"""
import re
import subprocess
import sys
from html import escape, unescape
from pathlib import Path

from PIL import ImageFont

A4 = (297, 210)  # mm, landscape


def main():
    src, station, out = sys.argv[1:4]
    page_mm = A4[::-1] if "portrait" in sys.argv[4:] else A4
    s = Path(src).read_text()
    head = re.match(r'<svg[^>]*>', s)[0]
    w_mm, h_mm = (float(v) for v in re.search(r'width="([\d.]+)mm" height="([\d.]+)mm"', head).groups())
    vw, vh = (float(v) for v in re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', head).groups())  # cropped pages start elsewhere
    per_mm = vw / w_mm  # units per mm on the poster's print
    assert abs(vh / h_mm - per_mm) < 0.01 * per_mm

    # The station's marker: the one nearest its name (U-Bahn names are in capitals on posters).
    label = re.search(r'<tspan x="([\d.]+)" y="([\d.]+)">' + re.escape(station.upper()) + '<', s)
    if not label:
        sys.exit(f"No station called {station} on {src}")
    lx, ly = float(label[1]), float(label[2])
    stations = s[s.index('<g id="stations"'):]
    stations = stations[:stations.index("</g>")]
    marks = [(float(m[1]), float(m[2])) for m in re.finditer(r'<circle cx="([\d.]+)" cy="([\d.]+)"', stations)]
    marks += [((float(m[1]) + float(m[3])) / 2, (float(m[2]) + float(m[4])) / 2)
              for m in re.finditer(r'<path d="M([\d.]+),([\d.]+) ([\d.]+),([\d.]+)"', stations)]
    cx, cy = min(marks, key=lambda p: (p[0] - lx) ** 2 + (p[1] - ly) ** 2)

    w, h = page_mm[0] * per_mm, page_mm[1] * per_mm
    x0, y0 = cx - w / 2, cy - h / 2
    new_head = re.sub(r'width="[^"]*" height="[^"]*" viewBox="[^"]*"',
                      f'width="{page_mm[0]}mm" height="{page_mm[1]}mm" viewBox="{x0:.1f} {y0:.1f} {w:.1f} {h:.1f}"', head)

    # The credit line, in lines that fit the page, on a white band at the bottom.
    credit = re.search(r'<text id="credits"[^>]*>(.*?)</text>', s, re.S)
    size = 2.2 * per_mm  # mm high, about 6 pt
    font = ImageFont.truetype("assets/fonts/UbuntuSans[wdth,wght].ttf", 100)
    font.set_variation_by_name("Regular")
    parts, lines = unescape(credit[1]).split(" · "), []
    for p in parts:
        words, line = p.split(" "), ""
        for word in words:
            if line and font.getlength(line + " " + word) / 100 * size > w - 10 * per_mm:
                lines.append(line)
                line = word
            else:
                line = f"{line} {word}".strip()
        lines.append(line)
    band = (len(lines) * 1.25 + 0.8) * size
    credits = (f'<rect x="{x0:.1f}" y="{y0 + h - band:.1f}" width="{w:.1f}" height="{band:.1f}" fill="#fff" opacity="0.9"/>'
               + "".join(f'<text x="{x0 + 5 * per_mm:.1f}" y="{y0 + h - band + (k + 1) * 1.25 * size:.1f}" '
                         f'font-size="{size:.1f}" fill="#333">{escape(t)}</text>' for k, t in enumerate(lines)))
    body = s.replace(head, new_head, 1)
    body = body.replace(credit[0], "", 1).replace("</svg>", credits + "</svg>")
    tmp = Path(out).with_suffix(".svg")
    tmp.write_text(body)
    subprocess.run(["inkscape", str(tmp), "--export-type=pdf", "--export-area-page", f"--export-filename={out}"],
                   check=True, timeout=300, capture_output=True)
    tmp.unlink()
    print(f"{out}: {page_mm[0]} x {page_mm[1]} mm, centred on {station} at {cx:.0f}, {cy:.0f}; "
          f"{per_mm:.3f} units per mm, as on the poster")


if __name__ == "__main__":
    main()
