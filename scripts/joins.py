"""The joins of the free cut: CUTS, the ways one shot gives way to the next, and HEARD, the sound each one makes."""
import cv2
import numpy as np

import film as F
from film import H, S, W, XF, YF, cl, eio, eo, lerp, prog, ss
from lights import bar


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
