"""The colour of the free cut: GROUNDS, the papers and backdrops, and LOOKS, the grades."""
import functools

import cv2
import numpy as np
from scipy.interpolate import PchipInterpolator

import film as F
from film import S
from lights import bgr, linear


# --- grounds: paper and coloured backdrops, linear light, blue green red -----------------------------------
GROUNDS = {
    "paper": (bgr(.255, .275, .295), "warm grey paper"),
    "white": (bgr(.62, .62, .62), "a white studio wall, never burnt out"),
    "bone": (bgr(.36, .46, .52), "pale cream"),
    "sand": (bgr(.20, .32, .42), "warm beige"),
    "stone": (bgr(.115, .125, .135), "mid grey"),
    "fog": (bgr(.36, .35, .33), "light cool grey"),
    "ink": (bgr(.014, .013, .013), "nearly black"),
    "night": (bgr(.055, .026, .014), "midnight blue"),
    "wine": (bgr(.018, .008, .055), "very dark red"),
    "moss": (bgr(.022, .045, .028), "very dark green"),
    "clay": (bgr(.075, .14, .32), "terracotta"),
    "blush": (bgr(.26, .285, .52), "powder pink"),
    "butter": (bgr(.17, .455, .60), "pale yellow"),
    "sky": (bgr(.56, .385, .245), "light blue"),
    "lilac": (bgr(.46, .31, .355), "soft violet"),
    "sage": (bgr(.18, .25, .205), "grey green"),
    "coral": (bgr(.12, .15, .60), "warm red-pink, loud"),
    "ochre": (bgr(.04, .195, .47), "mustard"),
    "graphite": (bgr(.052, .047, .044), "dark grey, a little blue"),
    "cobalt": (bgr(.24, .042, .016), "strong blue"),
    "petrol": (bgr(.075, .060, .008), "dark blue-green"),
    "emerald": (bgr(.040, .080, .010), "deep green"),
    "espresso": (bgr(.018, .029, .046), "very dark brown"),
    "cherry": (bgr(.018, .012, .26), "deep bright red"),
    "plum": (bgr(.060, .025, .064), "dark purple"),
}


def ground(name):
    if name == "accent":
        return linear(S["spec"].get("accent") or "#3F9FB5") * .8 + .01
    if name == "accent-dark":
        return linear(S["spec"].get("accent") or "#3F9FB5") * .16 + .006
    return GROUNDS[name][0] if name in GROUNDS else linear(name)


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
    # dye: what black, the greys between and white turn into on the finished picture, evenly spaced; with sat 0 one colour is left, else shadows and lights part
    "cinema": (dict(sat=.95, exposure=1.1, contrast=.3, dye=[(.115, .078, .010), (.345, .335, .290), (.580, .655, .675), (.82, .955, 1.)]), "petrol in the shadows, cream in the lights, skin stays skin"),
    "tungsten": (dict(sat=.95, exposure=1.15, contrast=.35, dye=[(.17, .055, .03), (.315, .295, .31), (.455, .60, .69), (.70, .90, 1.)]), "lamp light: amber where it falls, blue evening in the shadows"),
    "forest": (dict(sat=.8, contrast=.3, dye=[(.035, .060, .010), (.385, .465, .41), (.86, .95, .94)]), "deep green shadows, pale moss in the lights"),
    "violet": (dict(sat=.95, contrast=.35, vig=1.1, dye=[(.165, .035, .085), (.55, .45, .47), (1., .95, .90)]), "violet blacks, cold white lights: night, sound, games"),
    "chrome": (dict(sat=.25, exposure=1.1, contrast=.9, vig=1.1, dye=[(.05, .024, .008), (.60, .505, .405), (1., .99, .965)]), "steel blue and hard, almost no colour: metal and glass, not faces"),
    "polar": (dict(sat=.85, exposure=1.35, contrast=.1, vig=.2, grain=.8, dye=[(.235, .16, .10), (.655, .60, .535), (1., .99, .97)]), "snow light: bright, pale colours, clear blue shadows"),
    "milk": (dict(exposure=1.5, contrast=-.15, vig=0, grain=.8, dye=[(.32, .325, .33), (.73, .735, .74), (.985, .99, .99)]), "white on white, the blacks no darker than grey"),
    "champagne": (dict(sat=.8, exposure=1.4, contrast=-.1, vig=.3, grain=.5, dye=[(.15, .185, .215), (.555, .625, .66), (.89, .96, .995)]), "bright and creamy, soft brown shadows"),
    "rose": (dict(sat=.85, exposure=1.3, contrast=0, vig=.4, grain=.5, dye=[(.120, .075, .150), (.488, .474, .540), (.90, .89, 1.)]), "pink in the lights, plum in the shadows"),
    "holiday": (dict(sat=.85, exposure=1.3, contrast=0, vig=.7, grain=1.6, dye=[(.12, .11, .20), (.43, .53, .615), (.78, .945, 1.)]), "an old print bleached by the sun: yellow whites, red-brown blacks"),
    "sepia": (dict(sat=0, exposure=1.1, contrast=.45, dye=[(.025, .035, .06), (.22, .33, .45), (.60, .73, .82), (.88, .96, 1.)]), "one colour: dark brown to cream"),
    "cyanotype": (dict(sat=0, exposure=1.15, contrast=.45, dye=[(.17, .06, .02), (.46, .27, .10), (.80, .68, .52), (.96, .98, .965)]), "one colour: prussian blue to white, a print made by the sun"),
    "duotone": (dict(sat=0, exposure=1.1, contrast=.4, dye="accent"), "one colour: the accent, from nearly black to nearly white"),
}


@functools.lru_cache(16)
def curve(name):
    g, y = LOOKS[name][0], F.TONE
    c = g.get("contrast", 0)
    y = y + c * ((y * y * (3 - 2 * y)) - y) if c >= 0 else y - c * (.42 + (y - .42) * .55 - y)
    v = g.get("lift", 0)
    k = 1 + (F.VIG - 1) * g.get("vig", 1)
    return (v + y * (1 - v)).astype(np.float32), cv2.merge([k.astype(np.float32)] * 3)


@functools.lru_cache(16)
def dyed(name, accent):
    d = LOOKS[name][0]["dye"]
    if d == "accent":
        v = linear(accent or "#3F9FB5")
        v = (v / max(float(v.max()), .02)) ** (1 / 2.2)
        d = [v * .12 + .008, v * .42 + .04, v * .40 + .42, v * .05 + .935]
    return np.uint8(np.clip(PchipInterpolator(np.linspace(0, 1, len(d)), np.float64(d))(np.linspace(0, 1, 256)), 0, 1) * 255 + .5)[None]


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
    im = F.grade(im, n, tone, vig, g.get("grain", 1), g.get("tone"), g.get("shade"))
    if "dye" in g:
        im = cv2.convertScaleAbs(cv2.LUT(im, dyed(name, S["spec"].get("accent"))), alpha=1 - F.ss(F.prog(n / F.FPS, F.END - .45, .45)))       # a coloured black is not the end of the film: the last fade still reaches black
    return im
