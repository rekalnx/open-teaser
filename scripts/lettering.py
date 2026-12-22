"""The type of the free cut: TYPE, the ways a word arrives and the marks that draw themselves."""
import functools
import itertools

import cv2
import numpy as np

import film as F
from film import H, W, XF, cl, eio, eo, lerp, prog, ss
from lights import bar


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



# --- words drawn once on a plate, then moved, masked and laid on the frame as one piece ---
@functools.lru_cache(40)
def plate(txt, size, track, small):
    """(mask, its base line, the word's width); the word starts 80 px from the left"""
    w, x = F.width(txt, size, track, small), 80
    P = np.zeros(((int(size * 1.5) + 143) // 4 * 4, (int(w) + 163) // 4 * 4), np.float32)
    for c in txt:
        g, adv, bl, pad = F.glyph(c, size, 0, small)
        np.maximum(P, cv2.warpAffine(g, np.float32([[1, 0, x - pad], [0, 1, 0]]), P.shape[::-1]), out=P)
        x += adv + track
    return P, bl, w


def put(P, bl, w, x, y, s=1.):
    """the plate on the frame: the word's middle at x, its base line at y; s enlarges it about that point"""
    return cv2.warpAffine(P, np.float32([[s, 0, x - (80 + w / 2) * s], [0, s, y - bl * s]]), (W, H))


def across(P, bl):
    """px from the word's left edge, and down from its base line"""
    return np.arange(P.shape[1], dtype=np.float32) - 80, np.arange(P.shape[0], dtype=np.float32)[:, None] - bl


@functools.lru_cache(40)
def reach(txt, size, small):
    """how far these letters go above and below their base line"""
    P, bl, _ = plate(txt, size, 0, small)
    on = np.nonzero(P.max(1) > .3)[0]
    return (int(bl - on[0]), int(on[-1] - bl + 1)) if len(on) else (int(size * .7), 0)


def slot(P, bl, size, dy):
    """the word moved down by dy, seen only inside its own line"""
    Y = across(P, bl)[1]
    return cv2.warpAffine(P, np.float32([[1, 0, 0], [0, 1, dy]]), P.shape[::-1]) * np.clip(np.minimum(Y + size * .98, size * .34 - Y) / (size * .06), 0, 1)


def edge(P):
    k = np.ones((3, 3), np.uint8)
    return cv2.dilate(P, k) - cv2.erode(P, k)


@functools.lru_cache(40)
def split(txt, n, small):
    """a sentence in n lines, as even as they can be, rather broken after a comma"""
    v = txt.split()
    ways = [[" ".join(v[i:j]) for i, j in zip((0, *c), (*c, len(v)))] for c in itertools.combinations(range(1, len(v)), n - 1)]
    return min(ways, key=lambda q: sum(F.width(s, 100, 0, small) ** 2 * (.8 if s[-1] in ",.;:" else 1) for s in q))


def lines(txt, size, small):
    """in as few lines as it needs at this size, three at most: (lines, size)"""
    for n in range(1, min(3, len(txt.split())) + 1):
        v = split(txt, n, small)
        z = min(F.fits(s, size, 0, 940, small) for s in v)
        if z >= int(size):
            break
    return v, z


def rect(L, x0, y0, x1, y1, v=1.):
    """a box to the fraction of a pixel, so that a thin line moves without steps"""
    ya, yb, xa, xb = max(0, int(y0)), min(H, int(y1) + 1), max(0, int(x0)), min(W, int(x1) + 1)
    if yb > ya and xb > xa:
        on = lambda i, j, p, q: np.clip(np.minimum(np.arange(i, j) + 1, q) - np.maximum(np.arange(i, j), p), 0, 1).astype(np.float32)
        np.maximum(L[ya:yb, xa:xb], np.outer(on(ya, yb, y0, y1), on(xa, xb, x0, x1)) * v, out=L[ya:yb, xa:xb])


def t_gleam(txt, size, x, y, t, a, b, sm):
    P, bl, w = plate(txt, size, -2, sm)
    X, Y = across(P, bl)
    d = X + .35 * Y - lerp(-size, w + size * 1.3, ss(prog(t, a + .2, 1.6)))
    return _fade(put(P * np.minimum(.08 + .92 * np.exp(-(d / size / .55) ** 2) + .8 * ss(prog(t, a + 1.25, .8)), 1), bl, w, x, y), a, b, t, .5)


def t_tall(txt, size, x, y, t, a, b, sm):
    """each letter stands on the base line from the start, only its height comes down"""
    w, u, bl = F.width(txt, size, -2, sm), 80, size * 2.8
    P = np.zeros((int(size * 3.2) + 80, int(w) + 160), np.float32)
    for i, c in enumerate(txt):
        g, adv, gb, pad = F.glyph(c, size, 0, sm)
        p = prog(t, a + i * .055, 1.1)
        if p > 0:
            s = 1 + 1.7 * (1 - eo(p))
            np.maximum(P, cv2.warpAffine(g, np.float32([[1, 0, u - pad], [0, s, bl - gb * s]]), P.shape[::-1]) * ss(cl(p * 5)), out=P)
        u += adv - 2
    return _fade(put(P, bl, w, x, y), a, b, t, .01)


def t_roll(txt, size, x, y, t, a, b, sm):
    """like the wheels of a mileage counter: the last one runs longest"""
    P0, bl, w = plate(txt, size, 2, sm)
    P, u, (up, low) = np.zeros_like(P0), 80, reach("0123456789" + txt, size, sm)
    for i, c in enumerate(txt):
        adv, n = F.glyph(c, size, 0, sm)[1], 2 + min(i, 5) if c in "0123456789" else 0
        r = n * (1 - prog(t, a, .7 + .15 * n)) ** 3
        for j in {int(r), int(np.ceil(r))}:
            g, own, _, pad = F.glyph(str((int(c) - j) % 10) if n else c, size, 0, sm)
            np.maximum(P, cv2.warpAffine(g, np.float32([[1, 0, u + (adv - own) / 2 - pad], [0, 1, (r - j) * (up + low) * 1.35]]), P.shape[::-1]), out=P)
        u += adv + 2
    Y = across(P, bl)[1]
    return _fade(put(P * np.clip(np.minimum(Y + up * 1.25, low + up * .25 - Y) / (up * .25), 0, 1), bl, w, x, y), a, b, t, .4)


def t_tag(txt, size, x, y, t, a, b, sm):
    """a solid bar draws itself, then the word rises in it as a cut-out: the picture shows through the letters"""
    size, L = F.fits(txt, size, 0, 860, sm), np.zeros((H, W), np.float32)
    P, bl, w = plate(txt, size, 0, sm)
    (up, low), m, p = reach(txt, size, sm), size * .17, eio(prog(t, a, .7))
    if p > 0:
        x0 = x - w / 2 - m * 1.2
        rect(L, x0, y - up - m, x0 + (w + 2.4 * m) * p, y + low + m)
        L *= 1 - put(P, bl, w, x, y + (1 - eo(prog(t, a + .3, .9))) * (up + low + m))
    return _fade(L, a, b, t, .01)


def t_echo(txt, size, x, y, t, a, b, sm):
    """two outlines climb out from behind the word, one behind the other"""
    size = int(size * .8)          # three of them have to find room
    P, bl, w = plate(txt, size, -2, sm)
    (up, low), E, L = reach(txt, size, sm), edge(P), put(P, bl, w, x, y)
    top, rows, full = y - up, np.arange(H, dtype=np.float32)[:, None], up + low + size * .1
    step = max(full * .62, min(full, (y - up - 170) / 2))          # near the top of the frame they climb less
    for i, v in ((1, 1.), (2, .6)):
        y1 = y - step * i * eo(prog(t, a + .15 + .12 * i, 1.3))
        L = np.maximum(L, put(E, bl, w, x, y1) * np.clip(float(top) - 4 - rows, 0, 1) * v)
        top = min(top, y1 - up)
    return _fade(L, a, b, t, .3)


def t_marquee(txt, size, x, y, t, a, b, sm):
    """it runs in from the right, slows down and never stops"""
    one = txt + "   \u2013   "
    n = F.width(one, size, 0, sm)
    P, bl, _ = plate(one * (int(W / n) + 2), size, 0, sm)
    s = W * (1 - eo(prog(t, a, 1.4))) - 130 * (t - a)
    return _fade(cv2.warpAffine(P, np.float32([[1, 0, (s if s > 0 else s % n - n) - 80], [0, 1, y - bl]]), (W, H)), a, b, t, .01)


@functools.lru_cache(4)
def round_(txt, size, small):
    """the words set on a circle, half as large again as they are shown, and how far round every pixel lies (0 to 1 from the top)"""
    r, one = size * 5.25, txt + "   "
    z = int(min(size * .6, size * .6 * 2 * np.pi * r / F.width(one, int(size * .6), 0, small)))
    line = one * max(1, int(2 * np.pi * r / F.width(one, z, z * .12, small)))
    gap, half, an = (2 * np.pi * r - F.width(line, z, 0, small)) / len(line), int(r + z * 1.2), 0.
    P = np.zeros((2 * half, 2 * half), np.float32)
    for c in line:
        g, adv, bl, pad = F.glyph(c, z, 0, small)
        an += (adv + gap) / 2 / r
        c1, s1 = np.cos(an), np.sin(an)
        np.maximum(P, cv2.warpAffine(g, np.float32([[c1, -s1, half + r * s1 - c1 * (pad + adv / 2) + s1 * bl], [s1, c1, half - r * c1 - s1 * (pad + adv / 2) - c1 * bl]]), P.shape[::-1]), out=P)
        an += (adv + gap) / 2 / r
    v, u = np.mgrid[-half:half, -half:half].astype(np.float32)
    return P, (np.arctan2(u, -v) / (2 * np.pi)) % 1, half


def t_circle(txt, size, x, y, t, a, b, sm):
    """x, y is the middle; the ring is seven times as wide as `size`"""
    P, A, half = round_(txt, int(size), sm)
    p, an = eio(prog(t, a, 1.6)), np.radians(9 * (t - a) - 40 * (1 - eo(prog(t, a, 2.2))))
    c1, s1 = np.cos(an) / 1.5, np.sin(an) / 1.5
    P = P * np.clip((p * 1.15 - A) / .15, 0, 1) if p < 1 else P
    return _fade(cv2.warpAffine(P, np.float32([[c1, -s1, x - half * (c1 - s1)], [s1, c1, y - half * (s1 + c1)]]), (W, H)), a, b, t, .01)


def t_lines(txt, size, x, y, t, a, b, sm):
    """y is the base line of the last line"""
    (v, z), L = lines(txt, size, sm), np.zeros((H, W), np.float32)
    for i, s in enumerate(v):
        P, bl, w = plate(s, z, -1, sm)
        L = np.maximum(L, put(slot(P, bl, z, (1 - eo(prog(t, a + i * .17, 1.))) * z * 1.3), bl, w, x, y - (len(v) - 1 - i) * z * 1.1))
    return _fade(L, a, b, t, .01)


def t_read(txt, size, x, y, t, a, b, sm):
    (v, z), L, n = lines(txt, size, sm), np.zeros((H, W), np.float32), 0
    for i, s in enumerate(v):
        P, bl, w = plate(s, z, -1, sm)
        X, u, q = across(P, bl)[0] + z * .1, 0, .18
        for k in s.split():
            d = F.width(k + " ", z, -1, sm) - 1
            q, u, n = q + .82 * ss(prog(t, a + .35 + n * .2, .45)) * ((X >= u) & (X < u + d)).astype(np.float32), u + d, n + 1
        L = np.maximum(L, put(P * q, bl, w, x, y - (len(v) - 1 - i) * z * 1.1))
    return _fade(L, a, b, t, .45)


def t_block(txt, size, x, y, t, a, b, sm):
    """a poster: the block is about seven times as wide as `size`, every line is set to fill that"""
    v, L = split(txt, min(3, len(txt.split())), sm), np.zeros((H, W), np.float32)
    for i, s in reversed(list(enumerate(v))):
        z = int(min(min(940, size * 7.2) / F.width(s, 100, -.8, sm) * 100, size * 3.4))
        (up, low), (P, bl, w), u = reach(s, z, sm), plate(s, z, -z * .008, sm), t - a - i * .16
        y -= low if i < len(v) - 1 else 0
        if u > 0:
            L = np.maximum(L, put(P, bl, w, x, y, 1 + .05 * np.exp(-9 * u)) * ss(cl(u / .08)))
        y -= up + size * .16
    return _fade(L, a, b, t, .01)


def t_swap(txt, size, x, y, t, a, b, sm):
    v = [s.strip() for s in txt.split("/") if s.strip()] or [txt]
    size, L = min(F.fits(s, size, -2, 940, sm) for s in v), np.zeros((H, W), np.float32)
    at = sum(eio(prog(t, a + i, .7)) for i in range(len(v)))
    for i, s in enumerate(v, 1):
        if abs(i - at) < 1:
            P, bl, w = plate(s, size, -2, sm)
            L = np.maximum(L, put(slot(P, bl, size, (i - at) * size * 1.3), bl, w, x, y))
    return _fade(L, a, b, t, .01)


def t_between(txt, size, x, y, t, a, b, sm):
    P, bl, w = plate(txt, size, 0, sm)
    (up, low), m, p, q = reach(txt, size, sm), size * .16, eio(prog(t, a, .6)), eio(prog(t, a + .4, .9))
    y0, y1, Y = lerp((low - up) / 2, -up - m, q), lerp((low - up) / 2, low + m, q), across(P, bl)[1]
    L = put(P * np.clip(np.minimum(Y - y0, y1 - Y), 0, 1), bl, w, x, y)
    for v in (y0, y1):
        rect(L, x - (w / 2 + m) * p, y + v - 1, x + (w / 2 + m) * p, y + v + 1)
    return _fade(L, a, b, t, .01)


def t_pour(txt, size, x, y, t, a, b, sm):
    P, bl, w = plate(txt, size, 0, sm)
    (up, low), (X, Y) = reach(txt, size, sm), across(P, bl)
    sea = lerp(low + size * .06, -up - size * .06, ss(prog(t, a + .35, 1.5))) + size * .035 * np.sin(X / size * 3.2 + 4 * t) + size * .02 * np.sin(X / size * 5.1 - 3 * t)
    return _fade(put(np.maximum(edge(P) * .75, P * np.clip((Y - sea) / 2 + .5, 0, 1)), bl, w, x, y), a, b, t, .5)


def t_dots(txt, size, x, y, t, a, b, sm):
    """a printer's screen: the dots grow from the middle of the word outwards until they touch and close"""
    P, bl, w = plate(txt, size, -2, sm)
    (X, Y), d = across(P, bl), max(8, size / 15)
    u, v = (X + Y) / d * .7071, (X - Y) / d * .7071
    p = np.clip(prog(t, a, 1.6) * 1.35 - .7 * np.abs(X / w - .5), 0, 1) ** .8
    return _fade(put(P * np.clip(p * d * .8 - np.hypot(u - np.round(u), v - np.round(v)) * d + .5 * np.minimum(1, p * 9), 0, 1), bl, w, x, y), a, b, t, .1)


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
    "tall": (t_tall, "letters start very tall and come down to their height, one after another"),
    "gleam": (t_gleam, "the word stands dim, a light passes over it, then it stays lit"),
    "between": (t_between, "a hairline parts in two and the word opens between them; the lines stay"),
    "pour": (t_pour, "an outline that fills from below like a glass"),
    "dots": (t_dots, "fine printed dots grow until they close into letters"),
    "tag": (t_tag, "cut out of a solid bar: the picture shows through the letters"),
    "echo": (t_echo, "two outlines of the word climb out above it"),
    "roll": (t_roll, "figures roll like a mileage counter and come to rest: dates, prices, numbers"),
    "lines": (t_lines, "a sentence in up to three lines that rise one after another; y is the last line"),
    "read": (t_read, "a sentence stands dim and lights up word by word, at reading speed; y is the last line"),
    "block": (t_block, "a poster: two or three lines, each as wide as the others, land one by one; y is the last line"),
    "swap": (t_swap, "words take turns in one place, one a second: write them as stone / moss / rain"),
    "marquee": (t_marquee, "the word again and again on a line that runs through the frame"),
    "circle": (t_circle, "the word again and again on a slowly turning circle; x, y its middle, `size` a seventh of its width"),
    # drawn, not written: `text` is left out
    "rule": (None, "a hairline that draws itself; x, y its middle, `size` its length"),
    "ring": (None, "a thin circle that draws itself; `size` its radius"),
    "box": (None, "a hairline frame round the picture; `size` its margin"),
    "corners": (None, "four corner marks; `size` their distance from the edge"),
    "ticks": (None, "a measuring scale down one side; x its place"),
    "dial": (None, "ticks round the product and a hand that swings to its place; `size` the radius"),
    "brackets": (None, "two tall brackets close in on the product; `size` half their distance"),
    "pointer": (None, "a dot at x, y and a thin line away from it, to name a part; `size` its length"),
    "cross": (None, "two hairlines glide across the frame and meet at x, y; `size` the gap round that point"),
    "ripples": (None, "thin circles keep widening from x, y and fade: water, scent, sound; `size` how far"),
    "wave": (None, "a moving sound wave; x, y its middle, `size` its length"),
}


LOOSE = {"side", "ghost", "lines", "read", "block", "swap", "marquee", "circle"}          # these choose their own size: they are not made to fit between the sides of the frame
MARKS = {"rule": 220, "ring": 400, "box": 60, "corners": 70, "ticks": 0, "dial": 430, "brackets": 380, "pointer": 300, "cross": 26, "ripples": 700, "wave": 800}          # what is drawn, not written, and the `size` it has when none is given


def strokes(*parts):
    """slanting and curved lines, smooth and to a fraction of a pixel; each is (its points, how bright)"""
    I = np.zeros((H, W), np.uint8)
    for q, v in parts:
        cv2.polylines(I, [np.int32(np.round(np.float64(q) * 16))], False, int(255 * v), 2, cv2.LINE_AA, 4)
    return I.astype(np.float32) / 255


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
    elif kind == "dial":
        spoke = lambda d, r0, r1: [(x + r * np.sin(np.radians(d)), y - r * np.cos(np.radians(d))) for r in (r0, r1)]
        hand = lerp(-150, 150, .72 * eio(prog(t, a + .3, 2.2))) + 1.5 * np.sin(1.3 * (t - a))
        L = strokes(*[(spoke(d, z, z + (40 if d % 50 == 0 else 22)), cl(p * 61 - i) * lerp(.45, 1, cl((hand - d) / 6 + 1))) for i, d in enumerate(range(-150, 151, 5))],
                    (spoke(hand, z - 90, z - 14), ss(prog(t, a, .5))))
    elif kind == "brackets":
        w, h = z * (1 + .55 * (1 - eo(prog(t, a, 1.3)))), z * 1.12
        for s in (-1, 1):
            rect(L, x + s * w - 1.5, y - h, x + s * w + 1.5, y + h)
            for v in (y - h, y + h):
                rect(L, x + s * w - (54 if s > 0 else 0), v - 1.5, x + s * w + (54 if s < 0 else 0), v + 1.5)
        L *= ss(prog(t, a, .5))
    elif kind == "pointer":
        s, k = -1 if x < W / 2 and x - z > 60 or x + z > W - 60 else 1, min(z * .4, 110)          # away from the middle, unless the frame ends there
        e = p * (k * 1.414 + z - k)
        d, an = min(e / 1.414, k), np.linspace(0, 2 * np.pi, 49)
        L = strokes(([(x, y), (x + s * d, y - d), (x + s * (d + max(0, e - k * 1.414)), y - d)], 1),
                    *[(np.c_[x + r * np.cos(an), y + r * np.sin(an)], v) for r, v in ((6 * eo(prog(t, a, .4)), 1), (3 * eo(prog(t, a, .4)), 1), (8 + 16 * eo(prog(t, a, .9)), .6))])
    elif kind == "cross":
        q = 1 - eo(prog(t, a, 1.6))
        x, y = lerp(x, W * .1, q), lerp(y, H * .12, q)
        for r in ((x - 1, 0, x + 1, y - z), (x - 1, y + z, x + 1, H), (0, y - 1, x - z, y + 1), (x + z, y - 1, W, y + 1), (x - 7, y - 1, x + 7, y + 1), (x - 1, y - 7, x + 1, y + 7)):
            rect(L, *r, .85 * ss(prog(t, a, .5)))
    elif kind == "ripples":
        n, an = int((t - a) / .6), np.linspace(0, 2 * np.pi, 181)
        ages = [t - a - i * .6 for i in range(max(0, n - 8), n + 1)]
        L = strokes(*[(np.c_[np.cos(an), np.sin(an)] * z * (1 - np.exp(-.9 * u)) + (x, y), .9 * np.exp(-.72 * u) * ss(cl(u / .3))) for u in ages])
    elif kind == "wave":
        u, s = np.linspace(0, p, 300), t - a
        L = strokes((np.c_[x + z * (u - .5), y + z * .11 * np.sin(np.pi * u) ** 2 * (np.sin(u * 44 - 5 * s) * (.6 + .4 * np.sin(u * 9 + 1.7 * s)) + .25 * np.sin(u * 80 + 3 * s))], 1))
    else:
        for i in range(int(41 * p)):
            yy = 360 + i * 30
            L[yy:yy + 2, int(x):int(x) + (46 if i % 5 == 0 else 22)] = .9
    return _fade(L, a, b, t, .01)
