"""Colours: OKLab, lighter tints for tunnels and darker outlines."""
import numpy as np

from transit.settings import *  # noqa: F403


def oklab(hex_color):
    """sRGB to OKLab, a colour space where averages look like real mixtures."""
    if len(hex_color) == 4:  # #c00, as the tests write it
        hex_color = "#" + "".join(c * 2 for c in hex_color[1:])
    lin = [((c / 255 + 0.055) / 1.055) ** 2.4 if c / 255 > 0.04045 else c / 255 / 12.92
           for c in (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))]
    m = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                  [0.0883024619, 0.2817188376, 0.6299787005]]) @ lin
    return np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                     [0.0259040371, 0.7827717662, -0.8086757660]]) @ np.cbrt(m)


def from_oklab(lab):
    lms = (np.array([[1, 0.3963377774, 0.2158037573], [1, -0.1055613458, -0.0638541728],
                     [1, -0.0894841775, -1.2914855480]]) @ lab) ** 3
    lin = np.array([[4.0767416621, -3.3077115913, 0.2309699292], [-1.2684380046, 2.6097574011, -0.3413193965],
                    [-0.0041960863, -0.7034186147, 1.7076147010]]) @ lms
    srgb = [1.055 * c ** (1 / 2.4) - 0.055 if c > 0.0031308 else 12.92 * c for c in np.clip(lin, 0, 1)]
    return "#" + "".join(f"{round(min(max(c, 0), 1) * 255):02x}" for c in srgb)


def lighter(c):
    """Halfway to white, the colour of tunnels."""
    return "#" + "".join(f"{round(int(c[i:i + 2], 16) * .5 + 255 * .5):02x}" for i in (1, 3, 5))


def on_white(color):
    """A line's colour for text on white: darker if it's light (Linz's amber O-Bus), else itself."""
    return darker(color, 0.7) if oklab(color)[0] > 0.72 else color


def ink_on(color):
    """Text on a box of this colour: black if it's light, else white."""
    return "#000" if oklab(color)[0] > 0.72 else "#fff"


def darker(color, by=0.45):
    lab = oklab(color)
    return from_oklab(np.array([lab[0] * by, lab[1] * by, lab[2] * by]))
