#!/usr/bin/env python3
"""Film engine: vertical teasers (1080x1920, always 60 fps) of any length from real footage, with sound.

  python3 film.py prep   film.json             cut the clips, find the product outlines, write prep.jpg (look at it)
  python3 film.py list   [lights|cuts|...]     everything a film can be made of, in words
  python3 film.py show   film.json lights      the same as pictures, on your own product
  python3 film.py plan   film.json             the director writes a cut to cut.json, for you to change
  python3 film.py stills film.json [t ...]     one contact sheet, a frame per shot (or at the times given)
  python3 film.py draft  film.json             a sketch to approve: whole film, half size, 15 fps, with sound
  python3 film.py final  film.json             whole film, full quality, with sound

Options: --model STYLE   --length SECONDS   --seed N   --workers N   --out FILE     (they win over film.json)
Briefs: references/film.md. Cuts: references/cuts.md. Needs ffmpeg, numpy, scipy, opencv, pillow.
"""
import argparse
import contextlib
import difflib
import functools
import hashlib
import json
import multiprocessing
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from copy import deepcopy

try:
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from scipy.signal import butter, fftconvolve, sosfilt
    from scipy.special import ndtri
except ImportError as e:
    sys.exit(f"film.py needs numpy, scipy, opencv and pillow ({e}). Debian, Ubuntu, Kali: "
             "sudo apt install python3-numpy python3-scipy python3-opencv python3-pil. "
             "Elsewhere: python3 -m pip install numpy scipy opencv-python-headless pillow")

cv2.setNumThreads(1)
W, H, FPS, SFPS, END = 1080, 1920, 60, 25, 30.0         # every film has 60 pictures a second; a clip keeps its own number, 25 when it does not say
HERE = os.path.dirname(os.path.abspath(__file__))
BANK, SFX = os.path.join(HERE, "..", "bank", "film"), os.path.join(HERE, "..", "bank", "sfx")
FIXED = {"calm": dict(at=10.0, name=26.3, fade=26.8, music="calm-petrichor"), "rhythm": dict(at=9.0, name=26.25, fade=27.0, music="rhythm-nightfall", ticks=True),
         "editorial": dict(at=12.0, name=20.4, fade=27.0, music="editorial-signal-to-noise", look="mono")}      # three finished edits of exactly 30 s
S = {}  # the loaded film: spec, clips, timing, shot list; filled by setup() in every worker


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


def styles():
    """the recipes the director cuts from: bank/film/styles/*.json"""
    d = os.path.join(BANK, "styles")
    return {f[:-5]: dict(json.load(open(os.path.join(d, f), encoding="utf-8")), name=f[:-5]) for f in sorted(os.listdir(d)) if f.endswith(".json")}


def tracks():
    return json.load(open(os.path.join(BANK, "music.json"), encoding="utf-8"))


def face(sp, name):
    """a typeface: a name from bank/film/fonts, or a font file beside the brief"""
    b = os.path.join(BANK, "fonts", name + ".ttf")
    f = b if re.fullmatch(r"[a-z-]+", name) and os.path.isfile(b) else os.path.join(sp["root"], name)
    if not os.path.isfile(f):
        die(f'no typeface "{name}": use one of {", ".join(sorted(x[:-4] for x in os.listdir(os.path.join(BANK, "fonts")) if x.endswith(".ttf")))}, or a .ttf beside film.json')
    return f


def read_spec(path, model=None, length=None, seed=None):
    try:
        sp = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        die(f"{path}: {e}")
    sp["root"] = os.path.dirname(os.path.abspath(path))
    if model or length or seed is not None:       # asked for on the command line: it wins over a cut written earlier
        sp.pop("cut", None)
    sp.update({k: v for k, v in (("length", length), ("seed", seed)) if v is not None})
    sp["model"] = model or sp.get("model", "rhythm")
    try:
        sp["length"] = float(sp.get("length", 30))
    except (TypeError, ValueError):
        die(f'length is a number of seconds, like 24, not {sp["length"]!r}')
    for k in {"brand", "word", "line", "date", "kind", "note_label", "folio"} & set(sp):          # "date": 2026 is a date too
        sp[k] = "" if sp[k] is None else str(sp[k])
    for k in ("product", "textures"):               # one clip without its list, or a plain file name, is just as clear
        v = sp.get(k) or []
        sp[k] = [x if isinstance(x, dict) else {"src": x} for x in (v if isinstance(v, list) else [v])]
    if sp.get("air") and not isinstance(sp["air"], dict):
        sp["air"] = {"src": sp["air"]}
    for k, v in sp.items():         # an accent stored as a letter of its own would be drawn beside its letter
        if isinstance(v, str) and k != "root":
            sp[k] = unicodedata.normalize("NFC", v)
    if not 6 <= sp["length"] <= 180:
        die("length must be 6 to 180 seconds")
    if isinstance(sp.get("cut"), str):
        name = os.path.splitext(os.path.basename(sp["cut"]))[0]
        sp["cut_name"] = name if name != "cut" else ""          # two cuts of one length are two files
        try:
            sp["cut"] = json.load(open(os.path.join(sp["root"], sp["cut"]), encoding="utf-8"))
        except (OSError, ValueError) as e:
            die(f'the cut {sp["cut"]}: {e}')
    if sp.get("cut"):
        style = sp["cut"]
    elif sp["model"] in FIXED and sp["length"] == 30:
        style = {}
    else:
        style = sp["style"] = styles().get(sp["model"]) or die(f"model must be one of {', '.join(sorted({*FIXED, *styles()}))}")
        import director
        if sp.get("tempo") and sp["tempo"] not in director.TEMPO:
            die(f'tempo must be one of {", ".join(director.TEMPO)}')
    if sp.get("cut"):               # a cut by hand shows the words it names, and needs no others
        sp.update({k: sp.get(k) or v for k, v in (("word", ""), ("line", ""), ("notes", []))})
    for k in ("brand", "product") if sp.get("cut") else ("brand", "word", "line", "notes", "product"):
        if not sp.get(k) and not (k == "notes" and style and sp.get(k) == []):
            die('the three fixed films show exactly three words: give three "notes", or name another "model" from `list styles`' if k == "notes" and sp.get(k) == [] else f'film.json needs "{k}"')
    if not (len(sp["notes"]) == 3 if not style else len(sp["notes"]) in (0, 2, 3, 4, 5)):
        die('"notes" needs exactly three short words' if not style else '"notes" needs two to five short words, or [] for none')
    mu = sp.get("music", "auto")
    if isinstance(mu, dict):
        mu = sp["music"] = {k: v for k, v in mu.items() if v is not None}
        if not isinstance(mu.get("src"), str) or not os.path.isfile(os.path.join(sp["root"], mu["src"])):
            die(f'music: no such file {mu.get("src")}')
        for k in ("lift", "bpm"):
            if k in mu and (isinstance(mu[k], bool) or not isinstance(mu[k], (int, float)) or mu[k] <= 0 and k == "bpm"):
                die(f'music: "{k}" is a number, not {json.dumps(mu[k])}')
        if mu.get("lift") is not None and not (isinstance(mu["lift"], (int, float)) and mu["lift"] >= 1.5):
            die(f'music: "lift" is {mu["lift"]}, but the film needs at least 1.5 s of the track before it. A track that is full from its first second has no lift: give the second of a later strong beat, or take another track')
    sp.setdefault("date", "")
    sp.setdefault("kind", "")
    sp.setdefault("note_label", "")
    sp.setdefault("folio", "N° 01")
    sp["notes"] = [unicodedata.normalize("NFC", str(n)) for n in sp["notes"]]
    main, small = sp.get("font") or style.get("font") or "serif", sp.get("label_font") or style.get("label_font")
    sp["font"], sp["label_font"] = face(sp, main), face(sp, small or main)
    if small and unknown(copy(sp), sp["label_font"]) and not unknown(copy(sp), sp["font"]):
        sp["label_font"] = sp["font"]           # the style's small face lacks the letters, the person's has them
    clips = [dict(c, role="product", id=f"product-{i+1}") for i, c in enumerate(sp["product"])]
    clips += [dict(c, role="texture", id=f"texture-{i+1}") for i, c in enumerate(sp.get("textures", [])[:3 if not style else 5])]
    clips += [dict(sp["air"], role="air", id="air")] if sp.get("air") else []
    for c in clips:
        if not isinstance(c.get("src"), str):
            die(f'{c["id"]}: a clip is {{"src": "file.mp4"}}, and its other fields beside it')
        b = c.get("box")
        if b and not (isinstance(b, list) and len(b) == 4 and all(isinstance(v, (int, float)) and -1 <= v <= 101 for v in b) and b[0] < b[2] and b[1] < b[3]):
            die(f'{c["id"]}: box is [left, top, right, bottom] in percent of the picture, not {b}')
        c["root"], c["path"] = sp["root"], os.path.join(sp["root"], c["src"])
        if not os.path.isfile(c["path"]):
            die(f'{c["id"]}: no such file {c["src"]}')
        if "moment" in c and not (isinstance(c["moment"], (int, float)) and 0 <= c["moment"] <= 8):
            die(f'{c["id"]}: moment is a second from 0 to 8, counted from the clip\'s "from"')
    return sp, clips


def copy(sp):
    """every letter the film may show"""
    def typed(s):
        for y in s.get("type") or [] if isinstance(s, dict) else []:
            yield from (str(y[k]) for k in ("text", "label") if isinstance(y, dict) and y.get(k) and not re.fullmatch(r"\$\w+", str(y[k])))
        yield from (str(m["text"]) for m in s.get("marks") or [] if isinstance(m, dict) and m.get("text") and not re.fullmatch(r"\$\w+", str(m["text"]))) if isinstance(s, dict) and isinstance(s.get("marks"), list) else ()
        for x in [*(s.get("parts") or []), *(s.get(k) for k in ("base", "picture", "fill"))] if isinstance(s, dict) else []:
            yield from typed(x)
    txt = "".join([sp["brand"], sp["word"], sp["line"], sp["date"], sp["kind"], sp["note_label"], sp["folio"], *sp["notes"]])
    return txt + "".join(w for s in (sp.get("cut") or {}).get("shots", []) for w in typed(s))


def unknown(txt, path):
    """the letters this font file cannot draw"""
    f = ImageFont.truetype(path, 60)
    none = bytes(f.getmask("\uffff"))
    return sorted(c for c in set(txt + txt.upper()) if not c.isspace() and bytes(f.getmask(c)) == none)


def readable(sp):
    """stops at copy this engine would set wrongly: it places letter by letter, from left to right"""
    txt = copy(sp)
    odd = [c for c in txt if unicodedata.bidirectional(c) in ("R", "AL") or unicodedata.category(c) in ("Mn", "Mc")]
    if odd:
        die(f"the copy has letters that join, stack or run from right to left ({' '.join(sorted(set(odd))[:6])}): this engine cannot set them. Use a Latin, Greek, Cyrillic or CJK spelling")
    for k in ("font", "label_font"):
        bad = unknown(txt, sp[k])
        if bad:
            die(f'the {k} has no glyph for {" ".join(bad)}: change the copy, or set "{k}" in film.json to a .ttf that has them')


def save(d, path):
    """a mask, an array or facts, whole or not at all: a stopped run must not leave half a cache file, and a second one must not read it"""
    tmp = f"{path}.{os.getpid()}{os.path.splitext(path)[1]}"       # two runs on one brief must not share it
    if path.endswith(".png"):
        cv2.imwrite(tmp, d)
    elif path.endswith(".npy"):
        np.save(tmp, d)
    else:
        with open(tmp, "w") as f:
            json.dump(d, f)
    try:
        os.replace(tmp, path)
    except PermissionError:         # Windows: another run on the same clips is reading the file it has just written
        if not os.path.isfile(path):
            raise
        os.remove(tmp)


def hdr(c):
    """phone clips in HDR read pale here"""
    if is_img(c):
        return False
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer", "-of", "csv=p=0", c["path"]], capture_output=True, text=True, errors="replace")
    return any(x in r.stdout for x in ("arib-std-b67", "smpte2084"))


def matrix(path):
    """HD video that does not say how it stores colour means BT.709; ffmpeg would take it for the older BT.601 and shift every hue"""
    if path.lower().endswith(IMG):
        return ""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,color_space", "-of", "json", path], capture_output=True, text=True, errors="replace")
    s = (json.loads(r.stdout or "{}").get("streams") or [{}])[0]
    return ":in_color_matrix=bt709" if s.get("color_space", "unknown") == "unknown" and min(s.get("width", 0), s.get("height", 0)) >= 720 else ""


def pace(path):
    """how many pictures a second a clip brings, 60 at most"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0", path], capture_output=True, text=True, errors="replace")
    a, _, b = r.stdout.strip().strip(",").partition("/")
    v = float(a) / float(b or 1) if a.isdigit() and b != "0" else 0
    return round(min(v, 60), 3) if v >= 10 else SFPS


def first_frame(c, out):
    cmd = ["ffmpeg", "-v", "error", "-y"] + ([] if is_img(c) else ["-ss", str(c.get("from", 0))]) + ["-i", c["path"], "-frames:v", "1"] + (["-vf", "scale=iw:ih" + matrix(c["path"])] if matrix(c["path"]) else []) + [out]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    im = cv2.imread(out) if os.path.isfile(out) else None
    if im is None:
        die(f'{c["id"]}: ffmpeg could not read a frame at {c.get("from", 0)} s of {c["src"]}: {r.stderr.strip()[:200]}')
    return im


is_img = lambda c: c["src"].lower().endswith(IMG)


def cutout_photo(c):
    """a product photo with a transparent ground: (the picture on a grey sweep in an upright frame with air round it, the transparency as mask), or None.
    The ground is ours to draw, so a wide product fits as well as a tall one"""
    im = cv2.imread(c["path"], cv2.IMREAD_UNCHANGED) if is_img(c) and c["role"] == "product" else None
    if im is None or im.ndim != 3 or im.shape[2] != 4:
        return None
    im = im if im.dtype == np.uint8 else (im / 257).astype(np.uint8)
    ys, xs = np.nonzero(im[..., 3] > 127)
    if (im[..., 3] < 10).mean() < (.02 if c.get("box") else .003) or not len(ys):          # rounded corners or a soft border do not make a photo a cut-out; one trimmed tight comes without a box
        return None
    im = im[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = im.shape[:2]
    k = 1620 / max(w / .80, h / .52 * W / H)
    if k < 1:           # no larger than the film uses it: the ground is painted in floats
        im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        h, w = im.shape[:2]
    cw = int(max(w / .80, h / .52 * W / H)) // 2 * 2
    ch = int(cw * H / W) // 2 * 2
    x, y = (cw - w) // 2, int(ch * .57 - h / 2)
    a = np.zeros((ch, cw), np.uint8)
    a[y:y + h, x:x + w] = im[..., 3]
    foot, yy, xx = y + h, np.arange(ch, dtype=np.float32)[:, None], np.arange(cw, dtype=np.float32)
    g = 178 + 14 / (1 + np.exp(-(yy - foot + .05 * ch) / (.03 * ch))) * np.ones((1, cw), np.float32)
    g *= 1 - .55 * np.exp(-((xx - cw / 2) / (.46 * w)) ** 4 - ((yy - foot) / (.012 * ch)) ** 2) - .22 * np.exp(-((xx - cw / 2) / (.55 * w)) ** 2 - ((yy - foot) / (.05 * ch)) ** 2)
    out = np.dstack([g] * 3)
    k = im[..., 3:].astype(np.float32) / 255
    out[y:y + h, x:x + w] = out[y:y + h, x:x + w] * (1 - k) + im[..., :3] * k
    return out.clip(0, 255).astype(np.uint8), a


def span(c, sw):
    """px a crop needs so that the whole box fits with a little air"""
    return int((c["box"][2] - c["box"][0]) / 100 * sw * 1.12) if c.get("box") else 0


def fill_screen(c, m, d):
    """the person's own recording on the product's screen: `screen`: {"src": file, "quad": its four corners in percent, from top left clockwise}.
    A white screen keeps its reflections and its notch (the recording is multiplied in), a black one gets it added as light"""
    v = c["screen"]
    if not (isinstance(v, dict) and v.get("src") and len(v.get("quad", [])) == 4):
        die(f'{c["id"]}: "screen" is {{"src": a picture or recording, "quad": [[x, y], [x, y], [x, y], [x, y]]}}, corners in percent, from top left clockwise')
    q = v["quad"]
    if not all(isinstance(p, list) and len(p) == 2 and all(isinstance(z, (int, float)) and -5 <= z <= 105 for z in p) for p in q) or cv2.contourArea(np.float32(q)) < 1:
        die(f'{c["id"]}: the corners of "screen" are in percent of the picture, from top left clockwise, like [[34, 33], [65, 33], [65, 72], [34, 72]], not {q}')
    src = os.path.join(c["root"], v["src"])
    if not os.path.isfile(src):
        die(f'{c["id"]}: no such file {v["src"]}')
    b, way = {**c, **m, "dir": d}, None
    if c.get("box"):
        b["bx"] = px(b, c["box"])
        if moves(b):                # the screen travels with the product, as long as the product does not turn
            on = np.zeros((m["h"], m["w"]), np.uint8)
            x0, y0, x1, y1 = [int(max(0, v)) for v in b["bx"]]
            on[y0:y1, x0:x1] = 255
            lost, way = track(b, on)
            if lost is not None:
                die(f'{c["id"]}: "screen" cannot follow a product that turns: use a clip in which it stands still or only drifts')
            np.save(os.path.join(d, "way.npy"), way)         # measured here: later the moving picture on the screen would mislead it
    q = np.float32([[x / 100 * m["sw"] - m["x0"], y / 100 * m["h"]] for x, y in v["quad"]])
    w, h = int(max(np.hypot(*(q[1] - q[0])), np.hypot(*(q[2] - q[3])))), int(max(np.hypot(*(q[3] - q[0])), np.hypot(*(q[2] - q[1]))))
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-t", "8", "-vf", f"fps={m['fps']},scale={w}:{h}:force_original_aspect_ratio=increase:out_color_matrix=bt601{matrix(src)},crop={w}:{h}", "-q:v", "2", os.path.join(d, "s%04d.jpg")], capture_output=True)
    pics = sorted(os.path.join(d, f) for f in os.listdir(d) if re.fullmatch(r"s\d{4}\.jpg", f))          # on disk: 8 s of a 4K screen do not fit into the memory of a small laptop
    if not pics:
        die(f'{c["id"]}: ffmpeg could not read {v["src"]}: {r.stderr.decode(errors="replace").strip()[:200]}')
    P0 = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), q)
    k = np.zeros((h, w), np.float32)
    n = int(w * .07)
    cv2.rectangle(k, (n, 0), (w - n, h), 1, -1)
    cv2.rectangle(k, (0, n), (w, h - n), 1, -1)
    for x, y in ((n, n), (w - n, n), (n, h - n), (w - n, h - n)):
        cv2.circle(k, (x, y), n, 1, -1, cv2.LINE_AA)
    size = (m["w"], m["h"])
    white = np.percentile(raw(d, 1).max(2)[cv2.warpPerspective(k, P0, size) > .9], 80)
    for i in range(1, m["n"] + 1 if m["n"] > 1 else 2):
        f = cv2.imread(os.path.join(d, f"{i:04d}.jpg")).astype(np.float32)
        P = P0 if way is None else np.vstack([way[min(i, len(way)) - 1].reshape(2, 3), [0, 0, 1]]) @ P0
        on = cv2.GaussianBlur(cv2.warpPerspective(k, P, size), (0, 0), 1.)[..., None]
        a = cv2.warpPerspective(cv2.imread(pics[(i - 1) % len(pics)]), P, size, flags=cv2.INTER_AREA).astype(np.float32)
        lit = f * (a / 255) * min(1.25, 235 / white) if white > 110 else 255 - (255 - f) * (1 - a / 255 * .92)
        cv2.imwrite(os.path.join(d, f"{i:04d}.jpg"), (f * (1 - on) + lit * on).clip(0, 255).astype(np.uint8), [1, 95])
    for f in pics:
        os.remove(f)
    raw.cache_clear()


def reuse(work, d, of):
    """the same frames cut for another box: link them, a clip takes some hundred megabytes"""
    for x in os.listdir(work):
        a = os.path.join(work, x)
        if "." in x:            # still being cut by another run
            continue
        try:
            with open(os.path.join(a, "meta.json")) as f:
                if json.load(f).get("of") != of:
                    continue
            for f in os.listdir(a):
                if re.fullmatch(r"\d{4}\.jpg", f):
                    try:
                        os.link(os.path.join(a, f), os.path.join(d, f))
                    except OSError:         # a file system without links
                        shutil.copyfile(os.path.join(a, f), os.path.join(d, f))
            return True
        except (OSError, ValueError):       # not a clip's folder, or one that is being written or deleted
            continue
    return False


def cut(c, work):
    """8 s of frames, scaled to cover 1080x1920 (up to 1.5x that from bigger sources), cropped round the subject"""
    st = os.stat(c["path"])
    file = [3, c["path"], st.st_size, int(st.st_mtime), c.get("from", 0)]           # raise the first number when the cutting below changes
    v = c.get("screen")
    if v and isinstance(v, dict) and os.path.isfile(os.path.join(c["root"], str(v.get("src")))):       # a new recording under the old name
        s = os.stat(os.path.join(c["root"], v["src"]))
        file += [v, s.st_size, int(s.st_mtime)]
    key = json.dumps(file + [c.get("box"), c.get("focus")])
    d = os.path.join(work, hashlib.sha1(key.encode()).hexdigest()[:12])
    meta = os.path.join(d, "meta.json")
    if not os.path.isfile(meta):
        for x in os.listdir(work):          # what a stopped run left behind
            if "." in x and os.path.isdir(os.path.join(work, x)) and time.time() - os.path.getmtime(os.path.join(work, x)) > 3600:
                shutil.rmtree(os.path.join(work, x), ignore_errors=True)
        tmp = f"{d}.{os.getpid()}"          # the folder gets its name when it is whole: another run may want the same clip, and this one may be stopped
        os.makedirs(tmp, exist_ok=True)
        try:
            cut_into(c, tmp, file, work)
            for k in range(30):
                try:
                    os.rename(tmp, d)
                    break
                except OSError:
                    if os.path.isfile(meta):            # the other run was quicker
                        break
                    if os.path.isdir(d):            # half deleted: without its meta.json nobody can use it
                        shutil.rmtree(d, ignore_errors=True)
                    if k == 29:
                        raise
                    time.sleep(.1)          # Windows: a virus scanner still has a file open
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    m = json.load(open(meta))
    c.update({k: v for k, v in m.pop("own", {}).items() if k != "outline"})
    if c.get("alpha") and c.get("outline") is not False:            # its own transparency, unless the brief wants no outline at all
        c["outline"] = None
    return d, m


def cut_into(c, d, file, work):
    src, own, v = c["path"], {}, c.get("screen")
    pair = cutout_photo(c)
    if pair:
        im, a = pair
        src = os.path.join(d, "source.png")
        cv2.imwrite(src, im)
        ys, xs = np.nonzero(a > 127)
        own = dict(box=[round(float(v), 2) for v in (xs.min() / a.shape[1] * 100, ys.min() / a.shape[0] * 100, (xs.max() + 1) / a.shape[1] * 100, (ys.max() + 1) / a.shape[0] * 100)], stand=None, alpha=True)
        c.update(own)
    else:
        im = first_frame(c, os.path.join(d, "source.png"))
    h, w = im.shape[:2]
    cover = max(W / w, H / h)
    s = min(1.0, cover * 1.5) if cover < 1 else cover
    sw, sh = max(W, round(w * s)), max(H, round(h * s))
    cx = ((c["box"][0] + c["box"][2]) / 200 if c.get("box") else c.get("focus", [50, 50])[0] / 100) * sw
    cw = min(sw, max(int(sh * W / H * 1.6), span(c, sw))) // 2 * 2
    x0 = int(min(max(cx - cw / 2, 0), sw - cw))
    vf = f"scale={sw}:{sh}:flags=lanczos:out_color_matrix=bt601{matrix(src)},crop={cw}:{sh}:{x0}:0"
    fps = SFPS if is_img(c) else pace(src)
    cmd = ["ffmpeg", "-v", "error", "-y"]
    cmd += ["-i", src, "-frames:v", "1"] if is_img(c) else ["-ss", str(c.get("from", 0)), "-i", c["path"], "-t", "8"]
    cmd += ["-vf", vf if is_img(c) else f"fps={fps}," + vf, "-q:v", "2", os.path.join(d, "%04d.jpg")]
    of = file + [vf]
    known = not pair and not v and reuse(work, d, of)
    r = None if known else subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    n = len([f for f in os.listdir(d) if re.fullmatch(r"\d{4}\.jpg", f)])
    if not known and (r.returncode or not n):
        die(f'{c["id"]}: ffmpeg failed: {r.stderr.strip()[:300]}')
    m = dict(n=n, fps=fps, w=cw, h=sh, x0=x0, sw=sw, enlarged=s, **({} if pair or v else {"of": of}))
    if own:
        a = cv2.resize(a, (sw, sh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    if c.get("screen"):
        fill_screen(c, m, d)
        if own:             # a mock-up is often empty where its display is: what stands there now belongs to the product
            a = cv2.fillPoly(a.copy(), [np.int32([[x / 100 * sw, y / 100 * sh] for x, y in c["screen"]["quad"]])], 255, cv2.LINE_AA)
    if own:
        cv2.imwrite(os.path.join(d, "alpha.png"), a[:, x0:x0 + cw])
    save({**m, "own": own} if own else m, os.path.join(d, "meta.json"))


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


def rounded(p):
    """a curve through the points of an outline drawn by hand; where it turns by more than 60 degrees it keeps its corner"""
    n = len(p)
    seg = np.roll(p, -1, 0) - p
    size = np.maximum(np.hypot(*seg.T), 1e-6)[:, None]
    u = seg / size
    way = np.roll(u, 1, 0) + u
    way = way / np.maximum(np.hypot(*way.T), 1e-6)[:, None]
    soft = (np.roll(u, 1, 0) * u).sum(1) > .5
    near = np.minimum(size, np.roll(size, 1, 0))         # a long side beside a short one must not belly out
    q = np.linspace(0, 1, 16, endpoint=False)[:, None]
    out = []
    for i in range(n):
        j = (i + 1) % n
        a, b = way[i] * near[i] if soft[i] else u[i] * size[i], way[j] * near[j] if soft[j] else u[i] * size[i]
        out.append((2 * q ** 3 - 3 * q ** 2 + 1) * p[i] + (q ** 3 - 2 * q ** 2 + q) * a + (3 * q ** 2 - 2 * q ** 3) * p[j] + (q ** 3 - q ** 2) * b)
    return np.concatenate(out)


def outline(c, med):
    """the product's mask, or None with the reason"""
    if c.get("outline") is False:
        return None, None, "off in film.json"
    if c.get("alpha"):
        m = cv2.threshold(cv2.imread(os.path.join(c["dir"], "alpha.png"), 0), 127, 255, 0)[1]
        return m, m, "ok (its own transparency)"
    if c.get("outline"):
        p = rounded(np.float32([[x / 100 * c["sw"] - c["x0"], y / 100 * c["h"]] for x, y in c["outline"]])).round().astype(np.int32)
        m = cv2.fillPoly(np.zeros(med.shape[:2], np.uint8), [p], 255, cv2.LINE_AA)
    else:
        m = cutout(med, c["bx"])
        if m is None:
            return None, None, "nothing found in the box"
        x0, y0, x1, y1 = c["bx"]
        ys, xs = np.nonzero(m)
        fill = len(ys) / max(1, (x1 - x0) * (y1 - y0))
        gap = max((xs.min() - x0) / (x1 - x0), (x1 - xs.max()) / (x1 - x0), (ys.min() - y0) / (y1 - y0), (y1 - ys.max()) / (y1 - y0))
        if not .25 < fill < 1.05 or gap > .10:         # a phone or a carton fills its box; a search that found nothing fills the margin round it too (1.08)
            return None, None, f"unsure (fills {fill:.0%} of the box, misses its edge by {gap:.0%})"
    s = cutout(med, px(c, c["stand"])) if c.get("stand") else None
    return m, m if s is None else np.maximum(m, s), "drawn by hand" if c.get("outline") else "found, look at it in prep-outline.jpg"


def edges(m):
    """how strongly each point near the outline faces left/right and up/down: what a light from the side catches. Half size."""
    m = cv2.resize(m, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    xs = np.nonzero(m.any(0))[0]
    w = xs[-1] - xs[0]                                   # the line's weight follows the narrow side of the product
    f = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), w * .018 + 1)
    deep = cv2.distanceTransform((f > .5).astype(np.uint8), cv2.DIST_L2, 5)
    d = np.minimum((w * .018 + 1) * ndtri(np.clip(f, 1e-4, .9999)), deep + 1)     # read off the blur: finer than a pixel, so no steps on slanted sides
    n = cv2.GaussianBlur(f, (0, 0), w * .02 + 1)
    gx, gy = cv2.Sobel(n, cv2.CV_32F, 1, 0), cv2.Sobel(n, cv2.CV_32F, 0, 1)
    g = np.hypot(gx, gy) + 1e-6
    a = (np.exp(-d / (w * .007 + .7)) + .06 * np.exp(-deep / (w * .04))) * np.clip(d / 2, 0, 1)
    return cv2.GaussianBlur(np.dstack([-gx / g * a, -gy / g * a]), (0, 0), .8).astype(np.float16)

def track(c, m):
    """the product's movement from the first frame to each other one (shift, turn, scale), so the outline can follow it"""
    g = lambda i: cv2.cvtColor(cv2.resize(raw(c["dir"], i), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    a = g(1)
    k = np.pad(cv2.resize(m, a.shape[::-1], interpolation=cv2.INTER_NEAREST), ((0, 4), (0, 64)))[:a.shape[0], :a.shape[1]]        # spare memory behind the last row: OpenCV 5.1 reads past the end of a mask and can crash
    p0 = cv2.goodFeaturesToTrack(a, 200, .01, 6, mask=k)
    A, out, share = np.eye(2, 3), [np.eye(2, 3)], [1.]
    p, ok = p0, None if p0 is None else np.ones(len(p0), bool)
    for i in range(2, c["n"] + 1):
        b = g(i)
        if p is not None and ok.sum() >= 8:
            p, st, _ = cv2.calcOpticalFlowPyrLK(a, b, p.astype(np.float32), None, winSize=(25, 25), maxLevel=3)
            ok &= st[:, 0] == 1
            E, same = cv2.estimateAffinePartial2D(p0[ok], p[ok], ransacReprojThreshold=1.5) if ok.sum() >= 8 else (None, None)
            A = A if E is None else E
            share.append(0. if E is None else float(same.mean()))
        else:
            share.append(0.)
        out.append(A)
        a = b
    out = np.array(out)
    out[:, :, 2] *= 2
    k = np.hanning(9)[1:-1] / np.hanning(9)[1:-1].sum()
    low = np.convolve(np.array(share) < .14, np.ones(6), "valid") >= 6          # so few points agree on one movement that the product must be turning
    lost = float(np.argmax(low)) / c["fps"] if low.any() else None
    return lost, np.stack([np.convolve(np.pad(x, 3, mode="edge"), k, "valid") for x in out.reshape(len(out), 6).T], 1)

def load_clips(sp, clips):
    """cut, measure and outline every clip; cached in <folder of film.json>/film-work"""
    work = os.path.join(sp["root"], "film-work")
    os.makedirs(work, exist_ok=True)
    for c in clips:
        d, m = cut(c, work)
        c.update(m, dir=d)
        key = json.dumps([12, c["role"], c.get("box"), c.get("outline"), c.get("stand")] + ["curve"] * isinstance(c.get("outline"), list))      # raise the number when the measuring below changes
        f = os.path.join(d, hashlib.sha1(key.encode()).hexdigest()[:8])
        if c.get("box"):
            c["bx"] = px(c, c["box"])
        if not os.path.isfile(f + ".json"):
            med = np.median(np.array([raw(d, i) for i in sorted({int(v) for v in np.linspace(1, c["n"], 9)})]), 0).astype(np.uint8)
            i = dict(p90=float(np.percentile(((med[::4, ::4] / 255.) ** 2.2).mean(2), 90)), moving=False, matte="")
            if c["n"] > 25:         # the second with the most movement, light changes left out: where to look for something that happens
                step = round(c["fps"] * .12)
                g = [cv2.imread(os.path.join(d, f"{k:04d}.jpg"), cv2.IMREAD_REDUCED_GRAYSCALE_8).astype(np.float32) for k in range(1, c["n"] + 1, step)]
                v = np.convolve([np.abs((b - b.mean()) - (a - a.mean())).mean() for a, b in zip(g, g[1:])], np.ones(3) / 3, "same")
                i["busy"] = round(float((np.argmax(v) + .5) * step / c["fps"]), 1) if v.max() > 1.6 * np.median(v) + .15 else None
            if c.get("box"):        # how bright its own strong colour already is: dark footage is raised, but never until a red car turns pink
                x0, y0, x1, y1 = [int(max(0, v)) for v in c["bx"]]
                v = (med[y0:y1:4, x0:x1:4].reshape(-1, 3) / 255.) ** 2.2
                hi = v.max(1)[v.min(1) < .15 * v.max(1)]
                hi = hi[hi > .05]
                i["vivid"] = float(np.percentile(hi, 90)) if len(hi) > .25 * len(v) else 0.
            if c["role"] == "product" and c.get("box"):
                way = os.path.join(d, "way.npy")
                i["moving"] = os.path.isfile(way) if c.get("screen") else moves(c)
                own, mk, i["matte"] = outline(c, raw(d, 1) if i["moving"] else med)
                if mk is not None:
                    save(edges(own), f + ".edge.npy")
                    if i["moving"]:
                        i["lost"], way = (None, np.load(way)) if c.get("screen") else track(c, own)
                        save(way, f + ".track.npy")
                    save(mk, f + ".png")
                    i["top"] = int(np.nonzero(mk.any(1))[0][0])
            save(i, f + ".json")
        c.update(json.load(open(f + ".json")))
        c["mask"] = f + ".png" if os.path.isfile(f + ".png") else None
        c["edge"] = f + ".edge.npy"
        c["track"] = np.load(f + ".track.npy") if os.path.isfile(f + ".track.npy") else None
        c["wide"] = c["role"] == "product" and c.get("box") is not None and (c["bx"][2] - c["bx"][0]) * max(W / c["w"], H / c["h"]) > 1000       # no view of its set shows it whole
        c["gain"] = float(np.clip(.40 / max(c["p90"], .01), .45, 2.2))            # one light level across mixed footage
        if c["gain"] > 1 and c.get("vivid"):
            c["gain"] = max(1., min(c["gain"], .7 / c["vivid"]))
        c["gain"] *= c.get("exposure", 1.0)
        c["black"] = c["p90"] * c["gain"] < .2         # dark on dark: beautiful before the lift, a hole in the film after it
    return clips


# --- frames and geometry --------------------------------------------------------------------------------
@functools.lru_cache(10)
def raw(d, i):
    im = cv2.imread(os.path.join(d, f"{i:04d}.jpg"))
    if im is None:
        die(f"missing frame {i} in {d}: delete film-work and run prep again")
    return im


def index(c, t):
    """clip time to a frame number; short clips play back and forth"""
    n = c["n"]
    f = (t * c["fps"]) % (2 * (n - 1))
    return f if f <= n - 1 else 2 * (n - 1) - f


def follow(c, M, t):
    """the camera M for anything that belongs to the outline, moved along with the product"""
    if c["track"] is None:
        return M
    i = index(c, t)
    j = min(int(i), len(c["track"]) - 2)
    A = lerp(c["track"][j], c["track"][j + 1], i - j).reshape(2, 3)
    return np.float32(np.c_[M[:, :2] @ A[:, :2], M[:, :2] @ A[:, 2] + M[:, 2]])


def trusted(c, t):
    """0 to 1: does the outline still fit at clip second t? A product that turns loses it, and its edge light fades with it"""
    return 1. if c.get("lost") is None else cl((c["lost"] - index(c, t) / c["fps"]) / .3 + .5)


LIN = (np.arange(256, dtype=np.float32) / 255) ** 2.2


@functools.lru_cache(4)
def drift(d, i):
    """how far each point moves from source frame i to the next one, and back from there, at a quarter of the size; nothing where that does not explain the change"""
    a, b = (cv2.cvtColor(cv2.resize(raw(d, k), None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for k in (i, i + 1))
    o = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    go, back = o.calc(a, b, None), o.calc(b, a, None)
    near = lambda q: cv2.GaussianBlur(cv2.absdiff(q, a).astype(np.float32), (0, 0), 6)
    was = near(b)
    k = np.clip((was - near(shifted(b, go))) / (was + .3) * 4 - .6, 0, 1)[..., None]
    return go * k, back * k


def shifted(im, by):
    h, w = im.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return cv2.remap(im, x + by[..., 0], y + by[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def between(d, i, u):
    """the picture at u (0 to 1) between source frames i and i + 1: what moves is moved, so a hand has one edge there, not two"""
    a, b, u = raw(d, i), raw(d, i + 1), float(u)         # a NumPy number would turn the maps into doubles, which remap does not take
    go, back = drift(d, i)
    far = lambda v: cv2.resize(v, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_LINEAR) * 4
    if max(np.abs(go).max(), np.abs(back).max()) > .1:
        a, b = shifted(a, far(u * u * back - (1 - u) * u * go)), shifted(b, far((1 - u) ** 2 * go - u * (1 - u) * back))
    return cv2.addWeighted(a, 1 - u, b, u, 0)


def frame(c, t):
    """linear light at t seconds into the clip"""
    n = c["n"]
    if n == 1:
        return cv2.LUT(raw(c["dir"], 1), LIN * np.float32(c["gain"]))
    f = index(c, t)
    i = min(int(f), n - 2)
    u = f - i
    a = raw(c["dir"], i + 1) if u < .03 else raw(c["dir"], i + 2) if u > .97 else between(c["dir"], i + 1, u)
    return cv2.LUT(a, LIN * np.float32(c["gain"]))


@functools.lru_cache(4)
def mask(path):
    m = cv2.erode(cv2.imread(path, 0), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))      # inside the edge, so no old background comes along
    return cv2.GaussianBlur(m, (0, 0), 1.2).astype(np.float32) / 255


@functools.lru_cache(4)
def loose(path):
    """the outline with a little of the wall round it, soft: no edge of the picture beneath shows, no notch where the outline is a pixel tight"""
    m = mask(path)
    k = max(3, int(max(m.shape) * .006))
    return cv2.GaussianBlur(cv2.dilate(m, np.ones((k, k), np.uint8), iterations=2), (0, 0), k * .6)


@functools.lru_cache(4)
def edge(path):
    return np.load(path).astype(np.float32)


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
    s = [t * k if t > 900 else min(t * k, 1000 / (x1 - x0)) for t in T]         # the whole product stays inside the frame, however wide it is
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
RIM = np.array([1.0, .93, .86], np.float32)


def beam(x0, ang, w):
    a = np.radians(ang)
    d = np.abs((XX - x0) * np.cos(a) + (YY - 960) * np.sin(a))
    return 1 / (1 + np.exp(np.clip((d - w) / (w * .15), -30, 30)))


def light(amb, *beams, pool=None, tint=None, room=None, gobo=None):
    """the light on one frame. tint and room colour the beams and the shadows; gobo is a pattern the beams fall through; a beam may carry its own colour"""
    warm, cool = (WARM, COOL) if S["film"].get("look") != "mono" else (WARM.mean(), COOL.mean())
    warm, cool = warm if tint is None else tint, cool if room is None else room
    L = np.full((qh, qw, 3), amb, np.float32) * cool
    for (x0, ang, w, i, *own) in beams:
        b = beam(x0, ang, max(w, 20)) * i
        L = L + (b if gobo is None else b * gobo)[..., None] * (own[0] if own else warm)
    if pool:
        x, y, r, i = pool
        L = L + (np.exp(-(((XX - x) / r) ** 2 + ((YY - y) / (r * 1.25)) ** 2)) * i)[..., None] * warm
    return cv2.resize(L.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)


YH, XH = np.mgrid[0:H // 2, 0:W // 2].astype(np.float32) * 2


def contour(c, M, x, y, i, reach=520):
    """a small lamp at (x, y) catching the product's edges: it draws the shape before the shape is lit"""
    e = cv2.warpAffine(edge(c["edge"]), np.float32(np.c_[M[:, :2], M[:, 2] * .5]), (W // 2, H // 2), flags=cv2.INTER_LINEAR)
    dx, dy = float(x) - XH, float(y) - YH          # a NumPy number would turn the whole picture into doubles, which OpenCV 4 does not mix with floats
    d = np.sqrt(dx * dx + dy * dy) + 1
    a = np.maximum(0, (e[..., 0] * dx + e[..., 1] * dy) / d) / (1 + (d / reach) ** 2) * i
    return cv2.resize(a, (W, H), interpolation=cv2.INTER_LINEAR)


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
def glyph(ch, size, q, small=False):
    f = ImageFont.truetype(S["spec"]["label_font" if small else "font"], size)
    w, pad = f.getlength(ch), 70
    im = Image.new("L", (int(w) + 2 * pad, int(size * 1.5) + 2 * pad), 0)
    ImageDraw.Draw(im).text((pad, pad), ch, font=f, fill=255)
    a = np.asarray(im, np.float32) / 255
    return (cv2.GaussianBlur(a, (0, 0), q) if q else a), w, f.getmetrics()[0] + pad, pad


def width(txt, size, track, small=False):
    return sum(glyph(c, size, 0, small)[1] for c in txt) + track * (len(txt) - 1)


def fits(txt, size, track=-4, room=940, small=False):
    """the largest size up to `size` that keeps the text inside the frame"""
    return int(size * min(1, room / max(1, width(txt, size, track, small))))


def word(txt, size, cx, base, t, t0, tout=None, track=-4, stag=.05, dur=.9, rise=0, small=False):
    """letters settle one after another, blur to sharp; they leave by lifting and blurring"""
    L = np.zeros((H, W), np.float32)
    x = cx - width(txt, size, track, small) / 2
    for i, c in enumerate(txt):
        p, o = eo(prog(t, t0 + i * stag, dur)), ss(prog(t, tout + i * .018, .3)) if tout else 0
        w = glyph(c, size, 0, small)[1]
        al = p * (1 - o)
        if al > .004 and c != " ":
            g, _, bl, pad = glyph(c, size, int(round(max((1 - p) * 22, o * 14) / 2) * 2), small)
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
    size = fits(txt, size, size * .42, room, True)
    tr = size * .42
    w = width(txt, size, tr, True)
    return word(txt, size, {"l": x + w / 2, "c": x, "r": x - w / 2}[align], base, t, t0, tout, tr, .018, .7, small=True)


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


PALE = .24          # linear light: from here on light letters lose their edge


def bright(im, a):
    """how bright the picture is where the word stands"""
    return float((im.mean(2) * a).sum()) / max(float(a.sum()), 1.) if a.max() > .1 else 0.


stamped = lambda im, a: im * (1 - .92 * a[..., None]) + INKD * a[..., None]          # dark letters on a bright wall


def under(im, L, a, whole, ink):
    """type standing in the set behind the product: lit by the same beam, with the wall darkened behind it when the wall is bright"""
    w = float(a.sum())
    if w < 1:
        return im
    k = cl((float((im.mean(2) * a).sum()) / w - .10) / .22)
    im = im * (1 - .55 * k * blur(whole, 60) * (1 - (whole - a)))[..., None]
    e = a[..., None]
    return im * (1 - e * .94) + INK * e * .62 * ink * np.maximum(L, .32 + .55 * k)


# A rig lights one shot: q runs 0 to 1 over the shot. It gives the room's level, the sun beams, a pool of light, lamps for the
# product's edge, and how much of the light reaches the set behind the product.
def rig(amb=.10, beams=(), pool=None, lamps=(), bg=.5, own=1., tint=None, room=None, gobo=None, hug=36):
    return lambda q, u: dict(own=own, hug=hug, tint=tint, room=room, gobo=gobo(q, u) if gobo else None, amb=amb(q, u) if callable(amb) else amb, beams=[b(q, u) for b in beams], pool=pool(q, u) if pool else None,
                             lamps=[a(q, u) for a in lamps], bg=bg(q, u) if callable(bg) else bg)


def orbit(a0, a1, i=1.5, r=620, y=950):
    """a lamp travelling round the product; degrees, 0 from the right, 90 from above"""
    return lambda q, u: (540 + r * np.cos(np.radians(lerp(a0, a1, q))), y - r * 1.15 * np.sin(np.radians(lerp(a0, a1, q))), i)


def whisper(d=1, k=1.):
    """nearly dark: a lamp draws the outline, the material only hints; k: how much it tells"""
    return rig(.028 * k, pool=lambda q, u: (540 + d * lerp(-260, 200, q), 900, 420 + 120 * (k - 1), lerp(.01 + .1 * (k - 1), .2 * k, q)), lamps=[orbit(90 + d * 95, 90 - d * 40, 8.)], bg=.4 + .12 * (k - 1))


def strip(d=1, w=70, i=1.5, ang=14):
    """a narrow soft light slides across the product in a dark room"""
    return rig(.045, beams=[lambda q, u: (540 - d * lerp(560, -420, q), ang * d, lerp(w, w * 1.8, q), i)], lamps=[orbit(90 + d * 70, 90 - d * 60, .9)], bg=.35)


def sun(d=1, w=230, i=1.0, ang=15, amb=.10):
    """hard window light, the set a stop and a half under the product"""
    return rig(amb, beams=[lambda q, u: (540 + d * lerp(300, -170, q), ang * d, w, i)], lamps=[orbit(90 - d * 60, 90 + d * 10, .5)], bg=.48)


def halo(d=1, r=560, i=.95):
    """a pool of light on the product, the edges of the picture falling away"""
    return rig(.045, pool=lambda q, u: (540 + d * lerp(-60, 60, q), 930, lerp(r * .8, r, q), i), lamps=[orbit(90 + d * 80, 90 + d * 20, .9)], bg=.6)


def dawn(d=1, t=1.2, top=.15):
    """the lift: from the outline to full light in `t` seconds"""
    o = lambda u: eo(cl(u / t))
    return rig(lambda q, u: lerp(.03, top, o(u)), beams=[lambda q, u: (540 + d * 60 * q, 14 * d, lerp(60, 330, o(u)), lerp(1.7, 1.0, o(u)))],
               lamps=[lambda q, u: (*orbit(150, 40)(q, u)[:2], lerp(2., .5, o(u)))], bg=lambda q, u: lerp(.3, .62, o(u)))


def prod(c, T0, T1, dur, k=None, at=(.5, .5), to=None, y=950, slide=0, ts=0., rate=.85, lit=None, wd=None, front=None, motes=0, ink=1.,
         curve=None, close=None, settle=0., ease=None, clock=None, sway=0.):
    """the product at T0 -> T1 px. k: the push lands fast and settles. slide: sideways travel in px. lit: a rig.
    ease(u), clock(u): the camera's and the footage's own timing. sway: px of a hand-held drift. wd(t, y): type on the cap line. settle: a moving clip with type behind it runs back to its first frame, where the outline fits, in this time"""
    to, lit = to or at, lit or sun()
    s0, s1 = sizes(c, T0, T1)
    wide = max(s0, s1) * (c["bx"][2] - c["bx"][0])
    if slide and max(T0, T1) <= 900 and wide > 700 and not c["wide"]:      # a broad product shown whole slides no further than there is room
        slide = max(min(0, wide - 1060), min(max(0, 1060 - wide), slide))
    if wd and curve:        # a pull-back: only where it ends has to leave room for the word
        s1 = headroom(c, y, to[1], s1 * 1.12)[0] / 1.12
    elif wd:
        s0, s1 = headroom(c, y, at[1], s0, s1)
    still = wd is not None and c["moving"] and c["mask"]     # the outline belongs to the first frame
    x0, y0, x1, y1 = c["bx"]

    cam = lambda p, u=0.: place(c, s0 * (s1 / s0) ** p, lerp(x0, x1, lerp(at[0], to[0], p)), lerp(y0, y1, lerp(at[1], to[1], p)),
                                540 + slide * (.5 - p) + (sway * (np.sin(1.7 * u) + .4 * np.sin(3.1 * u + 1)) if sway else 0), y + (sway * .7 * np.sin(2.3 * u + 2) if sway else 0))
    behind = room(c, cam(1))       # decided once, by the framing the shot settles on
    inks = {}

    def printed(who, t, u):
        """light letters sink into a bright wall: there the word is printed dark. Decided once a shot, when the word stands"""
        if who not in inks:
            inks[who] = f(t - u + .7 * dur, .7 * dur, who) > PALE
        return inks[who]

    def f(t, u, ask=None):
        p = curve(u) if curve else ease(u) if ease else ss(cl(u / dur)) if k is None else 1 - np.exp(-k * u)
        M, now = cam(p, u), rate * settle * .5 * (1 - cl(u / settle)) ** 2 if still and settle else 0 if still else ts + (clock(u) if clock else u * rate)
        g, cz = lit(ss(cl(u / dur)), u), 1 - close(t) if close else 1
        L = light(g["amb"] * cz, *[(x, a, w, i * cz, *o) for x, a, w, i, *o in g["beams"]], pool=g["pool"] and (*g["pool"][:3], g["pool"][3] * cz), tint=g["tint"], room=g["room"], gobo=g["gobo"])
        F = frame(c, now)
        im, m = warp(F, M), None
        if c["mask"]:
            if not c["moving"]:         # depth: the product is nearer than the wall, so the same move changes it more
                d = 1 + .05 * (p if s1 >= s0 else 1 - p)
                bx, by = M[:, :2] @ ((x0 + x1) / 2, y1) + M[:, 2]
                M = np.float32([[M[0, 0] * d, 0, bx + (M[0, 2] - bx) * d], [0, M[1, 1] * d, by + (M[1, 2] - by) * d]])
            m, b = warp(mask(c["mask"]), M), warp(loose(c["mask"]), M)
            if not c["moving"]:
                im = cv2.blendLinear(im, warp(F, M), 1 - b, b)
            b = blur(m, g["hug"])         # a wide soft border: a tight one draws a bright line round the product on a pale wall
            G = cv2.multiply(L, three(g["bg"] + (g["own"] - g["bg"]) * b))
            e = sum(contour(c, follow(c, M, now), *a[:2], a[2] * cz) for a in g["lamps"]) if g["lamps"] and trusted(c, now) else None
            if e is not None and c.get("lost") is not None:
                e = e * trusted(c, now)
            if e is not None:
                e = cv2.multiply(e, .22 + .9 * np.minimum(cv2.transform(im, np.full((1, 3), 1 / 3, np.float32)), .8))      # dark rubber answers less than glass
            im = cv2.multiply(im, G)
            if e is not None:
                im = cv2.add(im, cv2.merge([e * float(v) for v in RIM]))
        else:
            im = cv2.multiply(im, L)
        a = wd(t, capline(c, M) if behind else min(max(capline(c, M), 440), 700)) if wd else None
        if a is not None and behind:
            if ask == "behind":
                return bright(im, a * (1 - m))
            im = under(im, L, a * (1 - m), a, ink) if not printed("behind", t, u) else stamped(im, a * (1 - m))
        if motes:
            im = dust(im, L, t, motes, 1 - m if m is not None else 1)
        if front and ask is None:
            printed("front", t, u)          # asked first: the last camera that `front` sees must be the one of this frame
        for who, w in (("cap", a if not behind else None), ("front", front(t, M) if front else None)):
            if w is not None:
                if ask == who:
                    return bright(im, w)
                im = typ(im, w * cz) if not printed(who, t, u) else stamped(im, w)
        return im
    return f


def murky(c, at, T=1500):
    """would a close-up there be nothing but black? A dark flat product (a phone, a screen) shows something only near its corners"""
    if "small" not in c:
        c["small"] = (cv2.resize(raw(c["dir"], 1), None, fx=.125, fy=.125, interpolation=cv2.INTER_AREA) / 255.) ** 2.2 @ np.full(3, c["gain"] / 3)
    x0, y0, x1, y1 = c["bx"]
    M = place(c, sizes(c, T)[0], lerp(x0, x1, at[0]), lerp(y0, y1, at[1]), 540, 960)
    u, v, w, h = [int(a / 8) for a in (-M[0, 2] / M[0, 0], -M[1, 2] / M[1, 1], W / M[0, 0], H / M[1, 1])]
    return np.percentile(c["small"][max(v, 0):v + h + 1, max(u, 0):u + w + 1], 75) < .012


def tex(i, z0, z1, dur, k=None, dir=1, amb=.24, inten=.8, wide=300, lit=None, rate=.9, ease=None, ts=0., at=None, clock=None):
    """material i in close-up; without that clip, a macro of the product stands in. at: two points of its picture (0 to 1) to travel between, else its `focus`"""
    c = S["tex"][i] if i < len(S["tex"]) else None
    if c is None:
        a = [(.5, .16), (.35, .55), (.6, .85)][i % 3]
        c = pick(i)
        if murky(c, a):
            c, a = next(((q, a) for q in S["prod"] if not murky(q, a)), (c, [(.94, .06), (.06, .92), (.94, .94)][i % 3]))
        return prod(c, 1500 * z0, 1500 * z1, dur, k, at=a, ts=i * 1.3, ease=ease, clock=clock, lit=lit if lit else strip(dir, 130, 1.3) if amb < .1 else sun(dir, 280, 1.2, amb=amb + .05))
    fx, fy = c.get("focus", [50, 50])
    (ax, ay), (bx, by) = [(x * c["sw"] - c["x0"], y * c["h"]) for x, y in at or [(fx / 100, fy / 100)] * 2]
    cover = max(W / c["w"], H / c["h"]) * c.get("zoom", 1.0)

    def f(t, u):
        p = ease(u) if ease else ss(cl(u / dur)) if k is None else 1 - np.exp(-k * u)
        q = ss(cl(u / dur))
        M = place(c, cover * lerp(z0, z1, p), lerp(ax, bx, p), lerp(ay, by, p), 540 + dir * 40 * (.5 - q), 960)
        im = warp(frame(c, ts + (clock(u) if clock else u * rate)), M)
        if c.get("cool"):
            l = im.mean(2, keepdims=True)
            im = (l + (im - l) * .5) * np.array([1.10, 1.03, .93], np.float32)
        if lit:     # a rig made for a product: no wall behind to hold back here, so its room is lit as the product would be
            g = lit(q, u)
            return im * light(max(g["amb"], amb), *g["beams"], pool=g["pool"], tint=g["tint"], room=g["room"], gobo=g["gobo"])
        return im * light(amb, (540 - dir * lerp(420, -300, q), dir * 18, wide, inten))
    return f


LOW = dict(amb=.03, inten=.30)         # a material before the lift: the light may only grow until then
pick = lambda i: S["prod"][i % len(S["prod"])]
wide = lambda: min([c for c in S["matted"] if not c["black"]] or S["matted"] or S["prod"], key=lambda c: (c["bx"][3] - c["bx"][1]) / c["h"])       # the angle with the most air round it
alt = lambda i, shot, other: shot if i < len(S["prod"]) else other      # a thin pack gets a detail or a material, not the same framing again


def detail(y, dur, i=0, T=1550, dir=1, lit=None):
    """a close pass over part of the product: y 0 is its top, 1 its foot"""
    return prod(pick(i), T, T * .93, dur, 5., at=(.5 - .1 * dir, y), to=(.5 + .1 * dir, y), y=960, ts=y * 3, lit=lit or sun(dir, 240, 1.1, amb=.16))


near = lambda i: sorted(S["prod"], key=lambda c: c["bx"][1] - c["bx"][3])[i % len(S["prod"])]       # largest in the source first: close shots stay sharp
behind = lambda i: (S["matted"] or S["prod"])[i % len(S["matted"] or S["prod"])]


def reach(c):
    """the left and right end of the cut-out itself: a box drawn by hand is often a little tight"""
    on = np.nonzero(mask(c["mask"]).max(0) > .3)[0]
    return (float(on[0]), float(on[-1])) if len(on) else (c["bx"][0], c["bx"][2])


def lock(c, bgs, step, wd, T=650):
    """the product stays put while the world behind it changes every `step` s"""
    s0, s1 = headroom(c, 950, .5, *sizes(c, T, T * 1.05))
    x0, y0, x1, y1 = c["bx"]
    total = step * len(bgs)
    if c["wide"]:               # its picture cannot hold it whole; cut out, it needs no picture round it
        x0, x1 = reach(c)
        s0, s1 = 890 / (x1 - x0), 940 / (x1 - x0)

    def f(t, u):
        i = min(int(u / step), len(bgs) - 1)
        v = u - i * step
        s = lerp(s0, s1, u / total) * (1 + .04 * np.exp(-6 * v))
        M = np.float32([[s, 0, 540 - s * (x0 + x1) / 2], [0, s, 950 - s * (y0 + y1) / 2]]) if c["wide"] else place(c, s, (x0 + x1) / 2, (y0 + y1) / 2, 540, 950)
        m = warp(mask(c["mask"]), M)
        sh = np.zeros_like(m)
        sh[26:] = m[:-26]
        bg = bgs[i](t, v) * (1 - .55 * blur(sh, 24))[..., None]
        bg = typ(bg, wd(t, max(capline(c, M), 440)))
        q = u / total
        o = eo(cl(u / .9))         # the lift: the product opens with the first world
        L = light(lerp(.04, .16, o), (lerp(800, 420, ss(q)), 16, lerp(80, 270, o), 1.1))
        e = contour(c, M, *orbit(150, 30, lerp(2., .8, o))(q, u))[..., None] * RIM * .6
        return bg * (1 - m[..., None]) + (warp(frame(c, 0 if c["moving"] else u * .85), M) * L + e) * m[..., None]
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
    run = (eio(min(1, p + S.get("dp", 0))) - eio(p)) * np.hypot(max(cx, W - cx), max(cy, H - cy))        # how far it grows until the next part of this frame: a line drawn along the way, not three lines
    m, e = np.clip((r - d) / 3 + .5, 0, 1)[..., None], (np.clip(1 - np.maximum(0, np.abs(d - r - run / 2) - run / 2) / 1.6, 0, 1) * .55 * 1.6 / (1.6 + run) * (p < 1))[..., None]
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
closing = lambda t: .85 * ss(prog(t, END - .8, .8))


def named(t0):
    """the name on the product's cap line, the date above it"""
    sp = S["spec"]
    size = fits(sp["brand"], 322, 0)

    def wd(t, y):
        y = max(y, size * .72 + 260)
        return mx(word(sp["brand"], size, 540, y, t, t0, None, lerp(-20, -2, eo(cl((t - t0) / 2.4))), .03), lab(sp["date"], 40, 540, y - size * .72 - 78, t, t0 + .5),
                  rule(470, 610, y - size * .72 - 44, t, t0 + .7, .8) if sp["date"] else None)
    return wd


def pull(land, dur):
    """from close to whole in `land` seconds, then a slow drift to the last frame"""
    return lambda u: .84 * ss(cl(u / land)) + .16 * cl(u / dur)


def hero(dur, wd=None, land=3.):
    return prod(behind(0), 1700, 500, dur, curve=pull(land, dur), at=(.5, .22), to=(.5, .5), y=1010, ts=1., rate=.7, lit=dawn(1, 1.6, .13), wd=wd, motes=.7, ink=1.15, close=closing, settle=land)


def calm():
    sp = S["spec"]
    n = sp["notes"]
    notes = lambda t, M: mx(*[lab(f"0{i+1}   {x}", 40, 540, 330 + 72 * i, t, 13.0 + .22 * i, 14.3 + .05 * i) for i, x in enumerate(n)], rule(420, 660, 510, t, 13.6, .5, 14.4))
    ws = fits(sp["word"], 230)
    dark = behind(1)

    def kind(t, M):
        cx, cy = on_screen(dark, M)
        a, b = on_screen(dark, M, 1, 1)
        return mx(lab(sp["kind"], 36, 540, 300, t, 7.7, 9.6), rule(450, 630, 332, t, 8.0, 1., 9.6) if sp["kind"] else None, ring(cx, cy, min(440, 1.22 * np.hypot(a - cx, b - cy)), t, 7.6, 1.8, 9.6))
    return [(0, prod(pick(0), 1220, 1130, 2.9, at=(.5, .3), y=930, lit=whisper()), None), (2.9, S["air"](2.3), ("iris", 1.1, (540, 960))),
            (5.2, prod(pick(0), 1500, 1430, 2.2, at=(.4, .62) if S["airy"] else (.5, .2), to=(.52, .6) if S["airy"] else (.5, .27), ts=2., lit=strip()), None),
            (7.4, prod(dark, 640, 600, 2.6, lit=whisper(-1, 2.4), front=kind), None),
            (10.0, prod(pick(3), 760, 700, 2.8, slide=120, y=1060, ts=1., motes=.8, lit=dawn(1, 1.3), wd=lambda t, y: riser(sp["word"], ws, 540, y - 30, t, 10.35, 12.5)), None),
            (12.8, prod(wide(), 520, 465, 2.0, y=1130, lit=halo(-1), front=notes, motes=.9), None),
            (14.8, prod(pick(0), 1550, 1600, 1.5, at=(.32, .6), to=(.46, .6), ts=3., lit=sun(-1, 200, 1.1)), None),
            (16.3, tex(1, 1.1, 1.3, 1.7, dir=-1), ("slit", .8)), (18.0, prod(pick(1), 640, 700, 2.0, slide=-90, ts=3., lit=sun(1)), None),
            (20.0, alt(4, prod(pick(4), 980, 920, 1.2, at=(.5, .4), slide=-120, lit=halo()), detail(.68, 1.2)), None), (21.2, tex(0, 1.0, 1.12, 1.2), None), (22.4, hero(7.6, named(26.3), 3.8), ("iris", 1.0, (540, 1000)))]


def rhythm():
    sp = S["spec"]
    n = sp["notes"]

    def note(i, t0, t1):
        sz = fits(n[i], 330)
        return lambda t, y: mx(riser(n[i], sz, 540, y, t, t0, t1, .025, .5), lab(f'{sp["note_label"]} 0{i+1}'.strip(), 34, 540, y - sz * .78 - 40, t, t0 + .1, t1),
                               rule(500, 580, y - sz * .78 - 100, t, t0 + .15, .5, t1)) if t0 - .1 < t < t1 + .6 else np.zeros((H, W), np.float32)
    nt = [note(0, 9.0, 10.15), note(1, 10.5, 11.65), note(2, 12.0, 13.15)]
    words = lambda t, y: mx(*[f(t, y) for f in nt])
    tz = [(1.08, 1.0), (1.2, 1.12), (1.3, 1.15), (1.1, 1.0), (1.35, 1.2), (1.1, 1.0)]
    bgs = [tex(j // 2, *tz[j], .75, 6., 1 if j % 2 else -1, amb=.13, inten=.6) for j in range(6)]
    c = behind(0)
    if c["mask"]:
        bgs = [b if j // 2 < len(S["tex"]) else world(b) for j, b in enumerate(bgs)]
        mid = [(9.0, lock(c, bgs, .75, words), None)]
    else:       # no outline to hold the product with: material, then product, the word staying put
        over = lambda f: lambda t, u: typ(f(t, u), words(t, 620))
        mid = [(9.0 + .75 * j, over(bgs[j] if j % 2 == 0 else prod(pick(j // 2), 720, 650, .75, 6., ts=j * .6)), None) for j in range(6)]
    ws = fits(sp["word"], 250)
    S["cues"] = [(1.5 + .75 * j, "land") for j in range(3)] + [(9.75 + .75 * j, "land") for j in range(5)]
    macro = lambda i, a, d=1, T=1500: prod(pick(i), T, T * .92, .75, 6., at=(.5 - .06 * d, a), to=(.5 + .06 * d, a), ts=1. + a, lit=sun(d, 210, 1.1))
    whole = lambda i, T0, T1, lit: prod(pick(i), T0, T1, .75, 6., ts=2., lit=lit)
    return [(0, prod(pick(0), 1650, 1500, 1.5, at=(.5, .22), y=960, lit=strip(1, 90, 1.6)), None),
            (1.5, panels(prod(pick(0), 1500, 1400, 3.0, at=(.5, .22), y=960, lit=whisper(-1)), [tex(2, 1.15, 1.3, 3., **LOW), S["air"](3.), tex(1, 1.15, 1.3, 3., dir=-1, **LOW)], .75), None),
            (4.5, tex(0, 1.35, 1.08, 1.5, 4., **LOW), ("slit", .6)),
            (6.0, prod(behind(1), 600, 540, 3.0, y=1060, lit=whisper(-1, 2.4), ink=1.6, wd=lambda t, y: riser(sp["word"], ws, 540, y, t, 6.4, 8.55)), None), *mid,
            (13.5, prod(pick(3), 820, 750, 1.5, 5., slide=-200, ts=2., lit=sun(1)), ("iris", .6, (540, 960))),
            (15.0, alt(4, prod(pick(4), 1250, 1180, 1.5, at=(.45, .3), to=(.55, .3), ts=1., lit=halo(-1)), detail(.2, 1.5)), None),
            (16.5, macro(1, .64), None), (17.25, whole(1, 640, 570, halo()), None), (18.0, tex(1, 1.7, 1.5, .75, 6.), None),
            (18.75, macro(0, .2, -1, 1600), ("push", .3, 1)), (19.5, whole(alt(3, 3, 0), 700, 620, sun(-1)), None), (20.25, tex(2, 1.55, 1.35, .75, 6., -1), None),
            (21.0, alt(1, prod(wide(), 540, 480, 2.25, y=1040, ts=3., lit=sun(-1)), detail(.75, 2.25)), ("push", .3, 0)), (23.25, hero(6.75, named(26.25)), None)]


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

    first = prod(near(0), 1650, 1500, 2.4, at=(.42, .3), to=(.55, .34), lit=strip(1, 100, 1.6))

    def c0(t, u):
        g = np.zeros((H, W), np.float32)
        o = .55 * (1 - ss(prog(t, 1.9, .4)))
        for i, x in enumerate((X0, 540, X1)):
            g[:int(eio(prog(t, .15 + i * .15, 1.1)) * H), x:x + 1] = o
        for i, y in enumerate((Y0, Y1)):
            g[y:y + 1, :int(eio(prog(t, .4 + i * .15, 1.1)) * W)] = o
        q = eio(prog(t, .5, 1.1))
        return ink(window(first(t, u), 1 - q), mx(word(sp["line"], ls, 540, Y1 + 150, t, 1.0, 2.2, 2, .02, .6), head(t, 1.1), g * q))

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
    op = prod(pick(0), 640, 540, 2.4, lit=dawn(1, 1.5), ts=1.)

    def lift(t, u):
        g = eio(cl(u / 1.4))
        return ink(window(op(t, u), g), head(t) * (1 - g))
    fill = prod(pick(0), 1000, 960, 2.4, at=(.5, .45), y=960, lit=strip(1, 260, 1.6), ts=2.)
    bs = fits(sp["brand"], 300, 40)

    def card(t, u):
        a = word(sp["brand"], bs, 540, 1040, t, 20.5, 22.6, lerp(40, 6, eo(cl(u / 2))), .05)[..., None]
        k = np.minimum(fill(t, u), .09)     # dark enough to read on the paper
        return ink(page() * (1 - a) + k * a, mx(lab(sp["kind"], 32, 540, 1140, t, 20.9, 22.6), rule(470, 610, 1180, t, 21.1, .8, 22.6), head(t)))
    end = prod(pick(0), 1300, 480, 7.2, curve=pull(3.2, 7.2), at=(.5, .3), to=(.5, .5), y=980, lit=dawn(-1, 1.6), ts=1., rate=.6)

    def last(t, u):
        a = mx(head(t), rule(X0, X1, Y1 + 52, t, 23.0, .8, None, True), lab(sp["brand"], 40, X0, Y1 + 120, t, 23.2, None, "l", 620), lab(sp["date"], 40, X1, Y1 + 120, t, 23.4, None, "r", 300))
        return ink(window(end(t, u)), a) * (1 - closing(t))
    full = lambda i, T0, T1, **k: prod(pick(i), T0, T1, 1.2, 4., **k)
    return [(0, c0, None), (2.4, pg(0, tex(0, 1.0, 1.15, 2.4), 2.4), None), (4.8, pg(1, tex(1, 1.05, 1.2, 2.4, dir=-1), 4.8), ("push", .55, 1)), (7.2, pg(2, tex(2, 1.05, 1.3, 2.4), 7.2), ("push", .55, 1)),
            (9.6, duo(S["air"](1.2), prod(pick(0), 1300, 1360, 1.2, at=(.4, .6), lit=strip(1, 120)), 1, 9.6), None),
            (10.8, duo(prod(pick(1), 1350, 1420, 1.2, at=(.5, .2), lit=strip(-1, 120)), prod(pick(0), 1500, 1430, 1.2, at=(.62, .8), lit=strip(1, 120), ts=2.), -1, 10.8), None),
            (12.0, lift, None), (14.4, full(1, 860, 780, slide=160, ts=1.), None), (15.6, alt(2, prod(near(1), 1300, 1200, 1.2, 4., at=(.45, .3), ts=2., lit=halo()), detail(.2, 1.2)), None),
            (16.8, prod(wide(), 540, 480, 1.2, 4., ts=3., lit=halo(-1)), None), (18.0, alt(3, full(3, 1500, 1400, at=(.4, .62), to=(.55, .62), lit=sun(-1)), detail(.7, 1.2, dir=-1, lit=sun(-1))), None),
            (19.2, alt(4, full(4, 860, 780, ts=2.), tex(1, 1.4, 1.25, 1.2, 4.)), None), (20.4, card, None), (22.8, last, ("mix", .5))]


# --- one frame ------------------------------------------------------------------------------------------
def scene(t):
    a = S["film"].get("pulse", 0) or S["film"].get("glow", 0)
    if not a:
        return edit(t)
    e = float(np.interp(t, S["beat"][0], S["beat"][1]))         # the track itself moves the camera and the light a little
    k = 1 + S["film"].get("pulse", 0) * e
    im = edit(t) * (1 + S["film"].get("glow", 0) * e)
    return cv2.warpAffine(im.astype(np.float32), np.float32([[k, 0, 540 * (1 - k)], [0, k, 960 * (1 - k)]]), (W, H), flags=cv2.INTER_LINEAR) if k > 1.0005 else im


def edit(t):
    segs = S["segs"]
    i = max(j for j, s in enumerate(segs) if s[0] <= t)
    t0, f, tr = segs[i]
    im = f(t, t - t0)
    if tr and t < t0 + tr[1]:
        S["dp"] = SHUTTER / S["sub"] / tr[1] if S.get("sub", 1) > 1 else 0          # what one part of a blurred frame lasts, measured in this transition
        p, old = (t - t0) / tr[1], segs[i - 1][1](t, t - segs[i - 1][0])
        im = tr[2](old, im, p) if len(tr) > 2 and callable(tr[2]) else iris(old, im, p, *tr[2]) if tr[0] == "iris" else slit(old, im, p) if tr[0] == "slit" else push(old, im, p, tr[2]) if tr[0] == "push" else old * (1 - ss(p)) + im * ss(p)
    return im * (1 - ss(prog(t, END - .45, .45)))


def mono(im):
    """monochrome, with only the accent colour kept"""
    l = im.mean(2, keepdims=True)
    if S["accent"] is None:
        return l + (im - l) * .12
    c = im - l
    d = c @ S["accent"]
    g = np.clip((d / (l[..., 0] + 1e-3) - .05) / .13, 0, 1) * np.clip((d / (np.linalg.norm(c, axis=2) + 1e-4) - .925) / .04, 0, 1)      # enough colour, and the right one
    g = cv2.GaussianBlur(g, (0, 0), 3)[..., None]
    return l + (im - l) * (.12 + .88 * g)


VIG = (1 - .34 * np.clip((np.hypot((XF - 540) / 900, (YF - 940) / 1300) - .35) / .75, 0, 1) ** 1.6).astype(np.float32)
VIG3 = cv2.merge([VIG, VIG, VIG])
_x = np.linspace(0, 4, 65536, dtype=np.float64)
TONE = (np.clip((_x * (2.51 * _x + .03)) / (_x * (2.43 * _x + .59) + .14), 0, 1) ** (1 / 2.2)).astype(np.float32)      # filmic curve and gamma, looked up
three = lambda a: cv2.merge([a, a, a])


@functools.lru_cache(1)
def grain():
    """one plate of grain; every frame takes it from another corner"""
    return cv2.GaussianBlur(np.random.default_rng(3).standard_normal((H + 240, W + 240), np.float32), (0, 0), .7) * .034


def grade(im, t, tone=TONE, vig=None, coarse=1, hue=None, shade=None):
    """texture, bloom, film curve, vignette, grain. A look hands in its own curve, vignette, amount of grain and colour of the shadows"""
    im = im.astype(np.float32)
    s = cv2.resize(im, (qw, qh), interpolation=cv2.INTER_AREA)
    low = cv2.resize(cv2.GaussianBlur(s, (0, 0), 1.6), (W, H))
    k = cv2.divide(im + .01, low + .01)
    im = cv2.multiply(im, np.clip(k, .75, 1.35, out=k) * .4 + .6)       # texture
    h = np.clip(s - .5, 0, 2) * .6
    im = cv2.add(im, cv2.resize(cv2.GaussianBlur(h, (0, 0), 9) * np.array([.35, .45, .62], np.float32) + cv2.GaussianBlur(h, (0, 0), 34) * np.array([.22, .24, .26], np.float32), (W, H)))
    im = tone[cv2.multiply(im, VIG3 if vig is None else vig, scale=1.15 * 65535 / 4, dtype=cv2.CV_16U)]
    l = cv2.transform(im, np.full((1, 3), 1 / 3, np.float32))
    y, x = np.random.default_rng(int(t * FPS + 1e-6)).integers(0, 240, 2)          # new grain in every picture: where it stands still, the encoder lets slow movement stand still too
    d = 1 - l
    a = cv2.multiply(grain()[y:y + H, x:x + W], (.35 + 2 * l * d) * coarse) - .12 * l
    d = d * d * d
    im = cv2.multiply(im, (1.12, 1.12, 1.12, 0)) + cv2.merge([a + .012 * d, a + .006 * d, a - .004 * d])
    if hue:
        im = im * np.array(hue, np.float32)
    if shade:
        im = im + d[..., None] * np.array(shade, np.float32) * 2.2
    return cv2.convertScaleAbs(cv2.max(im.astype(np.float32), 0.), alpha=255)


SHUTTER = 1 / 120           # seconds of movement in one picture


def render(t, sub):
    S["sub"] = sub
    im = sum(scene(min(t + j / sub * SHUTTER, END - 1e-3)) for j in range(sub)) / sub
    lk = S["film"].get("look")
    if lk and lk != "mono":
        import looks
        return looks.graded(im, t, lk)
    return grade(mono(im) if lk else im, t)


def job(a):
    t, sub, size = a
    im = render(t, sub)
    if size:
        im = cv2.resize(im, size, interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", im, [1, 95])[1].tobytes()


def setup(path, model=None, length=None, seed=None, beat=None):
    """path: film.json, or what read_spec made of it. The workers get the latter: the file may change while they start"""
    global END
    sp, clips = deepcopy(path) if isinstance(path, tuple) else read_spec(path, model, length, seed)
    S["spec"] = sp
    S["film"] = FIXED.get(sp["model"], {})
    END = 30.0
    load_clips(sp, clips)
    S["prod"] = [c for c in clips if c["role"] == "product"]
    if any(not c.get("box") for c in S["prod"]):
        die("a product clip has no box: run prep first")
    S["tex"] = [c for c in clips if c["role"] == "texture"]
    S["matted"] = [c for c in S["prod"] if c["mask"]]
    air = next((c for c in clips if c["role"] == "air"), None)

    def air_shot(dur, z=(1.05, 1.12), ts=0., lit=None):
        if air is None:
            return prod(pick(1), 1250, 1330, dur, at=(.5, .75), ts=2., lit=lit or strip(-1, 110))
        S["tex"].append(air)
        f = tex(len(S["tex"]) - 1, *z, dur, amb=.02, inten=.17, wide=330, lit=lit, ts=ts)
        S["tex"].pop()
        return (lambda t, u: f(t, u) * .55) if lit else f         # smoke before a pale wall must stay smoke
    S["air"], S["airy"] = air_shot, air is not None
    a = sp.get("accent")
    S["accent"] = None
    if a:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", a):
            die("accent must look like #5FBF8F")
        v = np.array([int(a[i:i + 2], 16) / 255 for i in (5, 3, 1)], np.float32) ** 2.2
        v -= v.mean()
        S["accent"] = v / np.linalg.norm(v) if np.linalg.norm(v) > .01 else None
    S["cues"], S["own"] = [], []
    cut = sp.get("cut")
    if not cut and not sp.get("style") and any(c["wide"] for c in S["prod"]):
        sp["style"] = styles()[sp["model"]]         # the three fixed films frame an upright product; a wide one gets a planned film of the same name
    say = not multiprocessing.parent_process() and not S.get("mute")
    if not cut and sp.get("style"):
        import cuts
        import director
        cut = director.plan(sp, sp["style"], tracks(), len(S["prod"]), len(S["tex"]), air is not None, bool(S["matted"]), cuts.facts())
        if cut.get("left_out") and say:
            print(f'left out, {sp["length"]:g} s has no time to read them: {", ".join(cut["left_out"])}. A longer film has room for more of them')
        if cut.get("no_kind") and say:
            print(f'not in this cut: the kind "{sp["kind"]}". To show it, add {{"text": "$kind", "style": "label", "size": 40, "y": {1520 if cut["shots"][-1]["shot"] == "page" else 1590}}} to the `type` of the shot with the name')
        if cut.get("no_line") and say:
            print(f'not in this cut: the line "{sp["line"]}". To show it, give a calm shot of 2.5 s or more this `type`: {{"text": "$line", "style": "track", "size": 64, "y": 1540}}')
    if not cut:
        S["segs"] = {"calm": calm, "rhythm": rhythm, "editorial": editorial}[sp["model"]]()
        return
    import cuts
    S["cut"] = cut
    S["film"], END = cuts.head(cut)
    if S["film"]["pulse"] or S["film"]["glow"]:
        if beat is None:
            x, lift, _ = score(sp)
            beat = listen(x, lift - S["film"]["at"])
        S["beat"] = beat
    S["segs"] = cuts.build(cut)


# --- sound ----------------------------------------------------------------------------------------------
SR = 48000


def find_lift(x, at):
    """the second where the track opens up the most, with room for the film around it"""
    n = len(x) // SR
    r = 10 * np.log10((x[:n * SR].reshape(n, -1) ** 2).mean(1) + 1e-9)
    for room in (END - at, min(END - at, 14.5)):            # a track shorter than the film is made longer afterwards
        c = [(r[i:i + 4].mean() - r[i - 4:i].mean(), i) for i in range(int(at) + 1, int(n - room))]
        if c:
            break
    else:
        die(f"the music is too short: it needs {at:.0f} s before its lift and {min(END - at, 15):.0f} s after")
    return float(max(c)[1])


# kind: (sound, level against the music's own peaks)
SOUND = {"iris": ("whoosh-deep", .22), "slit": ("whoosh-air", .20), "push": ("swish-short", .20), "air": ("whoosh-air", .12), "dive": ("whoosh-fast", .16), "land": ("thump-sub-kick", .30), "cut": ("thump-sub-kick", .20), "hit": ("boom-reverb-kick", .34)}


def listen(x, start):
    """how hard the track pushes at each moment of the film, 0 to 1: its low notes and strokes, quick to rise and slow to fall"""
    m = x.mean(1)
    lo = sosfilt(butter(2, 160, "low", fs=SR, output="sos"), m)
    hop = SR // 60
    n = len(m) // hop
    f = lambda v: np.sqrt((v[:n * hop].reshape(n, hop) ** 2).mean(1))
    e = np.maximum(0, np.diff(np.log(f(lo) + 1e-3), prepend=-6.9)) + .6 * np.maximum(0, np.diff(np.log(f(m) + 1e-3), prepend=-6.9))
    out, v = np.zeros(n), 0.
    for i, a in enumerate(np.clip(e / (np.percentile(e, 98) + 1e-9), 0, 1)):
        v = max(a, v * .955)
        out[i] = v
    out = np.convolve(out, np.hanning(13) / np.hanning(13).sum(), "same")
    return np.arange(n) / 60 - start, out


def heard(src):
    """the file of a sound: beside the brief, or a name from the bank"""
    f = os.path.join(S["spec"]["root"], src)
    b = os.path.join(SFX, src + ".mp3")
    return f if os.path.isfile(f) else b if os.path.isfile(b) else die(f'no sound "{src}": a file beside the brief, or one of {", ".join(sorted(x[:-4] for x in os.listdir(SFX) if x.endswith(".mp3")))}')


def cues():
    """(film time, kind) read from the edit itself, so sound and picture cannot drift apart"""
    m, out = S["film"], list(S["cues"])
    for t, _, tr in S["segs"]:
        if tr and tr[0] in SOUND:
            out.append((t + tr[1] * .35, tr[0]))
        elif m.get("ticks") and t > m["at"] + .1 and all(abs(t - x) > .3 for x, _ in S["cues"]):
            out.append((t, "cut"))
    return sorted(out + [(m["at"], "hit"), (m["name"], "hit")])


def decode(path):
    """at most eight minutes: every worker holds the track, and a long mix would fill the memory"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-t", "480", "-i", path, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(float)
    return x if len(x) else die(f"cannot read the music {path}")


def score(sp):
    """the film's track: samples, the second it opens up, the caption credit"""
    m, mu = S["film"], sp.get("music", "auto")
    if isinstance(mu, str):
        ids, mu = {x["id"]: x for x in tracks()}, m["music"] if mu == "auto" else mu
        b = ids.get(mu) or die(f'no track "{mu}"' + "".join(f'; did you mean "{x}"?' for x in difflib.get_close_matches(str(mu), ids, 1)) + " film.py list music shows them")
        x = decode(os.path.join(BANK, "music", b["file"]))
        x = longer(x[:int((b["lift"] + b["after"]) * SR)] if b["after"] < END - m["at"] else x, b["lift"], END - m["at"] + .5, b["bpm"])
        return x, b["lift"], f'Music: "{b["title"]}" by {b.get("by", "Scott Buckley (www.scottbuckley.com.au)")}, {b.get("licence", "CC BY 4.0")}'
    x, lift = decode(os.path.join(sp["root"], mu["src"])), mu.get("lift")
    if lift is not None and lift > len(x) / SR - 3:
        die(f'music: "lift" is at {lift:g} s, but the track ends at {len(x) / SR:.0f} s' if len(x) < 479 * SR else 'music: only the first 8 minutes of a track are read: cut the part you want into a file of its own')
    if lift is None:
        lift = find_lift(x, m["at"])
        import multiprocessing as mp
        if mp.current_process().name == "MainProcess":
            print(f"music: lift found at {lift:.0f} s; set music.lift if you hear it elsewhere")
    return longer(x, lift, END - m["at"] + .5, mu.get("bpm", 0)), lift, mu.get("credit", "")


def longer(x, lift, need, bpm):
    """a track that ends before the film: it goes back to an earlier passage, at the place where the two sound most alike, on a bar if it has bars"""
    have = len(x) / SR - lift
    if have >= need:
        return x
    if have < 14:
        die(f"the music runs {have:.0f} s after its lift and the film needs {need:.0f}: take a longer track, or move the lift")
    hop, n = SR // 20, SR // 10                 # the sound's colour, 20 times a second in 24 bands
    mono = x.mean(1)
    edge = np.unique(np.geomspace(4, n // 2 - 1, 25).astype(int))
    spec = np.array([np.log(np.add.reduceat(np.abs(np.fft.rfft(mono[k:k + n] * np.hanning(n))) ** 2, edge[:-1]) + 1e-6) for k in range(0, len(mono) - n, hop)])
    step, w = 240 / bpm if bpm else .5, 30
    loud = np.convolve(np.log(np.array([(mono[k:k + n] ** 2).mean() for k in range(0, len(mono) - n, hop)]) + 1e-9), np.ones(60) / 60, "valid")        # over three seconds from here
    best = None
    far = have - 4.5 - w / 20
    if step > far:              # not one bar of so slow a track fits: any stroke will do
        step = 60 / bpm
    for back in np.arange(min(step * np.ceil(min(16, .4 * have) / step), step * np.floor(far / step)), have - 5 + 1e-6, step):
        d = int(round(back * 20))
        diff = np.abs(spec[d:] - spec[:-d]).mean(1)                # how unlike the moment `back` seconds earlier it is
        diff = np.convolve(diff, np.ones(2 * w) / (2 * w), "same")
        for p in np.arange(lift + back + 1.5, len(x) / SR - 3, 60 / bpm if bpm else .25):
            j = int(p * 20) - d
            if max(w, 60) < j < len(diff) - w:
                cost = (diff[j] + .6 * abs(loud[j + d - 60] - loud[min(j, len(loud) - 1)])) * (1 + .12 * (np.ceil((need - have) / back) - 1))
                if best is None or cost < best[0]:
                    best = (cost, p, back)
    _, p, back = best
    if bpm:                                     # a tempo is a round number: the ear is not. The strokes must meet
        e = np.maximum(0, np.diff(np.convolve(np.abs(mono), np.ones(240) / 240, "same")[::48]))         # 1 ms steps
        a = e[int((p - 1.5) * 1000):int((p + 1.5) * 1000)]
        back -= max(range(-120, 121), key=lambda k: float(np.dot(a, e[int((p - back - 1.5) * 1000) + k:][:len(a)]))) / 1000
    fade = int((min(.5, 60 / bpm) if bpm else 2.5) * SR)
    up = np.sin(np.linspace(0, np.pi / 2, fade))[:, None]
    out, a, b = x[:int(p * SR) + fade // 2], int((p - back) * SR) - fade // 2, int(p * SR) + fade // 2
    at = []
    while (len(out) / SR - lift) < need:
        at.append(len(out) / SR - lift + S["film"]["at"])
        more = x[a:b] if len(out) / SR - lift + back + len(x) / SR - p < need else x[a:]
        out = np.concatenate([out[:-fade], out[-fade:] * up[::-1] + more[:fade] * up, more[fade:]])
    if not multiprocessing.parent_process() and not S.get("told"):
        S["told"] = True
        print(f'music: the track is shorter than the film, so a passage comes back at {", ".join(f"{t:.0f}" for t in at)} s. Listen there; a longer track of the person\'s own is better')
    return out


def mix(sp, out):
    """the music laid so its lift lands on the film's, a low hit and a swell under the lift and the name, a long ring-out"""
    m = S["film"]
    x, lift, credit = score(sp)
    N = int(END * SR)
    T = np.arange(N) / SR
    i = int(round((lift - m["at"]) * SR))
    if i < -.5 * SR:
        die(f"the music would start {-i / SR:.1f} s into the film: " + (f"move the film's lift to {lift:.1f} s or earlier, " if lift >= 1.5 else "") + "give the music a later \"lift\", or choose a track with a longer lead")
    if i > 0:       # entering in the middle of a phrase: fade in
        x = x * np.clip((np.arange(len(x)) - i) / (.8 * SR), 0, 1)[:, None] if m.get("fade_in") else x
    x = np.pad(x, ((max(0, -i), N), (0, 0)))[max(0, i):][:N]
    flt = lambda a, f, k: sosfilt(butter(2, f, k, fs=SR, output="sos"), a, axis=0)
    ht = np.arange(3 * SR) / SR
    hall = np.random.default_rng(1).standard_normal((3 * SR, 2)) * (np.exp(-ht * 2.3) * np.clip(ht / .012, 0, 1))[:, None]
    hall = flt(flt(hall, 180, "high"), 6500, "low")
    hall /= np.sqrt((hall ** 2).sum(0))
    mid = flt(flt(x, 200, "high"), 4000, "low")         # what a phone plays
    level = lambda a, b: 10 * np.log10((mid[int(max(0, a) * SR):int(b * SR)] ** 2).mean() + 1e-12)
    gap = level(m["at"], min(m["at"] + 12, m["fade"])) - level(.8, min(5.8, m["at"] - .5)) if m["at"] > 3 else 0
    if gap > 10:                # an opening nobody hears on a phone: a little nearer, let go before the lift
        x = x * (10 ** (min(5, gap - 8) / 20 * (1 - ss(np.clip((T - m["at"] + 1.6) / 1.5, 0, 1)))))[:, None]
    end = None
    if m.get("finish") == "stroke":         # full to the last strong beat after the name, then only its echo
        a, b = int((m["name"] + .6) * 100), int((END - 1.3) * 100)
        e = np.sqrt(np.add.reduceat(x.mean(1) ** 2, np.arange(0, N, SR // 100)))
        e = np.maximum(0, e[6:] - e[:-6])
        end = (a + int(np.argmax(e[a:b])) + 6) / 100 if b > a else None
    if end:
        x = x * (np.clip(1 - (T - end - .18) / .25, 0, 1) ** 2)[:, None]
    else:
        x = x * ((1 - np.clip((T - m["fade"]) / (END - .5 - m["fade"]), 0, 1)) ** 2)[:, None]
    bus, top = x.copy(), np.percentile(np.abs(x[int(m["at"] * SR):int((m["at"] + 4) * SR)]), 99.9)

    def near(t):
        """how loud the music is there: an effect must not jump out of a quiet place"""
        w = x[int(max(0, t - .3) * SR):int((t + .3) * SR)]
        return min(top, max(.3 * top, np.percentile(np.abs(w), 99.9))) if len(w) else .3 * top

    def add(a, t, g):
        j = int(round(t * SR))
        n = max(0, min(len(a), N - j))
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
    # what the picture does, softly heard: a breath of air on every moving transition, a low touch when something lands on the beat
    peaks = {v["id"]: v["peak_at"] for v in json.load(open(os.path.join(SFX, "index.json"), encoding="utf-8"))["sfx"]}
    for t, kind in cues():
        f, g = SOUND[kind]
        at = peaks[f]
        q = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(SFX, f + ".mp3"), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
        a = flt(np.frombuffer(q.stdout, np.float32).reshape(-1, 2).astype(float), 5200, "low")
        a = np.pad(a, ((0, SR), (0, 0)))
        a = a / np.abs(a).max() + .5 * (lambda v: v / np.abs(v).max())(fftconvolve(a, hall[:SR], axes=0)[:len(a)])
        j = int((t - at) * SR)
        add(a[max(0, -j):], max(0, t - at), g * near(t))
    for t, f, g in S["own"]:            # a sound the picture asks for, as it was recorded
        a = decode(f)
        add(a / (np.abs(a).max() + 1e-9), t, g * near(t))
    tap = flt(flt(decode(os.path.join(SFX, "impact-punch-kick.mp3")), 200, "high"), 4000, "low")
    tap = tap[max(0, int(np.argmax(np.abs(tap).max(1))) - SR // 100):][:int(.4 * SR)]
    for t in (m["at"], m["name"]):      # the low hit is not there on a phone: a knock above it, one and a half decibels over the music, unless the music knocks itself
        if level(t, t + .15) - level(t - .3, t - .02) < 6:
            now = (mid[int(t * SR):int((t + .12) * SR)] ** 2).mean()
            add(tap, t, min(.5 * near(t) / np.abs(tap).max(), np.sqrt(.5 * now / (tap[:int(.12 * SR)] ** 2).mean())))
    e = (end or m["fade"]) + (0 if end else .3)
    add(grab(e, .4)[:int(2.8 * SR)], e, .4)
    add(swell(m["at"] + .02, 1.4), m["at"] - 1.4, .14)
    add(sub(72, 40, 1.6), m["at"], .22)
    add(swell(m["name"] + .02, 1.0), m["name"] - 1.0, .12)
    add(sub(80, 38, 2.2), m["name"], .30)
    bus = flt(bus, 28, "high") * (np.clip(T / .25, 0, 1) * (1 - np.clip((T - (END - .7)) / .3, 0, 1)))[:, None]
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
    readable(sp)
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
        if c["n"] > 1:              # what happens in the clip: eight moments, in seconds as `from` and `moment` count them
            row = []
            for i in range(8):
                k = round(i * (c["n"] - 1) / 7)
                a = w * (i % 4 + 1) // 4 - w * (i % 4) // 4
                q = raw(c["dir"], 1 + k)
                q = q[:, max(0, (q.shape[1] - q.shape[0] * a // 180) // 2):][:, :q.shape[0] * a // 180]
                q = cv2.resize(q, (min(a, max(1, q.shape[1] * 180 // q.shape[0])), 180), interpolation=cv2.INTER_AREA)
                q = cv2.copyMakeBorder(q, 0, 0, 0, a - q.shape[1], cv2.BORDER_CONSTANT)
                cv2.putText(q, f"{k / c['fps']:.1f}s", (3, 13), 0, .4, (0, 255, 255), 1, cv2.LINE_AA)
                row.append(q)
            im = np.vstack([im, np.hstack(row[:4]), np.hstack(row[4:])])
        else:
            im = np.vstack([im, np.zeros((360, w, 3), np.uint8)])
        head = np.zeros((26, w, 3), np.uint8)
        cv2.putText(head, c["id"], (6, 18), 0, .5, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(np.vstack([head, im, np.zeros((0, w, 3), np.uint8)]))
        n = c["id"].partition("-")[2]           # `air` is one clip and has no number
        line = f'{c["id"]:10s} {f"(clip {int(n) - 1}) " if n else ""}{c["src"]}  enlarged {c["enlarged"]:.2f}x  light {c["gain"]:.2f}x' + (f'  most movement at {c["busy"]} s' if c.get("busy") else "")
        if hdr(c):
            warn.append(f'{c["id"]}: an HDR clip, its colours come out paler; film with HDR video switched off in the camera settings if you can')
        if c["role"] == "product":
            if not c.get("box"):
                todo = True
                line += "  NEEDS A BOX"
            else:
                line += f'  outline: {c["matte"]}' + ("  (moves: held still when type goes behind it)" if c["moving"] else "")
                if c.get("lost") is not None:
                    warn.append(f'{c["id"]}: the product turns; the outline follows it for {c["lost"]:.1f} s, then its edge light fades. For a later part of the clip list the same file again with its own "from" and "box"')
                if c["black"]:
                    warn.append(f'{c["id"]}: a dark product in a dark room: little more than its rim would show. The plan uses your lighter clips instead. Ask for one on a light ground if there is none')
                if c["wide"]:
                    warn.append(f'{c["id"]}: wider than an upright frame can show. ' + ("Whole views set it on a coloured ground, close ones use the footage" if c["mask"] else "It needs an outline to be shown whole: draw `outline` by hand, or use a photo with a transparent ground"))
                src = max(c["bx"][2] - c["bx"][0], c["bx"][3] - c["bx"][1]) / c["enlarged"]
                line += f"  sharp up to size {src * 2.2:.0f}"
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
    cutouts = [(c, cv2.imread(c["mask"], 0)) for c in clips if c.get("mask")]
    if cutouts:             # each product alone on grey, large: a bite in the outline is easy to miss on the grid
        big = []
        for c, m in cutouts:
            ys, xs = np.nonzero(m)
            a = m[..., None] / 255.
            im = (raw(c["dir"], 1) * a + 120 * (1 - a))[max(0, ys.min() - 20):ys.max() + 20, max(0, xs.min() - 20):xs.max() + 20]
            k = min(900 / im.shape[0], 900 / im.shape[1])
            im = cv2.resize(im.astype(np.uint8), None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
            im = np.pad(im, ((26, 900 - im.shape[0]), (0, 8), (0, 0)), constant_values=120)
            cv2.putText(im, c["id"], (6, 18), 0, .5, (255, 255, 255), 1, cv2.LINE_AA)
            big.append(im)
        f = os.path.join(sp["root"], "prep-outline.jpg")
        cv2.imwrite(f, np.hstack(big))
        print("look at", f, "(every edge smooth and complete? the edge light draws this line)")
    bare = [c["id"] for c in clips if c["role"] == "product" and c.get("box") and not c.get("mask")]
    if bare:
        print(f'no outline: {", ".join(bare)}. It works without; to have words behind it and an edge light, draw `outline` by hand: [[x, y], ...] in percent, 12 to 16 points')
    if todo:
        print('next: read each product\'s "box": [left, top, right, bottom] in percent off prep.jpg, add it to film.json, run prep again')
        sys.exit(1)
    if not any(c.get("mask") for c in clips):
        print("warning: no outline: type goes in front of the product, and the held-product scene becomes plain cuts")


def worker(*brief):
    """a worker's start: read the brief, and leave with the main program. When that is killed its workers would stay behind and keep their memory"""
    threading.Thread(target=lambda: (multiprocessing.parent_process().join(), os._exit(1)), daemon=True).start()
    setup(*brief)


@contextlib.contextmanager
def pool(n, *brief):
    """workers that share one brief. One that gets killed ends the job with a sentence; multiprocessing.Pool would wait for it forever"""
    from concurrent.futures import ProcessPoolExecutor
    from concurrent.futures.process import BrokenProcessPool
    P = ProcessPoolExecutor(n, initializer=worker, initargs=brief)
    try:
        yield P
    except BrokenProcessPool:
        die("a render worker was stopped. Unless another message stands above, the memory ran out: run the same command again with --workers 1")
    finally:
        P.shutdown(cancel_futures=True)


def workers():
    """a worker peaks near 0.7 GB: as many as fit in the memory that is free, or in all of it less what the system needs"""
    free = 14.5
    try:
        free = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2 ** 30 - 1.5
        with open("/proc/meminfo") as f:
            free = int(re.search(r"MemAvailable:\s+(\d+)", f.read())[1]) / 2 ** 20 - .8
    except (AttributeError, ValueError, OSError, TypeError):
        pass
    return max(1, min(os.cpu_count() or 2, int(free / .8), 12))


def sheet(ims, cols=8):
    ims = ims + [np.zeros_like(ims[0])] * (-len(ims) % cols)
    return np.vstack([np.hstack(ims[i:i + cols]) for i in range(0, len(ims), cols)])


def shot_times(segs):
    e = [s[0] for s in segs] + [END]
    return [round(min(a + (b - a) * .62, END - 1), 2) for a, b in zip(e, e[1:])] + [END - 1.4]


def check(f, final=False):
    """what a machine can see: 60 pictures a second in a final film, black frames, loudness"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip().strip(",")
    smooth = not final or r == "60/1"
    if final:
        print("PASS  60 pictures a second" if smooth else f"FAIL  {r} pictures a second: a film has 60")
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", f, "-vf", "blackdetect=d=0.1:pix_th=0.06", "-an", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
    black = [float(x) for x in re.findall(r"black_start:([\d.]+)", e)]
    black = [x for x in black if .4 < x < END - .7]
    print(("FAIL  black picture at " + ", ".join(map(str, black))) if black else "PASS  no black frames inside the film")
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-vf", "fps=1,scale=36:64", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    y = np.frombuffer(r, np.uint8).reshape(-1, 64 * 36).mean(1)
    a, z = int(S["film"]["at"]) + 1, min(int(END) - 2, len(y))
    low = [str(k) for k in range(a, z) if y[k] < min(50, .5 * np.median(y[a:z]))]
    if low:
        e = [g[0] for g in S.get("segs", [])]
        n = sorted({sum(x <= int(k) + .5 for x in e) for k in low}) if e else []
        print("WARN  much darker than the rest after the lift, at second " + ", ".join(low) + (f' (shot {", ".join(map(str, n))} of the list)' if n else "") + ": show another clip there, or aim at an edge that has light on it: `\"at\": [0.95, 0.08]`. `exposure` only helps when the clip itself is too dark")
    l = loudness(f)
    print(f'{"PASS" if -16 < l < -13 else "FAIL"}  loudness {l:.1f} LUFS')
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", f, "-vn", "-af", "silencedetect=n=-55dB:d=0.7", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
    hole = [float(t) for t in re.findall(r"silence_start: (-?[\d.]+)", e)]
    hole = [f"{max(0, t):.1f}" for t in hole if t < S["film"]["name"]]
    print(("FAIL  no sound from " + ", ".join(hole) + " s") if hole else "PASS  no hole in the sound")
    return smooth and not black and not hole and -16 < l < -13


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["prep", "list", "show", "plan", "stills", "draft", "final"])
    ap.add_argument("spec", nargs="?")
    ap.add_argument("more", nargs="*")
    ap.add_argument("--model")
    ap.add_argument("--length", type=float)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.cmd == "list":
        import cuts
        return cuts.catalogue(a.spec)
    if not a.spec:
        ap.error("which film.json?")
    for x in ("ffmpeg", "ffprobe"):
        if not shutil.which(x):
            die(f"{x} is not installed")
    brief = (a.spec, a.model, a.length, a.seed)
    sp, clips = read_spec(*brief)
    if a.cmd == "prep":
        return prep(sp, clips)
    readable(sp)
    S["mute"] = a.cmd == "show"
    setup((sp, clips))          # cuts the clips once, before the workers start
    brief = ((sp, clips), None, None, None, S.get("beat"))
    n = a.workers or workers()
    slug = re.sub(r"[^a-z0-9]+", "-", sp["brand"].lower()).strip("-") or "film"
    kind = (sp.get("cut_name") or sp["cut"].get("style", "cut")) if sp.get("cut") else sp["model"] + (f'-{sp["seed"]}' if sp.get("seed") else "")
    base = os.path.join(sp["root"], f"{slug}-{kind}-{END:g}s")
    dec = lambda b: cv2.imdecode(np.frombuffer(b, np.uint8), 1)
    if a.cmd == "plan":
        import cuts
        return cuts.written(a.out or os.path.join(sp["root"], "cut.json"))
    if a.cmd == "show":
        import cuts
        return cuts.show(a.more[0] if a.more else "lights", brief, n, a.out)
    if a.cmd in ("stills", "draft") and sp.get("cut"):
        import cuts
        cuts.advice(sp["cut"])
    if a.cmd == "stills":
        ts = [float(x) for x in a.more] or shot_times(S["segs"])
        with pool(n, *brief) as P:
            ims = [dec(x) for x in P.map(job, [(min(t, END - .1), 1, (270, 480) if len(ts) > 4 else (540, 960)) for t in ts])]
        out = a.out or base + "-stills.jpg"
        cv2.imwrite(out, sheet(ims, min(8, len(ims))))
        for k in range(0, len(ts), 8):
            print(f"row {k // 8 + 1}:", " ".join(f"{t:g}" for t in ts[k:k + 8]))
        return print("look at", out)
    fps, sub, size = (15, 1, (540, 960)) if a.cmd == "draft" else (FPS, 2, None)
    out = a.out or base + ("-draft.mp4" if a.cmd == "draft" else ".mp4")
    stem, ext = os.path.splitext(out)
    part, wav = stem + ".part" + (ext or ".mp4"), stem + ".part.wav"      # the film gets its name when it is whole and checked: a stopped run leaves an earlier one alone
    credit = mix(sp, wav)
    total = int(END * fps)
    rate = int(max(5000, 45 * 8000 / END))         # up to 70 s the file stays under the 50 MB a chat bot may send
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "mjpeg", "-framerate", str(fps), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
                           "-c:v", "libx264", "-crf", "23" if a.cmd == "draft" else "21", "-maxrate", f"{rate}k", "-bufsize", f"{2 * rate}k", "-preset",
                           "veryfast" if a.cmd == "draft" else "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "224k", "-shortest", "-movflags", "+faststart", part], stdin=subprocess.PIPE)
    t0 = said = time.time()
    first = 0
    try:
        with pool(n, *brief) as P:
            for i, x in enumerate(P.map(job, [(k / fps, sub, size) for k in range(total)], chunksize=2), 1):
                ff.stdin.write(x)
                now = time.time()
                first = first or now           # the start of the workers does not count
                if i == max(12, 3 * n) or i % (total // 10) == 0 or now - said > 60:
                    said = now
                    left = (now - first) / i * (total - i)
                    print(f"{i * 100 // total} %  {now - t0:.0f} s, about {left / 60:.0f} min to go" if left > 90 else f"{i * 100 // total} %  {now - t0:.0f} s, about {left:.0f} s to go", flush=True)
        ff.stdin.close()
        if ff.wait():
            die("ffmpeg failed while writing the film")
        ok = check(part, a.cmd == "final")
    except BaseException as e:
        ff.kill()
        ff.wait()
        if os.path.isfile(part):
            os.remove(part)
        if isinstance(e, BrokenPipeError):
            die("ffmpeg stopped while writing the film: is the disk full?")
        raise
    finally:
        os.remove(wav)
    if not ok:
        out = stem + "-failed" + (ext or ".mp4")
    try:
        os.replace(part, out)
    except PermissionError:
        die(f"the film is finished, but {out} is open in another program: close it and rename {part}")
    if credit:
        print("credit for the caption:", credit)
    if a.cmd == "final":
        d = os.path.join(sp["root"], "film-work")
        print(f"{d} may be deleted when the film is approved; it is made again when needed")
    print(f"{out}  {os.path.getsize(out) / 1e6:.0f} MB")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    import film         # run the importable copy, so that cuts.py and the workers share its state
    film.main()
