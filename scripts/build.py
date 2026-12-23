#!/usr/bin/env python3
"""Compose a teaser project from a style in bank/styles, an asset pack, copy and a music track.

usage: python3 build.py <teaser.json> <out_dir> [--seed N] [--list]

teaser.json (paths are relative to the json file):
{
  "style": "noir-macro",            # a file in bank/styles/ (without .json), or "auto": the best match for
  "product": "wireless speaker", "traits": ["quiet", "precise"],   # ... these words (used by "auto"; seed varies it)
  "format": "9:16",                 # or "16:9"
  "length": 20,                     # seconds, 10-24
  "brand": "<brand name>", "date": "08.08", "accent": "#FF7A2F",
  "copy": {"hook": "Listen closely.", "word": "QUIET", "tag": "Machined aluminium", "line": "Sound, distilled.", "cta": ""},
  "assets": {"detail-a": "pack/detail-a.jpg", "detail-b": "...", "hero": "...", "alt": "...", "silhouette": "...",
             "clip-a": "pack/clip-a.mp4", "logo": "pack/logo.png"},
             # any picture slot may be a video, and any slot may be {"src": "...", "from": 3.2, "zoom": 2.0,
             # "focus": [40, 55]}: start second, crop zoom (2 = macro of the middle half) and crop centre in %.
             # One product video can fill every slot: different moments and crops (scripts/scan_video.py finds them).
  "music": "auto"                   # or a bank id, or a path to an audio file with a <same name>.beats.json beside it
}
Writes <out_dir>/index.html, assets/, hyperframes.json, CREDITS.md and build.json (the cut list), ready for
`npx hyperframes check` and `npx hyperframes render`. --list prints the styles and music in the bank.
"""
import hashlib, json, os, random, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
BANK = os.path.join(SKILL, "bank")

FORMATS = {
    # box: text column (left, width); rows: text tops for each position; safe zone for 9:16 per HyperFrames check
    "9:16": {"W": 1080, "H": 1920, "box": (192, 696), "narrow": (300, 480),
             "rows": {"top": 300, "upper": 520, "center": 800, "lower": 1060, "low": 1150}},
    "16:9": {"W": 1920, "H": 1080, "box": (240, 1440), "narrow": (560, 800),
             "rows": {"top": 130, "upper": 300, "center": 470, "lower": 700, "low": 780}},
}
# "fill": start big and let the fit shrink it to the column width (one word as large as it can be)
SIZES = {"9:16": {"fill": 640, "xxl": 300, "xl": 220, "l": 160, "m": 110, "s": 64, "xs": 38},
         "16:9": {"fill": 520, "xxl": 300, "xl": 220, "l": 160, "m": 110, "s": 60, "xs": 34}}
# transition metadata mirrored from teaser-kit.js (d: default length, peak: fraction of d where the cut reads)
TRANS = {"cut": (0, 0), "whip": (0.42, 0.5), "push": (0.6, 0.5), "cover": (0.7, 0.55), "zoomThrough": (0.55, 0.45),
         "pullBack": (0.6, 0.5), "iris": (0.7, 0.35), "wipe": (0.6, 0.5), "slant": (0.65, 0.5), "doors": (0.7, 0.5),
         "shutter": (0.6, 0.5), "dip": (0.6, 0.5), "flash": (0.36, 0.3), "dissolve": (0.8, 0.5),
         "spin": (0.55, 0.5), "stretch": (0.4, 0.45), "glitch": (0.34, 0.5),
         "typeMask": (0.9, 0.95), "cardOut": (0.8, 0.6)}
PIC = ("detail-a", "detail-b", "hero", "alt", "silhouette", "clip-a")
TOP_A = {"pullBack", "cardOut"}
PICTURES, VIDEOS = [".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif", ".svg"], [".mp4", ".mov", ".webm", ".m4v"]
TRANS_SFX = {"whip": "whoosh", "push": "whoosh", "cover": "whoosh", "zoomThrough": "whoosh", "pullBack": "whoosh",
             "iris": "whoosh", "wipe": "swish", "slant": "swish", "doors": "whoosh", "shutter": "tick",
             "flash": "impact", "spin": "whoosh", "stretch": "swish", "glitch": "glitch",
             "typeMask": "whoosh", "cardOut": "whoosh", "cut": None, "dip": None, "dissolve": None}


def die(msg):
    sys.exit("build.py: " + msg)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def bank_index(kind):
    p = os.path.join(BANK, kind, "index.json")
    if not os.path.exists(p):
        return []
    d = load(p)
    return d if isinstance(d, list) else d.get("tracks") or d.get("items") or d.get("sfx") or []


def pick(v, rnd):
    return rnd.choice(v) if isinstance(v, list) else v


def probe_size(path):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation",
                              "-of", "csv=p=0", path], capture_output=True, text=True, errors="replace").stdout.split("\n")[0]
        w, h, *turn = [int(float(x)) for x in out.split(",") if x.strip()]
        return (h, w) if turn and turn[0] % 180 else (w, h)  # a phone stores an upright film lying down, with a turn flag
    except Exception:
        return None


_luma = {}


def luma(path, at=0.0):
    """mean luma 0-255 of a picture, or of a video's frame at `at` s (ffmpeg signalstats), or None"""
    if (path, at) not in _luma:
        try:
            log = subprocess.run(["ffmpeg", "-hide_banner", "-ss", "%.2f" % at, "-i", path, "-frames:v", "1", "-vf",
                                  "scale=64:-1,format=yuv420p,signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-f", "null", "-"],
                                 capture_output=True, text=True).stderr
            m = re.findall(r"YAVG=([0-9.]+)", log)
            _luma[(path, at)] = float(m[0]) if m else None
        except Exception:
            _luma[(path, at)] = None
    return _luma[(path, at)]


def hex_luma(h):
    h = h.lstrip("#")
    r, g, b = (int(h[k:k + 2], 16) / 255 for k in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def font_css(fam):
    return "'%s'" % fam if " " in fam else fam  # single quotes: this lands inside style="..." attributes


def auto_style(spec, seed):
    """rank styles by how many of the spec's product and trait words appear in their fits/summary/music mood;
    the seed walks down the top three, so re-running with --seed 2, 3 gives the next-best looks"""
    words = set(re.findall(r"[a-z]+", " ".join([spec.get("product", "")] + list(spec.get("traits", []))).lower()))
    alias = {"perfume": "fragrance", "parfum": "fragrance", "scent": "fragrance", "cologne": "fragrance", "phone": "smartphone",
             "earbuds": "audio", "headphones": "audio", "speaker": "audio", "sneaker": "sneakers", "shoe": "sneakers",
             "watch": "luxury", "jewelry": "luxury", "app": "software", "saas": "software", "calm": "slow", "quiet": "calm"}
    words |= {alias[w] for w in words if w in alias}
    ranked = []
    for f in sorted(os.listdir(os.path.join(BANK, "styles"))):
        if f.endswith(".json"):
            st = load(os.path.join(BANK, "styles", f))
            hay = set(re.findall(r"[a-z]+", " ".join(st.get("fits", []) + [st.get("summary", "")] + st.get("music", {}).get("mood", [])).lower()))
            ranked.append((-len(words & hay), f[:-5]))
    ranked.sort()
    return ranked[(seed - 1) % min(3, len(ranked))][1]


def main():
    args = sys.argv[1:]
    if "--list" in args:
        for f in sorted(os.listdir(os.path.join(BANK, "styles"))):
            if f.endswith(".json"):
                s = load(os.path.join(BANK, "styles", f))
                print("style  %-22s %s" % (s["id"], s.get("summary", "")))
        for t in bank_index("music"):
            print("music  %-22s %s %s bpm %s" % (t["id"], ",".join(t.get("mood", [])), t.get("energy", ""), t.get("bpm", "")))
        return
    if len(args) < 2:
        die(__doc__)
    spec_path, out = args[0], args[1]
    seed = int(args[args.index("--seed") + 1]) if "--seed" in args else 1
    rnd = random.Random(seed)
    spec = load(spec_path)
    base = os.path.dirname(os.path.abspath(spec_path))
    if spec.get("style", "auto") == "auto":
        spec["style"] = auto_style(spec, seed)
        print("style auto: %s" % spec["style"])
    style_path = os.path.join(BANK, "styles", spec["style"] + ".json")
    if spec["style"].endswith(".json"):  # an edited copy of a style kept next to the pack
        style_path = os.path.join(base, spec["style"])
    if not os.path.exists(style_path):
        die("no style %r in bank/styles (python3 build.py --list)" % spec["style"])
    st = load(style_path)
    fmt = spec.get("format", "9:16")
    if fmt not in FORMATS:
        die("format must be one of %s" % ", ".join(FORMATS))
    F, SZ = FORMATS[fmt], SIZES[fmt]
    W, H = F["W"], F["H"]
    PW, PH = (H * 3 // 4, H) if H > W else (W, W * 3 // 4)  # a picture is laid out larger than the frame, so the camera has room (.plate in teaser-kit.css)
    try:
        length = float(spec.get("length", 20))
    except (TypeError, ValueError):
        die("length is a number of seconds, not %r" % spec["length"])
    if not 10 <= length <= 24:
        die("length must be 10-24 s (the bank's music beds are 24 s)")
    look, typ = st.get("look", {}), st.get("type", {})
    accent = str(look.get("accent") or spec.get("accent") or "#FF7A2F")  # a style that owns its accent keeps it
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
        die("accent must look like #FF7A2F, not %r" % accent)
    ground = look.get("ground", "#050506")
    ink = look.get("ink", "#EDEDE8")
    copy = {k: str(v) for k, v in {"brand": spec.get("brand"), "date": spec.get("date"), **(spec.get("copy") or {})}.items() if v}
    if not copy.get("brand") and not spec.get("assets", {}).get("logo"):
        die('the brief needs "brand", or a "logo" in assets')
    for k in spec.get("assets", {}):
        if k not in PIC + ("logo",):
            print("warning: asset %r is not a slot, it is not used; the slots are %s, logo" % (k, ", ".join(PIC)))
    amod = {k: (v if isinstance(v, dict) else {}) for k, v in spec.get("assets", {}).items() if v}
    assets = {k: os.path.join(base, v["src"] if isinstance(v, dict) else v) for k, v in spec.get("assets", {}).items() if v}
    for k, p in assets.items():
        if not os.path.exists(p):
            die("asset %s not found: %s" % (k, p))
        if os.path.splitext(p)[1].lower() not in PICTURES + VIDEOS:  # it gets copied into a page a browser opens: pictures and video only
            die("asset %s: %s is not a picture (%s) or a video (%s)" % (k, p, " ".join(PICTURES), " ".join(VIDEOS)))
        svg = p.lower().endswith(".svg")
        if svg and k != "logo":
            die("asset %s: an .svg can only be the logo; send this picture as .png or .jpg" % k)
        if not svg and not all(probe_size(p) or (0,)):
            die("asset %s: ffprobe cannot read %s" % (k, p))
        try:
            [float(x) for x in (amod.get(k, {}).get("from", 0), amod.get(k, {}).get("zoom", 1), *amod.get(k, {}).get("focus", (50, 50)))]
        except (TypeError, ValueError):
            die('asset %s: "from" (seconds), "zoom" and "focus" ([x, y] in percent) are numbers' % k)

    # ---------- music and beat grid ----------
    tracks = bank_index("music")
    mus = spec.get("music", "auto")
    track = None
    if mus == "auto":
        want = set(st.get("music", {}).get("mood", []))
        energy = st.get("music", {}).get("energy")
        scored = sorted(tracks, key=lambda t: (-len(want & set(t.get("mood", []))), t.get("beat_reliable") is False, t.get("energy") != energy, t["id"]))
        if scored:
            cands = [t for t in scored if len(want & set(t.get("mood", []))) == len(want & set(scored[0].get("mood", [])))]
            track = cands[(seed - 1) % len(cands)]
    elif mus and not os.path.exists(os.path.join(base, mus)):
        track = next((t for t in tracks if t["id"] == mus), None)
        if not track:
            die("no music %r in bank/music" % mus)
    if track:
        music_file = os.path.join(BANK, "music", track["file"])
        beats_file = os.path.join(BANK, "music", track.get("beats", track["file"].rsplit(".", 1)[0] + ".beats.json"))
    elif mus and mus != "auto":
        music_file = os.path.join(base, mus)
        beats_file = music_file.rsplit(".", 1)[0] + ".beats.json"
        track = {"id": os.path.basename(mus), "credit": spec.get("music_credit", "")}
    else:
        music_file = beats_file = None
    beats, steady = [], True
    if beats_file and os.path.exists(beats_file):
        b = load(beats_file)
        b = b if isinstance(b, dict) else {"beats": b}
        beats = [x["time"] if isinstance(x, dict) else float(x) for x in b.get("beats") or b.get("onsets", [])]       # a track without a steady beat lists its strokes
        steady = bool(b.get("beats"))
    beats = [t for t in beats if t <= length]
    if len(beats) < 8:  # no usable grid: a steady 120 bpm grid keeps cuts even
        beats = [i * 0.5 for i in range(int(length * 2) + 1)]

    # the ending is two events, an info card (>= 1.4 s), then the brand alone; or one, where nothing would leave the card. qa wants >= 2 s on the last one
    en = st.get("end", {})
    leaves = en.get("line", True) or en.get("ring") or copy.get("line") and en.get("show_line")
    end_hold = max(float(en.get("hold", 2.6)), 2.0 + 1.4 * bool(leaves))
    body_end = length - end_hold
    seq = [s for s in st["sequence"] if not s.get("needs") or all(n in assets or n in copy and copy[n] for n in s["needs"])]
    have = [k for k in PIC if k in assets]
    if not have:
        print("warning: no pictures: only the type cards are left")

    def source(s):
        """what a shot shows: its slot, else its fallback, whichever has a picture behind it; None drops the shot"""
        for sl in (s.get("slot", "solid:ground"), s.get("fallback")):
            k = (sl or "").split(":")
            if k[0] == "blur" and have:
                return sl if k[1] in assets else "blur:" + have[0]
            if sl and k[0] != "blur" and (k[0] not in PIC or k[0] in assets):
                return sl
    seq = [dict(s, slot=source(s)) for s in seq if source(s)]

    def pic_key(s):
        k = s["slot"].split(":")
        return s["slot"] if k[0] == "blur" else k[0] if k[0] in PIC else None

    # A picture shows at most twice, the second time at a new framing; the last use keeps its native frame.
    # A small pack spread over many shots read as "the same three renders on loop"; the dropped shots'
    # time goes to the rest, so a thin pack makes fewer, longer shots instead of repeats.
    seen, keep = {}, []
    for s in reversed(seq):
        k = pic_key(s)
        n = seen.get(k, 0) if k else 0
        if k and n >= 2 and not s.get("keep"):
            continue
        if k:
            seen[k] = n + 1
        keep.append(dict(s, _reframe=bool(k and n == 1)))
    seq = keep[::-1]
    if not seq:
        die("no shot of style %s can be made from these pictures: send more, or take another style" % spec["style"])
    lines = [t for s in seq for t in (s["text"] if isinstance(s.get("text"), list) else [s["text"]] if s.get("text") else [])]
    lost = [k for k in copy if k not in ("brand", "date") and k not in [t["role"] for t in lines] and not (k == "line" and st.get("end", {}).get("show_line"))]
    if lost:
        print("warning: not on screen: %s. The shots that carry it need pictures this pack does not have, or the style has no place for it" % ", ".join(lost))
    units = [float(s.get("units", 1)) for s in seq]
    total_u = sum(units)
    # cut times: proportional targets snapped to the nearest beat, never closer than 0.45 s
    cuts, acc = [0.0], 0.0
    for i, u in enumerate(units[:-1]):
        acc += u
        target = acc / total_u * body_end
        lo, hi = cuts[-1] + 0.45, body_end - 0.45 * (len(units) - 1 - i)
        cuts.append(round(min([b for b in beats if lo <= b <= hi], key=lambda b: abs(b - target), default=max(lo, min(target, hi))), 3))
    end_t = min([b for b in beats if steady and cuts[-1] + 0.8 < b <= length - (3.4 if leaves else 2.0)], key=lambda b: abs(b - body_end), default=body_end)        # strokes far apart would pull the ending seconds away
    end_t = round(end_t, 3)

    # ---------- shots ----------
    def tname(s, i):
        tn = "cut" if i == 0 else pick(s.get("in", "cut"), rnd)
        return tn if tn in TRANS else die('style %s: no transition "%s"; use one of %s' % (spec["style"], tn, ", ".join(TRANS)))

    plan = []
    for i, s in enumerate(seq):
        tn = tname(s, i)
        d = float(s.get("in_d", TRANS.get(tn, (0, 0))[0]))
        peak = TRANS.get(tn, (0, 0))[1]
        t_in = max(0.0, cuts[i] - d * peak) if i else 0.0
        plan.append({"s": s, "trans": tn, "d": d, "t_in": round(t_in, 3), "cut": cuts[i]})
    end_tr = pick(st.get("end", {}).get("in", "cut"), rnd)
    if end_tr not in ("cut", "dip"):  # measured 3/3: the brand card arrives by a hard cut (or through black), never a dissolve
        end_tr = "cut"
    end_d = TRANS.get(end_tr, (0, 0))[0]
    end_in = round(end_t - end_d * TRANS.get(end_tr, (0, 0))[1], 3)
    for i, p in enumerate(plan):
        nxt_in, nxt_d = (plan[i + 1]["t_in"], plan[i + 1]["d"]) if i + 1 < len(plan) else (end_in, end_d)
        p["t_out"] = round(nxt_in + nxt_d, 3)

    os.makedirs(os.path.join(out, "assets", "img"), exist_ok=True)
    os.makedirs(os.path.join(out, "assets", "audio"), exist_ok=True)
    shutil.copytree(os.path.join(BANK, "kit"), os.path.join(out, "assets", "kit"), dirs_exist_ok=True)
    copied = {}

    def asset(slot):
        key = slot.split(":")[0]
        if key not in assets:
            return None
        src = assets[key]
        if src not in copied:  # one copy per source file, however many slots use it
            ext = os.path.splitext(src)[1].lower()
            sub = "clip" if ext in VIDEOS else "img"
            os.makedirs(os.path.join(out, "assets", sub), exist_ok=True)
            dst = "assets/%s/%s%s" % (sub, key, ext)
            shutil.copy(src, os.path.join(out, dst))
            copied[src] = dst
        return copied[src]

    def begins(key):
        """the second a slot starts at, never past its clip's end"""
        return max(0.0, min(float(amod.get(key, {}).get("from", 0)), (probe_dur(assets[key]) or 1e9) - 0.2))

    def still(key):
        """a picture for CSS backgrounds (letters filled with the product): a video slot gives its frame at "from" """
        src = asset(key)
        if not src or not src.startswith("assets/clip/"):
            return src
        dst = "assets/img/%s-still.jpg" % key
        os.makedirs(os.path.join(out, "assets", "img"), exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % begins(key), "-i", assets[key],
                        "-frames:v", "1", "-q:v", "3", os.path.join(out, dst)], check=True)
        return dst

    reframe = [False]
    cutter, cutting = ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 2))), {}          # up to a minute a clip on one core

    def footage(key, size, i, dur):
        """a video slot for shot i: (src, the second it starts at). Zoom, focus, fewer than 50 pictures a second or a clip shorter than the shot need a file of their own: cut out, and held on its last picture"""
        path, start = assets[key], begins(key)
        runs = probe_dur(path) or start + dur
        start = max(0.0, min(start, runs - dur))
        short = runs - start < dur - 0.04
        if short:
            print("warning: %s runs %.1f s but its shot %.1f s: its last picture is held. Send a longer clip" % (key, runs, dur))
        m = amod.get(key, {})
        z, (fx, fy) = float(m.get("zoom", 1)), m.get("focus", [50, 50])
        if reframe[0]:  # tighter only while the total enlargement stays under 2x (past that it reads soft)
            z = max(z, min(z * 1.6, 2.0 / max(PW / size[0], PH / size[1])))
        slow = pace(path) < 50          # the film has 60 pictures a second: the ones between two of the clip's own are made here
        if z <= 1 and "focus" not in m and not short and not slow:
            return asset(key), start
        sw, sh = size
        cw, ch = (sh * PW / PH, sh) if sw / sh > PW / PH else (sw, sw * PH / PW)
        cw, ch = cw / max(z, 1), ch / max(z, 1)
        x, y = (sw - cw) * float(fx) / 100, (sh - ch) * float(fy) / 100
        fit = ["minterpolate=fps=60:mi_mode=mci:me_mode=bilat"] * slow + ["scale=%d:%d" % (PW, PH)]
        if cw * ch > PW * PH:
            fit.reverse()                # the slow step at the smaller size
        vf = ",".join(["crop=%d:%d:%d:%d" % (int(cw) // 2 * 2, int(ch) // 2 * 2, x, y), *fit, "tpad=stop_mode=clone:stop_duration=%.2f" % dur])
        st = os.stat(path)
        same = hashlib.sha1(repr((os.path.abspath(path), st.st_size, st.st_mtime_ns, start, dur, vf)).encode()).hexdigest()[:8]
        name = "assets/clip/%s-%s.mp4" % (key, same)          # cut again only when the clip or its place in the film changed
        if name not in cutting and not os.path.exists(os.path.join(out, name)):
            cutting[name] = cutter.submit(cut_clip, ["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % start, "-t", "%.3f" % (dur + 0.4), "-i", path, "-an", "-vf", vf, "-t", "%.3f" % (dur + 0.1),
                                                     "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p"], os.path.join(out, name))
        return name, 0.0

    def crop_css(key, size=None):
        """zoom and focus of a slot as object-view-box / object-position (no transform: camera moves own that)"""
        m = amod.get(key, {})
        z, (fx, fy) = float(m.get("zoom", 1)), [float(x) for x in m.get("focus", [50, 50])]
        if reframe[0]:
            # second use of a picture: up to 1.6x tighter, but never past 2x total enlargement (judges read that as soft)
            room = 2.0 / max(PW / size[0], PH / size[1]) if size else z
            z = max(z, min(z * 1.6, room))
        if z > 1:
            k = 1 - 1 / z
            return "object-view-box:inset(%.1f%% %.1f%% %.1f%% %.1f%%);" % (k * fy, k * (100 - fx), k * (100 - fy), k * fx)
        return "object-position:%s%% %s%%;" % (fx, fy) if "focus" in m else ""

    dark_style = hex_luma(ground) < 0.35
    spot, vinfo, soft = [0.0], [{}], {}

    def plate_html(slot, filt, i):
        """returns (html inside .rig, is_video, video_src)"""
        kind = slot.split(":")[0]
        if kind == "solid":
            col = {"accent": accent, "ink": ink, "ground": ground}.get(slot.split(":")[1] if ":" in slot else "ground", slot.split(":", 1)[-1])
            return '<div class="solid" style="background:%s"></div>' % col, False, None
        if kind == "grad":  # grad:#hex,#hex[,#hex] - a slow diagonal colour field
            cols = [c.replace("accent", accent).replace("ground", ground).replace("ink", ink) for c in slot.split(":", 1)[1].split(",")]
            return '<div class="solid" style="background:linear-gradient(160deg, %s)"></div>' % ", ".join(cols), False, None
        if kind == "glow":
            return ('<div class="solid" style="background:radial-gradient(ellipse 70%% 50%% at 50%% 55%%, %s 0%%, %s 70%%)"></div>'
                    % (accent + "55", ground)), False, None
        blur = kind == "blur"
        key = slot.split(":")[1] if blur else kind
        src = asset(key)
        is_video = src.startswith("assets/clip/")
        size = probe_size(assets[key]) or (PW, PH)
        up = max(PW / size[0], PH / size[1]) * max(1.0, float(amod.get(key, {}).get("zoom", 1)))
        if up > 2.0 and key not in soft:  # past 2x a picture turns visibly soft (3-7x reads as mush)
            soft[key] = up
        f, spot[0] = filt, float(look.get("spot", 0))
        y = luma(assets[key], begins(key) if is_video else 0.0) if look.get("auto_grade", True) else None
        if y is not None:
            # auto exposure: a style's brightness() was tuned on one pack; set it from this picture's own luma instead,
            # so a dark macro is lifted and a bright phone photo is lowered to the style's level
            target = float(look.get("exposure", 70 if dark_style else 125))
            k = max(0.55, min(3.5, target / max(y, 4)))
            if dark_style and y > 130 and is_video:
                k = max(k, 0.78)  # footage of skin and rooms goes muddy brown past this (round 6); stills can go lower
            f = re.sub(r"brightness\([^)]*\)", "", f) + " brightness(%.2f)" % k
            if dark_style and y > 130:
                # a high-key photo in a dark style: harden it and pool the light on the product
                # (measured: white-ground packs average Y 150-200)
                f = re.sub(r"contrast\([^)]*\)", "", f) + (" contrast(1.12)" if is_video else " contrast(1.25)")
                spot[0] = max(spot[0], 0.5 if is_video else 0.85)
        if not look.get("keep_hue"):
            f = re.sub(r"hue-rotate\([^)]*\)", "", f)  # keep the product's own colours
        f = f + (" blur(18px) brightness(0.55)" if blur else "")
        css = ("filter:%s;" % f.strip() if f.strip() else "") + crop_css(key, size)
        if is_video:
            src, start = footage(key, size, i, plan[i]["t_out"] - plan[i]["t_in"])
            vinfo[0] = {"style": "filter:%s;" % f.strip() if f.strip() else "", "from": start}
            return "", True, src
        return '<img class="plate" src="%s"%s>' % (src, ' style="%s"' % css if css else ""), False, None

    disp, body, mono = typ.get("display", {}), typ.get("body", {}), typ.get("mono", {})
    roles = st.get("roles", {})
    css_extra, js, shots_html, sfx_events, groups = [], [], [], [], []
    tcount = [0]

    def text_el(role, txt, pos, size, i, color=None):
        if not txt:
            return "", None
        tcount[0] += 1
        tid = "t%d" % tcount[0]
        r = roles.get(role, {})
        face = {"display": disp, "body": body, "mono": mono}[r.get("face", "display" if role in ("hook", "word", "brand") else "body" if role != "tag" else "mono")]
        case = r.get("case", face.get("case", ""))
        txt = txt.upper() if case == "upper" else txt.lower() if case == "lower" else txt
        top = pos if isinstance(pos, (int, float)) else F["rows"].get(pos, F["rows"]["center"])
        px = SZ.get(size or r.get("size", "l"), 160)
        if H > W:  # glyphs reach 0.1 em above the line box; the top platform bar ends at y 288
            top = max(top, int(288 + 0.1 * min(px, 300)))
        # 9:16 platforms cover the right edge below y 840: text that starts in the lower band keeps to the narrow
        # column. Higher text keeps the wide column; TK.fit moves it to the narrow one if its fitted size ends below 840.
        left, width = F["narrow"] if (H > W and top > 760) else F["box"]
        style = "top:%dpx;left:%dpx;width:%dpx;font-size:%dpx;font-family:%s;font-weight:%s;letter-spacing:%s;color:%s" % (
            top, left, width, px, font_css(face.get("family", "Inter")), face.get("weight", 700), face.get("tracking", "0"), (color or r.get("color", ink)).replace("accent", accent).replace("ground", ground))
        if face.get("italic"):
            style += ";font-style:italic"
        cls = "tk-text " + r.get("cls", "tk-shadow")
        return '<div id="%s" class="%s" style="%s">%s</div>' % (tid, cls, style, escape(txt)), tid

    for i, p in enumerate(plan):
        s, sid = p["s"], "s%d" % i
        z = 100 + i
        if p["trans"] in TOP_A and i:
            z = plan[i - 1]["z"] - 1
        p["z"] = z
        slot = s["slot"]
        filt = s.get("filter", look.get("plate_filter", ""))
        spot[0], reframe[0] = 0.0, s.get("_reframe", False)
        inner, is_vid, vsrc = plate_html(slot, filt, i)
        spot_html = '<div class="tk-spot" style="--sp:%.2f"></div>' % spot[0] if spot[0] > 0 else ""
        texts = []
        for k, tx in enumerate(s.get("text", []) if isinstance(s.get("text"), list) else ([s["text"]] if s.get("text") else [])):
            txt = copy.get(tx["role"], tx.get("literal", ""))
            if isinstance(tx.get("pos"), (int, float)):  # the styles count in a frame 1920 high
                tx = dict(tx, pos=tx["pos"] * H / 1920)
            if tx["role"] == "word" and not txt:
                continue
            if tx.get("stack") and " " in txt.strip():
                words = txt.split()
                r = roles.get(tx["role"], {})
                px = SZ.get(tx.get("size") or r.get("size", "l"), 160)
                top0 = F["rows"].get(tx.get("pos", "upper"), 520) if not isinstance(tx.get("pos"), (int, float)) else tx["pos"]
                if H > W:
                    top0 = max(top0, int(288 + 0.1 * min(px, 300)))
                gap = px * float(tx.get("leading", 0.92))
                gid = "g%d_%d" % (i, k)
                for wi, wd in enumerate(words):
                    h, tid = text_el(tx["role"], wd, top0 + wi * gap, tx.get("size"), i, tx.get("color"))
                    h = h.replace('class="tk-text ', 'data-tk-lead="%s" class="tk-text %s ' % (tx.get("leading", 0.92), gid), 1)
                    t2 = dict(tx, delay=float(tx.get("delay", 0)) + wi * float(tx.get("step", 0.12)))
                    texts.append((h, tid, t2))
                groups.append(gid)
                continue
            h, tid = text_el(tx["role"], txt, tx.get("pos", "center"), tx.get("size"), i, tx.get("color"))
            fsrc = still(tx["fill"]) if tx.get("fill") else None
            if h and fsrc:  # letters cut out of a picture from the pack
                css_extra.append("#%s .c { background: url(%s) 50%% 50%% / %dpx auto; -webkit-background-clip: text; background-clip: text; color: transparent;"
                                 " filter: brightness(%s); -webkit-text-stroke: 1.5px rgba(237,237,232,0.3); }" % (tid, fsrc, int(W * 0.4), tx.get("lift", 1.6)))
            if h:
                texts.append((h, tid, tx))
        dur = round(p["t_out"] - p["t_in"], 3)
        texts_html = "".join(h for h, _, _ in texts)
        flat = slot.split(":")[0] in ("solid", "grad", "glow")
        if texts and not flat and dark_style and look.get("scrim", 0.45):  # on a paper ground the shade reads as a grey band (round 7)
            # type over a picture: a soft dark band behind it, so it reads over a busy frame
            boxes = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r"top:(\d+)px;[^\"]*?font-size:(\d+)px", texts_html)]
            if boxes:
                y0 = min(t for t, _ in boxes)
                y1 = max(t + 1.15 * fs for t, fs in boxes)
                # shade from the nearer frame edge, never a band across the middle: judges read a band over a face
                # as a grey rendering artefact (round 6)
                rgba = "rgba(0,0,0,%s)" % look.get("scrim", 0.45)
                if (y0 + y1) / 2 < H / 2:
                    top, hgt, deg = 0, int(y1 + 320), 180
                else:
                    top, hgt, deg = int(y0 - 320), H - int(y0 - 320), 0
                texts_html = ('<div class="tk-scrim" style="top:%dpx;height:%dpx;background:linear-gradient(%ddeg, %s 0%%, %s 45%%, transparent 100%%)"></div>'
                              % (top, hgt, deg, rgba, rgba)) + texts_html
        if is_vid:
            vi = vinfo[0]
            shots_html.append('  <div id="%s" class="shot vshot" style="z-index:%d"><div class="cam"><div class="rig">\n'
                              '    <video id="v%d" class="plate clip" src="%s" style="%s" data-start="%.3f" data-media-start="%.3f" data-duration="%.3f" data-track-index="%d" muted playsinline></video></div>\n'
                              '    <div id="o%d" class="clip" data-start="%.3f" data-duration="%.3f" data-track-index="%d">%s</div></div></div>'
                              % (sid, z, i, vsrc, vi["style"], p["t_in"], vi["from"], dur, 40 + i % 2, i, p["t_in"], dur, 20 + i % 2, spot_html + texts_html))
        else:
            shots_html.append('  <div id="%s" class="shot clip" data-start="%.3f" data-duration="%.3f" data-track-index="%d" style="z-index:%d">\n'
                              '    <div class="cam"><div class="rig">%s</div>%s%s</div></div>' % (sid, p["t_in"], dur, 1 + i % 2, z, inner, spot_html, texts_html))
        # motion: a flat type card floats so no frame holds dead still
        if flat:
            js.append("TK.rig.float(\"#%s\", {\"t\": %.3f, \"d\": %.3f});" % (sid, p["t_in"], dur))
        mv = pick(s.get("move", "push"), rnd)
        if mv and mv != "still" and not (is_vid and mv in ("spin", "tilt")):
            mo = dict(s.get("move_opts", {}))
            if s.get("_reframe"):  # the repeat also moves the other way
                mv = {"push": "pull", "pull": "push"}.get(mv, mv)
                if "dir" in mo:
                    mo["dir"] = {"left": "right", "right": "left", "up": "down", "down": "up"}.get(mo["dir"], mo["dir"])
                for a, b in (("from", "to"),):
                    if a in mo and b in mo:
                        mo[a], mo[b] = mo[b], mo[a]
            mo.update(t=p["t_in"], d=dur)
            js.append("TK.move.%s(\"#%s\", %s);" % (mv, sid, json.dumps(mo)))
        # the first shot's type starts 0.3 s before frame 0, so frame 0 (the thumbnail) already shows the hook forming
        land = p["t_in"] + p["d"] * 0.65 if i else 0.0
        for h, tid, tx in texts:
            fx = pick(tx.get("fx", "rise"), rnd)
            o = dict(tx.get("opts", {}))
            o["t"] = round(land + float(tx.get("delay", 0)), 3)
            call = "TK.type.%s(\"#%s\", %s);" % (fx, tid, json.dumps(o))
            js.append(call if i else "TK.lead(0.3, function () { %s });" % call)
            if tx.get("exit") and i + 1 <= len(plan):
                nxt = plan[i + 1]["t_in"] if i + 1 < len(plan) else end_in
                js.append("TK.type.%s(\"#%s\", {\"t\": %.3f});" % (tx["exit"], tid, nxt - 0.32))
        for fxs in s.get("fx", []):
            # "flash@0.4", or {"fx": "flash", "at": 0.4, "color": "#E8341C", "peak": 0.9} to pass options through
            extra = dict(fxs) if isinstance(fxs, dict) else {}
            name, _, at = (extra.pop("fx", "") if extra else fxs).partition("@")
            at = extra.pop("at", at)
            ft = round(p["t_in"] + (float(at) if at not in ("", None) else 0.3) * dur, 3)
            if name in ("punch", "shake"):
                js.append("TK.rig.%s(\"#%s\", %s);" % (name, sid, json.dumps(dict(extra, t=ft))))
                if name == "punch":
                    sfx_events.append(("impact", ft, 0.5))
            elif name in ("streak", "strobe", "flash"):
                o = {"t": ft}
                if name == "streak":
                    o.update(d=0.7, y=int(H * 0.5))
                o.update({k: (accent if v == "accent" else ink if v == "ink" else v) for k, v in extra.items()})
                js.append("TK.fx.%s(%s);" % (name, json.dumps(o)))
        if i:
            to = dict(s.get("in_opts", {}))
            if p["trans"] == "typeMask":
                to.setdefault("text", (copy.get("word") or copy.get("brand") or "NEW").upper())
            to.update(t=p["t_in"], d=p["d"])
            js.append("TK.trans.%s(\"#s%d\", \"#%s\", %s);" % (p["trans"], i - 1, sid, json.dumps(to)))
            if TRANS_SFX.get(p["trans"]):
                sfx_events.append((TRANS_SFX[p["trans"]], p["cut"], 0.55))

    # ---------- end card ----------
    ez = 100 + len(plan) + 5
    bg = en.get("bg", "ground")
    bg_html = ""
    if bg.startswith("blur:") and asset(bg.split(":")[1]):
        bg_html = '<img class="plate" src="%s" style="filter:blur(30px) brightness(0.3)">' % asset(bg.split(":")[1])
    bgcol = {"ground": ground, "accent": accent, "ink": ink}.get(bg, ground)
    left, width = F["box"]
    nl, nw = F["narrow"]
    cy = (640 if H > W else F["rows"]["center"])
    brand_face = typ.get(en.get("face", "display"), disp)
    bcol = en.get("color", ink if bg != "ink" else ground).replace("accent", accent)
    case = en.get("case", "upper")
    btxt = copy.get("brand", "")
    btxt = btxt.upper() if case == "upper" else btxt
    parts = []
    if en.get("ring"):
        r = 360 if H > W else 300
        parts.append('<div class="ec-ring" style="position:absolute;left:%dpx;top:%dpx;width:%dpx;height:%dpx;border:3px solid %s;border-radius:50%%"></div>'
                     % (W // 2 - r // 2, cy - r // 2 + 40, r, r, accent))
    if "logo" in assets:
        lsrc = asset("logo")
        parts.append('<img class="ec-logo" src="%s" style="position:absolute;left:%dpx;top:%dpx;width:%dpx;height:%dpx;object-fit:contain">'
                     % (lsrc, W // 2 - 220, cy - 60, 440, 200))
        end_fn = "logo"
    else:
        parts.append('<div class="tk-text ec-brand" style="top:%dpx;left:%dpx;width:%dpx;font-size:%dpx;font-family:%s;font-weight:%s;letter-spacing:%s;padding-left:%s;color:%s%s">%s</div>'
                     % (cy, left, width, SZ.get(en.get("size", "m"), 110), font_css(brand_face.get("family", "Inter")), brand_face.get("weight", 700),
                        en.get("tracking", "0.2em"), en.get("tracking", "0.2em"), bcol, ";font-style:italic" if brand_face.get("italic") else "", escape(btxt)))
        end_fn = pick(en.get("fn", "rise"), rnd)
    if en.get("line", True):
        parts.append('<div class="ec-line" style="position:absolute;left:%dpx;top:%dpx;width:%dpx;height:3px;background:%s;transform-origin:50%% 50%%"></div>'
                     % (W // 2 - 120, cy + SZ.get(en.get("size", "m"), 110) + 40, 240, accent))
    if copy.get("date"):
        parts.append('<div class="tk-text ec-date" style="top:%dpx;left:%dpx;width:%dpx;font-family:%s;font-size:%dpx;letter-spacing:0.3em;padding-left:0.3em;color:%s">%s</div>'
                     % (cy + SZ.get(en.get("size", "m"), 110) + 80, nl, nw, font_css(mono.get("family", "Space Mono")), SZ["xs"], bcol, escape(copy["date"])))
    if copy.get("line") and en.get("show_line"):
        parts.append('<div class="tk-text ec-cta" style="top:%dpx;left:%dpx;width:%dpx;font-family:%s;font-weight:%s;font-size:%dpx;color:%s">%s</div>'
                     % (cy + SZ.get(en.get("size", "m"), 110) + 150, nl, nw, font_css(body.get("family", "Inter")), body.get("weight", 500), SZ["s"] - 16, bcol, escape(copy["line"])))
    end_dur = round(length - end_in, 3)
    shots_html.append('  <div id="end" class="shot clip" data-start="%.3f" data-duration="%.3f" data-track-index="3" style="z-index:%d">\n'
                      '    <div class="cam" style="background:%s"><div class="rig">%s</div>%s</div></div>' % (end_in, end_dur, ez, bgcol, bg_html, "".join(parts)))
    if plan:
        to = {"t": end_in, "d": end_d}
        js.append("TK.trans.%s(\"#s%d\", \"#end\", %s);" % (end_tr, len(plan) - 1, json.dumps(to)))
    js.append("TK.end.%s(\"#end\", {\"t\": %.3f});" % (end_fn, end_t + 0.05))
    # logo hold by length (measured 1.0-3.6 s): the info card before it keeps moving, the brand alone after it holds still
    logo_t, logo_cut = round(length - 2.0, 3), None
    if logo_t > end_t + 1.2 and leaves:
        logo_cut = logo_t
        js.append("TK.endCut(\"#end\", {\"from\": %.3f, \"t\": %.3f});" % (end_t, logo_t))
    ek = en.get("sfx", "impact")  # a riser or swell builds into the hush; a hit lands with the card
    sfx_events.append((ek, end_t - 0.35 if ek.startswith(("riser", "swell")) else end_t, 0.9))
    if en.get("riser", True):
        sfx_events.append(("riser", end_t - 0.35, 0.45))  # peaks into the 0.35 s hush before the card

    # ---------- audio ----------
    audio_html = []
    if music_file and os.path.exists(music_file):
        # music drops out 0.35 s before the end card (brand teasers go quiet, then one hit lands with the card);
        # cut to length with an 80 ms fade so the stop does not click and the clip equals its file
        mstop = round(end_t - 0.35 if st.get("music", {}).get("stop", "at_end") == "at_end" else length, 3)
        runs = probe_dur(music_file) or mstop
        if runs < mstop:
            print("warning: the music ends at %.1f s, the film goes on in silence until %.1f s: take a longer track" % (runs, mstop))
            mstop = round(runs, 3)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", music_file, "-vn", "-t", "%.3f" % mstop, "-af", "afade=t=out:st=%.3f:d=0.08" % (mstop - 0.08),
                        "-c:a", "aac", "-b:a", "160k", os.path.join(out, "assets", "audio", "music.m4a")], check=True)
        audio_html.append('  <audio id="music" class="clip" src="assets/audio/music.m4a" data-start="0" data-duration="%.3f" data-volume="%s" data-track-index="10"></audio>'
                          % (mstop, st.get("music", {}).get("volume", 1)))
    sfx = bank_index("sfx")
    used, credits_sfx = {}, []
    for n, (kind, at, vol) in enumerate(sfx_events):
        cands = [x for x in sfx if x.get("type", "").startswith(kind) or kind in x.get("tags", [])]
        if not cands:
            continue
        x = cands[(n + seed) % len(cands)]
        start = round(at - float(x.get("peak_at", 0.1)), 3)
        if abs(at - end_t) < 0.01 and not kind.startswith(("riser", "swell")):
            start = round(max(start, end_t - 0.04), 3)  # the end hit starts with the card: nothing leaks into the hush
        if start < 0:
            continue
        if x["id"] not in used:
            shutil.copy(os.path.join(BANK, "sfx", x["file"]), os.path.join(out, "assets", "audio", x["file"]))
            used[x["id"]] = x
        audio_html.append('  <audio id="sfx%d" class="clip" src="assets/audio/%s" data-start="%.3f" data-duration="%.3f" data-volume="%s" data-track-index="%d"></audio>'
                          % (n, x["file"], start, min(float(x.get("duration", 2)), length - start), vol, 11 + n % 6))

    # ---------- write ----------
    fonts = {f.get("family") for f in (disp, body, mono, brand_face) if f.get("family")}
    font_rules = "\n".join(".ff-%d { font-family: %s; }" % (k, font_css(f)) for k, f in enumerate(sorted(fonts)))
    grade = look.get("grade")
    init = {"W": W, "H": H, "accent": accent, "ink": ink, "ground": ground, "duration": length, "seed": seed}
    # grain stops crawling once the end card has landed: the card holds dead still to the last frame
    fx_js = ["TK.fx.grain({\"level\": %s, \"duration\": %.2f});" % (look.get("grain", 0.12), end_t + 0.8)]
    fx_js.append("TK.fx.vignette({\"level\": %s});" % look.get("vignette", 1))  # 0 switches it off
    if grade and grade.get("over_product"):
        fx_js.append("TK.fx.tint({\"color\": \"%s\", \"level\": %s});" % (grade.get("tint", accent), grade.get("level", 0.35)))
    if look.get("letterbox") and W > H:  # bars inside a vertical frame read as a mistake, not as cinema
        fx_js.append("TK.fx.letterbox({\"t\": 0, \"d\": 0.01});")
    html = """<!doctype html>
<!-- Teaser built by scripts/build.py from style "%(style)s" (seed %(seed)d). Edit freely; rebuilding overwrites this file. -->
<html lang="en" data-resolution="%(res)s">
<head>
  <meta charset="UTF-8"><meta name="viewport" content="width=%(W)d, height=%(H)d">
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
  <link rel="stylesheet" href="assets/kit/teaser-kit.css">
  <script src="assets/kit/teaser-kit.js"></script>
  <style>
    html, body { width: %(W)dpx; height: %(H)dpx; }
    #root { --tk-ground: %(ground)s; --tk-ink: %(ink)s; color: %(ink)s; font-family: %(body_font)s; }
    .tk-display { font-family: %(disp_font)s; font-weight: %(disp_w)s; }
%(font_rules)s
%(css)s
  </style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="%(len)s" data-width="%(W)d" data-height="%(H)d" data-fps="60">
%(shots)s
%(audio)s
</div>
<script>
  const tl = gsap.timeline({ paused: true });
  TK.init(tl, %(init)s);
  const fitAll = () => { document.querySelectorAll(".tk-text").forEach(e => TK.fit(e, 28)); %(groups)s.forEach(g => TK.fitGroup("." + g, 28)); };
  fitAll();
  // fit again once every face is really loaded (a face only some text uses can arrive after fonts.ready)
  if (document.fonts) Promise.all(%(families)s.map(f => document.fonts.load("700 100px '" + f + "'").catch(() => 0))).then(() => document.fonts.ready).then(fitAll);
  %(fx)s
  %(js)s
  window.__timelines = window.__timelines || {}; window.__timelines["main"] = tl;
</script>
</body>
</html>
""" % {"style": st["id"], "seed": seed, "res": "portrait" if H > W else "landscape", "W": W, "H": H, "ground": ground, "ink": ink,
       "body_font": font_css(body.get("family", "Inter")), "disp_font": font_css(disp.get("family", "Inter")), "disp_w": disp.get("weight", 900),
       "font_rules": font_rules, "css": "\n".join(css_extra), "len": length, "shots": "\n".join(shots_html), "audio": "\n".join(audio_html),
       "init": json.dumps(init), "groups": json.dumps(groups), "families": json.dumps(sorted(fonts)), "fx": "\n  ".join(fx_js), "js": "\n  ".join(js).replace("</", "<\\/")}
    if cutting:
        print("cutting %d clips to 60 pictures a second, this can take minutes ..." % len(cutting), flush=True)
    for x in cutting.values():
        x.result()
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    with open(os.path.join(out, "hyperframes.json"), "w") as f:
        json.dump({"$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
                   "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
                   "media": {"autoProxy": True}}, f, indent=2)
    cred = ["# Credits", ""]
    if track and track.get("credit") and track.get("credit") != "none required":
        cred.append("- " + track["credit"] + (" " + track["url"] if track.get("url") else ""))
    elif track:
        cred.append("- Music: %s (%s)" % (track.get("title", track["id"]), track.get("licence", "the person's own file: add its credit" if "file" not in track else "see bank/music/CREDITS.md")))
    for x in used.values():
        cred.append("- SFX: \"%s\" by %s%s, CC0" % (x.get("title", x["id"]), x.get("creator", "?"), " (%s)" % x["url"] if x.get("url") else ""))
    with open(os.path.join(out, "CREDITS.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(cred) + "\n")
    summary = {"style": st["id"], "seed": seed, "format": fmt, "length": length, "music": track and track.get("id"),
               "credit": track and track.get("credit"), "end_card": logo_cut or end_t, "info_card": end_t,
               "shots": [{"id": "s%d" % i, "slot": p["s"].get("slot"), "in": p["trans"], "cut": p["cut"], "start": p["t_in"], "end": p["t_out"]} for i, p in enumerate(plan)]}
    with open(os.path.join(out, "build.json"), "w") as f:
        json.dump(summary, f, indent=1)
    print("wrote %s: %d shots, end card at %.2f s, music %s, %d sfx" % (out, len(plan), end_t, summary["music"], len(used)))
    for k, up in sorted(soft.items()):
        print("warning: %s is enlarged %.1fx (source %s), it will look soft; lower its zoom or ask for a sharper file" % (k, up, os.path.basename(assets[k])))
    if summary["credit"] and summary["credit"] != "none required":
        print("caption credit: " + summary["credit"])


_dur = {}


def cut_clip(cmd, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    subprocess.run(cmd + [dst + ".part.mp4"], check=True)
    os.replace(dst + ".part.mp4", dst)          # a stopped run never leaves half a clip under the real name


def pace(path):
    """how many pictures a second a clip brings"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0", path], capture_output=True, text=True, errors="replace").stdout
    a, b = (re.findall(r"\d+", r) + ["0", "1"])[:2]
    return float(a) / (float(b) or 1)


def probe_dur(path):
    """seconds of a clip; a browser recording does not store them, so there the pictures are counted through"""
    if path not in _dur:
        said = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, errors="replace").stdout.strip()
        if not re.fullmatch(r"[\d.]+", said):
            log = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-an", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr
            h, m, s = (re.findall(r"time=(\d+):(\d+):([\d.]+)", log) or [(0, 0, 0)])[-1]
            said = int(h) * 3600 + int(m) * 60 + float(s)
        _dur[path] = float(said) or None
    return _dur[path]


if __name__ == "__main__":
    main()
