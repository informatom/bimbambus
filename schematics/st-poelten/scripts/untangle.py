#!/usr/bin/env python3
"""Find where in a hub lines should change their lanes so that none runs on top of another.

Usage (from schematics/st-poelten): python3 -I scripts/untangle.py HUB...

Tries each line's "change" in turn, a quarter lane at a time, and keeps what leaves the least of the
lines on top of each other within the hub. Prints the values for layout.toml; changes nothing."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from shapely.geometry import MultiLineString, box  # noqa: E402
import build  # noqa: E402
import schema  # noqa: E402


def main():
    layout = schema.load(ROOT / "layout.toml")
    st = layout["style"]
    for name in sys.argv[1:]:
        hub = layout["hubs"][name]
        (x, y), (w, h) = hub["at"], hub["size"]
        frame = box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        lines = [k for k in layout["lines"] if any("@" + name in r for r in schema.routes(layout, k))]
        change = hub.setdefault("change", {})

        def shape(k):
            pts = [schema.outline(schema.path(layout, k, way)) for way in range(len(schema.routes(layout, k)))]
            return MultiLineString(pts).buffer(st["width"] / 2).intersection(frame.buffer(4))

        def cost(k, mine, shapes):
            """What's on top of another line in the hub (large), what touches just outside it (larger), all crossings (small)."""
            total = abs(change.get(k, 0)) * .02
            for other, s in shapes.items():
                if other != k:
                    near = mine.intersection(s)
                    total += .05 * near.area + 5 * near.difference(frame).area
                    total += sum(g.area for g in build.on_top(near.intersection(frame), st["width"] * .85))
            return total

        shapes = {k: shape(k) for k in lines}
        for _ in range(4):
            before = dict(change)
            for k in lines:
                tried = []
                for i in range(-14, 15):
                    change[k] = round(i * st["pitch"] / 4, 2)
                    s = shape(k)
                    tried.append((cost(k, s, shapes), abs(i), change[k], s))
                _, _, change[k], shapes[k] = min(tried, key=lambda v: v[:3])
            if change == before:
                break
        left = [(a, b) for i, a in enumerate(lines) for b in lines[i + 1:] if build.on_top(shapes[a].intersection(shapes[b]).intersection(frame), st["width"])]
        print(name, "change = {", ", ".join(f"{k} = {v}" for k, v in change.items() if v), "}  still on top:", left)


if __name__ == "__main__":
    main()
