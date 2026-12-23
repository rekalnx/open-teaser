#!/usr/bin/env python3
"""Teaser QA on a rendered video. Needs only Python 3 and ffmpeg/ffprobe.

Usage: python3 qa.py <video.mp4> [--cuts 3.6,5.4,...] [--sheet sheet.jpg] [--json]

--cuts: the scene-change times from your beat sheet (read from build.json when the video sits in a build.py project). Without it, cuts are
detected from frame differences, which also catches instant text swaps and
misses motion-matched cuts, so pass --cuts whenever you know them.

Measures what the teaser rules in references/qa.md can check from the file:
length, frame size, first frame not black (vertical), cut count and shot
lengths, where the last cut (end card) lands, how long the end card holds
still, loudness and peak, the level drop just before the end card, and how
much of each frame carries a lit picture (imagery).
Writes a contact sheet (2 frames/s) for a visual pass. Exit code 1 on FAIL.
"""
import json
import os
import re
import subprocess
import sys


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace")


def probe(path):
    r = run(["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_type,width,height,r_frame_rate:format=duration", "-of", "json", path])
    d = json.loads(r.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s["codec_type"] == "video"), None)
    if v is None:
        sys.exit(f"FAIL  {path}: no video stream (missing file or failed render?) {r.stderr.strip()[:200]}")
    num, den = v["r_frame_rate"].split("/")
    return {"duration": float(d["format"]["duration"]), "w": v["width"], "h": v["height"],
            "fps": float(num) / float(den), "audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def first_luma(path):
    r = run(["ffmpeg", "-hide_banner", "-i", path, "-frames:v", "1", "-vf",
             "signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-f", "null", "-"])
    m = re.search(r"YAVG=([\d.]+)", r.stderr + r.stdout)
    return float(m.group(1)) if m else None


def frame0_contrast(path):
    """Strongest detail away from the median of frame 0 (grey, 270 px wide): a black or
    empty-gradient frame scores ~0-15, any visible subject or word scores far higher."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-frames:v", "1", "-vf",
                          "scale=270:-2,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    px = sorted(raw)
    # both ways: dark type on a bright colour block counts as much as light type on black
    return max(px[int(len(px) * 0.999)] - px[len(px) // 2], px[len(px) // 2] - px[int(len(px) * 0.001)]) if px else 0


def imagery(path, dur, n=24):
    """Median share of each frame (before the end card) that is lit: brighter than the frame's
    median by 24 levels or brighter than 60. Measured: ten brand teasers 3.8-100%, flat icon-on-black
    teasers 1.3-1.6%, the product template 20.6%."""
    p = probe(path)
    w, h = 160, 2 * round(80 * p["h"] / p["w"])        # the limit was measured on frames this wide: smaller, thin lines melt into the ground
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{0.03 * dur:.2f}", "-t", f"{0.80 * dur:.2f}", "-i", path, "-vf", f"fps={n / (0.80 * dur):.4f},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    shares = []
    for raw in (out[i:i + w * h] for i in range(0, len(out) - w * h + 1, w * h)):
        med = sorted(raw)[len(raw) // 2]
        shares.append(sum(1 for v in raw if v > med + 24 or v > 60) / len(raw))
    return sorted(shares)[len(shares) // 2] * 100 if shares else None


def cuts(path, w=72, h=128):
    """Hard cuts from frame differences. ffmpeg's scene score misses cuts between
    dark, minimal frames, so: mean absolute difference of consecutive 72x128 grey
    frames, and a cut is a frame whose difference is a spike against its neighbours."""
    fps = 30          # the limits below were measured on films with 30 pictures a second
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={fps},scale={w}:{h},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    n = w * h
    frames = [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]
    d = [0.0] + [sum(abs(a - b) for a, b in zip(f0, f1)) / n for f0, f1 in zip(frames, frames[1:])]
    out = []
    for i in range(1, len(d)):
        nb = sorted(d[max(1, i - 3):i] + d[i + 1:i + 4])
        ref = nb[len(nb) // 2] if nb else 0.0
        if d[i] > 1.0 and d[i] > 2.5 * ref + 0.3:
            t = i / fps
            if not out or t - out[-1] >= 0.2:
                out.append(t)
    return out, d, fps


def freeze_tail(path, dur):
    r = run(["ffmpeg", "-hide_banner", "-i", path, "-vf", "freezedetect=n=0.002:d=0.5",
             "-an", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", r.stderr)]
    if starts and len(ends) < len(starts):  # last freeze runs to the end
        return dur - starts[-1]
    return 0.0


def loudness(path):
    r = run(["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    p = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", tail)
    return (float(i.group(1)) if i else None, float(p.group(1)) if p and p.group(1) != "-inf" else None)


def rms(path, a, b):
    if b <= a:
        return None
    r = run(["ffmpeg", "-hide_banner", "-ss", f"{max(a, 0):.3f}", "-t", f"{b - a:.3f}", "-i", path, "-vn",
             "-af", "astats=measure_overall=RMS_level:measure_perchannel=0", "-f", "null", "-"])
    m = re.findall(r"RMS level dB: (-?[\d.]+|-inf)", r.stderr)
    return float(m[-1]) if m and m[-1] != "-inf" else -120.0


def sheet(path, out, dur):
    rows = max(1, -(-int(dur * 2 + 0.999) // 10))  # 2 frames/s, 10 per row, enough rows for the whole film
    run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf",
         f"fps=2,scale=216:-2,tile=10x{rows}", "-frames:v", "1", "-update", "1", out])


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(2)
    path = "./" + a[0] if a[0].startswith("-") else a[0]
    sheet_out = a[a.index("--sheet") + 1] if "--sheet" in a else re.sub(r"\.\w+$", "", path) + "_sheet.jpg"
    res, rows = {}, []
    add = lambda lvl, name, msg: rows.append((lvl, name, msg))

    p = probe(path)
    res.update(p)
    vertical = p["h"] > p["w"]
    d = p["duration"]
    add("PASS" if 8 <= d <= 45 else "WARN", "length", f"{d:.2f} s (teasers: 10-30 s, hard limit 45)")
    add("PASS" if min(p["w"], p["h"]) >= 1080 else "WARN", "size", f"{p['w']}x{p['h']}")
    add("PASS" if p["fps"] > 59.9 else "FAIL", "smooth", f"{p['fps']:.2f} fps: every film has 60 (`data-fps=\"60\"` on the root, or `render --fps 60`)")

    y, c = first_luma(path), frame0_contrast(path)
    res["first_frame_luma"], res["first_frame_contrast"] = y, c
    if vertical:
        add("PASS" if c >= 30 else "FAIL", "frame0",
            f"detail contrast {c} (>= 30), mean luma {y}: vertical frame 0 is the thumbnail and hook, never black or empty")
    else:
        add("INFO", "frame0", f"detail contrast {c}, mean luma {y}")

    changes, diffs, fps = cuts(path)
    detected = [round(t, 3) for t in changes if 0.1 < t < d - 0.1]
    res["detected_changes"] = detected
    hush = None
    if "--cuts" not in a:  # a build.py project: its build.json lists the cuts (beside the video or one folder up)
        for bj in (os.path.join(os.path.dirname(os.path.abspath(path)), "build.json"),
                   os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(path))), "build.json")):
            if os.path.exists(bj):
                b = json.load(open(bj, encoding="utf-8"))
                hush = b.get("info_card")  # the music stops before the first of the two ending cards
                a += ["--cuts", ",".join("%.3f" % s["cut"] for s in b.get("shots", []) if s.get("cut")) + ",%.3f" % b["end_card"]]
                break
    if "--cuts" in a:
        cs = sorted(float(x) for x in a[a.index("--cuts") + 1].split(",") if x.strip())
        src = "beat sheet"
    else:
        cs, src = detected, "detected (cuts + instant text swaps; motion-matched cuts can be missed)"
    res["cuts"] = cs
    if "--cuts" in a:
        # a cut you list must show some picture change on that frame (catches typos)
        for c in cs:
            i = round(c * fps)
            near = max(diffs[max(1, i - 1):i + 2] or [0.0])
            if near < 0.3:
                add("WARN", "cut check", f"no picture change at {c:.2f} s: is this cut time right?")
    shots = [b - a_ for a_, b in zip([0.0] + cs, cs + [d])]
    if cs:
        hush = hush or cs[-1]
        last = cs[-1]
        res["end_card_at"] = last
        frac = last / d
        add("PASS" if 0.85 <= frac <= 0.95 else "WARN", "end card",
            f"last cut at {last:.2f} s = {frac * 100:.0f}% of length (target 85-95%)")
        add("PASS" if d - last >= 1.98 else "FAIL", "end hold", f"{d - last:.2f} s after last cut (min 2.0 s)")
    else:
        add("WARN", "end card", "no cut found: one continuous shot, check the end card by eye")
    add("INFO", "cuts", f"{len(cs)} cuts from {src}; shots min {min(shots):.2f} / median {sorted(shots)[len(shots) // 2]:.2f} / max {max(shots):.2f} s")
    if vertical and max(shots) > 5:
        add("WARN", "pacing", f"a {max(shots):.1f} s shot: vertical wants a new beat every 2-4 s")

    lit = imagery(path, d)
    res["imagery_pct"] = lit
    if lit is not None:
        add("PASS" if lit >= 3 else "WARN", "imagery",
            f"{lit:.1f}% of a typical frame is lit picture (brand teasers 3.8-100%; small icons on black ~1.5%: "
            f"use the product's own pictures, references/assets.md)")

    still = freeze_tail(path, d)
    res["still_tail"] = still
    add("PASS" if still >= 1.5 else "WARN", "end still", f"final {still:.2f} s frozen (landed end card holds dead still, >= 1.5 s)")

    if p["audio"]:
        i, pk = loudness(path)
        res["lufs"], res["peak"] = i, pk
        add("PASS" if i is not None and -16 <= i <= -9 else "WARN", "loudness", f"{i} LUFS integrated (social target -14, range -16..-9)")
        add("PASS" if pk is not None and pk <= -1.0 else "WARN", "peak", f"{pk} dBFS sample peak (keep <= -1)")
        if cs:
            before, gap = rms(path, hush - 2.0, hush - 0.5), rms(path, hush - 0.35, hush - 0.02)
            res["rms_before_end"], res["rms_gap"] = before, gap
            if gap is not None and gap <= -100:
                add("PASS", "drop", "silent in the 0.35 s before the end card (measured teasers: sound drops before the logo)")
            else:
                drop = (before or 0) - (gap or 0)
                add("PASS" if drop >= 6 else "WARN", "drop", f"level {drop:.1f} dB lower in the 0.35 s before the end card (want >= 6 dB)")
    else:
        add("WARN", "audio", "no audio track")

    sheet(path, sheet_out, d)
    res["sheet"] = sheet_out
    add("INFO", "sheet", f"{sheet_out}: look at every frame before delivering")

    if "--json" in a:
        print(json.dumps({"checks": rows, "data": res}, indent=1))
    else:
        for lvl, name, msg in rows:
            print(f"{lvl:5} {name:10} {msg}")
    sys.exit(1 if any(r[0] == "FAIL" for r in rows) else 0)


if __name__ == "__main__":
    main()
