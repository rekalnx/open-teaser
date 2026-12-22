"""The type of the free cut: TYPE, the ways a word arrives and the marks that draw themselves."""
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


MARKS = {"rule": 220, "ring": 400, "box": 60, "corners": 70, "ticks": 0}          # what is drawn, not written, and the `size` it has when none is given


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
