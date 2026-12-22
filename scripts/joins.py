"""The joins of the free cut: CUTS, the ways one shot gives way to the next, and HEARD, the sound each one makes."""
import cv2
import numpy as np

import film as F
from film import H, S, W, XF, XX, YF, YY, cl, eio, eo, lerp, prog, qh, qw, ss
from lights import bar, drift


def soft(im, s):
    return F.blur(im, s) if s > 2.5 else im


def free(c, T):
    """scale for a cut-out product: no picture edge to respect"""
    x0, y0, x1, y1 = c["bx"]
    a, b = max(x1 - x0, y1 - y0), max(1, min(x1 - x0, y1 - y0))
    return T * min(1.35, (a / b) ** .3) / a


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
        box = F.fit(b, x, W - x, y, H - y)
        h = box.shape[0]
        out[H // 2 - n:H // 2 + n, x:W - x] = box[h // 2 - n:h // 2 + n]
    return out


def c_whip(a, b, p, d):
    """a fast pan: both pictures smear along the way"""
    q = eio(p)
    k = int(8 + 190 * max(0., 1 - abs(2 * p - 1)) ** 1.5) | 1
    im = F.push(a, b, p, 1) if d > 0 else F.push(b, a, 1 - p, 1)
    return cv2.blur(im.astype(np.float32), (k, 1)) if 0 < q < 1 else im


soften = lambda x: ss(np.clip(x, 0, 1))
full = lambda m: cv2.resize(np.float32(m), (W, H), interpolation=cv2.INTER_LINEAR)                      # from the small grid (XX, YY) to the frame
blend = lambda a, b, m: cv2.blendLinear(np.asarray(a, np.float32), np.asarray(b, np.float32), np.float32(1 - m), np.float32(m))
shaded = lambda im, m: cv2.multiply(np.asarray(im, np.float32), F.three(np.float32(m)))
moved = lambda im, M, edge=cv2.BORDER_CONSTANT: cv2.warpAffine(np.asarray(im, np.float32), np.float32(M), (W, H), flags=cv2.INTER_LINEAR, borderMode=edge)
WHOLE = np.ones((H, W), np.float32)


def laid(im, M, ground, shade=0., drop=30):
    """a whole picture moved by M, lying on another one with a soft shadow"""
    m = moved(WHOLE, M)
    k = 1 - m
    if shade > .003:
        s = cv2.warpAffine(cv2.resize(m, (qw, qh)), np.float32([[1, 0, 0], [0, 1, drop / 4]]), (qw, qh))
        k = k * (1 - shade * full(cv2.GaussianBlur(s, (0, 0), 14)))
    return cv2.add(shaded(ground, k), moved(im, M))


def c_melt(a, b, p, d):
    """by areas of light, not by pixels: grain would make it flicker"""
    def tone(im):
        l = cv2.GaussianBlur(cv2.resize(np.asarray(im, np.float32), (qw, qh), interpolation=cv2.INTER_AREA).mean(2), (0, 0), 4)
        return l / (l + .15)
    k = np.clip((tone(a) - .5 * tone(b) + .4) / 1.2, 0, 1)
    return blend(a, b, full(soften((p - .55 * k) / .45)))


def c_ink(a, b, p, d):
    """three drops that spread into each other; their edge keeps moving"""
    n, v = drift(5, 30, 50 * p, 0), drift(9, 16, 0, 40 * p)
    u = cv2.remap(v, np.float32(XX / 4 + 22 * n), np.float32(YY / 4 + 22 * v), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    k = np.minimum.reduce([np.hypot(XX - x, YY - y) / 1500 + late for x, y, late in ((540 - 60 * d, 930, 0), (540 + 330 * d, 420, .16), (540 - 300 * d, 1560, .22))])
    k, q = np.clip(k + .04 * u + .05 * n + .1, 0, 1), lerp(p, ss(p), .5)
    m = soften((q * 1.13 - k) / .13)
    return blend(shaded(a, full(1 - .4 * soften((q * 1.24 - k) / .24) * (1 - m))), b, full(m))


def c_mist(a, b, p, d):
    r = np.clip(np.hypot(XX - 540, (YY - 950) * .7) / 860 + .10 * drift(5, 30, 50 * p, 30 * p), 0, 1.3) / 1.3
    k = ss(prog(p, .32, .30))
    def fog(im):
        c = cv2.mean(im)[:3]
        return cv2.add(soft(im, 42) * .82, tuple(.12 * v + .06 * sum(c) for v in c))        # steam: paler than the picture
    x = blend(a, fog(np.asarray(a, np.float32)), full(soften((p * 2.9 - 1 + r) / .45))) if k < 1 else 0
    y = blend(fog(np.asarray(b, np.float32)), b, full(soften((prog(p, .42, .58) * 1.45 - r) / .45))) if k > 0 else 0
    return x * (1 - k) + y * k


def c_leak(a, b, p, d):
    """light that got into the camera: it warms the picture, it never burns it out"""
    x = (XX - 540) * d + .3 * (YY - 960)
    c, g = lerp(-1350, 1350, ss(p)), max(cv2.mean(a)[1], cv2.mean(b)[1]) * np.sin(np.pi * p) * (.75 + .25 * soften((YY - 200) / 1500))
    r = ((x - c) / (420 + 45 * drift(5, 30, 60 * p, 30 * p))) ** 2
    return cv2.add(blend(a, b, full(soften((c - x) / 1000 + .5))), full(np.dstack([i * np.exp(-k * r) * g for i, k in ((.06, 2.6), (.29, 1.6), (.72, 1))])))


def c_passer(a, b, p, d):
    x = (XX - 540) * d + .10 * (YY - 960) + 50 * np.sin(YY / 420 + 1)
    c, w = lerp(-980, 980, p), 215 + 110 * soften((YY - 250) / 800)
    return shaded(blend(a, b, full(soften((c - x) / 160 + .5))), full(1 - .92 * soften((w - np.abs(x - c)) / 180)))


def c_print(a, b, p, d):
    k, g = eio(cl(p / .62)), prog(p, .40, .60) ** 2.2
    s, r = lerp(1, .60, k), np.radians(-5 * d * ss(prog(p, .2, .8)))
    c, n, x, y = s * np.cos(r), s * np.sin(r), 540 + d * 1150 * g, 960 - 40 * k + 60 * g
    return laid(a, [[c, -n, x - c * 540 + n * 960], [n, c, y - n * 540 - c * 960]], zoomed(b, 1.10 - .10 * eo(p)), .7 * ss(cl(p / .3)), 60)


def c_wall(a, b, p, d, gap=70):
    q, s = lerp(ss(p), eio(p), .4), 1 - .30 * ss(np.sin(np.pi * p))
    at = lambda i: [[s, 0, 540 + s * (d * (i - q) * (W + gap) - 540)], [0, s, 960 * (1 - s)]]
    k = .5 * ss(cl(5 * min(p, 1 - p)))
    return laid(b, at(1), laid(a, at(0), F.blur(blend(a, b, WHOLE * ss(p)), 70) * .40, k, 50), k, 50)


def c_fall_back(a, b, p, d):
    s, q = 1 - .20 * ss(cl(p / .8)), lerp(ss(p), eio(p), .6)
    back = laid(a * (1 - .55 * ss(p)), [[s, 0, 540 * (1 - s)], [0, s, 900 * (1 - s)]], F.blur(np.asarray(a, np.float32), 60) * .22)
    return laid(b, [[1, 0, 0], [0, 1, d * H * (1 - q)]], back, .7 * ss(cl(p / .2)), -70 * d)


def c_lean(a, b, p, d):
    def leant(im, deg):
        r = np.radians(deg)
        s = np.cos(r) + 16 / 9 * abs(np.sin(r))                 # large enough that no corner shows
        c, n = s * np.cos(r), s * np.sin(r)
        return moved(im, [[c, -n, 540 - c * 540 + n * 960], [n, c, 960 - n * 540 - c * 960]], cv2.BORDER_REPLICATE)
    k, q = ss(prog(p, .41, .18)), lerp(ss(p), eio(p), .5)
    return (leant(a, 30 * d * q) * (1 - k) if k < 1 else 0) + (leant(b, 30 * d * (q - 1)) * k if k > 0 else 0)


def c_whip_up(a, b, p, d):
    q = eio(p)
    k = int(8 + 330 * max(0., 1 - abs(2 * p - 1)) ** 1.5) | 1
    im = F.push(a, b, p, 0) if d > 0 else F.push(b, a, 1 - p, 0)
    return cv2.blur(im.astype(np.float32), (1, k)) if 0 < q < 1 else im


def c_dial(a, b, p, d, x0=-90, y0=2000):
    """round a point just outside the lower corner, so the hand needs only a quarter turn and leaves no second edge"""
    t = np.radians(lerp(1, 91, lerp(ss(p), eio(p), .4)))
    ahead = lambda x, y: x * float(np.cos(t)) - y * float(np.sin(t))          # px from the hand
    n, x, y = ahead((XF if d > 0 else W - 1 - XF) - x0, y0 - YF), (XX if d > 0 else W - XX) - x0, y0 - YY
    back = .5 * full(np.exp(np.minimum(ahead(x, y), 0) / (.25 * np.hypot(x, y)))) * (n < 0) * ss(cl((1 - p) / .3))
    line = np.clip(2.4 - np.abs(n), 0, 1) * .7
    return cv2.add(shaded(blend(a, b, np.clip(.5 - n / 1.5, 0, 1)), (1 - back) * (1 - line)), cv2.merge([np.float32(line * v) for v in F.INK]))


def c_light_bar(a, b, p, d):
    h = (YF[:, :1] if d > 0 else H - 1 - YF[:, :1]) - lerp(-500, H + 500, lerp(ss(p), p, .5))
    k = ss(cl(10 * min(p, 1 - p)))
    g = 1 + k * (.9 * np.exp(-np.abs(h) / 120) + .5 * np.exp(-(h / 40) ** 2))
    return blend(a, b, np.broadcast_to(soften(.5 - h / 24), (H, W))) * g[..., None] + .30 * k * np.exp(-(h / 5) ** 2)[..., None] * F.INK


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
    "melt": (c_melt, .9, "the shadows change first, the lights of the last picture stay longest"),
    "ink": (c_ink, 1.1, "the next picture spreads like ink in water"),
    "mist": (c_mist, 1., "the last picture steams over from its edges, the next one clears from the middle"),
    "leak": (c_leak, .9, "warm stray light drifts through while one picture melts into the next"),
    "passer": (c_passer, .6, "something dark passes close to the lens, the next shot stands behind it"),
    "print": (c_print, .9, "the last picture shrinks to a print and is carried away"),
    "wall": (c_wall, .9, "the camera steps back, moves along to the next picture and steps up to it"),
    "fall-back": (c_fall_back, .7, "the last picture falls back and dims, the next one comes up in front of it"),
    "lean": (c_lean, .6, "the camera leans over in one shot and stands up again in the next"),
    "whip-up": (c_whip_up, .32, "the fast pan, upwards"),
    "dial": (c_dial, .9, "a long thin hand sweeps round and brings the next shot with it"),
    "light-bar": (c_light_bar, .9, "a level bar of light passes down and leaves the next shot behind it"),
}
HEARD = {"iris": "iris", "slit": "slit", "push-up": "push", "push-side": "push", "wipe": "air", "cover": "push", "whip": "dive", "doors": "iris", "bands": "slit", "shutters": "slit", "through": "dive", "outline": "iris", "frame": "air", "focus": "air",
         "ink": "iris", "mist": "air", "leak": "air", "passer": "push", "print": "air", "wall": "air", "fall-back": "push", "lean": "dive", "whip-up": "dive", "dial": "air", "light-bar": "air"}
