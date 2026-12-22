"""The lights of the free cut: LIGHTS, name -> (rig, when to use it, what it looks like). See references/cuts.md."""
import functools

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter

import film as F
from film import S, XX, YY, cl, eo, lerp, orbit, qh, qw, rig, ss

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
    M = np.float32([[1, 0, -(qw * .5 + dx % (qw * 2))], [0, 1, -(qh * .5 + dy % (qh * 2))]])
    return cv2.warpAffine(field(seed, scale), M, (qw, qh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)          # the noise repeats after its own size, so it runs on without a seam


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


# --- shapes that move as a whole: drawn once, larger than the frame, then only shifted and turned -----------
def drawn(shapes, soft, w=420, h=640):
    im = np.zeros((h * 4, w * 4), np.uint8)
    for p in shapes:
        cv2.fillPoly(im, [np.int32(np.round(p * 64))], 255, cv2.LINE_AA, 4)
    return cv2.GaussianBlur(cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255, (0, 0), soft)


def moved(im, deg, dx, dy, k=1.):
    M = cv2.getRotationMatrix2D((im.shape[1] / 2, im.shape[0] / 2), deg, k)
    M[:, 2] += (qw - im.shape[1]) / 2 + dx, (qh - im.shape[0]) / 2 + dy
    return cv2.warpAffine(im, np.float32(M), (qw, qh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


@functools.lru_cache(4)
def frond(flip, seed, soft):
    """one palm leaf: a rib bending under its own weight, long narrow blades on both sides"""
    r = np.random.default_rng(seed)
    t, v = np.linspace(0, 1, 34), np.linspace(0, 1, 10)
    x, y = 20 + 400 * t, 190 + 300 * t ** 1.8 - 110 * np.sin(np.pi * t)
    a, rib = np.arctan2(np.gradient(y), np.gradient(x)), 3.8 - 3 * t
    out = [np.c_[np.r_[x, x[::-1]], np.r_[y - rib, (y + rib)[::-1]]]]
    for i in range(3, 34):
        for s in (-1, 1):
            n, b = 190 * np.sin(np.pi * min(1, .16 + .84 * t[i])) ** .6 * r.uniform(.88, 1.08), a[i] + s * lerp(1.2, .45, t[i]) + r.uniform(-.09, .09)
            px, py = x[i] + n * v * np.cos(b), y[i] + n * v * np.sin(b) + r.uniform(18, 46) * v ** 2
            k = 4.6 * np.sin(np.pi * v ** .6) ** .8
            out.append(np.c_[np.r_[px - k * np.sin(b), (px + k * np.sin(b))[::-1]], np.r_[py + k * np.cos(b), (py - k * np.cos(b))[::-1]]])
    im = drawn(out, soft, 560)
    return im[:, ::-1].copy() if flip else im


def palms(d):
    """one leaf close to the wall and sharp, one further off and soft"""
    return lambda q, u: 1 - .92 * np.maximum(moved(frond(d < 0, 3, 1.9), (6 + 2 * np.sin(1.25 * u)) * d, d * (75 + 3 * np.sin(.9 * u)), 20),
                                             .78 * moved(frond(d > 0, 4, 4.2), (-20 + 1.6 * np.sin(u + 2)) * d, -d * 60, 230 + 3 * np.sin(1.2 * u), 1.15))


@functools.lru_cache(1)
def twigs():
    r, out = np.random.default_rng(2), []

    def grow(x, y, a, n, w):
        p = [(x, y)]
        for _ in range(6):
            a += r.uniform(-.16, .16)
            p.append((p[-1][0] + n / 6 * np.cos(a), p[-1][1] + n / 6 * np.sin(a)))
        g = np.gradient(np.array(p), axis=0)
        side = np.c_[-g[:, 1], g[:, 0]] / np.hypot(*g.T)[:, None] * np.linspace(w, w * .6, 7)[:, None] / 2
        out.append(np.r_[p + side, (p - side)[::-1]])
        for i, s in ((2, 1), (4, -1), (6, 1), (6, -1)) if w > .9 else ():
            if r.random() < .74:
                grow(*p[i], a + s * r.uniform(.3, .75), n * r.uniform(.55, .8), w * r.uniform(.5, .68))
    grow(-10, 520, -.75, 300, 15)
    grow(-10, 180, .1, 190, 9)
    return drawn(out, 1.7)


def branches(d):
    f = lambda q, u: 1 - .88 * moved(twigs(), 1.5 * np.sin(1.1 * u), 5 * np.sin(1.1 * u + .5) + 2 * np.sin(2.3 * u), 0)
    return f if d > 0 else lambda q, u: f(q, u)[:, ::-1]


# --- openings and lamps -------------------------------------------------------------------------------------
def torch(d):
    """a spiral that ends on the product, held by a hand that is not quite still"""
    def g(q, u):
        r, a = 480 * (1 - q) ** 1.2, 4.4 * (1 - q)
        x, y = 540 + d * r * np.cos(a) + 9 * np.sin(2.1 * u), 970 - r * 1.15 * np.sin(a) + 8 * np.sin(2.9 * u + 1)
        k = np.hypot(XX - x, (YY - y) * .94) / (262 + 60 * q)
        return .62 * bar(1 - k, .035) + .75 * np.exp(-(k / .45) ** 2) + .10 * np.exp(-(k / 2.2) ** 2)
    return g


def door(d):
    x = (XX - 540) * d + 330
    return lambda q, u: bar(x, 7) * bar(lerp(60, 640, q) - x - .06 * (YY - 960), 7 + 16 * q) * bar(YY - 250 - .16 * x, 9)


def headlights(d):
    """two lamps, so the window falls twice, a little apart; it leans and stretches as the car goes by"""
    def g(q, u):
        a = np.tan(lerp(-1.02, 1.02, q))
        x, k = (XX - 540) * d - 420 * a, 1 + .55 * abs(a)
        y = bar(220 - np.abs(np.abs(YY - 860 + .28 * a * x) - 245), 9)
        one = lambda x: bar(145 - np.abs(np.abs(x) / k - 170), 9) * y
        return .06 + .62 * one(x) + .42 * one(x - 44 * k)
    return g


def pendant(d):
    a = np.arctan2(XX - 540, YY + 420)

    def g(q, u):
        k = np.abs(a - .30 * d * np.cos(1.7 * u + .5)) / .235
        return .04 + bar(1 - k, .07) * (1.15 - .35 * k * k) * np.exp(-((YY - 960) / 1100) ** 2)
    return g


def showroom(d):
    """four rows of lamps, from the back of the hall to the front"""
    rows = [np.exp(-((YY - 90 - 500 * i + .07 * d * (XX - 540)) / 290) ** 2 - ((XX - 540) / 1000) ** 2) for i in range(4)]
    return lambda q, u: sum(ss(cl((u + .22 - .30 * i) / .42)) * r for i, r in enumerate(rows))


def louvres(d):
    _, y = turned(-5 * d)
    return lambda q, u: bar(np.cos((y - 90 * eo(cl(u / 1.5))) / 128 * 2 * np.pi) + lerp(-.93, 1.6, ss(cl(u / 1.4))), .10)


def climb(d):
    return lambda q, u: bar(YY + .16 * d * (XX - 540) - lerp(1500, 330, ss(cl(u / 1.6)) ** .8), 13)


def arches(d):
    x, y = turned(-6 * d)

    def g(q, u):
        a = (x + .10 * d * y - 130 * d * (.8 - q) + 1080) % 720 - 360
        return .05 + .95 * bar(262 - np.where(y < -350, np.hypot(a, y + 350), np.abs(a)), 9)
    return g


def folds(d):
    def g(q, u):
        x = XX + 150 * np.sin(YY / 900 + .8 * u) * (YY / 1920 + .3) + 70 * np.sin(XX / 240 - 1.1 * u * d) + 40 * np.sin(XX / 97 + 2)
        a = x / 82 * d
        return .10 + 1.12 * (.5 + .5 * np.sin(a + .8 * np.sin(a))) ** 1.2 * (.70 + .30 * np.sin(x / 213 + .5 * u))
    return g


@functools.lru_cache(2)
def pulses(seed, scale):
    """smooth noise along a line, without an end"""
    n = gaussian_filter(np.random.default_rng(seed).standard_normal(4096), scale, mode="wrap")
    return (n / n.std()).astype(np.float32)


def rays(d):
    x, y, s = (XX - 540) * d + 760, YY + 620, np.arange(4096)
    a, far = np.degrees(np.arctan2(y, x)) * 9, np.exp(-np.hypot(x, y) / 5200)
    own = np.exp(-((a - 582) / 52) ** 2)         # the product always stands in one of them

    def g(q, u):
        n = np.interp(a + 6 * u, s, pulses(61, 11)) + .8 * np.interp(a - 4 * u + 200, s, pulses(62, 11))
        return (.10 + bar(n * (1 - .85 * own) + 1.3 * own - .35, .32)) * far
    return g


def fan(d):
    """four blades on thin arms round a hub near the top; one is worked out, folding makes the other three"""
    x, y = XX - 540 + 270 * d, (YY - 430) * 1.12
    hub = bar(np.hypot(x, y) - 74, 11)

    def g(q, u):
        a = .5 + .42 * u * d
        r, s = np.abs(x * np.cos(a) + y * np.sin(a)), np.abs(y * np.cos(a) - x * np.sin(a))
        r, s = np.maximum(r, s), np.minimum(r, s)
        return .10 + .90 * hub * (1 - bar(78 + .07 * r - s, 13) * bar(r - 170, 13) * bar(1010 - r, 18)) * (1 - .8 * bar(16 - s, 7) * bar(200 - r, 10))
    return g


# --- lights that are a picture in colour: a beam as wide as the frame that carries a colour for every point ------
everywhere = lambda i, own=None: lambda q, u: (540, 0, 3000, i) if own is None else (540, 0, 3000, i, np.float32(own(q, u)))
SCENES = [bgr(1.30, 1.02, .72), bgr(.50, .50, .58), bgr(1.04, .74, .94), bgr(.92, 1.0, 1.06), bgr(.95, .66, .42), bgr(.55, .70, 1.0)]
CITY = [bgr(.30, .72, 1.35), bgr(1.05, 1.0, .95), bgr(.25, .22, 1.30), bgr(1.20, .95, .25)]
BOW = [(-58, bgr(.12, .06, 1.1)), (-30, bgr(.12, .60, 1.0)), (0, bgr(.35, 1.05, .45)), (30, bgr(1.0, .75, .16)), (58, bgr(1.15, .2, .45))]


def screen(d):
    """each scene stands for half a second and turns into the next in as long: a cut would flicker"""
    k = np.exp(-(((XX - 540 + d * 420) / 760) ** 2 + ((YY - 1250) / 980) ** 2))[..., None]
    return lambda q, u: k * lerp(SCENES[int(u / .9) % 6], SCENES[(int(u / .9) + 1) % 6], ss(cl(u / .9 % 1 * 2 - 1)))


def city(d):
    x = (XX - 540) * d + .22 * (YY - 960) + 1280
    return lambda q, u: sum(np.exp(-((x - (430 * u + 640 * i + 700) % 2560) / 210) ** 2)[..., None] * c for i, c in enumerate(CITY))


def prism(d):
    x, y = turned(-32 * d)
    y, ends = y + .00022 * x * x, 1.05 * np.exp(-((x + d * 60) / 520) ** 4)[..., None]
    return lambda q, u: ends * sum(np.exp(-((y - lerp(300, -200, q) - at) / 25) ** 2)[..., None] * c for at, c in BOW)


def horizon(d):
    def g(q, u):
        h = ss(np.clip((YY - lerp(1180, 1060, q)) / 760 + .5, 0, 1))[..., None]
        return (1 - h) * bgr(1.36, .99, .70) + h * bgr(.44, .79, 1.38) + 4 * h * (1 - h) * bgr(.08, .02, .15)
    return g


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
    "torch": (lambda d: rig(.028, [everywhere(1.05)], lamps=[orbit(90 + d * 80, 90 - d * 30, 1.4)], bg=.55, tint=bgr(.84, .97, 1.05), room=F.COOL, gobo=torch(d)), "before", "a hand torch searches the dark and finds the product"),
    "door": (lambda d: rig(.03, [everywhere(1.)], lamps=[orbit(90 + d * 80, 90 + d * 20, 1.4)], bg=.55, tint=bgr(.56, .86, 1.16), room=bgr(1.4, 1.0, .7), gobo=door(d)), "before", "a door opens: its warm light grows from a line to the whole doorway"),
    "headlights": (lambda d: rig(.035, [everywhere(.95)], lamps=[orbit(90 - d * 80, 90 + d * 80, 1.4)], bg=.60, tint=bgr(.80, .96, 1.08), room=bgr(1.5, 1.0, .62), gobo=headlights(d)), "before",
                   "a car passes outside and throws the window across the dark room"),
    "screen": (lambda d: rig(.03, [everywhere(.62, screen(d))], lamps=[orbit(90 + d * 85, 90 + d * 60, 1.3)], bg=.55, room=bgr(1.4, 1.0, .7)), "before", "the changing light of a screen in a dark room"),
    "pendant": (lambda d: rig(.03, [everywhere(.95)], lamps=[lambda q, u: (540 + d * 560 * np.cos(1.7 * u + .5), 60, 1.6)], bg=.55, tint=bgr(.62, .90, 1.14), gobo=pendant(d)), "before", "a hanging lamp swings slowly to and fro"),
    "sweep": (lambda d: rig(.10, [lambda q, u: (540 - d * lerp(600, -240, eo(cl(u / 1.2))), 24 * d, 250, 1.15)], lamps=[orbit(90 + d * 90, 90 - d * 60, 1.2)], bg=.45), "any", "a broad light rushes in like a passing car and stays"),
    "city": (lambda d: rig(.05, [everywhere(.85, city(d))], lamps=[orbit(90 + d * 80, 90 - d * 80, 1.2)], bg=.60, room=bgr(1.4, 1.0, .7)), "any", "the coloured lights of a city at night glide past"),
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
    "louvres": (lambda d: rig(lambda q, u: lerp(.03, .13, eo(cl(u / 1.4))), across(d, 400, 1.12, 13, 60, -40), lamps=[orbit(90 - d * 60, 90, .8)], bg=lambda q, u: lerp(.45, .60, eo(cl(u / 1.4))), gobo=louvres(d)), "after",
                "blinds open from thin lines to full light in about a second: for the lift"),
    "climb": (lambda d: rig(lambda q, u: lerp(.035, .15, ss(cl(u / 1.6))), across(d, 900, 1.05, 4, 40, -40), lamps=[orbit(90 + d * 80, 90 + d * 10, 1.)], bg=.64, tint=bgr(.70, .91, 1.09), room=bgr(1.15, 1.0, .85), gobo=climb(d)), "after",
              "the edge of the sun climbs from the foot to the top and stays: for the lift"),
    "showroom": (lambda d: rig(lambda q, u: lerp(.035, .10, ss(cl(u / 1.3))), [everywhere(1.05)], lamps=[orbit(90 + d * 80, 90 - d * 40, 1.4)], bg=.72, tint=bgr(.92, .99, 1.03), gobo=showroom(d)), "after",
                 "the lamps of a dark hall come on row after row: for the lift"),
    "flood": (lambda d: rig(.09, [lambda q, u: (540 + d * 60 * (1 - q), 12 * d, lerp(700, 420, ss(cl(u / 1.5))), 1.05, lerp(gel() * .9, F.WARM, np.float32(ss(cl((u - .35) / 1.2)))))], lamps=[orbit(150, 40, 1.)], bg=.66), "after",
              "the accent colour fills the room, then clears to white: for the lift"),
    "arches": (lambda d: rig(.10, across(d, 1200, 1.1, 0, 0, 0), lamps=[orbit(90 - d * 60, 90, .5)], bg=.66, tint=bgr(.62, .89, 1.12), room=bgr(1.2, 1.0, .82), gobo=arches(d)), "after", "evening sun through a row of tall arches"),
    "palms": (lambda d: rig(.12, across(d, 1100, 1.12, 0, 0, 0), lamps=[orbit(90 - d * 60, 90, .4)], bg=.70, gobo=palms(d)), "after", "palm leaves swaying in hard sun"),
    "branches": (lambda d: rig(.12, across(d, 1100, 1.02, 0, 0, 0), lamps=[orbit(90 - d * 60, 90, .4)], bg=.72, tint=bgr(.92, .98, 1.02), room=bgr(1.2, 1.0, .82), gobo=branches(d)), "after", "bare branches in a pale winter sun"),
    "fan": (lambda d: rig(.06, across(d, 620, .95, 6, 40, -40), lamps=[orbit(90 - d * 60, 90, .8)], bg=.62, tint=bgr(.62, .90, 1.14), gobo=fan(d)), "after", "the slow shadow of a ceiling fan"),
    "curtain": (lambda d: rig(.13, across(d, 1100, 1.1, 0, 0, 0), lamps=[orbit(90 - d * 60, 90, .4)], bg=.80, tint=bgr(.84, .96, 1.05), room=bgr(1.1, 1., .9), gobo=folds(d)), "after", "daylight through a thin curtain that moves"),
    "rays": (lambda d: rig(.10, [everywhere(1.25)], lamps=[orbit(90 + d * 50, 90 + d * 40, .8)], bg=.72, tint=bgr(.74, .93, 1.08), gobo=rays(d)), "after", "shafts of light fan out from a high corner"),
    "prism": (lambda d: rig(.07, [lambda q, u: (540, 0, 700, .36), everywhere(1., prism(d))], lamps=[orbit(90 - d * 60, 90, .6)], bg=.66), "after", "a narrow band of rainbow crosses a dimmed set"),
    "horizon": (lambda d: rig(.08, [everywhere(.85, horizon(d))], lamps=[orbit(90 - d * 80, 90 - d * 30, .8)], bg=.80), "after", "warm ground, cool sky, one soft line between"),
}
