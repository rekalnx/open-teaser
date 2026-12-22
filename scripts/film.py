#!/usr/bin/env python3
"""Film engine: a 30 s vertical teaser (1080x1920, 30 fps) from real footage, in three models.

  python3 film.py prep   film.json             cut the clips, find the product outlines, write prep.jpg (look at it)
  python3 film.py stills film.json [t ...]     one contact sheet, a frame per shot (or at the times given)
  python3 film.py draft  film.json             whole film, half size, 15 fps, with sound
  python3 film.py final  film.json             whole film, full quality, with sound

Options: --model calm|rhythm|editorial (overrides the file)   --workers N   --out FILE
film.json is described in references/film.md. Needs ffmpeg, numpy, scipy, opencv, pillow.

calm       long moves, iris and slit reveals, a ring, dust in the light   (lift at 10.0 s)
rhythm     cuts on the bar, triptych, product held still while its world changes (lift at 9.0 s)
editorial  a magazine page in monochrome, one colour kept, frames that slide  (lift at 12.0 s)
"""
import argparse
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

try:
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from scipy.signal import butter, fftconvolve, sosfilt
except ImportError as e:
    sys.exit(f"film.py needs numpy, scipy, opencv and pillow ({e}). Debian/Kali: "
             "sudo apt install python3-numpy python3-scipy python3-opencv python3-pil")

cv2.setNumThreads(1)
W, H, FPS, SFPS, END = 1080, 1920, 30, 25, 30.0
HERE = os.path.dirname(os.path.abspath(__file__))
BANK = os.path.join(HERE, "..", "bank", "film")
MODELS = {"calm": dict(at=10.0, name=26.3, fade=26.8), "rhythm": dict(at=9.0, name=26.25, fade=27.0),
          "editorial": dict(at=12.0, name=20.4, fade=27.0)}
S = {}  # the loaded film: spec, clips, shot list; filled by setup() in every worker


def die(msg):
    sys.exit("error: " + msg)


# --- maths ----------------------------------------------------------------------------------------------
cl = lambda x: min(1.0, max(0.0, x))
prog = lambda t, a, d: cl((t - a) / d)
eo = lambda x: 1 - (1 - x) ** 4
eio = lambda x: 8 * x ** 4 if x < .5 else 1 - (-2 * x + 2) ** 4 / 2
ss = lambda x: x * x * (3 - 2 * x)
lerp = lambda a, c, x: a + (c - a) * x
qw, qh = W // 4, H // 4
YY, XX = np.mgrid[0:qh, 0:qw].astype(np.float32) * 4
YF, XF = np.mgrid[0:H, 0:W].astype(np.float32)


# --- clips: cutting, measuring, outlines ----------------------------------------------------------------
IMG = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff")


def read_spec(path, model=None):
    try:
        sp = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        die(f"{path}: {e}")
    sp["root"] = os.path.dirname(os.path.abspath(path))
    sp["model"] = model or sp.get("model", "rhythm")
    if sp["model"] not in MODELS:
        die(f"model must be one of {', '.join(MODELS)}")
    for k in ("brand", "word", "line", "notes", "product"):
        if not sp.get(k):
            die(f'film.json needs "{k}"')
    if len(sp["notes"]) != 3:
        die('"notes" needs exactly three short words')
    sp.setdefault("date", "")
    sp.setdefault("kind", "")
    sp.setdefault("note_label", "NOTE")
    sp.setdefault("folio", "N° 01")
    sp["font"] = os.path.join(sp["root"], sp["font"]) if sp.get("font") else os.path.join(BANK, "TeaserSerif-Regular.ttf")
    clips = [dict(c, role="product", id=f"product-{i+1}") for i, c in enumerate(sp["product"])]
    clips += [dict(c, role="texture", id=f"texture-{i+1}") for i, c in enumerate(sp.get("textures", [])[:3])]
    clips += [dict(sp["air"], role="air", id="air")] if sp.get("air") else []
    for c in clips:
        c["path"] = os.path.join(sp["root"], c["src"])
        if not os.path.isfile(c["path"]):
            die(f'{c["id"]}: no such file {c["src"]}')
    return sp, clips


def missing_glyphs(sp):
    f = ImageFont.truetype(sp["font"], 60)
    none = bytes(f.getmask("\uffff"))
    txt = "".join([sp["brand"], sp["word"], sp["line"], sp["date"], sp["kind"], sp["note_label"], sp["folio"], *sp["notes"]])
    return sorted({c for c in txt + txt.upper() if not c.isspace() and bytes(f.getmask(c)) == none})


def save(d, path):
    """whole or not at all: a stopped run must not leave half a cache file"""
    with open(path + ".tmp", "w") as f:
        json.dump(d, f)
    os.replace(path + ".tmp", path)


def first_frame(c, out):
    cmd = ["ffmpeg", "-v", "error", "-y"] + ([] if is_img(c) else ["-ss", str(c.get("from", 0))]) + ["-i", c["path"], "-frames:v", "1", out]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    im = cv2.imread(out) if os.path.isfile(out) else None
    if im is None:
        die(f'{c["id"]}: ffmpeg could not read a frame at {c.get("from", 0)} s of {c["src"]}: {r.stderr.strip()[:200]}')
    return im


is_img = lambda c: c["src"].lower().endswith(IMG)


def cut(c, work):
    """8 s of frames at 25 fps, scaled to cover 1080x1920 (up to 1.5x that from bigger sources), cropped round the subject"""
    st = os.stat(c["path"])
    key = json.dumps([c["path"], st.st_size, int(st.st_mtime), c.get("from", 0), c.get("box"), c.get("focus")])
    d = os.path.join(work, hashlib.sha1(key.encode()).hexdigest()[:12])
    os.makedirs(d, exist_ok=True)
    meta = os.path.join(d, "meta.json")
    if os.path.isfile(meta):
        return d, json.load(open(meta))
    im = first_frame(c, os.path.join(d, "source.png"))
    h, w = im.shape[:2]
    cover = max(W / w, H / h)
    s = min(1.0, cover * 1.5) if cover < 1 else cover
    sw, sh = max(W, round(w * s)), max(H, round(h * s))
    cx = ((c["box"][0] + c["box"][2]) / 200 if c.get("box") else c.get("focus", [50, 50])[0] / 100) * sw
    cw = min(sw, int(sh * W / H * 1.6)) // 2 * 2
    x0 = int(min(max(cx - cw / 2, 0), sw - cw))
    vf = f"scale={sw}:{sh}:flags=lanczos,crop={cw}:{sh}:{x0}:0"
    cmd = ["ffmpeg", "-v", "error", "-y"]
    cmd += ["-i", c["path"], "-frames:v", "1"] if is_img(c) else ["-ss", str(c.get("from", 0)), "-i", c["path"], "-t", "8"]
    cmd += ["-vf", vf if is_img(c) else f"fps={SFPS}," + vf, "-q:v", "2", os.path.join(d, "%04d.jpg")]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    n = len([f for f in os.listdir(d) if re.fullmatch(r"\d{4}\.jpg", f)])
    if r.returncode or not n:
        die(f'{c["id"]}: ffmpeg failed: {r.stderr.strip()[:300]}')
    m = dict(n=n, w=cw, h=sh, x0=x0, sw=sw, enlarged=s)
    save(m, meta)
    return d, m


def px(c, box):
    """percent of the source frame to pixels of the cut frames"""
    x0, y0, x1, y1 = box
    return np.array([x0 / 100 * c["sw"] - c["x0"], y0 / 100 * c["h"], x1 / 100 * c["sw"] - c["x0"], y1 / 100 * c["h"]])


def moves(c):
    """does the product (or the camera) move? the outline is one still shape, so it must not"""
    if c["n"] < 10:
        return False
    x0, y0, x1, y1 = [int(v) for v in np.clip(c["bx"], 0, [c["w"], c["h"], c["w"], c["h"]])]
    g = []
    for i in np.linspace(1, c["n"], 7).astype(int):
        a = cv2.cvtColor(raw(c["dir"], i), cv2.COLOR_BGR2GRAY)[y0:y1, x0:x1].astype(np.float32)
        e = np.hypot(cv2.Sobel(a, cv2.CV_32F, 1, 0), cv2.Sobel(a, cv2.CV_32F, 0, 1))
        g.append(e / (cv2.GaussianBlur(e, (0, 0), 25) + 8))      # edges with the light divided out
    win = cv2.createHanningWindow(g[0].shape[::-1], cv2.CV_32F)
    return bool(max(np.hypot(*cv2.phaseCorrelate(g[0], a, win)[0]) for a in g[1:]) > 2.5)


def cutout(im, box):
    """GrabCut inside the box at a third of the size; returns a 0/255 mask at full size"""
    h, w = im.shape[:2]
    s = 640 / h
    sm = cv2.resize(im, (int(w * s), 640), interpolation=cv2.INTER_AREA)
    x0, y0, x1, y1 = box * s
    px_, py_ = (x1 - x0) * .02 + 1, (y1 - y0) * .02 + 1
    x0, y0 = int(max(1, x0 - px_)), int(max(1, y0 - py_))
    x1, y1 = int(min(sm.shape[1] - 2, x1 + px_)), int(min(638, y1 + py_))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    m = np.zeros(sm.shape[:2], np.uint8)
    try:
        cv2.setRNGSeed(1)
        cv2.grabCut(sm, m, (x0, y0, x1 - x0, y1 - y0), np.zeros((1, 65)), np.zeros((1, 65)), 7, cv2.GC_INIT_WITH_RECT)
    except cv2.error:
        return None
    m = np.where((m == 1) | (m == 3), 255, 0).astype(np.uint8)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k, iterations=2)
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs:
        return None
    m[:] = 0
    cv2.drawContours(m, [max(cs, key=cv2.contourArea)], -1, 255, -1)
    m = cv2.resize(m, (w, h), interpolation=cv2.INTER_CUBIC)
    return cv2.threshold(cv2.GaussianBlur(m, (0, 0), 3), 127, 255, 0)[1]


def outline(c, med):
    """the product's mask, or None with the reason"""
    if c.get("outline") is False:
        return None, "off in film.json"
    if c.get("outline"):
        p = np.array([[x / 100 * c["sw"] - c["x0"], y / 100 * c["h"]] for x, y in c["outline"]], np.int32)
        m = cv2.fillPoly(np.zeros(med.shape[:2], np.uint8), [p], 255, cv2.LINE_AA)
    else:
        m = cutout(med, c["bx"])
        if m is None:
            return None, "nothing found in the box"
        x0, y0, x1, y1 = c["bx"]
        ys, xs = np.nonzero(m)
        fill = len(ys) / max(1, (x1 - x0) * (y1 - y0))
        gap = max((xs.min() - x0) / (x1 - x0), (x1 - xs.max()) / (x1 - x0), (ys.min() - y0) / (y1 - y0), (y1 - ys.max()) / (y1 - y0))
        if not .25 < fill < 1.0 or gap > .10:
            return None, f"unsure (fills {fill:.0%} of the box, misses its edge by {gap:.0%})"
    if c.get("stand"):
        s = cutout(med, px(c, c["stand"]))
        m = m if s is None else np.maximum(m, s)
    return m, "ok"


def load_clips(sp, clips):
    """cut, measure and outline every clip; cached in <folder of film.json>/film-work"""
    work = os.path.join(sp["root"], "film-work")
    os.makedirs(work, exist_ok=True)
    for c in clips:
        d, m = cut(c, work)
        c.update(m, dir=d)
        key = json.dumps([2, c["role"], c.get("box"), c.get("outline"), c.get("stand")])      # raise the number when the measuring below changes
        f = os.path.join(d, hashlib.sha1(key.encode()).hexdigest()[:8])
        if c.get("box"):
            c["bx"] = px(c, c["box"])
        if not os.path.isfile(f + ".json"):
            med = np.median(np.array([raw(d, i) for i in sorted({int(v) for v in np.linspace(1, c["n"], 9)})]), 0).astype(np.uint8)
            i = dict(p90=float(np.percentile(((med[::4, ::4] / 255.) ** 2.2).mean(2), 90)), moving=False, matte="")
            if c["role"] == "product" and c.get("box"):
                i["moving"] = moves(c)
                mk, i["matte"] = outline(c, raw(d, 1) if i["moving"] else med)
                if mk is not None:
                    cv2.imwrite(f + ".png", mk)
                    i["top"] = int(np.nonzero(mk.any(1))[0][0])
            save(i, f + ".json")
        c.update(json.load(open(f + ".json")))
        c["mask"] = f + ".png" if os.path.isfile(f + ".png") else None
        c["gain"] = float(np.clip(.40 / max(c["p90"], .01), .45, 2.2)) * c.get("exposure", 1.0)   # one light level across mixed footage
    return clips


# --- frames and geometry --------------------------------------------------------------------------------
@functools.lru_cache(10)
def raw(d, i):
    im = cv2.imread(os.path.join(d, f"{i:04d}.jpg"))
    if im is None:
        die(f"missing frame {i} in {d}: delete film-work and run prep again")
    return im


def frame(c, t):
    """linear light at t seconds into the clip; short clips play back and forth"""
    n = c["n"]
    if n == 1:
        return np.maximum(raw(c["dir"], 1).astype(np.float32) / 255, 0) ** 2.2 * c["gain"]
    f = (t * SFPS) % (2 * (n - 1))
    f = f if f <= n - 1 else 2 * (n - 1) - f
    i = min(int(f), n - 2)
    u = f - i
    a = raw(c["dir"], i + 1)
    if u > .05:
        a = cv2.addWeighted(a, 1 - u, raw(c["dir"], i + 2), u, 0)
    im = (a.astype(np.float32) / 255) ** 2.2 * c["gain"]
    return im


@functools.lru_cache(4)
def mask(path):
    m = cv2.erode(cv2.imread(path, 0), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))      # inside the edge, so no old background comes along
    return cv2.GaussianBlur(m, (0, 0), 1.2).astype(np.float32) / 255


def place(c, s, ax, ay, sx, sy):
    """source point (ax, ay) at screen (sx, sy) with scale s, held inside the picture so no border ever shows"""
    s = max(s, W / c["w"], H / c["h"])
    return np.float32([[s, 0, min(0, max(W - s * c["w"], sx - s * ax))], [0, s, min(0, max(H - s * c["h"], sy - s * ay))]])


warp = lambda im, M: cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC if M[0, 0] > 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def sizes(c, *T):
    """scales that put the product at T px on screen; long shapes get more; keeps a move alive when the source is too tight"""
    x0, y0, x1, y1 = c["bx"]
    side, short = max(x1 - x0, y1 - y0), max(1, min(x1 - x0, y1 - y0))
    k = min(1.35, (side / short) ** .3) / side
    s = [t * k for t in T]
    lo = max(W / c["w"], H / c["h"]) * 1.01
    return [v * max(1, lo / min(s)) for v in s]


def headroom(c, y, fy, *s):
    """scales cut back until there is room for a word above the outline (hand or stand included)"""
    if not c["mask"]:
        return s
    lim = (y - 470) / max(1, lerp(c["bx"][1], c["bx"][3], fy) - min(c["top"], c["bx"][1]))
    lo = max(W / c["w"], H / c["h"])
    k = max(min(1, lim / max(s)), min(1, lo / min(s)))
    return [v * k for v in s]


def on_screen(c, M, fx=.5, fy=.5):
    x0, y0, x1, y1 = c["bx"]
    return M[0, 0] * lerp(x0, x1, fx) + M[0, 2], M[1, 1] * lerp(y0, y1, fy) + M[1, 2]


# --- light, dust, blur ----------------------------------------------------------------------------------
WARM, COOL = np.array([.78, .93, 1.06], np.float32), np.array([1.08, 1.0, .86], np.float32)
INK = np.array([.80, .90, .96], np.float32)


def beam(x0, ang, w):
    a = np.radians(ang)
    d = np.abs((XX - x0) * np.cos(a) + (YY - 960) * np.sin(a))
    return 1 / (1 + np.exp(np.clip((d - w) / (w * .15), -30, 30)))


def light(amb, *beams):
    warm, cool = (WARM, COOL) if S["spec"]["model"] != "editorial" else (WARM.mean(), COOL.mean())
    L = np.full((qh, qw, 3), amb, np.float32) * cool
    for (x0, ang, w, i) in beams:
        L = L + (beam(x0, ang, max(w, 20)) * i)[..., None] * warm
    return cv2.resize(L.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)


def blur(im, s):
    h, w = im.shape[:2]
    return cv2.resize(cv2.GaussianBlur(cv2.resize(im, (w // 4, h // 4), interpolation=cv2.INTER_AREA), (0, 0), s / 4), (w, h), interpolation=cv2.INTER_LINEAR)


_r = np.random.default_rng(7)
DUST = np.c_[_r.uniform(0, qw, 180), _r.uniform(0, qh, 180), _r.uniform(1.5, 6, 180), _r.uniform(.2, 1, 180)]


def dust(im, L, t, amt, where=1):
    """motes drifting up behind the product; only the ones in the light show"""
    q = np.zeros((qh, qw), np.float32)
    np.add.at(q, (((DUST[:, 1] - DUST[:, 2] * t) % qh).astype(int), ((DUST[:, 0] + np.sin(t * .7 + DUST[:, 1]) * 6) % qw).astype(int)), DUST[:, 3])
    q = cv2.GaussianBlur(q, (0, 0), 1.1) * np.clip(cv2.resize(L, (qw, qh)).mean(2) - .3, 0, 3)
    return im + (cv2.resize(q, (W, H)) * amt * where)[..., None] * np.array([.85, .95, 1.05], np.float32)


# --- type -----------------------------------------------------------------------------------------------
@functools.lru_cache(400)
def glyph(ch, size, q):
    f = ImageFont.truetype(S["spec"]["font"], size)
    w, pad = f.getlength(ch), 70
    im = Image.new("L", (int(w) + 2 * pad, int(size * 1.5) + 2 * pad), 0)
    ImageDraw.Draw(im).text((pad, pad), ch, font=f, fill=255)
    a = np.asarray(im, np.float32) / 255
    return (cv2.GaussianBlur(a, (0, 0), q) if q else a), w, f.getmetrics()[0] + pad, pad


def width(txt, size, track):
    return sum(glyph(c, size, 0)[1] for c in txt) + track * (len(txt) - 1)


def fits(txt, size, track=-4, room=940):
    """the largest size up to `size` that keeps the text inside the frame"""
    return int(size * min(1, room / max(1, width(txt, size, track))))


def word(txt, size, cx, base, t, t0, tout=None, track=-4, stag=.05, dur=.9, rise=0):
    """letters settle one after another, blur to sharp; they leave by lifting and blurring"""
    L = np.zeros((H, W), np.float32)
    x = cx - width(txt, size, track) / 2
    for i, c in enumerate(txt):
        p, o = eo(prog(t, t0 + i * stag, dur)), ss(prog(t, tout + i * .018, .3)) if tout else 0
        w = glyph(c, size, 0)[1]
        al = p * (1 - o)
        if al > .004 and c != " ":
            g, _, bl, pad = glyph(c, size, int(round(max((1 - p) * 22, o * 14) / 2) * 2))
            M = np.float32([[1, 0, x - pad], [0, 1, base + (1 - p) * rise - o * 50 - bl]])
            L = np.maximum(L, cv2.warpAffine(g, M, (W, H), flags=cv2.INTER_LINEAR) * al)
        x += w + track
    return L


def riser(txt, size, cx, base, t, t0, tout=None, stag=.04, dur=.8):
    """a word that rises from behind its own baseline"""
    a = word(txt, size, cx, base, t, t0, tout, -4, stag, dur, size * .55)
    y = int(base + size * .25)
    if y < H:
        e = a[y:y + 40]
        e *= np.linspace(1, 0, 40, dtype=np.float32)[:len(e), None]
        a[y + 40:] = 0
    return a


def lab(txt, size, x, base, t, t0, tout=None, align="c", room=900):
    """small tracked capitals; x is the left edge, the centre or the right edge"""
    txt = txt.upper()
    if not txt:
        return None
    size = fits(txt, size, size * .42, room)
    tr = size * .42
    w = width(txt, size, tr)
    return word(txt, size, {"l": x + w / 2, "c": x, "r": x - w / 2}[align], base, t, t0, tout, tr, .018, .7)


def rule(x0, x1, y, t, t0, d=.9, tout=None, left=False):
    """a hairline that draws itself"""
    p, o = eio(prog(t, t0, d)), ss(prog(t, tout, .4)) if tout else 0
    L = np.zeros((H, W), np.float32)
    c = (x0 + x1) / 2
    a, b = (x0, x0 + (x1 - x0) * p) if left else (c - (c - x0) * p, c + (x1 - c) * p)
    if 0 <= y < H - 2:
        L[int(y):int(y) + 2, int(a):int(b)] = 1 - o
    return L


def ring(cx, cy, r, t, t0, d, tout):
    p, o = eio(prog(t, t0, d)), ss(prog(t, tout, .4))
    L = np.zeros((H, W), np.float32)
    if p > 0 and o < 1:
        cv2.ellipse(L, (int(cx * 8), int(cy * 8)), (int(r * 8), int(r * 8)), 0, -90, -90 + 360 * p, 1 - o, 2, cv2.LINE_AA, 3)
    return L


def mx(*a):
    a = [x for x in a if x is not None]
    return np.maximum.reduce(a) if a else np.zeros((H, W), np.float32)


def typ(im, a, ink=.85):
    """light type in front, with a soft shade under it, stronger where the picture is bright"""
    if a.max() < .004:
        return im
    k = cl((float((im.mean(2) * a).sum()) / float(a.sum()) - .10) / .22)
    b = blur(a, 26)
    im = im * (1 - .35 * b - .4 * k * b / max(float(b.max()), .1))[..., None]
    return im * (1 - a[..., None]) + INK * a[..., None] * ink * (1 + .5 * k)


# --- shots: each returns f(t, u), t film time, u time in the shot -----------------------------------------
def capline(c, M):
    """where type sits: on the product's top edge (the hand or stand included)"""
    return M[1, 1] * min(c["bx"][1], c.get("top", c["bx"][1])) + M[1, 2] + 12


room = lambda c, M: bool(c["mask"]) and capline(c, M) > 440         # type can stand behind the product


def under(im, L, a, whole, ink):
    """type standing in the set behind the product: lit by the same beam, with the wall darkened behind it when the wall is bright"""
    w = float(a.sum())
    if w < 1:
        return im
    k = cl((float((im.mean(2) * a).sum()) / w - .10) / .22)
    im = im * (1 - .55 * k * blur(whole, 60) * (1 - (whole - a)))[..., None]
    e = a[..., None]
    return im * (1 - e * .94) + INK * e * .62 * ink * np.maximum(L, .32 + .55 * k)


def prod(c, T0, T1, dur, k=None, at=(.5, .5), to=None, y=950, slide=0, ts=0., rate=.85, amb=.24, bm=(860, 380, 16, 260, 1.1),
         wd=None, front=None, motes=0, ink=1., curve=None, close=None):
    """the product at T0 -> T1 px. k: the push lands fast and settles. slide: sideways travel in px. wd(t, y): type on the cap line"""
    to = to or at
    s0, s1 = sizes(c, T0, T1)
    if wd:
        s0, s1 = headroom(c, y, at[1], s0, s1)
    still = wd is not None and c["moving"] and c["mask"]     # the outline belongs to the first frame
    x0, y0, x1, y1 = c["bx"]
    cam = lambda p: place(c, lerp(s0, s1, p), lerp(x0, x1, lerp(at[0], to[0], p)), lerp(y0, y1, lerp(at[1], to[1], p)), 540 + slide * (.5 - p), y)
    behind = room(c, cam(1))       # decided once, by the framing the shot settles on

    def f(t, u):
        p = curve(u) if curve else ss(cl(u / dur)) if k is None else 1 - np.exp(-k * u)
        M = cam(p)
        q, cz = ss(cl(u / dur)), 1 - close(t) if close else 1
        b = bm(u) if callable(bm) else [(lerp(bm[0], bm[1], q), bm[2], bm[3], bm[4])]
        L = light((amb(p) if callable(amb) else amb) * cz, *[(x, a, w, i * cz) for x, a, w, i in b])
        im = warp(frame(c, 0 if still else ts + u * rate), M)
        a = None
        if wd:
            a = wd(t, capline(c, M) if behind else min(max(capline(c, M), 440), 700))
            if behind:
                im = under(im * L, L, a * (1 - warp(mask(c["mask"]), M)), a, ink)
                a = None
            else:
                im = im * L
        else:
            im = im * L
        if motes:
            im = dust(im, L, t, motes, 1 - warp(mask(c["mask"]), M) if c["mask"] else 1)
        if a is not None:
            im = typ(im, a * cz)
        if front:
            im = typ(im, front(t, M) * cz)
        return im
    return f


def tex(i, z0, z1, dur, k=None, dir=1, amb=.24, inten=.75):
    """material i in close-up; without that clip, a macro of the product stands in"""
    c = S["tex"][i] if i < len(S["tex"]) else None
    if c is None:
        a = [(.5, .16), (.35, .55), (.6, .85)][i % 3]
        return prod(pick(i), 1500 * z0, 1500 * z1, dur, k, at=a, ts=i * 1.3, amb=.14, bm=(540 - dir * 420, 540 + dir * 420, 18, 220, 1.3))
    fx, fy = c.get("focus", [50, 50])
    ax, ay = fx / 100 * c["sw"] - c["x0"], fy / 100 * c["h"]
    cover = max(W / c["w"], H / c["h"]) * c.get("zoom", 1.0)

    def f(t, u):
        p = ss(cl(u / dur)) if k is None else 1 - np.exp(-k * u)
        q = ss(cl(u / dur))
        M = place(c, cover * lerp(z0, z1, p), ax, ay, 540 + dir * 40 * (.5 - q), 960)
        im = warp(frame(c, u * .9), M)
        if c.get("cool"):
            l = im.mean(2, keepdims=True)
            im = (l + (im - l) * .5) * np.array([1.10, 1.03, .93], np.float32)
        return im * light(amb, (540 - dir * lerp(420, -380, q), dir * 18, 300, inten))
    return f


pick = lambda i: S["prod"][i % len(S["prod"])]
wide = lambda: min(S["matted"] or S["prod"], key=lambda c: (c["bx"][3] - c["bx"][1]) / c["h"])       # the angle with the most air round it
alt = lambda i, shot, other: shot if i < len(S["prod"]) else other      # a thin pack gets a detail or a material, not the same framing again


def detail(y, dur, i=0, T=1550, dir=1):
    """a close pass over part of the product: y 0 is its top, 1 its foot"""
    return prod(pick(i), T, T * .93, dur, 5., at=(.5 - .1 * dir, y), to=(.5 + .1 * dir, y), y=960, ts=y * 3, amb=.18, bm=(540 - 380 * dir, 540 + 380 * dir, 18 * dir, 240, 1.25))


behind = lambda i: (S["matted"] or S["prod"])[i % len(S["matted"] or S["prod"])]


def lock(c, bgs, step, wd, T=650):
    """the product stays put while the world behind it changes every `step` s"""
    s0, s1 = headroom(c, 950, .5, *sizes(c, T, T * 1.05))
    x0, y0, x1, y1 = c["bx"]
    total = step * len(bgs)

    def f(t, u):
        i = min(int(u / step), len(bgs) - 1)
        v = u - i * step
        s = lerp(s0, s1, u / total) * (1 + .04 * np.exp(-6 * v))
        M = place(c, s, (x0 + x1) / 2, (y0 + y1) / 2, 540, 950)
        m = warp(mask(c["mask"]), M)
        sh = np.zeros_like(m)
        sh[26:] = m[:-26]
        bg = bgs[i](t, v) * (1 - .55 * blur(sh, 24))[..., None]
        bg = typ(bg, wd(t, max(capline(c, M), 440)))
        L = light(.24, (lerp(840, 380, ss(cl(u / total))), 16, 260, 1.1))
        return bg * (1 - m[..., None]) + warp(frame(c, 0 if c["moving"] else u * .85), M) * L * m[..., None]
    return f


def panels(base, fs, step, dur=.55):
    """three vertical panels slide in over `base`, one per step, from below and above in turn"""
    def f(t, u):
        out, pw = base(t, u).copy(), W // 3
        for i, g in enumerate(fs):
            p = eo(prog(u, i * step, dur))
            if p > 0:
                off = int((1 - p) * H) * (1 if i % 2 == 0 else -1)
                a, b = max(0, off), min(H, H + off)
                if b > a:
                    out[a:b, i * pw + 3:(i + 1) * pw - 3] = g(t, u)[a - off:b - off, pw + 3:2 * pw - 3]
        return out
    return f


def world(f):
    """a backdrop with no second product in it: a material clip as it is, a stand-in macro thrown out of focus"""
    return lambda t, u: blur(f(t, u), 46) * .7


# --- transitions ----------------------------------------------------------------------------------------
def iris(a, b, p, cx, cy):
    r, d = eio(p) * (np.hypot(max(cx, W - cx), max(cy, H - cy)) + 10), np.hypot(XF - cx, YF - cy)
    m, e = np.clip((r - d) / 3 + .5, 0, 1)[..., None], (np.clip(1 - np.abs(d - r) / 1.6, 0, 1) * .55 * (p < 1))[..., None]
    return (a * (1 - m) + b * m) * (1 - e) + INK * e


def slit(a, b, p, n=5, st=.09):
    out, sw = a.copy(), W / n
    for i in range(n):
        h = int(eio(cl((p - i * st) / (1 - (n - 1) * st))) * H)
        x0, x1 = int(i * sw), int((i + 1) * sw)
        y0, y1 = (0, h) if i % 2 == 0 else (H - h, H)
        out[y0:y1, x0:x1] = b[y0:y1, x0:x1]
    return out


def push(a, b, p, axis):
    s = int(round(eio(p) * (W if axis else H)))
    return np.concatenate([a[:, s:], b[:, :s]], 1) if axis else np.concatenate([a[s:], b[:s]], 0)


# --- the three edits: (start, shot, transition into it) ---------------------------------------------------
closing = lambda t: .85 * ss(prog(t, 29.2, .8))


def named(t0):
    """the name on the product's cap line, the date above it"""
    sp = S["spec"]
    size = fits(sp["brand"], 322, 0)

    def wd(t, y):
        y = max(y, size * .72 + 260)
        return mx(word(sp["brand"], size, 540, y, t, t0, None, lerp(-20, -2, eo(cl((t - t0) / 2.4))), .03), lab(sp["date"], 40, 540, y - size * .72 - 78, t, t0 + .5),
                  rule(470, 610, y - size * .72 - 44, t, t0 + .7, .8) if sp["date"] else None)
    return wd


def hero(dur, wd=None, i=0, T=(740, 520)):
    p = lambda u: .78 * eo(cl(u / dur)) + .22 * cl(u / dur)        # lands fast, then keeps drifting to the last frame
    return prod(behind(i), *T, dur, curve=p, y=1010, ts=1., rate=.7, amb=lambda q: lerp(.14, .28, min(1, q)),
                bm=lambda u: [(560 + 50 * u, 14, lerp(100, 430, p(u)), lerp(1.8, 1.05, p(u)))], wd=wd, motes=.7, ink=1.2, close=closing)


def calm():
    sp = S["spec"]
    n = sp["notes"]
    notes = lambda t, M: mx(*[lab(f"0{i+1}   {x}", 40, 540, 300 + 72 * i, t, 12.95 + .25 * i, 13.85 + .05 * i) for i, x in enumerate(n)], rule(420, 660, 480, t, 13.6, .5, 14.0))
    ws = fits(sp["word"], 230)

    def kind(t, M):
        cx, cy = on_screen(pick(1), M)
        r = min(430, .62 * np.hypot(*(on_screen(pick(1), M, 1, 1)[j] - (cx, cy)[j] for j in (0, 1))) * 1.35)
        return mx(lab(sp["kind"], 36, 540, 230, t, 6.1, 8.0), rule(450, 630, 262, t, 6.4, 1., 8.0) if sp["kind"] else None, ring(cx, cy, r, t, 6.0, 1.6, 7.9))
    opening = tex(2, 1.0, 1.55, 3.0)
    return [(0, lambda t, u: opening(t, u) * ss(cl(u / .5)), None), (3.0, S["air"](2.6), ("iris", 1.1, (540, 960))),
            (5.6, prod(pick(1), 760, 810, 2.6, slide=240, amb=.34, bm=(900, 300, -16, 300, .8), front=kind, motes=1.1), None),
            (8.2, prod(pick(0), 980, 840, 1.8, at=(.5, .3), y=960, amb=lambda p: lerp(.05, .17, p), bm=lambda u: [(lerp(-150, 760, ss(cl(u / 1.8))), 16, lerp(90, 260, ss(cl(u / 1.8))), 1.7)]), None),
            (10.0, prod(pick(3), 720, 760, 2.8, slide=220, y=1060, amb=.30, bm=(150, 950, 14, 320, 1.0), ts=1., motes=.9,
                        wd=lambda t, y: riser(sp["word"], ws, 540, y - 30, t, 10.3, 12.55)), None),
            (12.8, prod(wide(), 510, 455, 1.4, y=1130, bm=(950, 350, -20, 340, .9), front=notes, motes=.9), None),
            (14.2, prod(pick(0), 1350, 1400, 1.4, at=(.32, .6), to=(.44, .6), ts=3., bm=(900, 400, -14, 260, 1.0)), None),
            (15.6, tex(1, 1.1, 1.3, 2.0, dir=-1), ("slit", .8)), (17.6, prod(pick(1), 520, 565, 2.2, slide=-90, ts=3., bm=(240, 860, 16, 280, 1.15)), None),
            (19.8, alt(4, prod(pick(4), 780, 830, 1.3, slide=-130, amb=.32), detail(.68, 1.3)), None), (21.1, tex(0, 1.0, 1.1, 1.3), None), (22.4, hero(7.4, named(26.3)), ("iris", 1.0, (540, 1000)))]


def rhythm():
    sp = S["spec"]
    n = sp["notes"]

    def note(i, t0, t1):
        sz = fits(n[i], 330)
        return lambda t, y: mx(riser(n[i], sz, 540, y, t, t0, t1, .025, .5), lab(f'{sp["note_label"]} 0{i+1}', 34, 540, y - sz * .78 - 40, t, t0 + .1, t1),
                               rule(500, 580, y - sz * .78 - 100, t, t0 + .15, .5, t1)) if t0 - .1 < t < t1 + .6 else np.zeros((H, W), np.float32)
    nt = [note(0, 9.0, 10.15), note(1, 10.5, 11.65), note(2, 12.0, 13.15)]
    words = lambda t, y: mx(*[f(t, y) for f in nt])
    tz = [(1.08, 1.0), (1.2, 1.12), (1.3, 1.15), (1.1, 1.0), (1.35, 1.2), (1.1, 1.0)]
    bgs = [tex(j // 2, *tz[j], .75, 6., 1 if j % 2 else -1) for j in range(6)]
    c = behind(0)
    if c["mask"]:
        bgs = [b if j // 2 < len(S["tex"]) else world(b) for j, b in enumerate(bgs)]
        mid = [(9.0, lock(c, bgs, .75, words), None)]
    else:       # no outline to hold the product with: material, then product, the word staying put
        over = lambda f: lambda t, u: typ(f(t, u), words(t, 620))
        mid = [(9.0 + .75 * j, over(bgs[j] if j % 2 == 0 else prod(pick(j // 2), 720, 650, .75, 6., ts=j * .6)), None) for j in range(6)]
    ws = fits(sp["word"], 250)
    cap = lambda T0, T1, d: prod(pick(0), T0, T1, d, at=(.5, .25), y=960, amb=lambda p: lerp(.05, .17, p), bm=lambda u: [(lerp(-150, 760, ss(cl(u / d))), 16, lerp(90, 260, cl(u / d)), 1.7)])
    b0 = cap(1620, 1490, 1.5)
    hits = [(16.5, 2, 1120, 990, .52, None), (17.25, 1, 1000, 875, .4, ("push", .3, 0)), (18.0, 0, 930, 820, .45, None), (18.75, 4, 870, 780, .5, ("push", .3, 1)), (19.5, 3, 720, 610, .5, None), (20.25, 1, 660, 550, .5, ("push", .3, 0))]
    thin = {0: detail(.72, .75, T=1750), 1: tex(1, 1.6, 1.45, .75, 6.), 3: detail(.12, .75, dir=-1), 4: tex(2, 1.5, 1.35, .75, 6., -1)}
    return [(0, lambda t, u: b0(t, u) * ss(cl(u / .3)), None),
            (1.5, panels(cap(1490, 1400, 3.0), [tex(2, 1.15, 1.3, 3.), S["air"](3.), tex(1, 1.15, 1.3, 3.)], .75), None), (4.5, tex(0, 1.3, 1.05, 1.5, 4.), ("slit", .6)),
            (6.0, prod(behind(1), 490, 440, 3.0, y=1080, bm=(240, 760, 16, 280, 1.15), wd=lambda t, y: riser(sp["word"], ws, 540, y, t, 6.5, 8.5)), None), *mid,
            (13.5, prod(pick(3), 810, 740, 1.5, 5., slide=-240, amb=.32, ts=2.), ("iris", .6, (540, 960))), (15.0, alt(4, prod(pick(4), 780, 830, 1.5, slide=260, amb=.32, ts=1.), detail(.2, 1.5)), None),
            *[(t0, thin[j] if i >= len(S["prod"]) and j in thin else prod(pick(i), T0, T1, .75, 6., at=(.5, a), ts=1. + j * .7, bm=(860, 380, 16, 260, 1.15) if j % 2 else (220, 700, -16, 260, 1.15)), tr) for j, (t0, i, T0, T1, a, tr) in enumerate(hits)],
            (21.0, hero(4.5), None), (25.5, hero(4.0, named(26.25), 0, (700, 500)), None)]


PAPER, INKD = np.array([.255, .275, .295], np.float32), np.array([.012, .012, .014], np.float32)
X0, X1, Y0, Y1 = 110, 970, 330, 1405
page = lambda: np.broadcast_to(PAPER, (H, W, 3)).copy()


def fit(im, x0, x1, y0, y1, cy=950):
    """the part of a full frame that fills the box"""
    bw, bh = x1 - x0, y1 - y0
    ch = int(W * bh / bw)
    if ch <= H:
        y = int(min(max(cy - ch / 2, 0), H - ch))
        return cv2.resize(im[y:y + ch], (bw, bh), interpolation=cv2.INTER_AREA)
    cw = int(H * bw / bh)
    return cv2.resize(im[:, (W - cw) // 2:(W - cw) // 2 + cw], (bw, bh), interpolation=cv2.INTER_AREA)


def window(im, g=0.):
    """the picture in a 4:5 frame on paper; g = 1 opens it to the full screen"""
    if g >= 1:
        return im
    x0, x1, y0, y1 = [int(lerp(a, b, g)) for a, b in ((X0, 0), (X1, W), (Y0, 0), (Y1, H))]
    out = page()
    out[y0:y1, x0:x1] = fit(im, x0, x1, y0, y1)
    return out


ink = lambda im, a: im * (1 - a[..., None]) + INKD * a[..., None]


def editorial():
    sp = S["spec"]
    n = sp["notes"]
    head = lambda t, t0=.3: mx(lab(sp["brand"], 30, X0, 190, t, t0, None, "l", 400), lab(sp["folio"], 30, X1, 190, t, t0 + .1, None, "r", 400))
    ls = fits(sp["line"], 62, 2)

    def c0(t, u):
        g = np.zeros((H, W), np.float32)
        o = .55 * (1 - ss(prog(t, 1.9, .4)))
        for i, x in enumerate((X0, 540, X1)):
            g[:int(eio(prog(t, .15 + i * .15, 1.1)) * H), x:x + 1] = o
        for i, y in enumerate((Y0, Y1)):
            g[y:y + 1, :int(eio(prog(t, .4 + i * .15, 1.1)) * W)] = o
        return ink(page(), mx(word(sp["line"], ls, 540, 930, t, .6, 2.1, 2, .02, .8), rule(400, 680, 980, t, 1.0, 1.0, 2.15), head(t), g))

    def pg(i, f, t0):
        return lambda t, u: ink(window(f(t, u)), mx(head(t), rule(X0, X1, Y1 + 52, t, t0 + .3, .7, None, True), lab(n[i], 40, X0, Y1 + 120, t, t0 + .35, None, "l", 620),
                                                    lab(f"0{i+1} / 03", 30, X1, Y1 + 118, t, t0 + .45, None, "r")))

    def duo(fa, fb, dir, t0):
        def f(t, u):
            out, p = page(), eo(cl(u / .6))
            for g, a, b, sg in ((fa, 230, 930, dir), (fb, 990, 1690, -dir)):
                off = X0 + int((1 - p) * W) * sg
                x0, x1 = max(0, off), min(W, off + X1 - X0)
                if x1 > x0:
                    out[a:b, x0:x1] = fit(g(t, u), X0, X1, a, b)[:, x0 - off:x1 - off]
            return ink(out, mx(head(t), lab("   ".join(n), 30, 540, 1790, t, 9.8, None)))
        return f
    op = prod(pick(0), 610, 530, 2.4, bm=(100, 980, 16, 300, 1.3), ts=1.)

    def lift(t, u):
        g = eio(cl(u / 1.4))
        return ink(window(op(t, u), g), head(t) * (1 - g))
    fill = prod(pick(0), 1000, 960, 2.4, at=(.5, .45), y=960, amb=.05, bm=(150, 950, 16, 260, 1.7), ts=2.)
    bs = fits(sp["brand"], 300, 40)

    def card(t, u):
        a = word(sp["brand"], bs, 540, 1040, t, 20.5, 22.6, lerp(40, 6, eo(cl(u / 2))), .05)[..., None]
        k = np.minimum(fill(t, u), .09)     # dark enough to read on the paper
        return ink(page() * (1 - a) + k * a, mx(lab(sp["kind"], 32, 540, 1140, t, 20.9, 22.6), rule(470, 610, 1180, t, 21.1, .8, 22.6), head(t)))
    end = prod(pick(0), 550, 470, 7.2, y=980, bm=(900, 300, -16, 300, 1.2), ts=1., rate=.6)

    def last(t, u):
        a = mx(head(t), rule(X0, X1, Y1 + 52, t, 23.0, .8, None, True), lab(sp["brand"], 40, X0, Y1 + 120, t, 23.2, None, "l", 620), lab(sp["date"], 40, X1, Y1 + 120, t, 23.4, None, "r", 300))
        return ink(window(end(t, u)), a) * (1 - closing(t))
    full = lambda i, T0, T1, **k: prod(pick(i), T0, T1, 1.2, 4., **k)
    return [(0, c0, None), (2.4, pg(0, tex(0, 1.0, 1.15, 2.4), 2.4), None), (4.8, pg(1, tex(1, 1.05, 1.2, 2.4, dir=-1), 4.8), ("push", .55, 1)), (7.2, pg(2, tex(2, 1.05, 1.3, 2.4), 7.2), ("push", .55, 1)),
            (9.6, duo(S["air"](1.2), prod(pick(1), 600, 640, 1.2, amb=.32), 1, 9.6), None), (10.8, duo(prod(pick(4), 900, 950, 1.2, at=(.5, .3), amb=.32), prod(pick(3), 600, 640, 1.2, amb=.32, ts=2.), -1, 10.8), None),
            (12.0, lift, None), (14.4, full(1, 860, 780, slide=200, amb=.32, ts=1.), None), (15.6, alt(2, full(2, 760, 670, ts=2.), detail(.2, 1.2)), None), (16.8, alt(3, full(3, 800, 740, slide=-200, amb=.32, ts=1.), detail(.7, 1.2, dir=-1)), None),
            (18.0, full(1, 600, 520, ts=4.), None), (19.2, alt(4, full(4, 900, 800, amb=.32, ts=2.), tex(1, 1.4, 1.25, 1.2, 4.)), None), (20.4, card, None), (22.8, last, ("mix", .5))]


# --- one frame ------------------------------------------------------------------------------------------
def scene(t):
    segs = S["segs"]
    i = max(j for j, s in enumerate(segs) if s[0] <= t)
    t0, f, tr = segs[i]
    im = f(t, t - t0)
    if tr and t < t0 + tr[1]:
        p, old = (t - t0) / tr[1], segs[i - 1][1](t, t - segs[i - 1][0])
        im = iris(old, im, p, *tr[2]) if tr[0] == "iris" else slit(old, im, p) if tr[0] == "slit" else push(old, im, p, tr[2]) if tr[0] == "push" else old * (1 - ss(p)) + im * ss(p)
    return im * (1 - ss(prog(t, 29.55, .45)))


def look(im):
    """editorial: monochrome, with only the accent colour kept"""
    l = im.mean(2, keepdims=True)
    if S["accent"] is None:
        return l + (im - l) * .12
    c = im - l
    d = c @ S["accent"]
    g = np.clip((d / (l[..., 0] + 1e-3) - .05) / .13, 0, 1) * np.clip((d / (np.linalg.norm(c, axis=2) + 1e-4) - .925) / .04, 0, 1)      # enough colour, and the right one
    g = cv2.GaussianBlur(g, (0, 0), 3)[..., None]
    return l + (im - l) * (.12 + .88 * g)


def grade(im, n):
    s = cv2.resize(im, (qw, qh), interpolation=cv2.INTER_AREA)
    h = np.clip(s - .42, 0, 2)
    im = im + cv2.resize(cv2.GaussianBlur(h, (0, 0), 9) * np.array([.35, .45, .62], np.float32) + cv2.GaussianBlur(h, (0, 0), 34) * np.array([.22, .24, .26], np.float32), (W, H))
    im = np.maximum(im, 0) * 1.25
    im = np.clip((im * (2.51 * im + .03)) / (im * (2.43 * im + .59) + .14), 0, 1) ** (1 / 2.2)
    l = im.mean(2, keepdims=True)
    im = l + (im - l) * 1.12
    im = im + (1 - l) ** 3 * np.array([.012, .006, -.004], np.float32)
    g = np.random.default_rng(n).standard_normal((H, W)).astype(np.float32)
    im = im + (cv2.GaussianBlur(g, (0, 0), .7) * .034)[..., None] * (.35 + l * (1 - l) * 2)
    return (np.clip(im, 0, 1) * 255 + .5).astype(np.uint8)


def render(t, sub):
    im = sum(scene(min(t + j / sub * .5 / FPS, END - 1e-3)) for j in range(sub)) / sub
    return grade(look(im) if S["spec"]["model"] == "editorial" else im, int(t * FPS))


def job(a):
    t, sub, size = a
    im = render(t, sub)
    if size:
        im = cv2.resize(im, size, interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", im, [1, 95])[1].tobytes()


def setup(path, model):
    sp, clips = read_spec(path, model)
    S["spec"] = sp
    load_clips(sp, clips)
    S["prod"] = [c for c in clips if c["role"] == "product"]
    S["tex"] = [c for c in clips if c["role"] == "texture"]
    S["matted"] = [c for c in S["prod"] if c["mask"]]
    air = next((c for c in clips if c["role"] == "air"), None)

    def air_shot(dur):
        if air is None:
            return prod(pick(1), 1250, 1330, dur, at=(.5, .75), ts=2., amb=.12, bm=(100, 1000, 20, 180, 1.4))
        S["tex"].append(air)
        f = tex(len(S["tex"]) - 1, 1.05, 1.12, dur, amb=.34, inten=.35)
        S["tex"].pop()
        return f
    S["air"] = air_shot
    a = sp.get("accent")
    S["accent"] = None
    if a:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", a):
            die("accent must look like #5FBF8F")
        v = np.array([int(a[i:i + 2], 16) / 255 for i in (5, 3, 1)], np.float32) ** 2.2
        v -= v.mean()
        S["accent"] = v / np.linalg.norm(v) if np.linalg.norm(v) > .01 else None
    S["segs"] = {"calm": calm, "rhythm": rhythm, "editorial": editorial}[sp["model"]]()


# --- sound ----------------------------------------------------------------------------------------------
SR = 48000


def find_lift(x, at):
    """the second where the track opens up the most, with room for the film around it"""
    n = len(x) // SR
    r = 10 * np.log10((x[:n * SR].reshape(n, -1) ** 2).mean(1) + 1e-9)
    c = [(r[i:i + 4].mean() - r[i - 4:i].mean(), i) for i in range(int(at) + 1, int(n - (END - at)))]
    if not c:
        die(f"the music is too short: it needs {at:.0f} s before its lift and {END - at:.0f} s after")
    return float(max(c)[1])


def mix(sp, out):
    """the music laid so its lift lands on the film's, a low hit and a swell under the lift and the name, a long ring-out"""
    m = MODELS[sp["model"]]
    mu = sp.get("music", "auto")
    if mu == "auto":
        b = json.load(open(os.path.join(BANK, "music.json"), encoding="utf-8"))[sp["model"]]
        path, lift, credit = os.path.join(BANK, b["file"]), b["lift"], b["credit"]
    else:
        path, lift, credit = os.path.join(sp["root"], mu["src"]), mu.get("lift"), mu.get("credit", "")
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(float)
    if not len(x):
        die(f"cannot read the music {path}")
    if lift is None:
        lift = find_lift(x, m["at"])
        print(f"music: lift found at {lift:.0f} s; set music.lift if you hear it elsewhere")
    N = int(END * SR)
    T = np.arange(N) / SR
    i = int(round((lift - m["at"]) * SR))
    x = np.pad(x, ((max(0, -i), N), (0, 0)))[max(0, i):][:N]
    flt = lambda a, f, k: sosfilt(butter(2, f, k, fs=SR, output="sos"), a, axis=0)
    ht = np.arange(3 * SR) / SR
    hall = np.random.default_rng(1).standard_normal((3 * SR, 2)) * (np.exp(-ht * 2.3) * np.clip(ht / .012, 0, 1))[:, None]
    hall = flt(flt(hall, 180, "high"), 6500, "low")
    hall /= np.sqrt((hall ** 2).sum(0))
    x = x * ((1 - np.clip((T - m["fade"]) / (29.5 - m["fade"]), 0, 1)) ** 2)[:, None]
    bus = x.copy()

    def add(a, t, g):
        j = int(round(t * SR))
        n = min(len(a), N - j)
        bus[j:j + n] += a[:n] * g

    def grab(t, L):
        w = x[int(t * SR):int(t * SR) + int(L * SR)]
        return fftconvolve(np.pad(w * np.hanning(len(w))[:, None], ((0, 3 * SR), (0, 0))), hall, axes=0)

    def sub(f0, f1, L):
        t = np.arange(int(L * SR)) / SR
        s = np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t * 9)) / SR) * np.exp(-t * 4.8 / L) * np.clip(t / .004, 0, 1)
        return np.tanh(s * 1.2)[:, None] * [1, 1]

    def swell(t, L):
        w = grab(t, .35)[int(.15 * SR):int((.15 + L) * SR)][::-1]
        return w * (np.linspace(0, 1, len(w)) ** 1.6)[:, None] / (np.abs(w).max() + 1e-6)
    add(grab(m["fade"] + .3, .4)[:int(2.8 * SR)], m["fade"] + .3, .4)
    add(swell(m["at"] + .02, 1.4), m["at"] - 1.4, .14)
    add(sub(72, 40, 1.6), m["at"], .22)
    add(swell(m["name"] + .02, 1.0), m["name"] - 1.0, .12)
    add(sub(80, 38, 2.2), m["name"], .30)
    bus = flt(bus, 28, "high") * (np.clip(T / .25, 0, 1) * (1 - np.clip((T - 29.3) / .3, 0, 1)))[:, None]
    bus *= .7 / np.abs(bus).max()
    tmp = out + ".raw.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-", "-c:a", "pcm_s24le", tmp], input=bus.astype(np.float32).tobytes(), check=True)
    lufs = loudness(tmp)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", f"volume={-14.5 - lufs}dB,alimiter=limit=0.84:attack=4:release=120:level=false", out], check=True)
    os.remove(tmp)
    return credit


def loudness(path):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1])


# --- commands -------------------------------------------------------------------------------------------
def prep(sp, clips):
    """prep.jpg: each clip's own frame with a 10 % grid, its box, and the outline found"""
    bad = missing_glyphs(sp)
    if bad:
        die(f"the font has no glyph for {' '.join(bad)}: change the copy or set \"font\" to a .ttf that has them")
    tiles, warn, todo = [], [], False
    for c in clips:
        for b in ("box", "stand"):
            v = c.get(b)
            if v and not (len(v) == 4 and 0 <= v[0] < v[2] <= 100 and 0 <= v[1] < v[3] <= 100):
                die(f'{c["id"]}: {b} is [left, top, right, bottom] in percent of the frame')
    load_clips(sp, clips)
    for c in clips:
        im = cv2.imread(os.path.join(c["dir"], "source.png"))
        h, w = im.shape[:2]
        if c.get("mask"):
            s = h / c["h"]
            m = cv2.warpAffine(cv2.imread(c["mask"], 0), np.float32([[s, 0, c["x0"] * s], [0, s, 0]]), (w, h))
            im = np.where(m[..., None] > 127, im, (im * .35).astype(np.uint8))
        k = 720 / h
        im = cv2.resize(im, (int(w * k), 720), interpolation=cv2.INTER_AREA)
        w = im.shape[1]
        for g in range(1, 10):
            cv2.line(im, (w * g // 10, 0), (w * g // 10, 720), (90, 90, 255), 1)
            cv2.line(im, (0, 72 * g), (w, 72 * g), (90, 90, 255), 1)
            cv2.putText(im, str(g * 10), (w * g // 10 + 2, 12), 0, .4, (0, 255, 255), 1, cv2.LINE_AA)
            cv2.putText(im, str(g * 10), (2, 72 * g - 3), 0, .4, (0, 255, 255), 1, cv2.LINE_AA)
        if c.get("box"):
            a = [int(v / 100 * (w if i % 2 == 0 else 720)) for i, v in enumerate(c["box"])]
            cv2.rectangle(im, (a[0], a[1]), (a[2], a[3]), (0, 255, 0), 2)
        head = np.zeros((26, w, 3), np.uint8)
        cv2.putText(head, c["id"], (6, 18), 0, .5, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(np.vstack([head, im, np.zeros((0, w, 3), np.uint8)]))
        line = f'{c["id"]:10s} {c["src"]}  enlarged {c["enlarged"]:.2f}x  light {c["gain"]:.2f}x'
        if c["role"] == "product":
            if not c.get("box"):
                todo = True
                line += "  NEEDS A BOX"
            else:
                line += f'  outline: {c["matte"]}' + ("  (moves: held still when type goes behind it)" if c["moving"] else "")
                src = max(c["bx"][2] - c["bx"][0], c["bx"][3] - c["bx"][1]) / c["enlarged"]
                if src < 420:
                    warn.append(f'{c["id"]}: the product is only {src:.0f} px in the source; close shots will look soft')
        print(line)
    f = os.path.join(sp["root"], "prep.jpg")
    rows, row = [], []
    for x in tiles + [None]:
        if x is None or (row and sum(a.shape[1] for a in row) + x.shape[1] > 2400):
            rows.append(np.hstack(row))
            row = []
        if x is not None:
            row.append(x)
    wmax = max(r.shape[1] for r in rows)
    cv2.imwrite(f, np.vstack([np.pad(r, ((0, 0), (0, wmax - r.shape[1]), (0, 0))) for r in rows]))
    if not [c for c in clips if c["role"] == "texture"]:
        warn.append("no textures: macros of the product stand in; two or three material clips make a richer film")
    if len(sp["product"]) < 3:
        warn.append(f'{len(sp["product"])} product clip(s): the same picture will come back; three to five angles are better')
    for x in warn:
        print("warning:", x)
    print("look at", f)
    if todo:
        die('read each product\'s "box": [left, top, right, bottom] in percent off prep.jpg, add it to film.json, run prep again')
    if not any(c.get("mask") for c in clips):
        print("warning: no outline: type goes in front of the product, and the held-product scene becomes plain cuts")


def pool(path, model, n):
    import multiprocessing as mp
    return mp.Pool(n, initializer=setup, initargs=(path, model))


def sheet(ims, cols=8):
    ims = ims + [np.zeros_like(ims[0])] * (-len(ims) % cols)
    return np.vstack([np.hstack(ims[i:i + cols]) for i in range(0, len(ims), cols)])


def shot_times(segs):
    e = [s[0] for s in segs] + [END]
    return [round(min(a + (b - a) * .62, 29.0), 2) for a, b in zip(e, e[1:])] + [28.6]


def check(f):
    """what a machine can see: length, black frames, loudness"""
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", f, "-vf", "blackdetect=d=0.1:pix_th=0.06", "-an", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
    black = [float(x) for x in re.findall(r"black_start:([\d.]+)", e)]
    black = [x for x in black if .4 < x < 29.3]
    print(("FAIL  black picture at " + ", ".join(map(str, black))) if black else "PASS  no black frames inside the film")
    l = loudness(f)
    print(f'{"PASS" if -16 < l < -13 else "FAIL"}  loudness {l:.1f} LUFS')
    return not black and -16 < l < -13


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["prep", "stills", "draft", "final"])
    ap.add_argument("spec")
    ap.add_argument("times", nargs="*", type=float)
    ap.add_argument("--model", choices=list(MODELS))
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--out")
    a = ap.parse_args()
    for x in ("ffmpeg", "ffprobe"):
        if not shutil.which(x):
            die(f"{x} is not installed")
    sp, clips = read_spec(a.spec, a.model)
    if a.cmd == "prep":
        return prep(sp, clips)
    if any(not c.get("box") for c in clips if c["role"] == "product"):
        die("a product clip has no box: run prep first")
    if missing_glyphs(sp):
        die("the font misses some letters of the copy: run prep")
    setup(a.spec, a.model)          # cuts the clips once, before the workers start
    try:
        mem = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2 ** 30
    except (AttributeError, ValueError, OSError):
        mem = 16
    n = a.workers or max(1, min(os.cpu_count() or 2, int((mem - 1.5) / .6), 12))   # a worker peaks near 0.4 GB; leave room for the system
    slug = re.sub(r"[^a-z0-9]+", "-", sp["brand"].lower()).strip("-") or "film"
    base = os.path.join(sp["root"], f"{slug}-{sp['model']}")
    dec = lambda b: cv2.imdecode(np.frombuffer(b, np.uint8), 1)
    if a.cmd == "stills":
        ts = a.times or shot_times(S["segs"])
        with pool(a.spec, a.model, n) as P:
            ims = [dec(x) for x in P.map(job, [(min(t, 29.9), 1, (270, 480)) for t in ts])]
        out = a.out or base + "-stills.jpg"
        cv2.imwrite(out, sheet(ims))
        print("times:", " ".join(map(str, ts)))
        return print("look at", out)
    fps, sub, size = (15, 1, (540, 960)) if a.cmd == "draft" else (FPS, 3, None)
    out = a.out or base + ("-draft.mp4" if a.cmd == "draft" else ".mp4")
    wav = base + ".wav"
    credit = mix(sp, wav)
    total = int(END * fps)
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "mjpeg", "-framerate", str(fps), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "23", "-preset",
                           "veryfast" if a.cmd == "draft" else "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "224k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    import time
    t0 = time.time()
    with pool(a.spec, a.model, n) as P:
        for i, x in enumerate(P.imap(job, [(k / fps, sub, size) for k in range(total)], 2)):
            ff.stdin.write(x)
            if i % (total // 10) == total // 10 - 1:
                print(f"{(i + 1) * 100 // total} %  {time.time() - t0:.0f} s", flush=True)
    ff.stdin.close()
    if ff.wait():
        die("ffmpeg failed while writing the film")
    os.remove(wav)
    if credit:
        print("credit for the caption:", credit)
    print(f"{out}  {os.path.getsize(out) / 1e6:.0f} MB")
    sys.exit(0 if check(out) else 1)


if __name__ == "__main__":
    main()
