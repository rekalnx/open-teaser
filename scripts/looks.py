"""The colour of the free cut: GROUNDS, the papers and backdrops, and LOOKS, the grades."""
import functools

import cv2
import numpy as np

import film as F
from film import S
from lights import bgr, linear


# --- grounds: paper and coloured backdrops, linear light, blue green red -----------------------------------
GROUNDS = {"paper": bgr(.255, .275, .295), "white": bgr(.62, .62, .62), "bone": bgr(.36, .46, .52), "sand": bgr(.20, .32, .42), "stone": bgr(.115, .125, .135), "fog": bgr(.36, .35, .33), "ink": bgr(.014, .013, .013),
           "night": bgr(.055, .026, .014), "wine": bgr(.018, .008, .055), "moss": bgr(.022, .045, .028), "clay": bgr(.075, .14, .32)}


def ground(name):
    if name == "accent":
        return linear(S["spec"].get("accent") or "#3F9FB5") * .8 + .01
    if name == "accent-dark":
        return linear(S["spec"].get("accent") or "#3F9FB5") * .16 + .006
    return GROUNDS[name] if name in GROUNDS else linear(name)


dark = lambda g: float(np.mean(g)) < .14          # light type on it


def on(im, a, g, k=1.):
    """type printed on a ground: ink on light ones, light on dark ones"""
    return im * (1 - a[..., None]) + (F.INK * .85 * k if dark(g) else F.INKD) * a[..., None]


# --- looks ------------------------------------------------------------------------------------------------
LOOKS = {
    "natural": (None, "the footage as graded for the fixed films"),
    "mono": (None, "black and white, only the accent colour kept"),
    "noir": (dict(sat=0, contrast=.75, exposure=1.02, vig=1.25, grain=1.3), "black and white, deep blacks"),
    "silver": (dict(sat=0, contrast=-.15, lift=.035, tone=(1.03, 1., .98)), "black and white, soft and matte"),
    "gold": (dict(sat=.85, tint=(.74, .95, 1.10), contrast=.3, shade=(.0, .004, .016)), "honey and brown"),
    "ice": (dict(sat=.62, tint=(1.13, 1.02, .90), contrast=.25, shade=(.020, .010, .0)), "cold, quiet, blue in the shadows"),
    "clean": (dict(sat=.94, exposure=1.22, contrast=.05, vig=.35, grain=.45), "bright and open, almost no grain"),
    "film": (dict(sat=.86, tint=(.92, 1., 1.05), contrast=-.1, lift=.045, shade=(.012, .012, .0), grain=1.7), "faded print, warm lights, green shadows"),
    "bleach": (dict(sat=.42, contrast=.65, exposure=1.05, grain=1.4), "silver left in the print: hard and pale"),
    "velvet": (dict(sat=1.08, tint=(.92, .92, 1.08), contrast=.45, shade=(.010, .0, .024), vig=1.2), "rich, red in the dark"),
    "night": (dict(sat=.9, tint=(1.10, 1.0, .92), contrast=.4, shade=(.030, .014, .0), vig=1.15), "teal night"),
    "pastel": (dict(sat=.80, exposure=1.22, contrast=-.3, lift=.05, vig=.4, grain=.5), "soft, light, powdery"),
}


@functools.lru_cache(16)
def curve(name):
    g, y = LOOKS[name][0], F.TONE
    c = g.get("contrast", 0)
    y = y + c * ((y * y * (3 - 2 * y)) - y) if c >= 0 else y - c * (.42 + (y - .42) * .55 - y)
    v = g.get("lift", 0)
    k = 1 + (F.VIG - 1) * g.get("vig", 1)
    return (v + y * (1 - v)).astype(np.float32), cv2.merge([k.astype(np.float32)] * 3)


def graded(im, n, name):
    g = LOOKS[name][0]
    if g is None:
        return F.grade(im, n)
    im = im.astype(np.float32)
    if g.get("sat", 1) != 1:
        l = im.mean(2, keepdims=True)
        im = l + (im - l) * g["sat"]
    im = np.maximum(im * (np.array(g.get("tint", (1, 1, 1)), np.float32) * g.get("exposure", 1)), 0)
    tone, vig = curve(name)
    return F.grade(im, n, tone, vig, g.get("grain", 1), g.get("tone"), g.get("shade"))
