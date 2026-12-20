"""Close-ups of every tram end on a poster, numbered, on contact sheets: for checking that all
turning loops are closed after a change to routes.

    python3 -I scripts/tools/sheet.py SVG OUT_PREFIX        (e.g. output/u-s-tram-wien-a1.svg work/ends)

Works on all three posters (about 10 s). Renders the whole page once (OUT_PREFIX-page.png),
finds the ends (the largest circles in the tram-stops group, and on the colour poster the bars
across shared track, as wide as those), groups those close together and writes OUT_PREFIX-1.png
and OUT_PREFIX-2.png, sorted from north to south."""
import re
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont, ImageOps

Image.MAX_IMAGE_PIXELS = None
svg, prefix = sys.argv[1], sys.argv[2]
s = open(svg).read()
ox, oy, vw, vh = (float(v) for v in re.search(r'viewBox="([-\d.]+) ([-\d.]+) ([\d.]+) ([\d.]+)"', s).groups())
unit = vw / 7200  # map units per A1 unit: 1 on A1, 2 on the A0 bus poster
big = f"{prefix}-page.png"
subprocess.run(["python3", "-I", "scripts/tools/crop.py", svg, big, str(ox), str(oy), str(ox + vw), str(oy + vh),
                str(round(2 * vw / unit))], check=True)
im = Image.open(big).convert("RGB")
k = im.size[0] / vw
g = s[s.index('<g id="tram-stops"'):]
g = g[:g.index("</g>")]
dots = [(float(x), float(y), float(r)) for x, y, r in re.findall(r'cx="([-\d.]+)" cy="([-\d.]+)" r="([\d.]+)"', g)]
end_r = max(r for *_, r in dots)
ends = [(x, y) for x, y, r in dots if r == end_r]
# on the colour poster, ends on shared track are bars across the lines, as wide as an end dot
for a, b, c, d in re.findall(rf'd="M([-\d.]+),([-\d.]+)L([-\d.]+),([-\d.]+)" stroke="#333" stroke-width="{2 * end_r + 1.2:g}"', g):
    ends.append(((float(a) + float(c)) / 2, (float(b) + float(d)) / 2))
places = []
for x, y in ends:
    for c in places:
        if min(((x - a) ** 2 + (y - b) ** 2) ** .5 for a, b in c) < 75 * unit:
            c.append((x, y))
            break
    else:
        places.append([(x, y)])
print(len(ends), "ends in", len(places), "places")
S, T, cols = 100 * unit, 330, 6  # half a tile in map units, tile in px
pad = round(S * k)  # ends near the page's edge: the tile reaches past it
im = ImageOps.expand(im, border=pad, fill="#fafafa")
rows = -(-len(places) // cols)
font = ImageFont.truetype("assets/fonts/UbuntuSans[wdth,wght].ttf", 22)
font.set_variation_by_name("Bold")
sheet = Image.new("RGB", (cols * (T + 8), rows * (T + 8)), "white")
draw = ImageDraw.Draw(sheet)
for i, c in enumerate(sorted(places, key=lambda c: (round(c[0][1] / (400 * unit)), c[0][0]))):
    x, y = sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c)
    tile = im.crop([pad + int((v - o) * k) for v, o in ((x - S, ox), (y - S, oy), (x + S, ox), (y + S, oy))])
    X, Y = (i % cols) * (T + 8), (i // cols) * (T + 8)
    sheet.paste(tile.resize((T, T), Image.LANCZOS), (X, Y))
    draw.text((X + 6, Y + 4), f"{i + 1}", font=font, fill="#0044cc")
    print(f"{i + 1:3d}  x {x:.0f}  y {y:.0f}")
half = -(-rows // 2) * (T + 8)
sheet.crop((0, 0, sheet.size[0], half)).save(f"{prefix}-1.png")
sheet.crop((0, half, sheet.size[0], sheet.size[1])).save(f"{prefix}-2.png")
