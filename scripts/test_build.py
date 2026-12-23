#!/usr/bin/env python3
"""Self-check of the composer (build.py) on made-up pictures: every style, thin packs, phone clips, hostile copy. Two to three minutes.

usage: python3 test_build.py
"""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
STYLES = sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(HERE, "..", "bank", "styles", "*.json")))
SHELF = {"move": "M", "trans": "T", "type": "Y", "end": "E"}          # the kit's own short names: M("push", ...)
COPY = {"hook": "Listen closely.", "word": "QUIET", "tag": "Made by hand", "line": "Sound, distilled."}


def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


def build(d, name, **spec):
    """(exit code, what it printed, build.json, index.html)"""
    spec = {"style": "noir-macro", "length": 20, "brand": "KORU", "date": "08.08", "copy": COPY, "music": "auto", **spec}
    p, out = os.path.join(d, name + ".json"), os.path.join(d, name)
    with open(p, "w") as f:
        json.dump(spec, f)
    r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "build.py"), p, out], capture_output=True, text=True, errors="replace")
    if r.returncode:
        return r.returncode, r.stdout + r.stderr, None, ""
    return 0, r.stdout, json.load(open(os.path.join(out, "build.json"))), open(os.path.join(out, "index.html"), encoding="utf-8").read()


def colour(path, at=0.5):
    """the middle of a frame as (r, g, b)"""
    return tuple(subprocess.run(["ffmpeg", "-v", "error", "-ss", str(at), "-i", path, "-frames:v", "1", "-vf", "crop=iw/8:ih/8,scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                capture_output=True).stdout)


def main():
    sys.stdout.reconfigure(line_buffering=True)
    kit = open(os.path.join(HERE, "..", "bank", "kit", "teaser-kit.js"), encoding="utf-8").read()
    kit = {k: set(re.findall(r'\b%s\("(\w+)"' % SHELF.get(k, "-") + r"|TK\.%s\.(\w+) = " % k, kit)) for k in ("move", "trans", "type", "end", "fx", "rig")}
    kit = {k: {a or b for a, b in v} for k, v in kit.items()}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        os.chdir(d)
        for k, c in (("hero", "0x806040"), ("detail-a", "0x405060"), ("detail-b", "0x605040")):
            ff("-f", "lavfi", "-i", "color=%s:s=1200x1600" % c, "-frames:v", "1", k + ".jpg")
        for c in ("red", "blue"):
            ff("-f", "lavfi", "-i", "color=%s:s=1080x1920:d=8:r=25" % c, c + ".mp4")
        ff("-f", "lavfi", "-i", "color=red:s=1080x1920:d=1.5:r=25", "short.mp4")
        # an upright clip, green in its middle, stored lying down with a turn flag, as phones do it
        ff("-f", "lavfi", "-i", "color=red:s=1920x1080:d=6:r=25", "-vf", "drawbox=x=720:y=360:w=480:h=360:color=lime:t=fill", "-pix_fmt", "yuv420p", "lying.mp4")
        ff("-display_rotation", "90", "-i", "lying.mp4", "-c", "copy", "phone.mp4")
        one, three = {"hero": "hero.jpg"}, {k: k + ".jpg" for k in ("hero", "detail-a", "detail-b")}

        jobs = [(s, f, L, n, p) for s in STYLES for f, L, n, p in (("9:16", 10, "one", one), ("9:16", 12, "three", three), ("9:16", 15, "three", three), ("16:9", 20, "three", three))]
        with ThreadPoolExecutor(6) as ex:
            res = list(ex.map(lambda j: build(d, "%s-%d" % (j[0], j[2]), style=j[0], format=j[1], length=j[2], assets=j[4]), jobs))
        for (s, f, L, n, p), (code, said, b, html) in zip(jobs, res):
            at = "%s %s %d s, pack of %s" % (s, f, L, n)
            assert code == 0, at + ": " + said
            for shelf, name in re.findall(r"TK\.(move|trans|type|fx|end|rig)\.(\w+)\(", html):       # a name the kit does not have stops the whole page
                assert name in kit[shelf], "%s: the kit has no %s.%s" % (at, shelf, name)
            assert L - b["end_card"] >= 1.98, "%s: the last card stands %.2f s" % (at, L - b["end_card"])
            for x in b["shots"]:
                k = x["slot"].split(":")
                assert k[0] not in ("hero", "alt", "silhouette", "clip-a", "detail-a", "detail-b") or k[0] in p, "%s: %s shows %s, which is not in the pack" % (at, x["id"], x["slot"])
                assert k[0] != "blur" or k[1] in p, at + ": a blur of nothing"
            cut = [x["cut"] for x in b["shots"]] + [b["info_card"]]
            assert min(y - x for x, y in zip(cut, cut[1:])) > 0.4, "%s: cuts too close: %s" % (at, cut)
            shown = re.sub("<[^>]*>", "", html.split("<script>")[0]).lower()
            for role in ("hook", "word", "tag", "line"):
                assert COPY[role].split()[0].lower() in shown or role in said, "%s: %s is not on screen and nobody said so" % (at, role)
        print("PASS  %d films from thin packs: no empty shot, no words lost in silence, no cuts on top of each other" % len(jobs))

        full = lambda v: {**three, "clip-a": v}
        for c in ("red", "blue"):           # the same folder twice, with another clip in the slot
            code, said, b, html = build(d, "again", assets=full({"src": c + ".mp4", "zoom": 1.2}))
            assert code == 0, said
        r, g, b_ = colour(re.search(r'again/[^"]*', "again/" + re.search(r'assets/clip/[^"]*', html)[0])[0])
        assert b_ > 200 and r < 60, "the second build still shows the first clip"
        for f in ("9:16", "16:9"):
            code, said, b, html = build(d, "phone" + f[:1], format=f, assets=full({"src": "phone.mp4", "zoom": 2, "focus": [50, 50]}))
            assert code == 0, said
            r, g, b_ = colour(os.path.join("phone" + f[:1], re.search(r'assets/clip/[^"]*', html)[0]))
            assert g > 200 and r < 60, "a phone clip is cropped in the wrong place in " + f
            rate = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0", os.path.join("phone" + f[:1], re.search(r'assets/clip/[^"]*', html)[0])], capture_output=True, text=True).stdout.strip()
            assert 'data-fps="60"' in html and rate == "60/1", "a film or its clip has fewer than 60 pictures a second: " + rate
        code, said, *_ = build(d, "phone1", format="16:9", assets=full({"src": "phone.mp4", "zoom": 2, "focus": [50, 50]}))
        assert code == 0 and "cutting" not in said, "a second build cuts the same clip again"
        code, said, b, html = build(d, "short", assets=full("short.mp4"))
        v = re.search(r'<video[^>]*src="([^"]*)"[^>]*data-duration="([\d.]+)"', html)
        runs = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", os.path.join("short", v[1])], capture_output=True, text=True).stdout)
        assert runs >= float(v[2]) and "last picture is held" in said, "a short clip leaves a hole"
        print("PASS  footage: a new clip replaces the old one, phone clips keep their middle, a short clip is held, all with 60 fps")

        code, said, b, html = build(d, "bad", style="swiss-grid", assets=three, copy={**COPY, "word": "</script><img/src=x onerror=boom()>", "hook": "<b>hi</b>"})
        assert code == 0 and "<img/src=x" not in html.split("</head>")[1].replace("&lt;img", "").replace("<\\/script><img/src=x", "").replace("<\\/SCRIPT><IMG/SRC=X", ""), "copy runs as code"
        assert html.count("</script>") == 3 and "<b>hi" not in html.lower(), "copy runs as code"
        with open("key.txt", "w") as f:
            f.write("secret")
        for why, x in (("accent", dict(accent="orange", assets=three)), ("a picture", dict(assets={"hero": "key.txt"})), ("format", dict(format="1:1", assets=three)), ("brand", dict(brand="", assets=three))):
            code, said, *_ = build(d, "no", **x)
            assert code and why in said and "Traceback" not in said, "%s: %s" % (why, said[-300:])
        print("PASS  hostile or wrong briefs: stopped with a sentence, never run as code")
        os.chdir(HERE)


if __name__ == "__main__":
    main()
