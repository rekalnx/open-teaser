"""The lights of the free cut: LIGHTS, name -> (rig, when to use it, what it looks like). See references/cuts.md."""
import functools

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter

import film as F
from film import S, XX, YY, cl, eo, lerp, orbit, qh, qw, rig

bgr = lambda *v: np.array(v, np.float32)


def linear(hexa):
    return np.array([int(hexa[i:i + 2], 16) / 255 for i in (5, 3, 1)], np.float32) ** 2.2


def gel(turn=False):
    """the accent colour as light, never fully saturated so the product keeps its own colour; turn: the colour across from it"""
    v = linear(S["spec"].get("accent") or "#3F9FB5")
    v = v / max(float(v.max()), .05)
    if turn:
        v = v.max() + v.min() - v
        v = v / max(float(v.max()), .05)
    return (v * .8 + .2) * 1.25


# --- patterns the light falls through -------------------------------------------------------------------
@functools.lru_cache(8)
def field(seed, scale):
    n = gaussian_filter(np.random.default_rng(seed).standard_normal((qh * 2, qw * 2)), scale, mode="wrap").astype(np.float32)
    return n / n.std()


def drift(seed, scale, dx, dy):
    """a piece of that noise, moved by less than a pixel at a time so it never stutters"""
    M = np.float32([[1, 0, -(qw * .5 + dx % (qw * .4))], [0, 1, -(qh * .5 + dy % (qh * .4))]])
    return cv2.warpAffine(field(seed, scale), M, (qw, qh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def turned(deg):
    a = np.radians(deg)
    x, y = XX - 540, YY - 960
    return x * np.cos(a) + y * np.sin(a), y * np.cos(a) - x * np.sin(a)


bar = lambda x, soft: 1 / (1 + np.exp(np.clip(-x / soft, -30, 30)))


def slats(d):
    _, y = turned(-12 * d)
    return lambda q, u: .06 + .94 * bar(np.cos((y + 60 * q) / 150 * 2 * np.pi) + .15, .20)


def panes(d):
    x, y = turned(-14 * d)
    y = y + .12 * d * x
    return lambda q, u: .05 + .95 * bar(np.cos((x + 70 * d * (q - .5)) / 420 * 2 * np.pi) + .80, .07) * bar(np.cos((y + 210) / 600 * 2 * np.pi) + .88, .05)


def leaves(d):
    return lambda q, u: .14 + .92 * bar(drift(5, 24, 11 * u * d + 40, 5 * u) + .75 * drift(9, 9, -8 * u * d + 40, 7 * u) + .15, .50)


def ripples(d):
    ridge = lambda n: np.clip(1.05 - np.abs(n) * .8, 0, 1)
    return lambda q, u: F.blur(np.float32(.42 + 1.2 * (ridge(drift(11, 17, 12 * u, 20 * u)) * ridge(drift(12, 13, -16 * u + 60, 10 * u))) ** 1.2), 9)


def line(d):
    """a level bar of light travelling down the frame"""
    return lambda q, u: np.exp(-((YY - lerp(260, 1560, q)) / 95) ** 2)


# --- lights: name -> (rig for a side d of 1 or -1, when to use it, what it looks like) ---------------------
across = lambda d, w, i, ang=15, a=300, b=-170: [lambda q, u: (540 + d * lerp(a, b, q), ang * d, w, i)]
steady = lambda x, y, r, i: lambda q, u: (x, y, r, i)
LIGHTS = {
    "whisper": (lambda d: F.whisper(d), "before", "nearly dark; a lamp creeps along the product's edge"),
    "glimpse": (lambda d: F.whisper(d, 2.4), "before", "the same, telling more: a dim first view of the whole"),
    "strip": (lambda d: F.strip(d), "before", "a narrow light slides across a dark room"),
    "scan": (lambda d: rig(.05, [steady(540, 90, 3000, 1.35)], lamps=[orbit(90 + d * 60, 90 - d * 40, 1.6)], bg=.30, gobo=line(d)), "before", "a level bar of light passes down the product"),
    "silhouette": (lambda d: rig(.02, pool=lambda q, u: (540 + d * 50, 860, lerp(420, 640, q), lerp(.55, .95, q)), lamps=[orbit(90 + d * 80, 90 + d * 20, 2.2)], bg=1.0, own=.07, hug=9), "before",
                   "the wall glows, the product stands black in front of it"),
    "eclipse": (lambda d: rig(.012, pool=lambda q, u: (540, 930, lerp(230, 470, q), 1.5), lamps=[orbit(20, 80, 3.), orbit(160, 100, 3.)], bg=.9, own=.03, room=F.COOL, hug=9), "before", "a ring of light opens behind a black product"),
    "moon": (lambda d: rig(.05, across(d, 260, .62, 20), lamps=[orbit(90 + d * 60, 90 + d * 10, 1.6)], bg=.5, tint=bgr(1.35, 1.02, .74), room=bgr(1.5, 1.0, .62)), "before", "cold night light through one window"),
    "candle": (lambda d: rig(.03, pool=lambda q, u: (540 - d * 210, 1080, 560, .92 + .05 * np.sin(7.1 * u) + .04 * np.sin(11.3 * u + 1)), lamps=[orbit(90 + d * 85, 90 + d * 60, 1.4)], bg=.55, tint=bgr(.42, .80, 1.28)), "before",
               "one warm flame beside the product"),
    "sweep": (lambda d: rig(.10, [lambda q, u: (540 - d * lerp(600, -240, eo(cl(u / 1.2))), 24 * d, 250, 1.15)], lamps=[orbit(90 + d * 90, 90 - d * 60, 1.2)], bg=.45), "any", "a broad light rushes in like a passing car and stays"),
    "sun": (lambda d: F.sun(d), "after", "hard window light, the set held darker than the product"),
    "halo": (lambda d: F.halo(d), "after", "a pool of light on the product, the edges falling away"),
    "dawn": (lambda d: F.dawn(d), "after", "from outline to full light in about a second: made for the lift"),
    "blinds": (lambda d: rig(.10, across(d, 620, 1.12, 10, 80, -80), lamps=[orbit(90 - d * 60, 90, .5)], bg=.60, gobo=slats(d)), "after", "late sun through blinds"),
    "window": (lambda d: rig(.10, across(d, 760, 1.12, 8, 60, -60), lamps=[orbit(90 - d * 60, 90, .5)], bg=.66, gobo=panes(d)), "after", "the shape of a window on the wall"),
    "leaves": (lambda d: rig(.13, across(d, 900, 1.12, 10, 40, -40), lamps=[orbit(90 - d * 60, 90, .4)], bg=.70, gobo=leaves(d)), "after", "sun through moving leaves"),
    "water": (lambda d: rig(.14, across(d, 900, .92, 0, 0, 0), lamps=[orbit(90 + d * 60, 90, .5)], bg=.66, tint=bgr(1.10, 1.02, .88), gobo=ripples(d)), "after", "light thrown up from moving water"),
    "clean": (lambda d: rig(.46, pool=steady(540, 880, 900, .62), bg=.94, tint=bgr(.97, 1., 1.), room=bgr(1.02, 1., .97)), "after", "bright, even studio light"),
    "dusk": (lambda d: rig(.09, across(d, 330, 1.15, 38, 260, -60), lamps=[orbit(90 - d * 80, 90 - d * 30, 1.)], bg=.55, tint=bgr(.40, .76, 1.30), room=bgr(1.45, .95, .72)), "after", "low orange sun, blue shadows"),
    "half": (lambda d: rig(.05, [lambda q, u: (540 + d * lerp(620, 520, q), 4 * d, 560, 1.1)], lamps=[orbit(90 + d * 80, 90 + d * 50, 1.1)], bg=.62), "after", "one side lit, one side dark, a hard line between"),
    "gels": (lambda d: rig(.05, [lambda q, u: (540 - d * lerp(520, 400, q), 10 * d, 420, 1.0, gel()), lambda q, u: (540 + d * lerp(560, 420, q), -12 * d, 330, .85, gel(True))],
                           lamps=[orbit(90 + d * 80, 90, .8)], bg=.62), "after", "the accent colour from one side, its opposite from the other"),
}
