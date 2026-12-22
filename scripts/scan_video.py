#!/usr/bin/env python3
"""Look inside a product video before cutting a teaser from it (ffmpeg only).

usage: python3 scan_video.py <video> [<out_dir>] [--step 1.0]

Prints the video's size, length and shot changes, then one line per sampled moment: time, brightness (Y 0-255),
motion (mean frame difference) and sharpness (edge energy). Writes <out_dir>/<name>-sheet.jpg, a contact sheet
with the time on every frame, so you can look at it and pick moments for the pack slots:
  hero        the steadiest, sharpest whole-product moment
  detail-a/b  close moments, or a wide moment used with "zoom": 2-3 and "focus" on the part that matters
  alt         a second angle or a moving moment
  clip-a      the moment with the most motion (a turn, a light sweep, a hand)
Then write those as {"src": "...", "from": <time>, "zoom": .., "focus": [x, y]} in teaser.json.
"""
import os
import re
import subprocess
import sys


def ff(args):
    return subprocess.run(["ffmpeg", "-hide_banner"] + args, capture_output=True, text=True, errors="replace").stderr


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:stream_side_data=rotation:format=duration", "-of", "default=nw=1", path],
                         capture_output=True, text=True, errors="replace").stdout
    d = dict(l.split("=", 1) for l in out.split() if "=" in l)
    w, h = int(d.get("width", 0)), int(d.get("height", 0))
    if float(d.get("rotation", 0)) % 180:  # a phone stores an upright film lying down, with a turn flag
        w, h = h, w
    return w, h, float(d["duration"]) if d.get("duration", "N/A") != "N/A" else None  # None: a recording that does not say


def main():
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        print(__doc__)
        sys.exit(1)
    src = a[0]
    out = a[1] if len(a) > 1 and not a[1].startswith("-") else os.path.dirname(os.path.abspath(src))
    step = float(a[a.index("--step") + 1]) if "--step" in a else 1.0
    w, h, dur = probe(src)
    if not w or dur == 0:
        sys.exit("no picture in %s" % src)

    # per-frame stats at 4 fps: brightness, motion (YDIF), sharpness (edge-detected brightness)
    vf = "fps=4,scale=320:-2,format=yuv420p,signalstats,metadata=print:key=lavfi.signalstats.YAVG,metadata=print:key=lavfi.signalstats.YDIF"
    st = ff(["-i", src, "-vf", vf, "-f", "null", "-"])
    yavg = [float(x) for x in re.findall(r"YAVG=([0-9.]+)", st)]
    ydif = [float(x) for x in re.findall(r"YDIF=([0-9.]+)", st)]
    dur = dur or len(yavg) / 4
    if not dur:
        sys.exit("cannot read %s" % src)
    print("%s  %dx%d  %.1f s  (%s)" % (os.path.basename(src), w, h, dur, "vertical" if h > w else "horizontal"))
    log = ff(["-i", src, "-vf", "scale=160:-2,select='gt(scene,0.3)',showinfo", "-f", "null", "-"])
    cuts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", log)]
    print("shot changes: %s" % (", ".join("%.2f" % c for c in cuts) or "none (one continuous shot)"))

    ed = ff(["-i", src, "-vf", "fps=4,scale=320:-2,edgedetect=low=0.08:high=0.2,format=yuv420p,signalstats,metadata=print:key=lavfi.signalstats.YAVG",
             "-f", "null", "-"])
    edge = [float(x) for x in re.findall(r"YAVG=([0-9.]+)", ed)]
    n = min(len(yavg), len(ydif), len(edge))
    print("   time   bright  motion  sharp")
    t = 0.0
    while t < dur - 0.05 and n:
        k0, k1 = int(t * 4), min(n, int((t + step) * 4))
        if k1 <= k0:
            break
        m = lambda v: sum(v[k0:k1]) / (k1 - k0)
        print("  %5.1f   %5.0f   %5.1f   %5.1f" % (t, m(yavg), m(ydif), m(edge)))
        t += step

    os.makedirs(out, exist_ok=True)
    cols = 6
    frames = max(6, min(36, int(dur / step)))
    rows = (frames + cols - 1) // cols
    sheet = os.path.join(out, os.path.splitext(os.path.basename(src))[0] + "-sheet.jpg")
    font = "drawtext=text='%{pts\\:hms}':x=6:y=6:fontsize=22:fontcolor=yellow:box=1:boxcolor=black@0.6"
    r = ff(["-y", "-i", src, "-vf", "fps=%f,scale=240:-2,%s,tile=%dx%d" % (frames / dur, font, cols, rows), "-frames:v", "1", "-update", "1", sheet])
    if not os.path.exists(sheet):  # drawtext needs a font config; fall back to an unlabelled sheet
        ff(["-y", "-i", src, "-vf", "fps=%f,scale=240:-2,tile=%dx%d" % (frames / dur, cols, rows), "-frames:v", "1", "-update", "1", sheet])
        print("sheet (unlabelled: frame k is at %.2f s x k): %s" % (dur / frames, sheet))
    else:
        print("sheet: %s" % sheet)


if __name__ == "__main__":
    main()
