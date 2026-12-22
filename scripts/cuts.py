"""The free cut: a shot list (cut.json) becomes a film of any length.

Every name a cut may use stands in a table here: LIGHTS, MOVES, SPEEDS, SHOTS, CUTS, TYPE, LOOKS, GROUNDS. A name that is not in
its table stops with a sentence. `film.py list` prints the tables, `film.py show` draws them on your own product, and
references/cuts.md explains how to write a cut.
"""
import functools
import re

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter

import director
import film as F
from film import H, S, W, XF, XX, YF, YY, cl, eio, eo, lerp, orbit, prog, qh, qw, rig, ss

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


# --- camera and footage timing ---------------------------------------------------------------------------
MOVES = {
    "drift": (lambda d: lambda u: ss(cl(u / d)), "slow in, slow out"),
    "settle": (lambda d: lambda u: 1 - np.exp(-5 * u), "lands fast on the cut and comes to rest"),
    "rush": (lambda d: lambda u: .25 * cl(u / d) + .75 * cl(u / d) ** 3, "gathers speed into the next cut"),
    "surge": (lambda d: lambda u: .12 * cl(u / d) + .88 * eio(cl(u / d)), "waits, moves fast through the middle, waits"),
    "steady": (lambda d: lambda u: cl(u / d), "one even speed"),
    "swing": (lambda d: lambda u: 1 - np.exp(-4.2 * u) * np.cos(4.2 * u), "goes a little too far and comes back"),
    "pull": (None, "from close to whole in `land` seconds, then a slow drift: the ending"),
}
SPEEDS = {
    "slow": (lambda d: lambda u: .45 * u, "about half speed (0.45, a material 0.5)"),
    "normal": (lambda d: lambda u: .85 * u, "nearly real time (0.85, a material 0.9)"),
    "fast": (lambda d: lambda u: 1.8 * u, "nearly double (1.8)"),
    "ramp-down": (lambda d: lambda u: .4 * u + 1.9 * (1 - np.exp(-3.2 * u)) / 3.2 * 1.0, "enters fast, falls into slow motion"),
    "ramp-up": (lambda d: lambda u: .4 * u + 1.9 * u * cl(u / d) ** 2, "slow motion that breaks into full speed"),
    "hold": (lambda d: lambda u: 0. * u, "the picture stands still, only light and camera move"),
}
POINTS = {"top": (.5, .2), "shoulder": (.4, .3), "corner": (.64, .3), "heart": (.5, .5), "left": (.34, .55), "right": (.66, .55), "low": (.5, .7), "base": (.5, .85)}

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


# --- type: name -> (mask maker, what it does). Each gets text, size, centre x, base line, film time, in, out, label face or not -----
def _fade(L, a, b, t, i=.3, o=.3):
    return L * ss(prog(t, a, i)) * (1 - (ss(prog(t, b, o)) if b else 0))


def _still(txt, size, x, y, track, small):
    return F.word(txt, size, x, y, 1e3, 0, None, track, 0, .1, small=small)


def t_track(txt, size, x, y, t, a, b, sm):
    return F.word(txt, size, x, y, t, a, b, lerp(size * .22, 0, eo(cl((t - a) / 2.2))), .03, small=sm)


def t_wipe(txt, size, x, y, t, a, b, sm):
    p = eio(prog(t, a, .9))
    return _fade(_still(txt, size, x, y, -2, sm), a, b, t, .05) * (1 - bar(XF - lerp(-120, W + 120, p), 34)) if p > 0 else np.zeros((H, W), np.float32)


def t_stamp(txt, size, x, y, t, a, b, sm):
    if t < a:
        return np.zeros((H, W), np.float32)
    s = 1 + .07 * np.exp(-(t - a) * 11)
    return _fade(cv2.warpAffine(_still(txt, size, x, y, -2, sm), np.float32([[s, 0, x * (1 - s)], [0, s, (y - size * .3) * (1 - s)]]), (W, H)), a, b, t, .07)


def t_line(txt, size, x, y, t, a, b, sm):
    L = _still(txt, size, x, y, 2, sm)
    k = np.ones((3, 3), np.uint8)
    return _fade(np.clip(cv2.dilate(L, k) - cv2.erode(L, k), 0, 1), a, b, t, .8)


def t_type(txt, size, x, y, t, a, b, sm):
    n = int(cl((t - a) / max(.05, .055 * len(txt))) * len(txt) + 1e-6)
    full = F.width(txt, size, 0, sm)
    return _fade(_still(txt[:n], size, x - full / 2 + F.width(txt[:n], size, 0, sm) / 2, y, 0, sm), a, b, t, .01) if n else np.zeros((H, W), np.float32)


def t_count(txt, size, x, y, t, a, b, sm):
    """figures run and lock from left to right"""
    out = []
    for i, c in enumerate(txt):
        out.append(str((int((t - a) * 24) * (i + 3) + i * 5) % 10) if c.isdigit() and t < a + .5 + i * .16 else c)
    return _fade(_still("".join(out), size, x, y, 2, sm), a, b, t, .2)


def t_halves(txt, size, x, y, t, a, b, sm):
    """the upper half slides in from one side, the lower from the other, and they close"""
    off = (1 - eo(prog(t, a, .8))) * W * .9
    L = _still(txt, size, x, y, -2, sm)
    m = int(y - size * .34)
    out = np.zeros_like(L)
    if 0 < m < H:
        out[:m] = cv2.warpAffine(L[:m], np.float32([[1, 0, off], [0, 1, 0]]), (W, m))
        out[m:] = cv2.warpAffine(L[m:], np.float32([[1, 0, -off], [0, 1, 0]]), (W, H - m))
    return _fade(out, a, b, t, .1)


def t_side(txt, size, x, y, t, a, b, sm):
    """set upright along the edge of the frame; x is where it stands, y its middle"""
    size = F.fits(txt, size, size * .1, 1500, sm)
    w = int(F.width(txt, size, size * .1, sm)) + 160
    p = np.zeros((H, W), np.float32)
    strip_ = np.zeros((int(size * 2), w), np.float32)
    cx = 80
    for c in txt:
        g, gw, bl, pad = F.glyph(c, size, 0, sm)
        X, Y = int(cx - pad), int(size * 1.4 - bl)
        y0, x0 = max(0, -Y), max(0, -X)
        h, ww = min(g.shape[0] - y0, strip_.shape[0] - Y - y0), min(g.shape[1] - x0, w - X - x0)
        if h > 0 and ww > 0:
            v = strip_[Y + y0:Y + y0 + h, X + x0:X + x0 + ww]
            np.maximum(v, g[y0:y0 + h, x0:x0 + ww], out=v)
        cx += gw + size * .1
    M = np.float32([[0, 1, x - size * 1.05], [-1, 0, y + w / 2]])
    return _fade(np.maximum(p, cv2.warpAffine(strip_, M, (W, H))), a, b, t, .7)


def t_ghost(txt, size, x, y, t, a, b, sm):
    """an oversized word sliding slowly behind everything, cropped by the frame"""
    size = int(size * min(3., 1500 / max(1, F.width(txt, size, -4, sm))))
    return _fade(_still(txt, size, x + 60 - 40 * (t - a), y + size * .2, -4, sm), a, b, t, .9) * .5


TYPE = {
    "settle": (lambda x, z, cx, y, t, a, b, sm: F.word(x, z, cx, y, t, a, b, small=sm), "letters come out of a blur one after another"),
    "rise": (lambda x, z, cx, y, t, a, b, sm: F.riser(x, z, cx, y, t, a, b), "letters climb from behind their own base line"),
    "track": (t_track, "wide spacing closes slowly: names and titles"),
    "wipe": (t_wipe, "a soft edge uncovers the word from left to right"),
    "stamp": (t_stamp, "there at once, on the beat"),
    "line": (t_line, "only the outline of the letters"),
    "type": (t_type, "typed, one letter after another"),
    "count": (t_count, "figures run and lock: dates, numbers"),
    "halves": (t_halves, "two halves slide together"),
    "side": (t_side, "upright along the edge of the frame"),
    "ghost": (t_ghost, "huge, faint, cropped, moving"),
    "label": (lambda x, z, cx, y, t, a, b, sm: F.lab(x, z, cx, y, t, a, b), "small spaced capitals"),
    # drawn, not written: `text` is left out
    "rule": (None, "a hairline that draws itself; x, y its middle, `size` its length"),
    "ring": (None, "a thin circle that draws itself; `size` its radius"),
    "box": (None, "a hairline frame round the picture; `size` its margin"),
    "corners": (None, "four corner marks; `size` their distance from the edge"),
    "ticks": (None, "a measuring scale down one side; x its place"),
}


def drawn(kind, z, x, y, t, a, b):
    if kind == "rule":
        return F.rule(x - z / 2, x + z / 2, y, t, a, .9, b)
    if kind == "ring":
        return F.ring(x, y, z, t, a, 1.6, b or 1e6)
    L, p = np.zeros((H, W), np.float32), eio(prog(t, a, 1.1))
    if p <= 0:
        return L
    z = int(z)
    if kind == "box":
        w, h = int((W - 2 * z) * p), int((H - 2 * z) * p)
        L[z:z + 2, z:z + w] = L[H - z - 2:H - z, W - z - w:W - z] = L[H - z - h:H - z, z:z + 2] = L[z:z + h, W - z - 2:W - z] = 1
    elif kind == "corners":
        n = int(70 * p)
        for yy, y1 in ((z, z), (H - z - 2, H - z - n)):
            for xx, x1 in ((z, z), (W - z - 2, W - z - n)):
                L[yy:yy + 2, x1:x1 + n] = L[y1:y1 + n, xx:xx + 2] = 1
    else:
        for i in range(int(41 * p)):
            yy = 360 + i * 30
            L[yy:yy + 2, int(x):int(x) + (46 if i % 5 == 0 else 22)] = .9
    return _fade(L, a, b, t, .01)


def words(v):
    """$brand, $word, $line, $date, $kind, $note1, $label1, or the text itself"""
    sp = S["spec"]
    v = str(v)
    m = re.fullmatch(r"\$(note|label)(\d)", v)
    if m:
        i = int(m[2])
        if not 1 <= i <= len(sp["notes"]):
            F.die(f"cut: {v}, but the brief has {len(sp['notes'])} notes")
        return sp["notes"][i - 1] if m[1] == "note" else f"{sp['note_label']} {i:02d}".strip()
    if v in ("$brand", "$word", "$line", "$date", "$kind"):
        return sp[v[1:]]
    if v.startswith("$"):
        F.die(f"cut: {v} is not a field; use $brand $word $line $date $kind $note1 $label1")
    return v


def piece(x, t0, dur):
    """one entry of a shot's `type` list -> (behind the product?, f(t, y)); y is given when the word stands on the product"""
    kind = x.get("style", "settle")
    a = t0 + x.get("in", .3)
    b = t0 + (dur - .35 if x["out"] == "cut" else x["out"]) if x.get("out") is not None else None
    cx, own_y, z = x.get("x", 64 if kind == "ticks" else 540), x.get("y"), x.get("size")
    behind = x.get("place", "front") == "behind"
    if TYPE[kind][0] is None:
        z = z or {"rule": 220, "ring": 400, "box": 60, "corners": 70, "ticks": 0}[kind]
        return False, lambda t, y=None: drawn(kind, z, cx, own_y or 960, t, a, b)
    txt = words(x.get("text", "$word"))
    small = x.get("face") == "label"
    if not txt:
        return behind, lambda t, y=None: np.zeros((H, W), np.float32)
    if kind == "label":
        z = z or 38
    elif kind not in ("side", "ghost"):
        z = F.fits(txt, z or 250, 0, x.get("room", 940), small)
    else:
        z = z or 120
    lift = x.get("above")          # px over the product's top edge; left out, letters with a tail (g, p, y) stand high enough to show it
    if lift is None:
        lift = 0
        if behind:
            foot = max((int(np.nonzero(g.max(1) > .3)[0].max()) - bl for g, _, bl, _ in (F.glyph(ch, z, 0, small) for ch in txt) if (g > .3).any()), default=0)
            lift = foot + 6 if foot > .04 * z else 0
    cap = words(x["label"]) if x.get("label") else ""

    def f(t, y=None):
        base = own_y if own_y not in (None, "auto") else (y if y is not None else 620)
        base = max(base, z * .72 + 200) if own_y is None else base
        L = TYPE[kind][0](txt, z, cx, base - lift, t, a, b, small)
        if cap:         # a small line over the word, with a hairline between
            y1 = base - lift - z * .72 - 44
            L = F.mx(L, F.lab(cap, 36, cx, y1 - 30, t, a + .15, b), F.rule(cx - 70, cx + 70, y1, t, a + .2, .7, b))
        return L
    return behind, f


def letters(s, dur, t0):
    """(type on the product's top edge or None, type in front or None)"""
    p = [piece(x, t0, dur) for x in s.get("type", [])]
    back, front = [f for b, f in p if b], [f for b, f in p if not b]
    return (lambda t, y: F.mx(*[f(t, y) for f in back])) if back else None, (lambda t, y=None: F.mx(*[f(t, y) for f in front])) if front else None


def spot(c):
    """where the middle of attention of a texture stands on the screen, from 0 to 1, in the framing the director shows an event in"""
    fx, fy = c.get("focus", [50, 50])
    x, y = fx / 100 * c["sw"] - c["x0"], fy / 100 * c["h"]
    M = F.place(c, max(W / c["w"], H / c["h"]) * c.get("zoom", 1.) * 1.12, x, y, 540, 960)
    return [float(cl((M[0, 0] * x + M[0, 2]) / W)), float(cl((M[1, 1] * y + M[1, 2]) / H))]


def facts():
    """what the director must know about the pack: which file each clip is, whether its set can show the product whole, how large it is in the source,
    and which of its named points are nothing but black in a close-up"""
    seat = lambda c: next(i for i, x in enumerate(S["prod"]) if x is c)
    out = dict(product=[], names=dict(lead=seat(F.behind(0)), wide=seat(F.wide()), near=seat(F.near(0))),
               texture=[dict(src=c["src"], zoom=c.get("zoom", 1.), enlarged=c.get("zoom", 1.) * c["enlarged"] * max(W / c["w"], H / c["h"]), focus=[v / 100 for v in c.get("focus", [50, 50])], moment=c.get("moment"), spot=spot(c), long=c["n"] / F.SFPS, after=c.get("after")) for c in S["tex"]])
    for c in S["prod"]:
        x0, y0, x1, y1 = c["bx"]
        dim = [k for k, p in POINTS.items() if F.murky(c, p)]
        own = c["small"][int(y0 / 8):int(y1 / 8) + 1, int(x0 / 8):int(x1 / 8) + 1]
        out["product"].append(dict(own=float(np.median(own)), src=c["src"], moment=c.get("moment"), long=c["n"] / F.SFPS, after=c.get("after"), wide=c["wide"], black=c["black"], dim=dim, px=float(max(x1 - x0, y1 - y0) / c["enlarged"]), tall=float(y1 - y0), stand=bool(c.get("stand")), held=bool(c["mask"]) and c["top"] < y0 - .05 * (y1 - y0), mask=bool(c["mask"])))
    return out


# --- shots: name -> (maker, what it is, keys it takes). A maker gets the shot, its length and its start ----------------------
def pick(v, matted=False):
    c = {"near": lambda: F.near(0), "wide": F.wide, "lead": lambda: F.behind(0)}[v]() if isinstance(v, str) else F.pick(int(v))
    return F.behind(int(v) if not isinstance(v, str) else 0) if matted and not c["mask"] else c


def ends(v):
    """`at`: one place on the product, or two to travel between; names or [x, y] from 0 to 1"""
    if isinstance(v, str) or isinstance(v[0], (int, float)):
        v = [v, v]
    v = [v[0], v[-1]]
    return [POINTS[p] if isinstance(p, str) else tuple(p) for p in v]


side = lambda s: -1 if s.get("side") in ("left", -1) else 1


def product(s, dur, t0):
    c = pick(s.get("clip", 0))
    if c["wide"] and c["mask"] and not c.get("stand") and (s.get("move") == "pull" or max(s.get("size", [700])) <= 1200):          # its set cannot show it whole: a coloured ground can
        return stage({"ground": "stone" if LIGHTS[s.get("light", "sun")][1] == "before" else "fog", **s}, dur, t0)
    a, b = ends(s.get("at", "heart"))
    T0, T1 = s.get("size", [700, 640])
    back, front = letters(s, dur, t0)
    high = height(s, dur, t0)
    kw = dict(at=a, to=b, y=s.get("y", 950), slide=s.get("slide", 0), ts=s.get("from", 0.), clock=SPEEDS[s.get("speed", "normal")][0](dur), sway=s.get("sway", 0),
              motes=s.get("dust", 0), ink=1.2, lit=LIGHTS[s.get("light", "sun")][0](side(s)), wd=back, front=(lambda t, M: front(t, high())) if front else None)
    if s.get("move") == "pull":
        kw.update(curve=F.pull(s.get("land", 3.), dur), settle=s.get("land", 3.))
    else:
        kw["ease"] = MOVES[s.get("move", "drift")][0](dur)
    if t0 + dur > F.END - .01:
        kw["close"] = F.closing
    return F.prod(pick(s.get("clip", 0), bool(back)), T0, T1, dur, **kw)


def over(f, s, dur, t0):
    back, front = letters(s, dur, t0)
    if not (back or front):
        return f
    spot = []

    best = calm(f, dur, t0)

    def g(t, u):
        im = f(t, u)
        L = F.mx(back(t, 900) if back else None, front(t, best()) if front else None) * (1 - (F.closing(t) if t0 + dur > F.END - .01 else 0))
        around = np.minimum(1, 2.4 * F.blur(L, 46))         # a word never fights a bright picture: the light drops a little around it
        return F.typ(im * (1 - .62 * around * np.clip(F.blur(im.mean(2), 46) * 3.2, 0, 1))[..., None], L)
    return g


def calm(f, dur, t0):
    """where a word with y "auto" reads best: the darkest, quietest band of the picture, looked at early and late in the shot.
    One of three usual heights, unless something bright stands there and another height is clearly better"""
    spot = []

    def look():
        if not spot:
            gs = [cv2.resize(np.maximum(f(t0 + dur * q, dur * q), 0).astype(np.float32).mean(2)[:, 80:1000], (46, 96), interpolation=cv2.INTER_AREA) ** .45 for q in (.15, .4, .85)]
            hard = lambda y: max(np.percentile(g[(y - 230) // 20:(y + 20) // 20], 90) for g in gs)          # its brightest part: what the letters must stand out from
            lines = sum(np.pad(np.abs(np.diff(gs[1], axis=k)), [(0, k == 0), (0, k == 1)]) for k in (0, 1))         # eyes, fingers, twigs: a word on them hides the picture and itself
            quiet = lambda y: gs[1][(y - 330) // 20:(y + 40) // 20].mean() + .8 * gs[1][(y - 330) // 20:(y + 40) // 20].std() + 1.5 * lines[(y - 230) // 20:(y + 20) // 20].mean()
            y = min((640, 1060, 1540), key=quiet)
            best = min(range(480, 1640, 60), key=hard)
            spot.append(best if hard(y) > .62 and hard(best) < hard(y) - .12 else y)
        return spot[0]
    return look


def height(s, dur, t0):
    """the height for the words in front of a product: None leaves it to each word; asked for "auto", it is looked for in the shot without them"""
    if any(x.get("y") == "auto" and x.get("place", "front") != "behind" for x in s.get("type", [])):
        return calm(part({**s, "type": []}, dur, t0), dur, t0)
    return lambda: None


def material(s, dur, t0):
    z = s.get("zoom", [1.05, 1.2])
    lit = LIGHTS[s["light"]][0](side(s)) if "light" in s else None
    lv = {} if s.get("level", "full") == "full" else F.LOW
    v = s.get("speed", "normal")
    clock = (lambda u: .4 * u + .55 * u * cl(u / dur) ** 2) if v == "ramp-up" else SPEEDS[v][0](dur) if v in ("hold", "ramp-down") or int(s.get("clip", 0)) >= len(S["tex"]) else None       # a pour at six times its speed is a flicker: up to double here
    f = F.tex(int(s.get("clip", 0)), z[0], z[1], dur, dir=side(s), lit=lit, rate={"slow": .5, "fast": 1.8}.get(v, .9), clock=clock, ease=MOVES[s.get("move", "drift")][0](dur), ts=float(s.get("from", 0)), at=ends(s["at"]) if "at" in s else None, **lv)
    return over(f, s, dur, t0)


def air(s, dur, t0):
    return over(S["air"](dur, s.get("zoom", (1.05, 1.12)), float(s.get("from", 0)), LIGHTS[s["light"]][0](side(s)) if "light" in s else None), s, dur, t0)


def part(s, dur, t0):
    return SHOTS[s.get("shot", "product")][0](s, dur, t0)


def parts(s, n, dur, t0):
    p = s.get("parts", [])
    if len(p) not in n:
        F.die(f'cut: "{s["shot"]}" needs {" or ".join(map(str, n))} parts, it has {len(p)}')
    return [part(x, dur, t0) for x in p]


def panels(s, dur, t0):
    return over(F.panels(part(s.get("base", {"light": "whisper", "size": [1500, 1400], "at": "top"}), dur, t0), parts(s, (3,), dur, t0), s.get("step", .75)), s, dur, t0)


def worlds(s, dur, t0):
    """the product stays put while the world behind it changes; `parts` are the worlds, usually materials"""
    c = pick(s.get("clip", "lead"), True)
    ps = s.get("parts", [])
    if not ps:
        F.die('cut: "worlds" needs parts')
    step = dur / len(ps)
    fs = [part({**x, "type": []}, step, t0 + i * step) for i, x in enumerate(ps)]
    fs = [f if x.get("shot") == "material" and x.get("clip", 0) < len(S["tex"]) else F.world(f) for f, x in zip(fs, ps)]
    back, front = letters(s, dur, t0)
    wd = lambda t, y: F.mx(back(t, y) if back else None, front(t) if front else None)
    S["cues"] += [(t0 + i * step, "land") for i in range(1, len(ps))]
    if c["mask"]:
        return F.lock(c, fs, step, wd, s.get("size", [650])[0])

    def f(t, u):        # no outline to hold the product with: its worlds take turns with it, the word stays
        i = min(int(u / step), len(ps) - 1)
        return F.typ(fs[i](t, u - i * step), wd(t, 620))
    return f


def free(c, T):
    """scale for a cut-out product: no picture edge to respect"""
    x0, y0, x1, y1 = c["bx"]
    a, b = max(x1 - x0, y1 - y0), max(1, min(x1 - x0, y1 - y0))
    return T * min(1.35, (a / b) ** .3) / a


def stage(s, dur, t0):
    """the product cut out on a seamless coloured ground, with its own shadow"""
    ok = [c for c in S["matted"] if not c.get("stand")]
    if not ok:
        return product({k: v for k, v in {"light": "halo", **s}.items() if k != "ground"}, dur, t0)
    c = pick(s.get("clip", "lead"))
    c = c if c["mask"] and not c.get("stand") else ok[0]
    g, d = ground(s.get("ground", "bone")), side(s)
    lit, mv, ck = LIGHTS[s.get("light", "clean")][0](d), MOVES[s.get("move", "drift")][0] or MOVES["settle"][0], SPEEDS[s.get("speed", "normal")][0](dur)
    mv = F.pull(s.get("land", 3.), dur) if s.get("move") == "pull" else mv(dur)
    T0, T1 = s.get("size", [760, 720])
    x0, y0, x1, y1 = c["bx"]
    (ax, ay), (bx, by) = ends(s.get("at", "heart"))
    y, slide, wide = s.get("y", 1010), s.get("slide", 0), free(c, max(T0, T1)) * (x1 - x0)
    if max(T0, T1) <= 900 and wide > 700:
        x0, x1 = F.reach(c)          # the whole product stays inside the frame, however wide it is: in the middle, and sliding no further than there is room
        wide = free(c, max(T0, T1)) * (x1 - x0)
        T0, T1, wide, ax, bx = T0 * min(1, 940 / wide), T1 * min(1, 940 / wide), min(wide, 940), .5, .5
        slide = max(wide - 1040, min(1040 - wide, slide))
    back, front = letters(s, dur, t0)
    high = height(s, dur, t0)
    last = t0 + dur > F.END - .01

    def f(t, u):
        p = mv(u)
        k = free(c, T0) * (T1 / T0) ** p
        px, py = lerp(x0, x1, lerp(ax, bx, p)), lerp(y0, y1, lerp(ay, by, p))
        M = np.float32([[k, 0, 540 + slide * (.5 - p) - k * px], [0, k, y - k * py]])
        q = lit(ss(cl(u / dur)), u)
        L = F.light(q["amb"], *q["beams"], pool=q["pool"], tint=q["tint"], room=q["room"], gobo=q["gobo"])
        foot, mid = k * (y1 - py) + y, 540 + slide * (.5 - p) + k * ((x0 + x1) / 2 - px)
        wall = .74 + .26 * np.exp(-(((YF - foot + 260) / 620) ** 2)) - .30 * bar(YF - foot - 30, 60) * np.exp(-np.maximum(0, YF - foot) / 900)
        im = g * wall[..., None] * (.45 + .62 * np.minimum(L, 1.3))
        m = cv2.warpAffine(F.mask(c["mask"]), M, (W, H), flags=cv2.INTER_LINEAR)
        cast = cv2.warpAffine(m, np.float32([[1, .16 * d, -.16 * d * foot + 26 * d], [0, .94, .06 * foot + 8]]), (W, H))
        touch = np.exp(-(((XF - mid) / (k * (x1 - x0) * .52)) ** 2) ** 2 - ((YF - foot) / 16) ** 2)
        im = im * (1 - .42 * F.blur(cast, 44) - .5 * touch * (1 - m))[..., None]
        if back:
            a = back(t, k * (min(y0, c.get("top", y0)) - py) + y + 12)
            im = on(im, a * (1 - m), g, .8)
        F_ = cv2.warpAffine(F.frame(c, 0 if c["moving"] else s.get("from", 0.) + ck(u)), M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        e = sum(F.contour(c, M, *a) for a in q["lamps"]) if q["lamps"] else 0
        im = im * (1 - m[..., None]) + (F_ * np.maximum(L, q["amb"]) * q["own"] + (e[..., None] * F.RIM * .5 if q["lamps"] else 0)) * m[..., None]
        if front:
            im = on(im, front(t, high()), g)
        return im * (1 - F.closing(t)) if last else im
    return f


def boxed(im, x0, x1, y0, y1):
    return F.fit(im, x0, x1, y0, y1)


def page(s, dur, t0):
    """a picture in a frame on paper; `open`: seconds in which the frame opens to the full screen"""
    inner = part({k: v for k, v in s.get("picture", {}).items() if k != "type"}, dur, t0)
    x0, x1, y0, y1 = s.get("box", [110, 970, 330, 1405])
    g, op = ground(s.get("ground", "paper")), s.get("open")
    back, front = letters(s, dur, t0)

    def f(t, u):
        im = inner(t, u)
        k = eio(cl(u / op)) if op else 0
        if k < 1:
            out = np.broadcast_to(g, (H, W, 3)).astype(np.float32).copy()
            a, b, c, d = int(lerp(x0, 0, k)), int(lerp(x1, W, k)), int(lerp(y0, 0, k)), int(lerp(y1, H, k))
            out[c:d, a:b] = boxed(im, a, b, c, d)
            im = out
        a = F.mx(back(t, y0 - 40) if back else None, front(t) if front else None)
        return on(im, a * (1 - k), g)
    return f


def card(s, dur, t0):
    """words on a plain ground; `fill`: a shot seen through the letters"""
    g = ground(s.get("ground", "ink"))
    fill = part({k: v for k, v in s["fill"].items() if k != "type"}, dur, t0) if s.get("fill") else None
    back, front = letters(s, dur, t0)
    glow = (.8 + .35 * np.exp(-(((XF - 540) / 700) ** 2 + ((YF - 900) / 900) ** 2)))[..., None]

    def f(t, u):
        im = (g * glow).astype(np.float32)
        a = F.mx(back(t, 1000) if back else None, front(t) if front else None)
        k = 1 + .11 * u / dur           # the words come towards us, so a card is never a slide
        a = cv2.warpAffine(np.float32(a), np.float32([[k, 0, 540 * (1 - k)], [0, k, 960 * (1 - k)]]), (W, H), flags=cv2.INTER_LINEAR)
        if fill is None:
            return on(im, a, g)
        k = fill(t, u)
        if not dark(g):
            k = k.mean(2, keepdims=True)          # on a light ground the letters are ink with a grain, not coloured mud
        return im * (1 - a[..., None]) + (np.maximum(k, .30) * 1.15 if dark(g) else np.minimum(k * .35, .07)) * a[..., None]
    return f


def split(s, dur, t0):
    """two pictures side by side or one over the other, sliding in from opposite ends"""
    a, b = parts(s, (2,), dur, t0)
    g, gap, cols = ground(s.get("ground", "ink")), int(s.get("gap", 10)) // 2 * 2, s.get("way", "rows") == "columns"

    def f(t, u):
        p = eo(cl(u / .6))
        out = np.broadcast_to(g, (H, W, 3)).astype(np.float32).copy()
        for i, h in enumerate((a, b)):
            n = (W if cols else H) // 2 - gap // 2
            q = boxed(h(t, u), 0, n if cols else W, 0, H if cols else n)
            o, z = int((1 - p) * (H if cols else W)) * (1 if i else -1), i * (n + gap)
            lim = H if cols else W
            u0, u1 = max(0, o), min(lim, lim + o)
            if u1 > u0:
                if cols:
                    out[u0:u1, z:z + n] = q[u0 - o:u1 - o]
                else:
                    out[z:z + n, u0:u1] = q[:, u0 - o:u1 - o]
        return out
    return over(f, s, dur, t0)


def grid(s, dur, t0):
    """the first picture fills the frame; the others take their places over it, one per step, while it draws back into its own"""
    ps = parts(s, (4, 6), dur, t0)
    g, gap, step = ground(s.get("ground", "ink")), int(s.get("gap", 10)) // 2 * 2, s.get("step", .375)
    rows = len(ps) // 2
    w, h = (W - 3 * gap) // 2, (H - (rows + 1) * gap) // rows
    order = [0, 3, 1, 2] if rows == 2 else [0, 3, 4, 1, 2, 5]
    S["cues"] += [(t0 + i * step, "land") for i in range(1, len(ps)) if i * step < dur]

    def f(t, u):
        b = eio(prog(u, step * (len(ps) - 2), .6))
        x1, y1 = int(lerp(W, gap + w, b)), int(lerp(H, gap + h, b))
        out = np.broadcast_to(g, (H, W, 3)).astype(np.float32).copy()
        x0 = y0 = int(gap * b)
        out[y0:y1, x0:x1] = boxed(ps[0](t, u), x0, x1, y0, y1)
        for n, i in enumerate(order[1:], 1):
            p = eo(prog(u, n * step, .5))
            if p <= 0:
                continue
            x, y = gap + (i % 2) * (w + gap), gap + (i // 2) * (h + gap)
            v = max(2, int(h * p))
            q = boxed(ps[i](t, u), 0, w, 0, h)
            out[y:y + v, x:x + w] = q[h - v:] if i % 2 else q[:v]
        return out
    return over(f, s, dur, t0)


def reel(s, dur, t0):
    """pictures on one strip that runs through the frame and slows to a stop on the last"""
    ps = parts(s, (3, 4), dur, t0)
    g, gap = ground(s.get("ground", "ink")), s.get("gap", 24)
    h = 1320

    def f(t, u):
        pos = eio(cl(u / (dur * .86))) * (len(ps) - 1) + .02 * u
        out = np.broadcast_to(g, (H, W, 3)).astype(np.float32).copy()
        for i, k in enumerate(ps):
            y = int(300 + (i - pos) * (h + gap))
            a, b = max(0, y), min(H, y + h)
            if b > a:
                out[a:b, 60:W - 60] = boxed(k(t, u), 60, W - 60, 0, h)[a - y:b - y]
        return out
    return over(f, s, dur, t0)


def inset(s, dur, t0):
    """a sharp picture in a small frame over a soft dark one"""
    a, b = parts(s, (2,), dur, t0)
    x0, x1, y0, y1 = s.get("box", [230, 850, 520, 1400])

    def f(t, u):
        p = eo(cl(u / .7))
        out = F.blur(a(t, u), 44) * .5
        m = int((y1 - y0) * (1 - p) / 2)
        if y1 - m > y0 + m + 4:
            out[y0 + m:y1 - m, x0:x1] = boxed(b(t, u), x0, x1, y0, y1)[m:y1 - y0 - m]
        return out
    return over(f, s, dur, t0)


_any = {"shot", "t", "center", "in", "in_time", "type", "focus", "turn", "hit", "sound", "note"}
_prod = {"clip", "size", "at", "y", "slide", "from", "speed", "sway", "dust", "light", "side", "move", "land"}
SHOTS = {
    "product": (product, "the product in its own set", _prod),
    "material": (material, "a texture clip in close-up; without that clip, a macro of the product", {"clip", "zoom", "at", "light", "side", "level", "speed", "move", "from"}),
    "air": (air, "smoke, mist, water: a breath. Dim as it is; with a `light` it holds after the lift too", {"from", "zoom", "light", "side"}),
    "stage": (stage, "the product cut out on a coloured ground (needs an outline and no `stand`; else a plain product shot)", _prod | {"ground"}),
    "worlds": (worlds, "the product holds still, the world behind it changes", {"clip", "size", "parts"}),
    "panels": (panels, "three upright panels slide in over a base shot", {"base", "parts", "step"}),
    "split": (split, "two pictures, rows or columns", {"parts", "way", "gap", "ground"}),
    "grid": (grid, "four or six pictures taking their places on the beat", {"parts", "step", "gap", "ground"}),
    "reel": (reel, "three or four pictures on a running strip", {"parts", "gap", "ground"}),
    "inset": (inset, "a small sharp frame over a soft dark picture. `box`: left, right, top, bottom in px", {"parts", "box"}),
    "page": (page, "a picture in a frame on paper. `box`: left, right, top, bottom in px", {"picture", "box", "ground", "open"}),
    "card": (card, "words on a plain ground, or letters filled with a picture", {"ground", "fill"}),
}


# --- cuts: name -> (f(old, new, p, side), usual length, what it does) ----------------------------------------
def zoomed(im, s):
    return cv2.warpAffine(im.astype(np.float32), np.float32([[s, 0, 540 * (1 - s)], [0, s, 960 * (1 - s)]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def c_wipe(a, b, p, d):
    x = (XF - 540) * d + (YF - 960) * .27
    m = (1 - bar(x - lerp(-1150, 1150, ss(p)), 70))[..., None]
    return a * (1 - m) + b * m


def c_cover(a, b, p, d):
    q = eio(p)
    s, o = int(q * W), int(q * W * .3)
    out = np.empty_like(b, np.float32)
    back = a * (1 - .5 * q)
    if d > 0:
        out[:, :W - s] = back[:, o:o + W - s]
        out[:, W - s:] = b[:, :s]
    else:
        out[:, s:] = back[:, s - o:W - o]
        out[:, :s] = b[:, W - s:]
    return out


def c_doors(a, b, p, d):
    s = int(eio(p) * H / 2)
    out = zoomed(b, 1 + .10 * (1 - eo(p))).copy()
    out[:H // 2 - s] = a[s:H // 2]
    out[H // 2 + s:] = a[H // 2:H - s]
    return out


def c_bands(a, b, p, d, n=6, st=.07):
    out, h = a.astype(np.float32).copy(), H // n
    for i in range(n):
        q = int(eio(cl((p - i * st) / (1 - (n - 1) * st))) * W)
        y = slice(i * h, (i + 1) * h)
        if q and (i % 2 == 0) == (d > 0):
            out[y, :q] = b[y, W - q:]
        elif q:
            out[y, W - q:] = b[y, :q]
    return out


def c_shutters(a, b, p, d):
    x = (XF * np.cos(.35) + YF * np.sin(.35) * d) / 190
    m = bar((ss(p) * 1.12 - .06 - (x - np.floor(x))) * 190, 1.2)[..., None]
    return a * (1 - m) + b * m


def c_through(a, b, p, d):
    k = ss(prog(p, .32, .36))
    x = zoomed(a, 1 + 1.1 * p ** 2.2) if k < 1 else 0
    y = zoomed(b, 1.35 - .35 * eo(prog(p, .3, .7))) if k > 0 else 0
    return x * (1 - k) + y * k


def c_focus(a, b, p, d):
    k = ss(prog(p, .3, .4))
    return soft(a, 46 * ss(cl(p / .6))) * (1 - k) + soft(b, 46 * (1 - ss(prog(p, .35, .65)))) * k


def c_outline(a, b, p, d):
    """the product's own shape opens onto the next shot"""
    c = next((c for c in S["matted"] if not c.get("stand")), None)        # the product alone, without what it stands on
    if not c:
        return F.iris(a, b, p, 540, 960)
    x0, y0, x1, y1 = c["bx"]
    k = free(c, 420) * 26 ** (p ** 1.5)
    m = cv2.warpAffine(F.mask(c["mask"]), np.float32([[k, 0, 540 - k * (x0 + x1) / 2], [0, k, 960 - k * (y0 * .4 + y1 * .6)]]), (W, H), flags=cv2.INTER_LINEAR)
    m = F.blur(m, min(16., 2 + 2.2 * k))        # grown large, a soft edge instead of the steps of the mask
    m = np.maximum(m * ss(cl(p / .12)), ss(prog(p, .8, .2)))[..., None]
    return a * (1 - m) + b * m


def c_frame(a, b, p, d):
    q = eio(p)
    x, y = int(lerp(330, 0, q)), int(lerp(700, 0, q))
    n = int((H - 2 * y) * eo(cl(p / .3)) / 2)
    out = (a * (1 - .55 * ss(p))).astype(np.float32)
    if n > 2:
        box = boxed(b, x, W - x, y, H - y)
        h = box.shape[0]
        out[H // 2 - n:H // 2 + n, x:W - x] = box[h // 2 - n:h // 2 + n]
    return out


def c_whip(a, b, p, d):
    """a fast pan: both pictures smear along the way"""
    q = eio(p)
    k = int(8 + 190 * max(0., 1 - abs(2 * p - 1)) ** 1.5) | 1
    im = F.push(a, b, p, 1) if d > 0 else F.push(b, a, 1 - p, 1)
    return cv2.blur(im.astype(np.float32), (k, 1)) if 0 < q < 1 else im


CUTS = {
    "cut": (None, 0, "a plain cut: the default, and most of a good film"),
    "mix": (lambda a, b, p, d: a * (1 - ss(p)) + b * ss(p), .6, "one picture melts into the next"),
    "iris": (lambda a, b, p, d: F.iris(a, b, p, 540, 960), 1., "a thin circle opens"),
    "slit": (lambda a, b, p, d: F.slit(a, b, p), .7, "five upright slats, up and down in turn"),
    "push-up": (lambda a, b, p, d: F.push(a, b, p, 0), .35, "the next picture pushes the last one out, upwards"),
    "push-side": (lambda a, b, p, d: F.push(a, b, p, 1) if d > 0 else F.push(b, a, 1 - p, 1), .35, "the same, sideways"),
    "whip": (c_whip, .32, "a fast pan that smears into the next shot"),
    "wipe": (c_wipe, .8, "a soft slanted edge passes over"),
    "cover": (c_cover, .5, "the next picture slides over, the last one gives way slowly"),
    "doors": (c_doors, .7, "the picture parts in the middle"),
    "bands": (c_bands, .6, "level bands from left and right in turn"),
    "shutters": (c_shutters, .6, "slanted slats turn"),
    "through": (c_through, .5, "the camera dives in and comes out in the next shot"),
    "focus": (c_focus, .8, "one picture goes soft, the next comes sharp"),
    "outline": (c_outline, .9, "the product's own shape opens onto the next shot"),
    "frame": (c_frame, .8, "the next shot opens from a small frame"),
}
HEARD = {"iris": "iris", "slit": "slit", "push-up": "push", "push-side": "push", "wipe": "air", "cover": "push", "whip": "dive", "doors": "iris", "bands": "slit", "shutters": "slit", "through": "dive", "outline": "iris", "frame": "air", "focus": "air"}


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


# --- a cut becomes a film -------------------------------------------------------------------------------------
def soft(im, s):
    return F.blur(im, s) if s > 2.5 else im


def tilted(f, a, b, dur):
    """a slow roll of the camera, enlarged just enough to keep the corners full"""
    def g(t, u):
        r = np.radians(lerp(a, b, ss(cl(u / dur))))
        s = abs(np.cos(r)) + H / W * abs(np.sin(r))
        c, n = np.cos(r) * s, np.sin(r) * s
        return cv2.warpAffine(f(t, u).astype(np.float32), np.float32([[c, -n, 540 - c * 540 + n * 960], [n, c, 960 - n * 540 - c * 960]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return g


def head(cut):
    """the timing the sound and the checks need"""
    L = float(cut["length"])
    return dict(at=float(cut["lift"]), name=float(cut["name"]), fade=max(float(cut["name"]) + .5, L - 3.2), music=cut.get("music", "nightfall"), look=cut.get("look"), ticks=bool(cut.get("ticks")), finish=cut.get("finish", "fade"), fade_in=True,
                pulse=min(float(cut.get("pulse", .010)), .04), glow=min(float(cut.get("glow", .05)), .15)), L


def proof(cut):
    """every name and number checked before anything is drawn"""
    bad = lambda i, m: F.die(f"cut: shot {i + 1}: {m}")
    known = lambda i, k, v, table: v in table or bad(i, f'{k} "{v}" is unknown; use one of {", ".join(table)}')
    for k in ("length", "lift", "name", "shots"):
        if k not in cut:
            F.die(f'cut: "{k}" is missing')
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    for k in ("length", "lift", "name", "pulse", "glow"):
        if k in cut and not num(cut[k]):
            F.die(f'cut: "{k}" is a number, not {F.json.dumps(cut[k])}')
    if not isinstance(cut["shots"], list) or not all(isinstance(s, dict) and num(s.get("t")) for s in cut["shots"]):
        F.die('cut: "shots" is a list of shots in curly brackets, each with its start "t" in seconds')
    L, sh = float(cut["length"]), cut["shots"]
    if not 6 <= L <= 180:
        F.die("cut: length must be 6 to 180 seconds")
    if not 1.5 <= cut["lift"] <= L - 3:
        F.die("cut: the lift must come after 1.5 s and leave 3 s")
    if not cut["lift"] <= cut["name"] <= L - 1.5:
        F.die("cut: the name must come after the lift and stay at least 1.5 s")
    if cut.get("finish", "fade") not in ("fade", "stroke"):
        F.die('cut: finish is "fade", or "stroke" to end on the last strong beat')
    if sum("sound" in s for s in sh) > 3:
        F.die("cut: more than three shots with a sound of their own; keep the ones the picture needs")
    if cut.get("look") and cut["look"] not in LOOKS:
        F.die(f'cut: look "{cut["look"]}" is unknown; use one of {", ".join(LOOKS)}')
    ts = [float(s.get("t", -1)) for s in sh]
    if not sh or ts[0] != 0 or any(b - a < .2 for a, b in zip(ts, ts[1:] + [L])):
        F.die("cut: the first shot starts at t 0, each next one at least 0.2 s later, the last before the end")
    if min(abs(t - cut["lift"]) for t in ts) > .15:
        F.die(f'cut: no shot starts at the lift ({cut["lift"]} s): the picture must change when the music opens')

    def shot(i, s):
        k = s.get("shot", "product")
        known(i, "shot", k, SHOTS)
        for x in set(s) - _any - SHOTS[k][2]:
            bad(i, f'"{k}" does not take "{x}"; it takes {", ".join(sorted(SHOTS[k][2] | {"in", "type", "focus", "turn"}))}')
        for key, table in (("light", LIGHTS), ("move", MOVES), ("speed", SPEEDS), ("in", CUTS)):
            if key in s:
                known(i, key, s[key], table)
        if s.get("move") == "pull" and k not in ("product", "stage"):
            bad(i, '"pull" belongs to a product or stage shot')
        if s.get("move") == "pull" and not (isinstance(s.get("land", 3.), (int, float)) and s.get("land", 3.) >= .3):
            bad(i, "land is the seconds a pull takes, .3 or more")
        for key, ok in (("way", ("rows", "columns")), ("side", ("left", "right", -1, 1))):
            if s.get(key, ok[0]) not in ok:
                bad(i, f'{key} is "{ok[0]}" or "{ok[1]}"')
        for key, low in (("t", 0), ("slide", -9999), ("sway", 0), ("dust", 0), ("gap", 0), ("in_time", 0), ("focus", 0), ("step", .03), ("open", .1), ("y", -9999)):
            if key in s and not (num(s[key]) and s[key] >= low or key == "open" and s[key] in (None, False)):
                bad(i, f"{key} is one number" + (f", {low} or more" if low >= 0 else ""))
        if "turn" in s and not (isinstance(s["turn"], list) and len(s["turn"]) == 2 and all(num(v) and abs(v) <= 45 for v in s["turn"])):
            bad(i, "turn is two angles in degrees, from and to, like [-2, 1]")
        if "box" in s and not (isinstance(s["box"], list) and len(s["box"]) == 4 and all(map(num, s["box"])) and 0 <= s["box"][0] < s["box"][1] - 100 <= W - 100 and 0 <= s["box"][2] < s["box"][3] - 100 <= H - 100):
            bad(i, f"box of a {k} is left, right, top, bottom in px of the 1080 x 1920 frame, like [110, 970, 330, 1405]")
        for key in ("base", "picture", "fill"):
            if key in s and not isinstance(s[key], dict):
                bad(i, f'{key} is a shot of its own, like {{"shot": "material", "clip": 0}}')
        for key in ("parts", "type"):
            if key in s and not (isinstance(s[key], list) and all(isinstance(x, dict) for x in s[key])):
                bad(i, f"{key} is a list of entries in curly brackets")
        for key in ("size", "zoom"):
            if key in s and not (isinstance(s[key], list) and (len(s[key]) == 2 or k == "worlds" and len(s[key]) == 1) and all(isinstance(v, (int, float)) and v > 0 for v in s[key])):
                bad(i, f"{key} is two numbers: where the move starts and ends")
        if "size" in s and k != "worlds" and (len(s["size"]) != 2 or not all(150 <= v <= 2600 for v in s["size"])):
            bad(i, "size is [from, to], the product's height on screen in px, 150 to 2600")
        if "gap" in s and num(s["gap"]) and s["gap"] > 200:
            bad(i, "gap is the space between the pictures in px, 200 or less")
        if "clip" in s and not (isinstance(s["clip"], int) and not isinstance(s["clip"], bool) or s["clip"] in ("near", "wide", "lead")):
            bad(i, 'clip is a number from 0, or "near", "wide", "lead"')
        n = len(F.S["spec"].get("product", []))
        if isinstance(s.get("clip"), int) and k in ("product", "stage", "worlds") and n and not 0 <= s["clip"] < n:
            bad(i, f'there is no product clip {s["clip"]}; they are numbered 0 to {n - 1}')
        if k == "material" and not (isinstance(s.get("clip", 0), int) and 0 <= s.get("clip", 0) < 5):
            bad(i, "a texture clip is a number from 0 to 4")
        if s.get("level", "full") not in ("full", "low"):
            bad(i, 'level is "full", or "low" for before the lift')
        if "from" in s and not (isinstance(s["from"], (int, float)) and s["from"] >= 0):
            bad(i, "from is a second inside the clip, 0 or more")
        if "center" in s and not (s.get("in") == "iris" and isinstance(s["center"], list) and len(s["center"]) == 2 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in s["center"])):
            bad(i, 'center is where an "iris" opens: [x, y] from 0 to 1 of the screen')
        at = s.get("at", "heart" if k != "material" else [.5, .5])
        at = [at] if isinstance(at, str) or isinstance(at, (list, tuple)) and at and isinstance(at[0], (int, float)) else at
        if not (isinstance(at, (list, tuple)) and 1 <= len(at) <= 2 and all(isinstance(p, str) or isinstance(p, (list, tuple)) and len(p) == 2 and all(isinstance(v, (int, float)) and -.5 <= v <= 1.5 for v in p) for p in at)):
            bad(i, "at is one place or two to travel between; a place is a name from `list points` or [x, y] from 0 to 1, not percent")
        for p in at:
            if isinstance(p, str) and k == "material":
                bad(i, f'"{p}" is a place on the product; a material takes [x, y] from 0 to 1 of its picture, or two of them')
            if isinstance(p, str):
                known(i, "at", p, POINTS)
        if "sound" in s:
            x = s["sound"]
            if not (isinstance(x, dict) and isinstance(x.get("src"), str) and set(x) <= {"src", "at", "level"} and all(isinstance(x.get(y, 0), (int, float)) and 0 <= x.get(y, 0) <= z for y, z in (("at", 30), ("level", 1)))):
                bad(i, 'sound is {"src": a file beside the brief or a name from bank/sfx, "at": seconds from the start of the shot, "level": 0 to 1}')
            F.heard(x["src"])
        if "ground" in s and s["ground"] not in {*GROUNDS, "accent", "accent-dark"} and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(s["ground"])):
            bad(i, f'ground "{s["ground"]}" is unknown; use {", ".join(GROUNDS)}, accent, accent-dark or #RRGGBB')
        for x in s.get("type", []):
            known(i, "type style", x.get("style", "settle"), TYPE)
            for y in set(x) - {"text", "style", "size", "x", "y", "in", "out", "place", "face", "room", "above", "label"}:
                bad(i, f'type does not take "{y}"')
            if x.get("place", "front") not in ("front", "behind"):
                bad(i, 'type: place is "front" or "behind"')
            is_drawn = TYPE[x.get("style", "settle")][0] is None
            for y in ("in", "out", "size", "x", "y", "above", "room"):
                if x.get(y) is not None and not isinstance(x[y], (int, float)) and not (x[y] == "cut" and y == "out" or x[y] == "auto" and y == "y" and not is_drawn):
                    bad(i, f'type: "{y}" is a number' + (', or "cut"' if y == "out" else ', or "auto" for a word' if y == "y" else ""))
            if num(x.get("size")) and x["size"] < 10:
                bad(i, "type: size is the height of the letters in px, 10 or more")
            None if is_drawn else words(x.get("text", "$word"))
        for x in [*s.get("parts", []), *[s[y] for y in ("base", "picture", "fill") if isinstance(s.get(y), dict)]]:
            if "sound" in x:
                bad(i, "a sound belongs to the shot itself, not to a picture inside it")
            shot(i, x)
    for i, s in enumerate(sh):
        shot(i, s)


def build(cut):
    proof(cut)
    L, sh, segs = float(cut["length"]), cut["shots"], []
    for i, s in enumerate(sh):
        t0 = float(s["t"])
        dur = (float(sh[i + 1]["t"]) if i + 1 < len(sh) else L) - t0
        f = part(s, dur, t0)
        if s.get("turn"):
            f = tilted(f, *s["turn"], dur)
        if s.get("focus"):          # seconds in which the shot comes sharp
            f = (lambda f, k: lambda t, u: soft(f(t, u), 40 * (1 - ss(cl(u / k)))))(f, float(s["focus"]))
        n, tr = s.get("in", "cut"), None
        fn = CUTS[n][0]
        if "center" in s:
            fn = lambda a, b, p, d, x=s["center"][0] * W, y=s["center"][1] * H: F.iris(a, b, p, x, y)
        if n != "cut" and i:
            before = t0 - float(sh[i - 1]["t"])
            tr = (HEARD.get(n, "mix"), min(float(s.get("in_time", CUTS[n][1])), dur * .8, before), functools.partial(lambda g, d, a, b, p: g(a, b, p, d), fn, side(s)))
        if s.get("hit"):
            S["cues"].append((t0, "land"))
        if s.get("sound"):
            S["own"].append((t0 + s["sound"].get("at", 0), F.heard(s["sound"]["src"]), s["sound"].get("level", .3)))
        segs.append((t0, f, tr))
    return segs


# --- the shelves: in words, and as pictures on the person's own product ---------------------------------------
def shelves():
    sty = F.styles()
    return {
        "styles": {k: f'{v["feel"]}. For: {", ".join(v["fits"])}. Look {v.get("look", "natural")}, type {v.get("font", "serif")}, tempo {v["tempo"]}, about {v["pace"][1]} s a shot' for k, v in sty.items()},
        "music": {t["id"]: f'{t["feel"]}. For: {", ".join(t["fits"])}. {t["before"]:.0f} s before the lift, {t["after"]:.0f} s after' + (f', {t["bpm"]} bpm' if t["bpm"] else ", no firm beat") for t in F.tracks()},
        "lights": {k: f"{v[2]} ({v[1]} the lift)" if v[1] != "any" else v[2] for k, v in LIGHTS.items()},
        "shots": {k: f'{v[1]}. Takes: {", ".join(sorted(v[2] | {"in", "type", "focus", "turn"}))}' for k, v in SHOTS.items()},
        "cuts": {k: f"{v[2]}" + (f", {v[1]} s" if v[1] else "") for k, v in CUTS.items()},
        "moves": {k: v[1] for k, v in MOVES.items()},
        "speeds": {k: v[1] for k, v in SPEEDS.items()},
        "type": {k: v[1] for k, v in TYPE.items()},
        "tempos": {k: v[1] for k, v in director.TEMPO.items()},
        "looks": {k: v[1] for k, v in LOOKS.items()},
        "grounds": {k: "" for k in [*GROUNDS, "accent", "accent-dark", "#RRGGBB"]},
        "points": {k: f"{v[0]:.2f} across, {v[1]:.2f} down the product" for k, v in POINTS.items()},
        "fonts": {f[:-4]: "" for f in sorted(F.os.listdir(F.os.path.join(F.BANK, "fonts"))) if f.endswith(".ttf")},
    }


def catalogue(which=None):
    sh = shelves()
    if which and which not in sh:
        F.die(f"nothing called {which}; there are {', '.join(sh)}")
    for k in [which] if which else sh:
        print(f"\n{k} ({len(sh[k])})")
        for n, t in sh[k].items():
            print(f"  {n:16s} {t}".rstrip())


def written(path):
    """the shot list as a file, one shot per line, so it can be read and changed"""
    cut = S.get("cut")
    if not cut:
        F.die("the fixed film of this name is code, not a cut; choose another --length (31 for example) or another style")
    top = {k: v for k, v in cut.items() if k != "shots"}
    if F.os.path.isfile(path):          # it may hold an evening of changes
        n, stem = 1, F.os.path.splitext(path)[0]
        while F.os.path.exists(f"{stem}.old-{n}.json"):
            n += 1
        F.os.rename(path, f"{stem}.old-{n}.json")
        print(f"the shot list that was there is kept as {stem}.old-{n}.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("{" + ",\n ".join(f"{F.json.dumps(k)}: {F.json.dumps(v)}" for k, v in top.items()) + ',\n "shots": [\n  ' + ",\n  ".join(F.json.dumps(s, ensure_ascii=False) for s in cut["shots"]) + "\n ]}\n")
    ts = [s["t"] for s in cut["shots"]] + [cut["length"]]
    for s, b in zip(cut["shots"], ts[1:]):
        k, small = s.get("shot", "product"), ""
        if k == "product" and b - s["t"] > 1.1:         # in a flash nobody sees it
            c = pick(s.get("clip", 0))
            px = 2.2 * max(c["bx"][2] - c["bx"][0], c["bx"][3] - c["bx"][1]) / c["enlarged"]
            small = f"  (soft: sharp up to size {px:.0f})" if min(s.get("size", [700])) > 1.25 * px else ""
        print(f'{s["t"]:6.2f}  {b - s["t"]:4.2f} s  {s.get("in", "cut"):10s} {k:9s} {s.get("light", ""):11s} {s.get("move", ""):7s} {s.get("note", "")}{small}')
    n = len(S["prod"]) + len(S["tex"]) + S["airy"]
    if cut["length"] > 9 * n:
        print(f'\nfew pictures: {n} for {cut["length"]:g} s, so each comes back often. Two or three more, or a film of about {9 * n} s, is better')
    print(f'\n{len(cut["shots"])} shots in {cut["length"]:g} s, lift {cut["lift"]:g}, name {cut["name"]:g}, music {cut["music"]}\nwritten to {path}: change anything, then put "cut": "{F.os.path.basename(path)}" in film.json')


def sample(kind, name):
    """a tiny cut that shows one thing"""
    p = dict(shot="product", clip="lead", size=[640, 600], light="sun", y=1040)
    m = dict(shot="material", clip=0)
    near = {**p, "size": [1450, 1350], "at": ["top", "shoulder"]}
    t, look = 1.3, "natural"
    b = {"lights": {**p, "light": name}, "looks": p, "type": {**p, "type": [dict(text="$word", style=name, place="behind" if name in ("settle", "rise", "track", "line", "stamp", "halves", "wipe", "type") else "front", **{"in": .1})]}}.get(kind, p)
    if kind == "looks":
        look = name
    if kind == "type" and name in ("side", "label", "count", "ghost"):
        b["type"][0].update({"side": dict(x=120, y=960), "label": dict(y=300, text="$kind"), "count": dict(y=420, text="$date"), "ghost": dict(y=420)}[name])
    if kind == "shots":
        b = {"material": m, "air": {}, "stage": dict(ground="bone"), "worlds": dict(parts=[m, {**m, "clip": 1}], type=[dict(text="$word", place="behind")]), "panels": dict(parts=[m, near, {**m, "clip": 1}], step=.3),
             "split": dict(parts=[near, m]), "grid": dict(parts=[near, m, p, {**m, "clip": 1}], step=.2), "reel": dict(parts=[m, near, p]), "inset": dict(parts=[m, p]), "page": dict(picture=p, type=[dict(text="$note1" if S["spec"]["notes"] else "$word", style="label", y=1530)]),
             "card": dict(ground="accent-dark", fill=m, type=[dict(text="$word", size=420, y=1040)])}.get(name, p)
        b = {**b, "shot": name}
    old = {"shot": "material", "clip": 0} if kind == "cuts" else {**p, "light": "whisper"}
    if kind == "type":
        t = .62
        if name in ("rule", "ring", "box", "corners", "ticks"):
            t, b["type"] = 1.3, [dict(style=name, y=420 if name == "rule" else 960, size={"rule": 500, "box": 110, "corners": 130}.get(name), **{"in": .1})]
    if kind == "cuts":
        b = {**p, "in": name, "in_time": 1.0} if name != "cut" else p
        t = .45
    return dict(length=8, lift=3, name=5.5, look=look, pulse=0, glow=0, shots=[{"t": 0, **old}, {"t": 3, **b}, {"t": 5.5, **p}]), 3 + t


def one(a):
    kind, name = a
    cut, t = sample(kind, name)
    S["cues"], S["own"], (S["film"], F.END) = [], [], head(cut)
    S["segs"] = build(cut)
    im = cv2.resize(F.render(t, 1), (270, 480), interpolation=cv2.INTER_AREA)
    im[:30] = (im[:30] * .35).astype(np.uint8)
    cv2.putText(im, name, (8, 21), 0, .6, (255, 255, 255), 1, cv2.LINE_AA)
    return im


def show(kind, brief, n, out):
    if kind not in ("lights", "looks", "type", "shots", "cuts"):
        F.die("show lights, looks, type, shots or cuts")
    names = list(shelves()[kind])
    with F.pool(n, *brief) as P:
        ims = list(P.map(one, [(kind, x) for x in names]))
    out = out or F.os.path.join(S["spec"]["root"], f"show-{kind}.jpg")
    cv2.imwrite(out, F.sheet(ims))
    print("look at", out)
