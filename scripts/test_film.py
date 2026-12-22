#!/usr/bin/env python3
"""Self-check for film.py on made-up material: python3 test_film.py   (about a minute; also proves the install)

test_film.py NAME runs one part only: fixed, free, shapes, sound, safety.
The worst pack on purpose: flat drawings as photos, no textures, no air, no date.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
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
    assert "outline: ok" in run("prep", spec)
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
        cuts.proof(json.loads(f.read().split("```json")[1].split("```")[0]))         # the example in the guide is a real one
    for name, st in film.styles().items():
        for length in (6, 15, 30, 47, 60, 180):
            for seed in (1, 2):
                for pack in ((6, 3, True, True), (1, 0, False, False)):
                    film.S["spec"] = {**sp0, "product": sp0["product"][:1] * pack[0]}
                    cut = director.plan({**sp0, "length": length, "seed": seed, "style": st}, st, film.tracks(), *pack)
                    cuts.proof(cut)
                    assert 1.5 <= length - cut["name"] <= 3.6, f"{name} {length} s: the name stands too long"
                    ts, shown = [s["t"] for s in cut["shots"]] + [length], []
                    assert length >= 20 or ts[1] <= 3.01, f"{name} {length} s: {ts[1]} s until the first cut"
                    for s, a, b in zip(cut["shots"], ts, ts[1:]):
                        for x in s.get("type", []):
                            if x.get("text", "").startswith(("$word", "$note")):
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
    for m, length in (("noir", "12"), ("street", "17.5"), ("studio", "47")):
        plan = os.path.join(d, m + ".json")
        write()
        run("plan", spec, "--model", m, "--length", length, "--out", plan)
        with open(plan, encoding="utf-8") as f:
            cut = json.load(f)
        write(cut=m + ".json")
        out = os.path.join(d, m + ".jpg")
        run("stills", spec, str(cut["lift"] - 1), str(cut["lift"] + 1.2), str(cut["length"] - 1.5), "--out", out)
        im = [t.mean() for t in np.hsplit(cv2.imread(out)[:480, :810], 3)]
        assert min(im) > 5 and im[1] > im[0] * 1.2, f"{m}: the light does not open at the lift {im}"
    # a cut changed by hand: a wrong name stops with a sentence that lists the right ones
    cut["shots"][0]["light"] = "disco"
    with open(plan, "w", encoding="utf-8") as f:
        json.dump(cut, f)
    said = run("stills", spec, "1", ok=False)
    assert '"disco" is unknown' in said and "whisper" in said and "Traceback" not in said, said[-400:]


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
    write(product=[{"src": "wide.png", "box": [10, 36.6, 90, 67.8]}], length=15, model="studio")
    out = os.path.join(d, "w.jpg")
    run("stills", spec, "14", "--out", out)
    t = cv2.imread(out)[:480, :270].astype(int)
    red = (t[..., 2] - t[..., 1] > 60).any(0)
    assert 120 < red.sum() < 262 and not red[:3].any() and not red[-3:].any(), f"the wide product is not whole at the end ({red.sum()} of 270 columns)"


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
    # every track with a tempo has its strokes where that tempo puts them, counted from the lift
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


PARTS = [free, fixed, shapes, safety, sound]


def part(f):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        f(d)


if __name__ == "__main__":          # the workers import this file
    todo = [f for f in PARTS if not sys.argv[1:] or f.__name__ in sys.argv[1:]]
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
