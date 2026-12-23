"""The free cut: a shot list (cut.json) becomes a film of any length.

Every name a cut may use stands in a table: MOVES, SPEEDS and SHOTS here, LIGHTS in lights.py, CUTS in joins.py, TYPE in lettering.py,
LOOKS and GROUNDS in looks.py. A name that is not in its table stops with a sentence. `film.py list` prints the tables, `film.py show`
draws them on your own product, and references/cuts.md explains how to write a cut.
"""
import functools
import re

import cv2
import numpy as np

import director
import film as F
from film import H, S, W, XF, YF, cl, eio, eo, lerp, prog, ss
from joins import CUTS, HEARD, free, soft
from lettering import LOOSE, MARKS, TYPE, drawn
from lights import LIGHTS, bar
from looks import GROUNDS, LOOKS, dark, ground, on


# --- camera and footage timing ---------------------------------------------------------------------------
MOVES = {
    "drift": (lambda d: lambda u: ss(cl(u / d)), "slow in, slow out"),
    "settle": (lambda d: lambda u: 1 - np.exp(-5 * u), "lands fast on the cut and comes to rest"),
    "rush": (lambda d: lambda u: .25 * cl(u / d) + .75 * cl(u / d) ** 3, "gathers speed into the next cut"),
    "surge": (lambda d: lambda u: .12 * cl(u / d) + .88 * eio(cl(u / d)), "waits, moves fast through the middle, waits"),
    "steady": (lambda d: lambda u: cl(u / d), "one even speed"),
    "swing": (lambda d: lambda u: 1 - np.exp(-4.2 * u) * np.cos(4.2 * u), "goes a little too far and comes back"),
    "pull": (None, "from close to whole in `land` seconds, then a slow drift: the ending"),
    "late": (lambda d: lambda u: ss(prog(u, .42 * d, .52 * d)), "stands still for the first half, then goes"),
    "step": (lambda d: lambda u: .5 * eio(cl(u / (.42 * d))) + .5 * eio(prog(u, .54 * d, .42 * d)), "two decided steps with a rest between them"),
    "breathe": (lambda d: lambda u: float(np.sin(np.pi * cl(u / d)) ** 2), "goes there and comes back: in and out in one breath"),
    "brake": (lambda d: lambda u: 1.2308 * cl(u / (.8 * d)) - 1.641 * max(0., cl(u / (.8 * d)) - .625) ** 2, "one even speed, a soft stop, and a moment of standing still"),
    "lean": (lambda d: lambda u: ss(cl(u / d)) - .55 * float(np.sin(np.pi * cl(u / d))) * (1 - cl(u / d)) ** 3, "draws back a little before it goes"),
}
SPEEDS = {
    "slow": (lambda d: lambda u: .45 * u, "about half speed (0.45, a material 0.5)"),
    "normal": (lambda d: lambda u: .85 * u, "nearly real time (0.85, a material 0.9)"),
    "fast": (lambda d: lambda u: 1.8 * u, "nearly double (1.8)"),
    "ramp-down": (lambda d: lambda u: .4 * u + 1.9 * (1 - np.exp(-3.2 * u)) / 3.2 * 1.0, "enters fast, falls into slow motion"),
    "ramp-up": (lambda d: lambda u: .4 * u + 1.9 * u * cl(u / d) ** 2, "slow motion that breaks into full speed"),
    "hold": (lambda d: lambda u: 0. * u, "the picture stands still, only light and camera move"),
    "reverse": (lambda d: lambda u: .85 * (d - u), "the clip runs backwards and ends where `from` is: a drop that rises, a cap that opens"),
    "dip": (lambda d: lambda u: 1.1 * u + .75 * d * float(np.sin(2 * np.pi * u / d)) / (2 * np.pi), "fast, slow in the middle, fast again"),
    "wake": (lambda d: lambda u: .85 * (.35 * d * (prog(u, .3 * d, .35 * d) ** 3 - prog(u, .3 * d, .35 * d) ** 4 / 2) + max(0., u - .65 * d)), "a still picture that comes alive"),
}
POINTS = {"top": (.5, .2), "shoulder": (.4, .3), "corner": (.64, .3), "heart": (.5, .5), "left": (.34, .55), "right": (.66, .55), "low": (.5, .7), "base": (.5, .85),
          "cap": (.5, .04), "tip": (.94, .06), "edge": (.97, .45), "foot": (.5, .97)}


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
    if "$" in v[1:] or " " in v:            # several in one text: "$note1 / $note2"
        v = re.sub(r"\$(brand|word|line|date|kind|(note|label)\d)\b", lambda m: words(m[0]), v)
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
        z = z or MARKS[kind]
        return False, lambda t, y=None: drawn(kind, z, cx, own_y or 960, t, a, b)
    txt = words(x.get("text", "$word"))
    small = x.get("face") == "label"
    if not txt.strip():
        return behind, lambda t, y=None: np.zeros((H, W), np.float32)
    if kind == "label":
        z = z or 38
    elif kind not in LOOSE:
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
    lab = lambda v: cv2.cvtColor(np.float32(np.clip(v, 0, 1) ** (1 / 2.2)).reshape(1, 1, 3), cv2.COLOR_BGR2LAB)[0, 0]

    def clash(c):
        """the grounds a coloured product would sink into: the same hue, about as light"""
        x0, y0, x1, y1 = [int(max(0, v)) for v in c["bx"]]
        im = F.frame(c, 0)[y0:y1 + 1, x0:x1 + 1].reshape(-1, 3)
        on = F.mask(c["mask"])[y0:y1 + 1, x0:x1 + 1].reshape(-1) > .5 if c["mask"] else np.ones(len(im), bool)
        p = lab(np.median(im[on] if on.any() else im, 0))
        far = lambda q: abs((np.degrees(np.arctan2(p[2], p[1]) - np.arctan2(q[2], q[1])) + 180) % 360 - 180)
        return [k for k in [*GROUNDS, "accent"] for q in [lab(ground(k))] if min(np.hypot(*p[1:]), np.hypot(*q[1:])) > 25 and far(q) < 28 and abs(p[0] - q[0]) < 35]
    out = dict(product=[], names=dict(lead=seat(F.behind(0)), wide=seat(F.wide()), near=seat(F.near(0))),
               texture=[dict(src=c["src"], zoom=c.get("zoom", 1.), enlarged=c.get("zoom", 1.) * c["enlarged"] * max(W / c["w"], H / c["h"]), focus=[v / 100 for v in c.get("focus", [50, 50])], moment=c.get("moment"), spot=spot(c), long=c["n"] / c["fps"], after=c.get("after")) for c in S["tex"]])
    for c in S["prod"]:
        x0, y0, x1, y1 = c["bx"]
        dim = [k for k, p in POINTS.items() if F.murky(c, p)]
        own = c["small"][int(y0 / 8):int(y1 / 8) + 1, int(x0 / 8):int(x1 / 8) + 1]
        out["product"].append(dict(clash=clash(c), own=float(np.median(own)), src=c["src"], moment=c.get("moment"), long=c["n"] / c["fps"], after=c.get("after"), wide=c["wide"], black=c["black"], dim=dim, px=float(max(x1 - x0, y1 - y0) / c["enlarged"]), tall=float(y1 - y0), stand=bool(c.get("stand")), held=bool(c["mask"]) and c["top"] < y0 - .05 * (y1 - y0), mask=bool(c["mask"])))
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
    rest = [x for x in s["type"] if x.get("y") != "auto"]          # the other words are part of the picture
    best = calm(over(f, {**s, "type": rest}, dur, t0) if 0 < len(rest) < len(s["type"]) else f, dur, t0)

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
        return calm(part({**s, "type": [x for x in s["type"] if x.get("y") != "auto"]}, dur, t0), dur, t0)          # the other words are part of the picture
    return lambda: None


def material(s, dur, t0):
    z = s.get("zoom", [1.05, 1.2])
    lit = LIGHTS[s["light"]][0](side(s)) if "light" in s else None
    lv = {} if s.get("level", "full") == "full" else F.LOW
    v = s.get("speed", "normal")
    clock = (lambda u: .4 * u + .55 * u * cl(u / dur) ** 2) if v == "ramp-up" else SPEEDS[v][0](dur) if v not in ("slow", "normal", "fast") or int(s.get("clip", 0)) >= len(S["tex"]) else None       # a pour at six times its speed is a flicker: up to double here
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


# the product by itself, cut out of its set: the pieces that the shots below are made of
def solo(s):
    """the clip asked for if its product can leave its set, else the first that can, else None"""
    c, ok = pick(s.get("clip", "lead")), [c for c in S["matted"] if not c.get("stand")]
    return c if c["mask"] and not c.get("stand") else ok[0] if ok else None


plain = lambda s: {"light": "halo", **{k: v for k, v in s.items() if k in _prod | {"type"}}}          # no outline to cut along: the product in its own set


def lamps(s, dur, name="clean", broad=1.):
    lit = LIGHTS[s.get("light", name)][0](side(s))

    def f(u):
        q = lit(ss(cl(u / dur)), u)
        return q, F.light(q["amb"], *[(x, a, w * broad, *i) for x, a, w, *i in q["beams"]], pool=q["pool"], tint=q["tint"], room=q["room"], gobo=q["gobo"])
    return f


def source(s, dur):
    """the picture of a clip at a moment of the shot; a moving clip holds still where its outline fits"""
    ck = SPEEDS[s.get("speed", "normal")][0](dur)
    return lambda c, u: F.frame(c, 0 if c["moving"] else s.get("from", 0.) + ck(u))


def wall(g, L, foot):
    """a seamless backdrop that turns into a floor at `foot`"""
    y = YF[:, :1] - foot
    return np.float32(g * (.74 + .26 * np.exp(-((y + 260) / 620) ** 2) - .30 * bar(y - 30, 60) * np.exp(-np.maximum(0, y) / 900))[..., None]) * (.45 + .62 * np.minimum(L, 1.3))


def paper(g):
    """a flat ground with a breath of light on it, never one dead colour"""
    return np.repeat(np.float32(g * (.80 + .28 * np.exp(-((YF[:, :1] - 800) / 900) ** 2))[..., None]), W, 1)


def seat(c, k, x, y, deg=0., fy=.5):
    """the camera that puts the middle of the product (fy: 0 its top, 1 its foot) at x, y, turned by `deg`"""
    x0, y0, x1, y1 = c["bx"]
    a, px, py = np.radians(deg), (x0 + x1) / 2, lerp(y0, y1, fy)
    p, q = k * np.cos(a), k * np.sin(a)
    return np.float32([[p, -q, x - p * px + q * py], [q, p, y - q * px - p * py]])


def stand(im, x, y, w, d, k=1., off=1.):
    """the shadow under a product w px wide: a hard line where it touches the floor and a wide soft one. k: how dark, off: more than 1 when it hovers"""
    a, b = int(max(0, y - 170)), int(min(H, y + 180))
    if b > a:
        X, Y = XF[:1] - x, YF[a:b, :1] - y - 4
        im[a:b] *= np.float32(1 - k * (.5 * np.exp(-(X / (w * .52)) ** 2 - (Y / (15 * off)) ** 2) + .28 * np.exp(-((X - 14 * d) / (w * .62)) ** 2 - (Y / 60) ** 2)))[..., None]


def put(im, c, M, q, L, src, own=1.):
    """the cut-out product laid into a picture, in the light of that picture"""
    x0, y0, x1, y1 = c["bx"]
    p = M[:, :2] @ np.float32([[x0, x1, x0, x1], [y0, y0, y1, y1]]) + M[:, 2:]
    pad = .06 * float(np.ptp(p, 1).max()) + 4
    a, b, e, f = int(max(0, p[0].min() - pad)), int(min(W, p[0].max() + pad)), int(max(0, p[1].min() - pad)), int(min(H, p[1].max() + pad))
    if b - a < 2 or f - e < 2:
        return
    N, box = np.float32(M - np.float32([[0, 0, a], [0, 0, e]])), np.s_[e:f, a:b]
    m = cv2.warpAffine(F.mask(c["mask"]), N, (b - a, f - e), flags=cv2.INTER_LINEAR)[..., None]
    P = cv2.warpAffine(src, N, (b - a, f - e), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE) * L[box] * np.float32(q["own"] * own)
    if q["lamps"]:
        P = P + sum(F.contour(c, M, *l) for l in q["lamps"])[box][..., None] * F.RIM * np.float32(.5 * own)
    im[box] = im[box] * (1 - m) + P * m


def cast(c, M, s):
    """the product's shape as a shadow, s px soft"""
    m = cv2.warpAffine(F.mask(c["mask"]), np.float32(M * .25), (W // 4, H // 4), flags=cv2.INTER_LINEAR)
    return cv2.resize(cv2.GaussianBlur(m, (0, 0), s / 4), (W, H), interpolation=cv2.INTER_LINEAR)


def lettered(f, s, dur, t0, g):
    """words over a shot on a coloured ground: ink on a light one"""
    if dark(g):
        return over(f, s, dur, t0)
    back, front = letters(s, dur, t0)
    return (lambda t, u: on(f(t, u), F.mx(back(t, 900) if back else None, front(t) if front else None), g)) if back or front else f


def tile(out, im, x, y, w, h, deg=0., k=1., shade=0., far=1.):
    """a picture laid into `out` as a print: its middle at x, y, turned by `deg`, k its opacity, shade its shadow, far how high it still is over the paper"""
    a = np.radians(deg)
    n, e, g = np.cos(a), np.sin(a), 90 if shade else 0
    bw, bh = abs(n) * w / 2 + abs(e) * h / 2 + 3, abs(e) * w / 2 + abs(n) * h / 2 + 3
    x0, x1, y0, y1 = int(max(0, x - bw - g)), int(min(W, x + bw + g)), int(max(0, y - bh - g)), int(min(H, y + bh + g * 1.6))
    if x1 - x0 < 2 or y1 - y0 < 2 or k <= 0:
        return
    box = np.s_[y0:y1, x0:x1]
    X, Y = XF[box] - np.float32(x), YF[box] - np.float32(y)
    if shade:          # soft, so every fourth pixel is enough
        u, v, z = X[::4, ::4], Y[::4, ::4] - 16 - 26 * far, 9 + 20 * far
        dim = np.float32(1 - shade * k * bar(w / 2 - 6 - np.abs(u * n + v * e), z) * bar(h / 2 - 6 - np.abs(v * n - u * e), z))
        out[box] *= cv2.warpAffine(dim, np.float32([[4, 0, 0], [0, 4, 0]]), (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[..., None]
    sc = max(w / W, h / H)
    cx, cy = W / 2, min(max(950, h / sc / 2), H - h / sc / 2)
    if sc < .55:          # halved first, or fine lines shimmer
        im, sc, cx, cy = cv2.resize(im, (W // 2, H // 2), interpolation=cv2.INTER_AREA), sc * 2, cx / 2, cy / 2
    M = np.float32([[sc * n, -sc * e, x - x0 - sc * (n * cx - e * cy)], [sc * e, sc * n, y - y0 - sc * (e * cx + n * cy)]])
    P = cv2.warpAffine(im, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    m = np.float32(np.clip(w / 2 - np.abs(X * n + Y * e) + .5, 0, 1) * np.clip(h / 2 - np.abs(Y * n - X * e) + .5, 0, 1) * k)[..., None]
    out[box] = out[box] * (1 - m) + P * m


PRINTS = [(315, 560, 540, 700, -3.2), (800, 1360, 520, 680, 2.6), (800, 500, 460, 610, 3.4), (300, 1400, 480, 640, -2.2)]          # middle x, y, width, height, degrees


def collage(s, dur, t0):
    """prints laid down one after another, the last one large in the middle"""
    ps = parts(s, (3, 4, 5), dur, t0)
    g, step = ground(s.get("ground", "bone")), s.get("step", .375)
    at = PRINTS[:len(ps) - 1] + [(550, 965, 660, 880, -.8)]
    S["cues"] += [(t0 + i * step, "land") for i in range(1, len(ps)) if i * step < dur]

    def f(t, u):
        out = paper(g)
        for i, (h, (x, y, w, v, a)) in enumerate(zip(ps, at)):
            q = u - i * step + (.1 if i else .5)          # the first one is just coming to rest: the shot never starts on an empty ground
            if q > 0:
                p = eo(cl(q / .6))
                k = (1 + (.035 + .012 * i) * u / dur) * (1 + .10 * (1 - p))          # the upper ones come a little nearer: depth
                tile(out, h(t, u), 540 + (x - 540) * k, 960 + (y - 960) * k + 50 * (1 - p), w * k, v * k, a + (1 - p) * (3 if i % 2 else -3), ss(cl(q / .09)), .5, 1.2 - p)
        return out
    return lettered(f, s, dur, t0, g)


def floating(s, dur, t0):
    """the cut-out product hangs a little tilted in the air, its shadow breathing on the floor"""
    c = solo(s)
    if not c:
        return product(plain(s), dur, t0)
    g, lamp, src, d = ground(s.get("ground", "bone")), lamps(s, dur), source(s, dur), side(s)
    mv, (T0, T1), floor = MOVES[s.get("move", "drift")][0](dur), s.get("size", [720, 780]), 1500
    x0, y0, x1, y1 = c["bx"]
    fits = min(1, 860 / (free(c, max(T0, T1)) * max(y1 - y0, np.hypot(x1 - x0, .3 * (y1 - y0)))))
    back, front = letters(s, dur, t0)

    def f(t, u):
        q, L = lamp(u)
        k = free(c, lerp(T0, T1, mv(u))) * fits
        y, half = s.get("y", 900) + 26 * np.sin(1.9 * u + .4) + 150 * np.exp(-2.6 * u), k * (y1 - y0) / 2
        im, off = wall(g, L, floor), max(0, floor - y - half) / 300
        stand(im, 540 + 20 * d, floor + 14, k * (x1 - x0) * (.82 + .14 * off), d, 1 / (1 + .45 * off), 1.3 + off)
        if back:
            im = on(im, back(t, y - half + 30), g, .8)
        put(im, c, seat(c, k, 540, y, d * (7.5 + 2.6 * np.sin(1.35 * u + .8))), q, L, src(c, u))
        return on(im, front(t), g) if front else im
    return f


def lineup(s, dur, t0):
    """one product becomes a row: the others step out from behind it, a pair on each beat"""
    cs = [solo(p) for p in s.get("parts") or [s] * 5]
    if not cs[0]:
        return product(plain(s), dur, t0)
    g, lamp, src, step, d = ground(s.get("ground", "bone")), lamps(s, dur), source(s, dur), s.get("step", .5), side(s)
    (T0, T1), foot = s.get("size", [700, 660]), s.get("y", 1260)
    ks = [free(c, 1) for c in cs]
    ws, hs = [k * (c["bx"][2] - c["bx"][0]) for k, c in zip(ks, cs)], [k * (c["bx"][3] - c["bx"][1]) for k, c in zip(ks, cs)]
    w, h = max(ws), max(hs)
    flat = w > 1.35 * h          # shoes and cars stand one over the other
    fits = min(1, (820 if flat else 350 if len(cs) < 4 else 300) / (max(T0, T1) * w))
    back, front = letters(s, dur, t0)
    S["cues"] += [(t0 + i * step, "land") for i in range(1, len(cs) // 2 + 1) if i * step < dur]

    def f(t, u):
        q, L = lamp(u)
        T = lerp(T0, T1, ss(cl(u / dur))) * fits
        im = wall(g, L, 2300 if flat else foot)
        if back:
            im = on(im, back(t, foot - T * h + 12), g, .8)
        pics = {id(c): src(c, u) for c in cs}
        for i in reversed(range(len(cs))):
            n = (i + 1) // 2          # how many places from the middle, and how far back
            p = eo(prog(u, n * step - .1, .8)) if i else 1
            if p > 0:
                z, o = T * .9 ** n, (d if i % 2 else -d) * p
                x, y = (540, foot - 290 + o * n * T * h * 1.12 + z * hs[i] / 2) if flat else (540 + o * min((0, 1, 1.78)[n] * T * w, (0, 404, 690)[n]), foot - 30 * n * p)
                stand(im, x, y, z * ws[i], d)
                put(im, cs[i], seat(cs[i], z * ks[i], x, y, 0, 1), q, L, pics[id(cs[i])], 1 - .2 * n * p)
        return on(im, front(t), g) if front else im
    return f


def shadow(s, dur, t0):
    """not the product yet: only its shadow, long and soft, on a coloured wall"""
    c = solo(s)
    if not c:
        c = pick(s.get("clip", 0))
        return product({**plain(s), "light": "strip" if not c["mask"] or c["top"] < c["bx"][1] else "silhouette"}, dur, t0)          # an outline of light does not follow a hand
    g, lamp, d = ground(s.get("ground", "clay")), lamps(s, dur, "sweep", 1.7), side(s)
    mv, (T0, T1) = MOVES[s.get("move", "drift")][0](dur), s.get("size", [1150, 1250])
    x0, y0, x1, y1 = c["bx"]
    most = min(780 / (x1 - x0), 1280 / (y1 - y0))
    y = s.get("y") or (1980 if 1.18 * min(free(c, T0), most) * (y1 - y0) > 760 else 1400)          # a tall one grows out of the lower edge of the frame, a flat one lies on the wall
    far = np.float32(np.clip((y - YF[:, :1]) / 1400, 0, 1))

    def f(t, u):
        q, L = lamp(u)
        p = mv(u)
        k, lean = min(free(c, lerp(T0, T1, p)), most), d * lerp(.50, .12, p)          # the lamp climbs: the shadow stands up
        M = np.float32([[k, -lean * k * 1.18, 0], [0, k * 1.18, 0]])
        M[:, 2] = np.float32([540 - d * min(lerp(230, 70, p), max(0, 520 - k * (x1 - x0) / 2)), y]) - M[:, :2] @ np.float32([(x0 + x1) / 2, y1])
        sh = (cast(c, M, 10) * (1 - far) + cast(c, M, 40) * far)[..., None]          # sharp where it starts, soft where it ends
        return g * (L * (1 - .86 * sh) + .05)
    return over(f, s, dur, t0)


def plinth(s, dur, t0):
    """the cut-out product rises into the picture on a round plinth"""
    c = solo(s)
    if not c:
        return product(plain(s), dur, t0)
    g, lamp, src, d = ground(s.get("ground", "bone")), lamps(s, dur), source(s, dur), side(s)
    (T0, T1), low = s.get("size", [640, 670]), s.get("y", 1330)
    x0, y0, x1, y1 = c["bx"]
    back, front = letters(s, dur, t0)

    def f(t, u):
        q, L = lamp(u)
        k = min(free(c, lerp(T0, T1, ss(cl(u / dur)))), 760 / (x1 - x0))
        w, y = k * (x1 - x0), low + 620 * (1 - eo(cl((u + .2) / 1.5)))
        rx = min(470, max(300, w * .66))
        ry = rx * .13
        im, X, Y = wall(g, L, 1700), (XF[:1] - 540) / rx, YF[:, :1] - y
        if back:
            im = on(im, back(t, y - k * (y1 - y0) + 12), g, .8)
        im *= np.float32(1 - .30 * bar(1.1 - np.abs(X - .12 * d), .08) * bar(Y + 10, 40))[..., None]          # its shadow on the wall
        a, b, e = int(540 - rx - 2), int(540 + rx + 2), int(max(0, min(H, y - ry - 2)))
        box = np.s_[e:, a:b]
        X, Y, own = X[:, a:b], Y[e:], (.45 + .62 * np.minimum(L[box], 1.3)) * g
        body, top = np.clip(Y + .5, 0, 1) * np.clip((1 - np.abs(X)) * rx + .5, 0, 1), np.clip((1 - np.sqrt(X * X + (Y / ry) ** 2)) * ry + .5, 0, 1)
        turn = (.46 + .52 * np.exp(-((X + .42 * d) / .55) ** 2) - .14 * bar(X * d - .72, .10)) * (1 - .25 * np.clip(Y / 700, 0, 1))          # light goes round it
        lid = 1.12 - .55 * np.exp(-(X * rx / (w * .52)) ** 2 - ((Y - 6) / 11) ** 2) - .30 * np.exp(-((X * rx - 40 * d) / (w * .7)) ** 2 - ((Y - 8) / 26) ** 2)
        im[box] = im[box] * np.float32((1 - body) * (1 - top))[..., None] + own * np.float32(turn * body * (1 - top) + lid * top)[..., None]
        put(im, c, seat(c, k, 540, y + 8, 0, 1), q, L, src(c, u))
        return on(im, front(t), g) if front else im
    return f


def seen(s, dur, t0, size):
    """the product and where the camera put it: f(t, u) -> (picture, M). In its own set, or on a ground when one is asked for or its set cannot show it whole"""
    c, x, got = pick(s.get("clip", "lead")), solo(s), {}
    (T0, T1), y, mv, src = s.get("size", size), s.get("y", 1000), MOVES[s.get("move", "drift")][0](dur), source(s, dur)
    if x and ("ground" in s or c["wide"]):
        g, lamp = ground(s.get("ground", "bone")), lamps(s, dur)
        x0, y0, x1, y1 = x["bx"]

        def f(t, u):
            q, L = lamp(u)
            k = min(free(x, lerp(T0, T1, mv(u))), 900 / (x1 - x0))
            foot, M = y + k * (y1 - y0) / 2, seat(x, k, 540, y)
            im = wall(g, L, foot)
            stand(im, 540, foot, k * (x1 - x0), side(s))
            put(im, x, M, q, L, src(x, u))
            return im, M
        return x, g, f

    def see(t, M):
        got["M"] = M
        return np.zeros((H, W), np.float32)
    f = F.prod(c, T0, T1, dur, at=(.5, .5), y=y, ts=s.get("from", 0.), clock=SPEEDS[s.get("speed", "normal")][0](dur), lit=LIGHTS[s.get("light", "sun")][0](side(s)), front=see, ease=mv)
    return c, None, lambda t, u: (f(t, u), got["M"])


def along(c, g, t, x, y):
    """a place on the product (0 to 1 in its box, as the clip begins), carried along to second t when the footage moves"""
    x0, y0, x1, y1 = c["bx"]
    P = np.float32([lerp(x0, x1, x), lerp(y0, y1, y)])
    if c["track"] is None or g is not None:
        return P
    i = F.index(c, t)
    j = min(int(i), len(c["track"]) - 2)
    A = lerp(c["track"][j], c["track"][j + 1], i - j).reshape(2, 3)
    return np.float32(A[:, :2] @ P + A[:, 2])


def arch(s, dur, t0):
    """a picture seen through an opening in a coloured wall; `open`: seconds in which the opening grows to the full screen"""
    inner = part({k: v for k, v in s.get("picture", {}).items() if k != "type"}, dur, t0)
    g, op, form, d = ground(s.get("ground", "clay")), s.get("open"), s.get("form", "arch"), side(s)
    r, ya, yb, near = {"arch": (350, 790, 1440, .8), "circle": (430, 930, 930, .8), "pill": (330, 690, 1250, .72)}[form]
    back, front = letters(s, dur, t0)

    def hole(X, Y, a, b, R):
        """px outside the opening, less than zero inside"""
        z = np.sqrt(X * X + (np.maximum(a - Y, 0) + (0 if form == "arch" else np.maximum(Y - b, 0))) ** 2) - R
        return np.maximum(z, Y - b) if form == "arch" else z

    def f(t, u):
        im, k = inner(t, u), eio(cl(u / op)) if op else 0
        if k >= 1:
            return im
        z = lerp(near, 1, k)
        a, b, R = lerp(ya, 960, k), lerp(yb, 2300 if form == "arch" else 960, k), lerp(r, 1150, k)
        x0, x1, y0, y1 = int(max(0, 538 - R)), int(min(W, 542 + R)), int(max(0, a - R - 2)), int(min(H, b + 2 + (0 if form == "arch" else R)))
        im = cv2.warpAffine(np.float32(im), np.float32([[z, 0, 540 * (1 - z) - x0], [0, z, 950 * (1 - z) - y0]]), (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        X, Y, box = XF[y0:y1, x0:x1] - 540, YF[y0:y1, x0:x1], np.s_[y0:y1, x0:x1]
        A, e = np.clip(.5 - hole(X, Y, a, b, R), 0, 1)[..., None], hole(X - 9 * d, Y - 13, a, b, R)
        face = np.clip(e + .5, 0, 1)[..., None] * np.float32(1 - k)          # the wall is thick: its inner face on the side of the light, and the shadow it throws on the picture
        im = im * np.float32(1 - .6 * (1 - k) * bar(e + 34, 18))[..., None] * (1 - face) + g * .34 * face
        out = g * np.float32(.80 + .30 * np.exp(-((XF[:1] + d * 320 - 540) / 800) ** 2) * np.exp(-((YF[:, :1] - 500) / 1000) ** 2))[..., None]
        if back or front:
            out = on(out, F.mx(back(t, ya - r - 50) if back else None, front(t) if front else None) * (1 - k), g)
        out[box] = out[box] * (1 - A) + im * A
        return out
    return f


def slot(s, dur, t0):
    """a narrow band in a coloured wall travels over a picture, then opens to the whole of it"""
    inner = part({k: v for k, v in s.get("picture", {}).items() if k != "type"}, dur, t0)
    g, op, up = ground(s.get("ground", "accent-dark")), min(s.get("open") or .8, .8 * dur), s.get("way", "rows") == "columns"
    v, long, mid = (XF[:1], W, 540) if up else (YF[:, :1], H, s.get("y", 960))
    go = max(.1, dur - op - .25)          # whole for a moment before the next cut

    def f(t, u):
        k = eio(prog(u, go, op))
        n, o = lerp((80 if up else 130) * eo(cl((u + .3) / .7)), long, k), mid - (1 - ss(cl(u / go))) * (190 if up else 280)
        A = np.float32(np.clip(n - np.abs(v - o) + .5, 0, 1))[..., None]
        edge = np.float32(1 - .5 * (1 - k) * (1 - bar(v - o + n - 26, 13)))[..., None]          # the wall is thick: it throws a shadow into the slot
        return paper(g) * (1 - A) + inner(t, u) * edge * A
    return lettered(f, s, dur, t0, g)


def compare(s, dur, t0):
    """one framing in two states: a hairline passes over it, rests in the middle, and goes on"""
    a, b = parts(s, (2,), dur, t0)
    v, n = (YF[:, :1, None], H) if s.get("way") == "rows" else (XF[:1, :, None], W)
    cut = (lambda i, j: np.s_[i:j]) if n == H else lambda i, j: np.s_[:, i:j]

    def f(t, u):
        x = n * (1.01 - .5 * eio(cl(u / (.4 * dur))) - .03 * u / dur - .5 * eio(prog(u, .62 * dur, .36 * dur)))
        old, out, i, j = a(t, u), b(t, u).copy(), int(min(n, max(0, x - 3))), int(min(n, max(0, x + 5)))
        out[cut(0, i)] = old[cut(0, i)]
        if j > i:          # the line itself, finer than a pixel
            q = cut(i, j)
            m, l = np.clip(x - v[q] + .5, 0, 1), np.clip(1.6 - np.abs(v[q] - x), 0, 1) * .8
            out[q] = (old[q] * m + out[q] * (1 - m)) * (1 - l) + F.INK * l
        return out
    return over(f, s, dur, t0)


def contact(s, dur, t0):
    """a contact sheet: a pen goes round the middle frame, the first part, and the camera dives into it"""
    ps = parts(s, (3, 4), dur, t0)
    g, d, pen = ground(s.get("ground", "paper")), side(s), ground(S["spec"].get("accent") or "#D8362A")
    w, h, dx, dy, sheet = 318, 565, 332, 639, []
    a = np.linspace(0, 1, 260)
    th, sq = 2 * np.pi * 1.06 * a - 2.2, lambda v: np.sign(v) * np.abs(v) ** .42
    loop = np.stack([sq(np.cos(th)) * (w / 2 + 20 + 9 * np.sin(2.3 * th + 1) + 14 * a), sq(np.sin(th)) * (h / 2 + 20 + 8 * np.sin(1.7 * th) + 12 * a)], 1)          # drawn by a hand

    def laid():
        """the sheet as it was printed, three moments of each part. It holds still, so it is drawn once"""
        if not sheet:
            big = np.zeros((2 * H, W + 400, 3), np.float32) + g
            ims = [[cv2.resize(np.float32(p(t0 + dur * q, dur * q)), (w, h), interpolation=cv2.INTER_AREA) for q in (.1, .5, .9)] for p in ps]
            for r in range(5):
                y = H + (r - 2) * dy - h // 2
                big[max(0, y - 28):y + h + 28] = (.012, .012, .013)
                for k in range(5):
                    x = 740 + (k - 2) * dx - w // 2
                    u, v = max(0, -x), min(w, W + 400 - x)
                    big[y:y + h, x + u:x + v] = ims[(r - 2) % len(ps)][(k + 1) % 3][:, u:v]
            sheet.append(big)
        return sheet[0]

    def f(t, u):
        p, live = eio(prog(u, .5 * dur, .32 * dur)), ps[0](t, u)
        if p >= 1:
            sheet.clear()          # 65 MB nobody looks at again
            return live
        z, r = (W / w) ** p * (1 + .05 * u / dur * (1 - p)), np.radians(-3.2 * d * (1 - p))
        n, e, x, y = z * np.cos(r), z * np.sin(r), lerp(540 + 30 * d * (1 - u / dur), 540, p), lerp(950, 960, p)
        out = cv2.warpAffine(laid(), np.float32([[n, -e, x - n * 740 + e * H], [e, n, y - e * 740 - n * H]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        tile(out, live, x, y, w * z, h * z, np.degrees(r))
        i = int(eio(prog(u, .1 * dur, .3 * dur)) * len(loop))
        if i > 1:
            c = np.zeros((H, W), np.uint8)
            cv2.polylines(c, [((loop[:i] @ np.float32([[n, e], [-e, n]]) + (x, y)) * 16).round().astype(np.int32)], False, 255, int(round(7 * z)), cv2.LINE_AA, 4)
            k = (c.astype(np.float32) * (.92 / 255 * (1 - p)))[..., None]
            out = out * (1 - k) + pen * k
        return out
    return lettered(f, s, dur, t0, g)


def loupe(s, dur, t0):
    """the product whole, and a round glass that travels over it and shows twice the detail"""
    c, g, base = seen(s, dur, t0, (880, 840))
    (ax, ay), (bx, by) = ends(s.get("at", ["shoulder", "low"]))
    R, ck = 205, SPEEDS[s.get("speed", "normal")][0](dur)
    back, front = letters(s, dur, t0)

    def f(t, u):
        im, M = base(t, u)
        p = ss(cl((u / dur - .1) / .85))
        now = 0 if c["moving"] and g is not None else s.get("from", 0.) + ck(u)
        P = along(c, g, now, lerp(ax, bx, p), lerp(ay, by, p))
        x, y = [float(v) for v in M[:, :2] @ P + M[:, 2]]
        r, a, b, e, h = R * eo(cl((u + .1) / .55)), int(max(0, x - R - 70)), int(min(W, x + R + 70)), int(max(0, y - R - 70)), int(min(H, y + R + 110))
        if b - a > 8 and h - e > 8:
            box, src = np.s_[e:h, a:b], F.frame(c, now)
            X, Y = XF[box] - np.float32(x), YF[box] - np.float32(y)
            look = lambda z, src=src: cv2.warpAffine(src, np.float32(np.c_[M[:, :2] * z, np.float32([x - a, y - e]) - M[:, :2] @ P * z]), (b - a, h - e), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            lit = np.clip(F.blur(im[box].mean(2), 60) / (F.blur(look(1).mean(2), 60) + .02), .05, 1.6)[..., None]          # as much light as lies on the product there
            big, D = look(2) * lit, np.sqrt(X * X + Y * Y)
            if g is not None:          # cut out: past the edge of the product the glass shows the ground
                A = np.clip(look(2, F.mask(c["mask"])), 0, 1)[..., None]
                big = big * A + g * .9 * (1 - A)
            m, rim = np.clip(r - D + .5, 0, 1)[..., None], np.clip(1.7 - np.abs(D - r), 0, 1)[..., None] * .85
            under = im[box] * np.float32(1 - .55 * bar(r + 6 - np.sqrt(X * X + (Y - 30) ** 2), 20))[..., None]
            im[box] = (under * (1 - m) + big * m) * (1 - rim) + F.INK * rim
        if back or front:
            w = F.mx(back(t, 500) if back else None, front(t) if front else None)
            im = F.typ(im, w) if g is None else on(im, w, g)
        return im
    return f


def callouts(s, dur, t0):
    """thin lines draw themselves from places on the product to small words over and under it"""
    x0, y0, x1, y1 = pick(s.get("clip", 0))["bx"]
    c, g, base = seen(s, dur, t0, (530, 500) if y1 - y0 > 1.6 * (x1 - x0) else (660, 620))          # a tall one smaller: two words stand under it
    marks = s.get("marks") or [{"at": p, "text": f"$note{i + 1}"} for i, p in enumerate((["top", [.82, .58], [.2, .74]])[:len(S["spec"]["notes"])])]
    x0, y0, x1, y1 = c["bx"]
    ms = [(*ends(m["at"])[0], words(m["text"]).upper()) for m in marks]
    level = [sum((b < .5) == (y < .5) for _, b, _ in ms[:i]) for i, (_, y, _) in enumerate(ms)]          # each word on a height of its own
    ups, ck = sum(y < .5 for _, y, _ in ms), SPEEDS[s.get("speed", "normal")][0](dur)
    back, front = letters(s, dur, t0)
    at = lambda *v: tuple(int(x * 16) for x in v)

    def f(t, u):
        im, M = base(t, u)
        z, L = np.zeros((H, W), np.uint8), [back(t, 500) if back else None, front(t) if front else None]
        pts = [[float(v) for v in M[:, :2] @ along(c, g, s.get("from", 0.) + ck(u), fx, fy) + M[:, 2]] for fx, fy, _ in ms]
        top = min([max(M[1, 1] * min(y0, c.get("top", y0)) + M[1, 2] - 110, 360 + 120 * (ups - 1))] + [y - 90 for (_, y), m in zip(pts, ms) if m[1] < .5])          # over a hand too, but never under the buttons of the apps
        foot = min(M[1, 1] * y1 + M[1, 2] + 170, 1520 - 120 * (len(ms) - ups - 1))
        for i, ((fx, fy, txt), n, (x, y)) in enumerate(zip(ms, level, pts)):
            a, up = .2 + .35 * i, fy < .5
            p, q = eo(prog(u, a, .3)), eio(prog(u, a + .05, .6))
            end = top - 120 * n if up else foot + 120 * n
            if p > 0:
                cv2.circle(z, at(x, y), int(12 * p * 16), 255, 2, cv2.LINE_AA, 4)
                cv2.circle(z, at(x, y), int(4 * p * 16), 255, -1, cv2.LINE_AA, 4)
            if q > 0:
                b = y + (-12 if up else 12)
                cv2.line(z, at(x, b), at(x, lerp(b, end, q)), 235, 2, cv2.LINE_AA, 4)
            w = F.width(txt, 46, 46 * .42, True) / 2
            for (gx, gy, _), m, (X, _) in zip(ms, level, pts):          # a longer line that would run through this word pushes it aside
                if (gy < .5) == up and m > n:
                    x += (-1 if gx >= fx else 1) * max(0, w + 22 - abs(X - x))
            L.append(F.lab(txt, 46, min(max(x, 70 + w), 1010 - w), end + (-24 if up else 58), t, t0 + a + .4))
        z = z.astype(np.float32) / 255
        if g is None:          # white lines have to show on a white bottle too
            im = im * (1 - np.maximum(.5 * np.minimum(1, 5 * F.blur(z, 9)), .55 * np.minimum(1, 4 * F.blur(F.mx(*L), 26))))[..., None]
        L = F.mx(z, *L)
        return F.typ(im, L) if g is None else on(im, L, g)
    return f


_any = {"shot", "t", "center", "in", "in_time", "type", "focus", "turn", "hit", "sound", "note"}
_prod = {"clip", "size", "at", "y", "slide", "from", "speed", "sway", "dust", "light", "side", "move", "land"}
_cut = {"clip", "size", "y", "from", "speed", "light", "side", "ground"}
SHOTS = {
    "product": (product, "the product in its own set", _prod),
    "material": (material, "a texture clip in close-up; without that clip, a macro of the product", {"clip", "zoom", "at", "light", "side", "level", "speed", "move", "from"}),
    "air": (air, "smoke, mist, water: a breath. Dim as it is; with a `light` it holds after the lift too", {"from", "zoom", "light", "side"}),
    "stage": (stage, "the product cut out on a coloured ground (needs an outline and no `stand`: a clip that cannot gives way to the next one that can; if none can, a plain product shot)", _prod | {"ground"}),
    "worlds": (worlds, "the product holds still, the world behind it changes", {"clip", "size", "parts"}),
    "panels": (panels, "three upright panels slide in over a base shot", {"base", "parts", "step"}),
    "split": (split, "two pictures, rows or columns", {"parts", "way", "gap", "ground"}),
    "grid": (grid, "four or six pictures taking their places on the beat", {"parts", "step", "gap", "ground"}),
    "reel": (reel, "three or four pictures on a running strip", {"parts", "gap", "ground"}),
    "inset": (inset, "a small sharp frame over a soft dark picture. `box`: left, right, top, bottom in px", {"parts", "box"}),
    "page": (page, "a picture in a frame on paper. `box`: left, right, top, bottom in px", {"picture", "box", "ground", "open"}),
    "card": (card, "words on a plain ground, or letters filled with a picture", {"ground", "fill"}),
    "callouts": (callouts, "thin lines draw themselves from the product to small words. `marks`: up to four of {at, text}; left out, the notes", _cut | {"move", "marks"}),
    "loupe": (loupe, "a round glass travels over the whole product and shows twice the detail; `at`: from where to where", _cut | {"move", "at"}),
    "compare": (compare, "one framing in two states (before and after, night and day): a hairline passes from the first to the second", {"parts", "way"}),
    "lineup": (lineup, "one product becomes a row that runs out of the frame, a pair more on each beat. `parts`: three or five product clips, the middle one first", _cut | {"parts", "step"}),
    "plinth": (plinth, "the cut-out product rises into the picture on a round plinth", _cut),
    "float": (floating, "the cut-out product hangs tilted in the air over its own shadow", _cut | {"move"}),
    "shadow": (shadow, "not the product yet: only its long shadow on a coloured wall", (_cut | {"move"}) - {"from", "speed"}),
    "arch": (arch, "a picture through an opening in a coloured wall. `form`: arch, circle, pill; `open`: seconds in which it grows to the full screen", {"picture", "ground", "form", "open", "side"}),
    "slot": (slot, "a narrow band travels over a hidden picture, then opens to the whole in `open` seconds. `way`: rows, columns", {"picture", "ground", "open", "way", "y"}),
    "collage": (collage, "three to five prints laid one over another on the beat, the last one large in the middle", {"parts", "step", "ground"}),
    "contact": (contact, "a contact sheet of three or four parts: a pen marks the first one and the camera dives into it", {"parts", "ground", "side"}),
}


# --- a cut becomes a film -------------------------------------------------------------------------------------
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


num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)


def proof(cut):
    """every name and number checked before anything is drawn"""
    bad = lambda i, m: F.die(f"cut: shot {i + 1}: {m}")
    known = lambda i, k, v, table: v in table or bad(i, f'{k} "{v}" is unknown; use one of {", ".join(table)}')
    for k in ("length", "lift", "name", "shots"):
        if k not in cut:
            F.die(f'cut: "{k}" is missing')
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
        if s.get("form", "arch") not in ("arch", "circle", "pill"):
            bad(i, 'form is "arch", "circle" or "pill"')
        if k == "callouts":
            ms = s.get("marks", [])
            if not (isinstance(ms, list) and len(ms) <= 4 and all(isinstance(m, dict) and set(m) == {"at", "text"} for m in ms)):
                bad(i, 'marks are up to four places with a word each, like [{"at": "top", "text": "$note1"}, {"at": [0.8, 0.4], "text": "steel"}]')
            for m in ms:
                if isinstance(m["at"], str):
                    known(i, "at", m["at"], POINTS)
                elif not (isinstance(m["at"], list) and len(m["at"]) == 2 and all(num(v) and 0 <= v <= 1 for v in m["at"])):
                    bad(i, "at of a mark is a name from `list points` or [x, y] from 0 to 1 inside the product's box")
                words(m["text"])
            if not ms and not F.S["spec"]["notes"]:
                bad(i, "callouts need words: notes in the brief, or marks of their own")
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
        if isinstance(s.get("clip"), int) and k != "material" and n and not 0 <= s["clip"] < n:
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
                if (x.get(y) is not None or y in x and y in ("in", "x")) and not isinstance(x[y], (int, float)) and not (x[y] == "cut" and y == "out" or x[y] == "auto" and y == "y" and not is_drawn):
                    bad(i, f'type: "{y}" is a number' + (', or "cut"' if y == "out" else ', or "auto" for a word' if y == "y" else ""))
            if num(x.get("size")) and x["size"] < 10:
                bad(i, "type: size is the height of the letters in px, 10 or more")
            if x.get("style") == "circle" and num(x.get("size")) and x["size"] > 250:
                bad(i, "type: size of a circle is a seventh of its width, 250 or less")
            None if is_drawn else words(x.get("text", "$word"))
            if x.get("label") and x.get("style") in ("lines", "read", "block", "echo"):
                bad(i, f'type: "{x["style"]}" grows upwards, into its own "label"; leave the label out or give it an entry of its own')
        if k == "lineup" and "parts" in s and not (len(s["parts"]) in (3, 5) and all(x.get("shot", "product") == "product" for x in s["parts"])):
            bad(i, 'parts of a lineup are three or five products, the middle one first, like [{"clip": 0}, {"clip": 1}, {"clip": 2}]')
        for x in [*s.get("parts", []), *[s[y] for y in ("base", "picture", "fill") if isinstance(s.get(y), dict)]]:
            if "sound" in x:
                bad(i, "a sound belongs to the shot itself, not to a picture inside it")
            shot(i, x)
    for i, s in enumerate(sh):
        shot(i, s)


def advice(cut):
    """what someone who cuts by hand should hear before rendering; nothing here stops the film"""
    sp, sh, out = S["spec"], cut["shots"], []
    said = F.json.dumps(sh)
    out += [f'the brief has a {k}, "{sp[k]}", and no shot shows it (${k})' for k in ("brand", "date", "kind", "line") if sp.get(k) and f"${k}" not in said]
    for i, s in enumerate(sh):
        dur = (float(sh[i + 1]["t"]) if i + 1 < len(sh) else float(cut["length"])) - float(s["t"])
        for x in s.get("type", []):
            k, a = x.get("style", "settle"), x.get("in", .3)
            if TYPE[k][0] is None:
                continue
            txt, need = words(x.get("text", "$word")), director.reading(k, words(x.get("text", "$word")), 0)
            have = (x["out"] if num(x.get("out")) else dur) - a
            if a >= 0 and have < need - .15:
                out.append(f'shot {i + 1}: "{txt}" in {k} needs {need:.1f} s to be read and has {have:.1f}')
            if num(x.get("y")) and x.get("place") != "behind" and not 300 <= x["y"] <= 1600:
                out.append(f'shot {i + 1}: "{txt}" stands at y {x["y"]}, where the buttons and captions of the apps lie (keep to 300 to 1590)')
            if i == len(sh) - 1 and x.get("text") == "$brand" and abs(float(s["t"]) + a - cut["name"]) > .15:
                out.append(f'the brand comes at {float(s["t"]) + a:.2f} s, but "name" says {cut["name"]}: the sound of the name plays there. Make them the same')
        if s.get("shot", "product") == "product" and dur > .8 and s["t"] >= cut["lift"] and s.get("move") != "pull":          # in the dark and for a moment nobody sees it
            c = pick(s.get("clip", 0))
            sharp = max(c["bx"][2] - c["bx"][0], c["bx"][3] - c["bx"][1]) / c["enlarged"] * 2.2
            if max(s.get("size", [0])) > 1.35 * sharp:
                out.append(f"shot {i + 1}: size {max(s['size'])} of a clip that is sharp up to {sharp:.0f}; it will look soft")
    print("\n".join("note: " + x for x in out)) if out else None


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
        "grounds": {**{k: v[1] for k, v in GROUNDS.items()}, "accent": "the brief's accent colour, softened", "accent-dark": "the same, nearly black", "#RRGGBB": "any colour of your own"},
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
    b = {"lights": {**p, "light": name}, "looks": p, "type": {**p, "type": [dict(text="$word", style=name, place="behind" if name in ("settle", "rise", "track", "line", "stamp", "halves", "wipe", "type", "tall", "gleam", "between", "pour", "dots", "tag", "echo") else "front", **{"in": .1})]}}.get(kind, p)
    if kind == "looks":
        look = name
    if name in ("louvres", "climb", "showroom", "flood"):           # half-way in, or they look like any bright light
        t = .6
    if kind == "type":
        b["type"][0].update({"side": dict(x=120, y=960), "label": dict(y=300, text="$kind"), "count": dict(y=420, text="$date"), "ghost": dict(y=420), "circle": dict(y=1000, size=125), "marquee": dict(y=600, size=170),
                             "lines": dict(text="$line", y=560), "read": dict(text="$line", y=560), "block": dict(text="$line", y=700, size=80), "roll": dict(text="$date" if S["spec"].get("date") else "2027", y=560),
                             "swap": dict(text=" / ".join([S["spec"]["word"], *S["spec"]["notes"]]), y=560, size=230)}.get(name, {}))
    if kind == "shots":
        b = {"material": m, "air": {}, "stage": dict(ground="bone"), "worlds": dict(parts=[m, {**m, "clip": 1}], type=[dict(text="$word", place="behind")]), "panels": dict(parts=[m, near, {**m, "clip": 1}], step=.3),
             "split": dict(parts=[near, m]), "grid": dict(parts=[near, m, p, {**m, "clip": 1}], step=.2), "reel": dict(parts=[m, near, p]), "inset": dict(parts=[m, p]), "page": dict(picture=p, type=[dict(text="$note1" if S["spec"]["notes"] else "$word", style="label", y=1530)]),
             "card": dict(ground="accent-dark", fill=m, type=[dict(text="$word", size=420, y=1040)]), "callouts": dict(clip="lead") if S["spec"]["notes"] else dict(marks=[dict(at="top", text="$word")]), "loupe": {}, "float": {}, "plinth": {}, "lineup": {}, "shadow": {},
             "compare": dict(parts=[{**p, "light": "moon"}, p]), "arch": dict(picture=p), "slot": dict(picture=p), "collage": dict(parts=[m, near, {**m, "clip": 1}, {**p, "light": "halo"}], step=.3), "contact": dict(parts=[p, m, {**m, "clip": 1}])}.get(name, p)
        b = {**b, "shot": name}
    old = {"shot": "material", "clip": 0} if kind == "cuts" else {**p, "light": "whisper"}
    if kind == "type":
        t = {"tall": .4, "lines": .5, "dots": .7, "roll": .7, "tag": .75, "read": .85, "swap": .9, "between": .95, "gleam": .95, "pour": 1., "block": 1., "marquee": 1., "echo": 1.1, "circle": 1.4}.get(name, .62)
        if name in MARKS:
            t, b["type"] = 1.3, [{"style": name, "size": {"rule": 500, "box": 110, "corners": 130}.get(name), "in": .1, "y": 960,
                                  **{"rule": dict(y=420), "pointer": dict(x=640, y=900), "wave": dict(y=420), "ripples": dict(y=1000), "dial": dict(y=1000), "brackets": dict(y=1040), "cross": dict(x=700, y=860)}.get(name, {})}]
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
