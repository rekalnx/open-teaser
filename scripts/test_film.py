#!/usr/bin/env python3
"""Self-check for film.py on made-up material: python3 test_film.py   (about a minute; also proves the install)

The worst pack on purpose: one flat drawing of a bottle as a photo, no textures, no air, no date.
"""
import json
import os
import subprocess
import sys
import tempfile

import cv2
import numpy as np

FILM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "film.py")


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


with tempfile.TemporaryDirectory() as d:
    spec = os.path.join(d, "film.json")
    base = dict(brand="TESTBRAND", word="hold", line="one line", notes=["one", "two", "three"], product=[{"src": "p.png"}])

    def write(**k):
        with open(spec, "w", encoding="utf-8") as f:
            json.dump({**base, **k}, f)

    bottle(os.path.join(d, "p.png"))
    write()
    assert "NEEDS A BOX" in run("prep", spec, ok=False)
    write(product=[{"src": "p.png", "box": [34, 35.5, 66, 75.5]}])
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
    write(product=[{"src": "p.png", "box": [34, 35.5, 66, 75.5], "outline": False}])
    assert "no outline" in run("prep", spec)
    run("stills", spec, "7.5", "9.4", "10.6", "28", "--model", "rhythm", "--out", os.path.join(d, "n.jpg"))
    # the user's own track: the lift is found where the level jumps (20 s)
    wav = os.path.join(d, "m.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=220:d=50", "-af", "volume='if(lt(t,20),0.05,0.8)':eval=frame", wav], check=True)
    sys.path.insert(0, os.path.dirname(FILM))
    import film
    out = os.path.join(d, "mix.wav")
    write(music={"src": "m.wav"}, model="calm", product=[{"src": "p.png", "box": [34, 35.5, 66, 75.5]}])
    sp, _ = film.read_spec(spec)
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-ac", "2", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32).reshape(-1, 2)
    assert film.find_lift(x.astype(float), 10.0) == 20.0
    film.setup(spec, "calm")
    assert all(0 < t < film.END and k in film.SOUND for t, k in film.cues())
    film.mix(sp, out)
    assert abs(film.loudness(out) + 14.5) < 1.5
    # bad input stops with a sentence, not a traceback
    write(brand="日本")
    assert "no glyph" in run("prep", spec, ok=False)
    write(product=[{"src": "gone.mp4"}])
    assert "no such file" in run("prep", spec, ok=False)
print("PASS")
