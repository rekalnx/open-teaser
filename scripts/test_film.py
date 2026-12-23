#!/usr/bin/env python3
"""Self-check for film.py on made-up material: python3 test_film.py   (two minutes on a desktop, much longer on a small laptop: run it in the background; also proves the install)

test_film.py NAME runs one part only: fixed, free, bank, clips, smooth, joins, shapes, sound, safety.
The worst pack on purpose: flat drawings as photos, no textures, no air, no date.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FILM = os.path.join(HERE, "film.py")
BOXED = [{"src": "p.png", "box": [34, 35.5, 66, 75.5]}]


def run(*a, ok=True):
    r = subprocess.run([sys.executable, FILM, *a, "--workers", "2"], capture_output=True, text=True, errors="replace")
    assert (r.returncode == 0) == ok, f"{a}: exit {r.returncode}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}"
    return r.stdout + r.stderr


def bottle(path, w=1080, h=1920):
    y = np.linspace(90, 150, h)[:, None, None]
    im = (np.ones((h, w, 3)) * y + np.random.default_rng(0).normal(0, 3, (h, w, 3))).clip(0, 255).astype(np.uint8)
    cv2.rectangle(im, (int(w * .35), int(h * .45)), (int(w * .65), int(h * .75)), (40, 60, 170), -1)
    cv2.rectangle(im, (int(w * .44), int(h * .36)), (int(w * .56), int(h * .45)), (25, 25, 25), -1)
    cv2.imwrite(path, im)


def brief(d):
    """a folder with the bottle in it; returns the brief's path and a function that writes it"""
    spec = os.path.join(d, "film.json")

    def write(**k):
        with open(spec, "w", encoding="utf-8") as f:
            json.dump({**dict(brand="TESTBRAND", word="hold", line="one line", notes=["one", "two", "three"], product=BOXED), **k}, f)

    bottle(os.path.join(d, "p.png"))
    write()
    return spec, write


def engine():
    sys.path.insert(0, HERE)
    import cuts
    import director
    import film
    return film, cuts, director


def fixed(d):
    """the three fixed films, and prep"""
    spec, write = brief(d)
    write(product=[{"src": "p.png"}])
    assert "NEEDS A BOX" in run("prep", spec, ok=False)
    write()
    assert "outline: found" in run("prep", spec)
    for m in ("calm", "rhythm", "editorial"):
        out = os.path.join(d, m + ".jpg")
        run("stills", spec, "3.4", "10.5", "13", "17.4", "28", "8.6", "--model", m, "--out", out)
        im = cv2.imread(out)
        for i in range(6):
            t = im[:480, i * 270:(i + 1) * 270]
            assert t.mean() > 12 and t.std() > 4, f"{m}: picture {i} is empty"
        dark, lit = im[:480, 1350:1620].mean(), im[:480, 540:810].mean()
        assert m == "editorial" or lit > dark * 1.3, f"{m}: the light does not open at the lift ({dark:.0f} to {lit:.0f})"
    # a box on bare wall: no outline, and the film must still build with type in front
    write(product=[{**BOXED[0], "outline": False}])
    assert "no outline" in run("prep", spec)
    run("stills", spec, "7.5", "9.4", "10.6", "28", "--model", "rhythm", "--out", os.path.join(d, "n.jpg"))


def free(d):
    """planned films: every style plans a sound cut at any length and for any pack, and the light opens at the lift"""
    spec, write = brief(d)
    film, cuts, director = engine()
    sp0, _ = film.read_spec(spec)
    film.S["spec"] = sp0
    with open(os.path.join(HERE, "..", "references", "cuts.md"), encoding="utf-8") as f:
        shown = json.loads(f.read().split("```json")[1].split("```")[0])
    cuts.proof(shown)                   # the example in the guide is a real one, and its track has the seconds before the lift
    assert next(t["before"] for t in film.tracks() if t["id"] == shown["music"]) > shown["lift"] - .5
    bpm = {t["id"]: t["bpm"] for t in film.tracks()}
    for name, st in film.styles().items():
        for length in (6, 15, 20, 24, 30, 47, 60, 180):
            for seed in (1, 2):
                for pack in ((6, 3, True, True), (1, 0, False, False)):
                    film.S["spec"] = {**sp0, "product": sp0["product"][:1] * pack[0]}
                    cut = director.plan({**sp0, "length": length, "seed": seed, "style": st}, st, film.tracks(), *pack)
                    cuts.proof(cut)
                    assert 1.5 <= length - cut["name"] <= 3.6, f"{name} {length} s: the name stands too long"
                    half = (cut["name"] - cut["lift"]) * bpm[cut["music"]] / 30
                    assert abs(half - round(half)) < .03, f"{name} {length} s: the name is {half % 1:.2f} of a half beat off"
                    ts, shown = [s["t"] for s in cut["shots"]] + [length], []
                    assert length >= 20 or ts[1] <= 3.01, f"{name} {length} s: {ts[1]} s until the first cut"
                    for s, a, b in zip(cut["shots"], ts, ts[1:]):
                        if s["shot"] == "callouts":
                            shown += sp0["notes"]
                            assert b - a > 2.2, f"{name} {length} s: three words in {b - a:.2f} s"
                        for x in s.get("type", []):
                            if x.get("text", "").startswith(("$word", "$note", "$line")):
                                word, out = cuts.words(x["text"]), x.get("out", b - a)
                                whole = (b - a - .35 if out == "cut" else out) - x["in"] - (director.reading(x["style"], word, 0) - .77)
                                shown.append(word)
                                assert whole > .35, f'{name} {length} s: "{word}" stands whole for {whole:.2f} s only'
                    assert sp0["word"] in shown and set(sp0["notes"]) <= {*shown, *cut.get("left_out", [])} or st.get("notes") == "list", f"{name} {length} s: a word is lost without a word"
    for name, st in film.styles().items():             # another seed is another film, and no picture comes back until it bores
        film.S["spec"], orders = {**sp0, "product": sp0["product"][:1] * 6}, set()
        for seed in range(1, 9):
            for length in (24, 47):
                cut = director.plan({**sp0, "length": length, "seed": seed, "style": st}, st, film.tracks(), 6, 3, True, True)
                seen = [x for s in cut["shots"][:-1] for x in director.pictures(s)]
                assert sum(x[0] == "whole" for x in seen) <= 3, f"{name} {length} s seed {seed}: the whole product too often"
                assert all(sum(x[:2] == ("tex", i) for x in seen) <= 3 for i in range(3)), f"{name} {length} s seed {seed}: one material too often {seen}"
                if length == 24:
                    orders.add(json.dumps([(s["shot"], s.get("clip")) for s in cut["shots"]]))
        assert len(orders) >= 5, f"{name}: eight seeds give {len(orders)} films"
    facts = dict(product=[dict(src=str(i), wide=False, black=False, dim=[], px=900., tall=1., stand=False, held=False, mask=True) for i in range(3)],
                 texture=[dict(src=str(i), zoom=1., enlarged=1., focus=[.5, .4], moment=4. if i == 0 else None) for i in range(3)])
    for seed in range(1, 9):                        # what happens in a clip happens in the film, inside its shot
        cut = director.plan({**sp0, "length": 24, "seed": seed, "style": film.styles()["sunlit"]}, film.styles()["sunlit"], film.tracks(), 3, 3, True, True, facts)
        ts = [s["t"] for s in cut["shots"]] + [24]
        assert any(s["shot"] == "material" and s.get("clip") == 0 and s.get("from", 0) <= 4 <= s.get("from", 0) + .9 * (b - a) for s, a, b in zip(cut["shots"], ts, ts[1:])), f"seed {seed}: the moment is not in the film"
    P = lambda i, **k: {**facts["product"][0], "src": str(i), **k}
    for name, st in film.styles().items():             # what comes after stays hidden until the lift, and a black product is not named in the dark
        for seed in range(1, 5):
            for pack in ([P(0, after=True), P(1), P(2)], [P(0, black=True), P(1, after=True), P(2)]):
                cut = director.plan({**sp0, "length": 24, "seed": seed, "style": st}, st, film.tracks(), 3, 2, True, True, dict(product=pack, texture=facts["texture"][1:], names=dict(lead=0, wide=0, near=0)))
                late = next(i for i, x in enumerate(pack) if x.get("after"))
                for x in cut["shots"]:
                    clip = {"lead": 0, "wide": 0, "near": 0}.get(x.get("clip"), x.get("clip"))
                    assert x["t"] >= cut["lift"] or x["shot"] not in ("product", "stage", "shadow") or clip % 3 != late, f"{name} seed {seed}: the clip marked \"after\" is there at {x['t']} s"
                    assert x["shot"] != "callouts" or not pack[clip % 3]["black"], f"{name} seed {seed}: words that name parts of a black shape"
    for m, length in (("noir", "12"), ("street", "17.5"), ("studio", "47")):
        plan = os.path.join(d, m + ".json")
        write()
        run("plan", spec, "--model", m, "--length", length, "--out", plan)
        with open(plan, encoding="utf-8") as f:
            cut = json.load(f)
        write(cut=m + ".json")
        out = os.path.join(d, m + ".jpg")
        run("stills", spec, str(cut["lift"] - 1), str(cut["lift"] + 1.2), str(cut["length"] - 1.5), "--out", out)
        im = [t.mean() for t in np.hsplit(cv2.imread(out), 3)]
        assert min(im) > 5 and im[1] > im[0] * 1.2, f"{m}: the light does not open at the lift {im}"
    # a cut changed by hand: a wrong name stops with a sentence that lists the right ones
    cut["shots"][0]["light"] = "disco"
    with open(plan, "w", encoding="utf-8") as f:
        json.dump(cut, f)
    said = run("stills", spec, "1", ok=False)
    assert '"disco" is unknown' in said and "whisper" in said and "Traceback" not in said, said[-400:]
    word = dict(text="$word", style="rise")
    for says, wrong in (("side is", dict(side="lft")), ("turn is", dict(turn=3)), ("slide is", dict(slide="50")), ("type is a list", dict(type={"text": "a"})), ("place is", dict(type=[{"text": "a", "place": "back"}])),
                        ("fill is a shot", dict(shot="card", fill="p.png")), ("box of a page", dict(shot="page", picture={}, box=[10, 20, 90, 80])), ("step is", dict(shot="panels", base={}, parts=[{}, {}, {}], step=0)), ("gap is", dict(shot="split", parts=[{}, {}], gap=900)),
                        ("zoom is", dict(shot="material", zoom=[1.2])), ("zoom is", dict(shot="material", zoom=1.2)), ("not percent", dict(at=[50, 40])), ("at is", dict(at=[])), ("at is", dict(at=.5)), ("land is", dict(move="pull", land=0)), ("way is", dict(shot="split", way="diagonal", parts=[{}, {}])),
                        ("a seventh of its width", dict(type=[{"text": "a", "style": "circle", "size": 400}])), ("number", dict(type=[{"text": "a", "x": None}])), ("marks are up to", dict(shot="callouts", marks=[{"at": "top"}])), ("form is", dict(shot="arch", form="star", picture={})), ("parts of a lineup", dict(shot="lineup", parts=[{}, {}])), ("grows upwards", dict(type=[{"text": "a", "style": "echo", "label": "b"}])),
                        ("a sound belongs", dict(shot="split", parts=[{"sound": "hit"}, {}])), ('"in" is', dict(type=[{**word, "in": "0.3"}])), ('"out" is', dict(type=[{**word, "out": "end"}])), ('"size" is', dict(type=[{**word, "size": "big"}])), ("size is the height", dict(type=[{**word, "size": -5}])),
                        ("size is", dict(size=[900])), ("size is", dict(size="big")), ("clip is", dict(clip=None)), ('its start "t"', dict(t="x"))):
        try:
            cuts.proof(dict(length=12, lift=4, name=9, shots=[{"t": 0, "shot": "product", **wrong}, {"t": 4, "shot": "product"}]))
        except SystemExit as e:
            assert says in str(e.code), f"{wrong}: {e.code}"
        else:
            raise AssertionError(f"nobody stopped {wrong}")
    odd = dict(product=[{**facts["product"][0], **x} for x in (dict(black=True, dim=["top", "shoulder", "corner", "heart", "low", "left", "right", "base"]), dict(wide=True), dict(px=300., stand=True, held=True), dict(mask=False))],
               texture=[{**facts["texture"][0], "after": True}])
    for name, st in film.styles().items():          # black, wide, held and without an outline: whatever the pack holds, the plan is one the engine takes
        for seed in range(1, 5):
            for n in (1, 2, 4):
                some = dict(product=odd["product"][seed - 1:][:n], texture=odd["texture"][:n % 2])
                film.S["spec"] = {**sp0, "product": sp0["product"][:1] * len(some["product"])}
                cuts.proof(director.plan({**sp0, "length": 20, "seed": seed}, st, film.tracks(), len(some["product"]), n % 2, True, True, some))
    film.S["spec"] = {**sp0, "product": sp0["product"][:1] * 6}
    # a clip of what came out of it: never before the lift, always at it
    facts["product"][1]["after"] = True
    for seed in range(1, 9):
        cut = director.plan({**sp0, "length": 24, "seed": seed}, film.styles()["studio"], film.tracks(), 3, 3, True, True, facts)
        early = [x for s in cut["shots"] if s["t"] < cut["lift"] - .01 for x in [s, *s.get("parts", []), s.get("base", {})] if x.get("shot") == "product" and x.get("clip") == 1]
        assert not early, f"seed {seed}: the end is shown before the lift: {early}"
        assert any(s.get("clip") == 1 for s in cut["shots"] if s["t"] >= cut["lift"]), f"seed {seed}: the clip of the end is not used"
        assert cut["shots"][-1]["clip"] == 1, f"seed {seed}: the film ends on the state before"
    # without an outline nothing can stand behind it; and what happens in a dark clip is shown in that clip
    facts["product"][1]["mask"], facts["product"][2] = False, {**facts["product"][2], "black": True, "own": .002, "moment": 5., "mask": False}
    facts["texture"][0]["moment"] = None
    for seed in range(1, 9):
        cut = director.plan({**sp0, "length": 24, "seed": seed}, film.styles()["velocity"], film.tracks(), 3, 3, True, True, facts)
        assert not [s for s in cut["shots"] if s.get("clip") == 1 and any(x.get("place") == "behind" for x in s.get("type", []))], f"seed {seed}: a word behind a clip without an outline"
        assert any(s.get("clip") == 2 and "from" in s for s in cut["shots"]), f"seed {seed}: the clip in which something happens was swapped"
    # a hand holds it: no light that draws the outline, not even where something happens
    facts["product"][2] = {**facts["product"][2], "black": False, "own": 1., "held": True}
    for seed in range(1, 17):
        cut = director.plan({**sp0, "length": 24, "seed": seed}, film.styles()["noir"], film.tracks(), 3, 3, True, True, facts)
        assert not [s for s in cut["shots"] if s.get("clip") == 2 and s.get("light") in ("whisper", "silhouette", "eclipse")], f"seed {seed}: the outline is drawn across the fingers"


def bank(d):
    """every light, look, kind of shot and type style draws a picture; a written style keeps to its time and never leaves 0 to 1"""
    spec, write = brief(d)
    write(date="24.12")
    for kind in ("lights", "looks", "shots", "type"):
        out = os.path.join(d, kind + ".png")
        run("show", spec, kind, "--out", out)
        im, n = cv2.imread(out), len(engine()[1].shelves()[kind])
        cols = im.shape[1] // 270
        for i in range(n):
            t = im[i // cols * 480 + 32:(i // cols + 1) * 480, i % cols * 270:(i % cols + 1) * 270]
            assert t.std() > 3 and t.mean() > 2.5, f"{kind}: picture {i + 1} is empty ({t.mean():.1f}, {t.std():.1f})"
    film, cuts, _ = engine()
    film.setup(spec, "studio", 12)
    for k in cuts.LIGHTS:                # no pattern of light jumps, however long the shot
        for d in (-1, 1):
            lit = cuts.LIGHTS[k][0](d)
            seen = [lit(i / 120, 2 + i / 10)["gobo"] for i in range(121)]
            if seen[0] is not None:
                steps = [float(np.abs(a[::4, ::4] - b[::4, ::4]).mean()) for a, b in zip(seen, seen[1:])]
                assert max(steps) < .04 + 2.5 * np.median(steps), f"{k}: the light jumps by {max(steps):.2f} at {2.1 + np.argmax(steps) / 10:.1f} s, it moves by {np.median(steps):.3f}"
    for x in (dict(shot="callouts"), dict(shot="loupe"), dict(shot="product", type=[{"text": "a", "in": .1}])):          # one frame looks the same whether or not it is the first one drawn
        x = {"light": "sweep", "size": [900, 640], "t": 0, **x}
        f = cuts.part(x, 3, 0)
        assert np.array_equal(f(1.2, 1.2), f(1.2, 1.2)), f"{x['shot']}: its first frame is not like the ones after it"
    for k, (f, _) in cuts.TYPE.items():
        for text, z in (("a", 38), ("Qg / two words", 160)) if f else (("", 90),):
            for t in (-1, .01, .7, 9):
                L = f(text, z, 540, 700, t, 0, 3, False) if f else cuts.drawn(k, cuts.MARKS[k] or z, 540, 900, t, 0, 3)
                assert L.shape == (film.H, film.W) and L.dtype == np.float32 and 0 <= L.min() and L.max() <= 1.001, f"{k} at {t}: {L.shape} {L.dtype} {L.min()} {L.max()}"
                assert 0 < t < 3 or L.max() < .05, f"{k}: there before it starts or after it ends ({t} s: {L.max():.2f})"


def joins(d):
    """every way from one shot to the next, half-way through it: a picture, and neither of the two alone"""
    spec, write = brief(d)
    film, cuts, _ = engine()
    ways = [k for k in cuts.CUTS if k != "cut"]
    sh = [dict(t=i * 1.5, shot="product", size=[700, 640] if i % 2 else [1100, 1000], light="dusk" if i % 2 else "dawn", **{"in": k}) for i, k in enumerate(["cut", *ways])]
    cut = dict(length=len(sh) * 1.5 + 1.5, lift=1.5, name=len(sh) * 1.5 - .5, music="red-machine", shots=sh)
    with open(os.path.join(d, "cut.json"), "w") as f:
        json.dump(cut, f)
    write(cut="cut.json")
    film.setup(spec, None)
    small = lambda t: cv2.resize(film.render(t, 1), (54, 96), interpolation=cv2.INTER_AREA).astype(float)
    for s in sh[1:]:
        long = cuts.CUTS[s["in"]][1]
        a, m, b = small(s["t"] - long / 2 - .1), small(s["t"]), small(s["t"] + long / 2 + .1)
        assert m.mean() > 8 and np.abs(m - a).mean() > 1.5 and np.abs(m - b).mean() > 1.5, f'{s["in"]}: half-way the picture is {m.mean():.1f} bright, {np.abs(m - a).mean():.1f} from the last and {np.abs(m - b).mean():.1f} from the next shot'


def shapes(d):
    """a wide product, a transparent photo, a strong colour, a black flat product and a screen to fill"""
    spec, write = brief(d)
    im = cv2.imread(os.path.join(d, "p.png"))[:900, :]
    wide = np.full((900, 1600, 3), 60, np.uint8)
    cv2.rectangle(wide, (160, 330), (1440, 610), (30, 30, 200), -1)
    cv2.imwrite(os.path.join(d, "wide.png"), wide)
    clear = np.zeros((700, 1500, 4), np.uint8)
    cv2.rectangle(clear, (100, 200), (1400, 520), (30, 30, 200, 255), -1)
    cv2.imwrite(os.path.join(d, "clear.png"), clear)
    dark = np.full((1920, 1080, 3), 200, np.uint8)
    cv2.rectangle(dark, (300, 500), (780, 1500), (6, 6, 6), -1)
    cv2.imwrite(os.path.join(d, "dark.png"), dark)
    cv2.imwrite(os.path.join(d, "app.png"), np.full((900, 420, 3), (40, 200, 40), np.uint8))
    white = cv2.rectangle(dark.copy(), (330, 540), (750, 1460), (250, 250, 250), -1)
    cv2.imwrite(os.path.join(d, "phone.png"), white)
    phone = {"src": "phone.png", "box": [27.8, 26, 72.2, 78.1], "screen": {"src": "app.png", "quad": [[30.6, 28.1], [69.4, 28.1], [69.4, 76], [30.6, 76]]}}
    write(product=[{"src": "wide.png", "box": [10, 36.6, 90, 67.8]}, {"src": "clear.png"}, {"src": "dark.png", "box": [27.8, 26, 72.2, 78.1]}, phone])
    said = run("prep", spec)
    assert said.count("wider than an upright frame") == 1 and "its own transparency" in said, said
    film, cuts, director = engine()
    drawn = np.float32([[40, 0], [60, 0], [60, 20], [62, 24], [90, 30], [96, 34], [98, 40], [98, 180], [94, 186], [6, 186], [2, 180], [2, 40], [10, 30], [38, 24]])         # a bottle in 14 points
    assert np.ptp(film.rounded(drawn)[:, 0]) < 99, "an outline drawn by hand bellies out along its straight sides"
    film.setup(spec, "velocity", 15)
    a, b, k, p = film.S["prod"]
    assert a["wide"] and not b["wide"] and 1 <= a["gain"] < 1.5, "a strong red must not be raised until it is pink"
    f = cuts.facts()["product"]
    assert "heart" in f[2]["dim"] and not f[0]["dim"], "the middle of a black product is black in a close-up, a red one is not"
    x0, y0, x1, y1 = [int(v) for v in p["bx"]]
    assert np.abs(film.raw(p["dir"], 1)[(y0 + y1) // 2, (x0 + x1) // 2] - (38, 188, 38)).max() < 14, "the screen does not show the person's picture"
    for seed in range(1, 6):        # every whole view of the wide product stands on a ground that holds it
        cut = director.plan({**film.S["spec"], "seed": seed}, film.S["spec"]["style"], film.tracks(), 4, 0, False, True, cuts.facts())
        flat = [s for s in cut["shots"] if s["shot"] == "product" and s.get("clip") == 0 and max(s["size"]) <= 1200]
        assert not flat, f"seed {seed}: the wide product is cut off in {flat}"
    # one numbering: clip 1 is the second product of the brief, on a ground as in its own set
    film.S["prod"][0]["stand"] = 60
    seen = lambda n: cuts.stage(dict(clip=n, light="clean", ground="white", size=[700, 700]), 2., 0.)(1., 1.)[950, 540]
    film.END = 15.
    r, g = seen(1), seen(3)
    assert r[2] > 3 * r[1] and g[1] > 2 * g[2], f"a stage shot shows another product than the one it names: {r}, {g}"
    del film.S["prod"][0]["stand"]
    said = [run("plan", spec, "--model", "velocity", "--length", "15", "--out", os.path.join(d, "mine.json")) for _ in range(3)]
    assert "mine.old-2.json" in said[2] and os.path.isfile(os.path.join(d, "mine.old-1.json")), "an earlier shot list was lost"
    write(cut={"length": 12, "lift": 3, "name": 10, "shots": [{"t": 0, "shot": "worlds", "clip": 1, "parts": [{"shot": "material", "type": [{"text": "$word", "label": "日本"}]}]}, {"t": 3, "clip": 1}]})
    assert "no glyph for" in run("stills", spec, "1", ok=False), "letters the font lacks went into the film as boxes"
    write(product=[{"src": "wide.png", "box": [10, 36.6, 90, 67.8]}], length=15, model="studio")
    out = os.path.join(d, "w.jpg")
    run("stills", spec, "14", "--out", out)
    held = lambda t: (t[..., 2].astype(int) - t[..., 1] > 60).any(0)
    red = held(cv2.imread(out))
    assert .44 < red.mean() < .97 and not red[:6].any() and not red[-6:].any(), f"the wide product is not whole at the end ({red.sum()} of {len(red)} columns)"
    for n, v in ("stone", 90), ("sand", 150):
        cv2.imwrite(os.path.join(d, n + ".png"), np.random.default_rng(v).normal(v, 9, (1920, 1080, 1)).repeat(3, 2).clip(0, 255).astype(np.uint8))
    shots = [dict(shot="stage", clip="lead", size=[860, 800], ground="bone", slide=150, move="surge"), dict(shot="stage", clip="lead", size=[900, 700], ground="stone", slide=-150, move="rush"),
             dict(shot="worlds", clip="lead", size=[800], parts=[{"shot": "material", "clip": 0}, {"shot": "material", "clip": 1}]), dict(shot="product", clip="lead", size=[1240, 1320], at="heart")]
    with open(os.path.join(d, "whole.json"), "w") as f:
        json.dump(dict(length=12, lift=3, name=10, music="nightfall", style="studio", shots=[{"t": 3 * i, **s} for i, s in enumerate(shots)]), f)
    write(product=[{"src": "wide.png", "box": [10, 36.6, 90, 67.8]}], textures=[{"src": "stone.png"}, {"src": "sand.png"}], cut="whole.json")
    run("stills", spec, "0.1", "2.8", "3.1", "5.8", "6.5", "7.5", "8.5", "--out", out)
    for i, t in enumerate(np.hsplit(cv2.imread(out), 7)):
        red = held(t)
        assert .5 < red.mean() < .97 and not red[:3].any() and not red[-3:].any(), f"picture {i}: the wide product is cut off ({red.mean():.2f} of the frame)"


def sound(d):
    """the person's own track: the lift is found where the level jumps (20 s)"""
    spec, write = brief(d)
    film, cuts, director = engine()
    wav, out = os.path.join(d, "m.wav"), os.path.join(d, "mix.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=220:d=50", "-af", "volume='if(lt(t,20),0.05,0.8)':eval=frame", wav], check=True)
    write(music={"src": "m.wav"}, model="calm")
    sp, _ = film.read_spec(spec)
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-ac", "2", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32).reshape(-1, 2)
    assert film.find_lift(x.astype(float), 10.0) == 20.0
    film.setup(spec, "calm")
    assert all(0 < t < film.END and k in film.SOUND for t, k in film.cues())
    film.mix(sp, out)
    assert abs(film.loudness(out) + 14.5) < 1.5
    write(music="calm-petrichor", length=47, model="sunlit")          # a track cut for a 30 s film goes on in a longer one
    film.setup(spec)
    film.mix(film.S["spec"], out)
    y = film.decode(out).mean(1)
    level = [10 * np.log10((y[k * film.SR:(k + 1) * film.SR] ** 2).mean() + 1e-12) for k in range(3, 43)]
    assert min(level) > -45, f"a silent second in the music: {np.round(level)}"
    # a film longer than its track, with a sound of its own and an end on the last stroke: no hole, and the end is quiet
    shutil.copy(os.path.join(HERE, "..", "bank", "sfx", "tick-shutter.mp3"), os.path.join(d, "cap.mp3"))
    plan = os.path.join(d, "cut.json")
    write()
    run("plan", spec, "--model", "velocity", "--length", "75", "--out", plan)
    with open(plan, encoding="utf-8") as f:
        cut = json.load(f)
    beat = 60 / next(t["bpm"] for t in film.tracks() if t["id"] == cut["music"])
    assert abs((cut["name"] - cut["lift"]) / beat * 2 - round((cut["name"] - cut["lift"]) / beat * 2)) < .03, "the name is not on the beat"
    cut["shots"][2]["sound"], cut["finish"] = {"src": "cap.mp3", "at": .2}, "stroke"
    with open(plan, "w", encoding="utf-8") as f:
        json.dump(cut, f)
    write(cut="cut.json")
    film.S.clear()
    film.setup(spec, None)
    sp = film.S["spec"]
    film.mix(sp, out)
    x = film.decode(out)[:, 0]
    level = [10 * np.log10((x[int(t * film.SR):int((t + .5) * film.SR)] ** 2).mean() + 1e-9) for t in np.arange(0, 74.5, .5)]
    assert min(level[int(cut["lift"] * 2):int(cut["name"] * 2)]) > -34 and level[-1] < -30, f"a hole in the sound {level}"
    cut["shots"][2]["sound"] = {"src": "gone.wav"}
    with open(plan, "w", encoding="utf-8") as f:
        json.dump(cut, f)
    assert 'no sound "gone.wav"' in run("stills", spec, "1", ok=False)
    # every track with a tempo has its strokes where that tempo puts them, counted from the lift. Finds a tempo some percent off, not one 4/3 or 1.5 times wrong
    from scipy.ndimage import maximum_filter1d
    from scipy.signal import stft

    def caught(t):
        """how much more happens where the beat should be than at any other moment"""
        x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(film.BANK, "music", t["file"]), "-ac", "1", "-ar", "22050", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
        f, at, z = stft(x, 22050, nperseg=1024, noverlap=896)
        z, e = np.abs(z), np.geomspace(30, 10000, 33)
        b = np.stack([z[(f >= lo) & (f < hi)].sum(0) for lo, hi in zip(e, e[1:])])
        b = np.log1p(200 * b / b.max())
        o = np.r_[0, np.maximum(0, b[:, 2:] - b[:, :-2]).sum(0), 0]
        o = np.maximum(0, o - np.convolve(o, np.ones(68) / 68, "same"))
        m = maximum_filter1d(o, 13)
        p = 60 / t["bpm"]
        p *= 2 if p < .44 else 1
        return t["id"], round(float(np.interp(np.arange(t["lift"], min(at[-1] - 1, t["lift"] + 40), p), at, m).mean() / m[(at > 1) & (at < at[-1] - 1)].mean()), 2)
    with ThreadPoolExecutor(8) as P:
        beats = dict(P.map(caught, [t for t in film.tracks() if t["bpm"] and not t.get("fixed")]))
    print("strokes on the beat:", beats)
    assert min(beats.values()) > 1.15, f"a wrong tempo in music.json: {beats}"


def safety(d):
    """bad input stops with a sentence, a killed worker ends the job, a stopped render leaves the earlier film alone"""
    spec, write = brief(d)
    film, _, _ = engine()
    write(brand="日本")
    assert 'set "font" in film.json' in run("prep", spec, ok=False)
    write(brand="سلام")
    assert "right to left" in run("prep", spec, ok=False)
    write(cut={"length": 8, "lift": 3, "name": 6, "shots": [{"t": 0, "shot": "callouts", "marks": [{"at": "top", "text": "日本"}]}, {"t": 3}]})
    assert "no glyph" in run("stills", spec, ok=False)
    write(product=[{"src": "gone.mp4"}])
    assert "no such file" in run("prep", spec, ok=False)
    write(length=8, model="studio")
    try:
        with film.pool(2, spec, None) as P:
            list(P.map(os._exit, [1]))
        raise AssertionError("a dead worker went unnoticed")
    except SystemExit as e:
        assert "--workers 1" in str(e)
    keep = os.path.join(d, "keep.mp4")
    with open(keep, "wb") as f:
        f.write(b"the good film")
    p = subprocess.Popen([sys.executable, FILM, "draft", spec, "--workers", "2", "--out", keep], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    p.stdout.readline()             # the first word on its progress: it is rendering
    p.kill()
    p.communicate(timeout=30)       # returns when nobody holds its output any more: its workers and its ffmpeg left with it
    with open(keep, "rb") as f:
        assert f.read() == b"the good film", "a stopped render destroyed the earlier film"


def clips(d):
    """what comes in: true colours, a new screen under an old name, frames cut once, common slips in the brief; and a whole draft, start to end"""
    spec, write = brief(d)
    film, _, _ = engine()
    for n, tags in ("tagged", ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]), ("plain", []):          # HD video as cameras write it, with and without its colour label
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=0xC81E1E:s=1080x1920:d=3:r=25", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", *tags, os.path.join(d, n + ".mp4")], check=True)
        write(product=[{"src": n + ".mp4", "box": [30, 30, 70, 70], "outline": False}])
        c = film.load_clips(*film.read_spec(spec))[0]
        rgb = film.raw(c["dir"], 5)[900, 500][::-1].astype(int)
        assert np.abs(rgb - (200, 30, 30)).max() < 6, f"{n}: a red of 200 30 30 comes in as {rgb}"
    one = c["dir"]
    write(product=[{"src": "plain.mp4", "box": [30, 31, 70, 70], "outline": False}])
    two = film.load_clips(*film.read_spec(spec))[0]["dir"]
    assert one != two and os.path.samefile(os.path.join(one, "0003.jpg"), os.path.join(two, "0003.jpg")), "another box cuts the same frames again"
    shutil.rmtree(os.path.join(d, "film-work"))
    ps = [subprocess.Popen([sys.executable, FILM, "prep", spec], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for _ in range(3)]
    said = [p.communicate(timeout=200)[0] for p in ps]
    assert not any(p.returncode for p in ps), "three runs on the same clips disturb each other: " + "\n".join(said)[-600:]
    assert not [f for f in os.listdir(os.path.join(d, "film-work")) if "." in f], "half a clip folder is left behind"
    for colour in (40, 200, 40), (200, 60, 40):
        cv2.imwrite(os.path.join(d, "app.png"), np.full((900, 420 + colour[0], 3), colour, np.uint8))
        write(product=[{**BOXED[0], "screen": {"src": "app.png", "quad": [[36, 46], [64, 46], [64, 74], [36, 74]]}}])
        c = film.load_clips(*film.read_spec(spec))[0]
        got = film.raw(c["dir"], 1)[1150, 540].astype(int)
        assert got.argmax() == np.argmax(colour), f"the screen shows an earlier picture: {got} for {colour}"
        assert not [f for f in os.listdir(c["dir"]) if f.startswith("s0")], "the recording's frames are left behind"
    assert film.contour(dict(edge=c["edge"]), np.float32([[1, 0, 0], [0, 1, 0]]), *film.orbit(0, 90)(np.float64(.5), 0.)).dtype == np.float32, "doubles in the picture stop OpenCV 4"
    # a product that moves through its clip: the line goes along, and another `from` is another cut
    raw = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "540x960", "-r", "30", "-i", "-", "-crf", "12", "-pix_fmt", "yuv420p", os.path.join(d, "go.mp4")], stdin=subprocess.PIPE)
    skin = np.random.default_rng(1).integers(20, 235, (12, 8, 3), np.uint8)
    for i in range(90):
        im = np.full((960, 540, 3), 170, np.uint8)
        im[380:680, 120 + i:320 + i] = cv2.resize(skin, (200, 300), interpolation=cv2.INTER_NEAREST)
        raw.stdin.write(im.tobytes())
    raw.stdin.close()
    raw.wait()
    still = film.load_clips(*film.read_spec(spec))[0]
    write(product=[{"src": "go.mp4", "box": [22, 39, 60, 71.5]}])
    go = film.load_clips(*film.read_spec(spec))[0]
    assert still["track"] is None and go["track"] is not None, "a moving product is taken for a still one"
    went, true = film.follow(go, np.float32([[1, 0, 0], [0, 1, 0]]), 2.) @ (0, 0, 1), 60 * go["sw"] / 540
    assert abs(went[0] - true) < 6 and abs(went[1]) < 6, f"the line went {went}, the product {true:.0f} px to the right"
    write(product=[{"src": "go.mp4", "from": 1, "box": [40, 39, 79, 71.5]}])
    later = film.load_clips(*film.read_spec(spec))[0]
    assert np.abs(film.raw(later["dir"], 1).astype(int) - film.raw(go["dir"], 1)).mean() > 3, "`from` changes nothing"
    write(product="p.png", textures=["p.png"], air="p.png", date=2026)
    sp, cs = film.read_spec(spec)
    assert sp["date"] == "2026" and [c["id"] for c in cs] == ["product-1", "texture-1", "air"]
    said = run("prep", spec, ok=False)
    assert "Traceback" not in said and "\nair " in said, said[-300:]
    for wrong, word in (dict(length="24 s"), "number of seconds"), (dict(product=[{"box": [1, 2, 3, 4]}]), "src"), (dict(product=[{"src": "p.png", "box": [60, 10, 40, 90]}]), "percent"), (dict(product=[{"src": "p.png", "box": [60, 10]}]), "percent"):
        write(**wrong)
        said = run("prep", spec, ok=False)
        assert word in said and "Traceback" not in said, said[-300:]
    write(length=6, model="studio")
    p = subprocess.Popen([sys.executable, FILM, "draft", spec, "--workers", "3"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    while not [f for f in os.listdir(d) if f.endswith(".part.wav")] and p.poll() is None:
        time.sleep(.05)
    write(length=6, model="street", brand="OTHER", product=[{"src": "gone.mp4"}])           # the next brief, written while this one renders
    said = p.communicate(timeout=300)[0]
    out = os.path.join(d, "testbrand-studio-6s-draft.mp4")
    assert p.returncode == 0 and os.path.isfile(out), said[-600:]
    tags = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,pix_fmt,color_range,color_space,duration", "-of", "json", out], capture_output=True, text=True).stdout
    v, a = sorted(json.loads(tags)["streams"], key=lambda s: s["codec_type"], reverse=True)
    assert (v["width"], v["pix_fmt"], v["color_range"], v["color_space"]) == (540, "yuv420p", "tv", "bt709") and abs(float(v["duration"]) - 6) < .1 and abs(float(a["duration"]) - 6) < .1, tags


def smooth(d):
    """60 pictures a second, each one new: clips keep their own rate, what moves in them moves between their frames too"""
    spec, write = brief(d)
    film, _, _ = engine()
    skin = cv2.resize(np.random.default_rng(1).integers(20, 235, (12, 8, 3), np.uint8), (200, 300), interpolation=cv2.INTER_CUBIC)

    def shot(x):
        im = np.full((960, 540, 3), 170, np.uint8)
        return cv2.warpAffine(skin, np.float32([[1, 0, x], [0, 1, 330]]), (540, 960), dst=im, borderMode=cv2.BORDER_TRANSPARENT)
    for rate in 30, 60, 120:
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "540x960", "-r", str(rate), "-i", "-", "-crf", "8", "-pix_fmt", "yuv420p", os.path.join(d, f"go{rate}.mp4")], stdin=subprocess.PIPE)
        for i in range(rate):
            p.stdin.write(shot(40 + 240 * i / rate).tobytes())
        p.stdin.close()
        assert not p.wait()
    assert [film.pace(os.path.join(d, f"go{r}.mp4")) for r in (30, 60, 120)] == [30, 60, 60], "a clip loses its own frames"
    box = dict(box=[5, 33, 47, 68], outline=False)
    write(product=[{"src": "go30.mp4", **box}, {"src": "go60.mp4", **box}], length=6, model="studio")
    film.setup(spec)
    c, fine = film.load_clips(*film.read_spec(spec))
    got, true, a, b = (film.frame(k, t) / k["gain"] for k, t in ((c, 10.5 / 30), (fine, 21 / 60), (c, 10 / 30), (c, 11 / 30)))
    off = lambda q: float(np.abs(q - true).mean())
    assert off(got) < .5 * off((a + b) / 2), f"between two frames of a clip everything is double: {off(got):.4f} off, a plain mix {off((a + b) / 2):.4f}"
    assert film.FPS == 60
    s = [x[0] for x in film.S["segs"]] + [film.END]
    t = max(zip(s, s[1:]), key=lambda v: v[1] - v[0])[0] + .8
    pics = [cv2.resize(film.scene(t + i / 60), (270, 480), interpolation=cv2.INTER_AREA) for i in range(9)]
    step = [float(np.abs(p - q).mean()) for p, q in zip(pics, pics[1:])]
    assert min(step) > .3 * max(step) > 0, f"pictures come twice: {step}"
    flat = np.full((film.H, film.W, 3), .4, np.float32)
    g = [film.grade(flat.copy(), i / 60).astype(int) for i in range(4)]
    assert all(np.abs(p - q).mean() > .5 for p, q in zip(g, g[1:])), "the grain stands still for more than one picture: the encoder then holds slow movement"
    slow = os.path.join(d, "slow.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(d, "go30.mp4"), "-f", "lavfi", "-i", "sine=d=1", "-shortest", slow], check=True)
    assert not film.check(slow, True), "a film with 30 pictures a second passes as finished"


PARTS = [free, fixed, bank, clips, smooth, joins, shapes, safety, sound]


def part(f):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        f(d)


if __name__ == "__main__":          # the workers import this file
    todo = [f for f in PARTS if not sys.argv[1:] or f.__name__ in sys.argv[1:]]
    if not todo:
        sys.exit("no such part; there are " + ", ".join(f.__name__ for f in PARTS))
    if len(todo) == 1:
        part(todo[0])
        print("PASS", todo[0].__name__)
        sys.exit()
    film = engine()[0]
    with ThreadPoolExecutor(max(1, film.workers() // 3)) as P:          # each part in a process of its own, as many at once as the memory allows
        rs = list(P.map(lambda f: subprocess.run([sys.executable, os.path.abspath(__file__), f.__name__], capture_output=True, text=True, errors="replace"), todo))
    for r in rs:
        print((r.stdout + r.stderr[-2500:]).strip())
    print("FAIL" if any(r.returncode for r in rs) else "PASS")
    sys.exit(any(r.returncode for r in rs))
