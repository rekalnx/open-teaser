#!/usr/bin/env python3
"""Generate placeholder teaser sound design with ffmpeg only (no Python deps).

Usage: python3 sfx.py <out_dir> [--bed SECONDS] [--riser SECONDS]

--bed: end-card cut time minus 0.4 (the bed stops before the silence gap).
--riser: the riser clip's slot length = the hero move length. Defaults 15 / 2.2.
Each <audio> clip's data-duration must equal its file length, or check warns clip_media_fit.

Writes: bed.wav (low drone), riser.wav (rising sweep), hit.wav (sub impact),
tick.wav (short blip), whoosh.wav (air pass). 48 kHz stereo.

These are synthesized placeholders: nobody has listened to them during
authoring. Replace them with licensed music/SFX when the person supplies some.
"""
import os
import subprocess
import sys


def ff(expr, dur, out, post=""):
    af = f"aevalsrc='{expr}':s=48000:d={dur}"
    chain = "aformat=channel_layouts=stereo"
    if post:
        chain = post + "," + chain
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", af, "-af", chain, out]
    subprocess.run(cmd, check=True)


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    out = args[0]
    bed = float(args[args.index("--bed") + 1]) if "--bed" in args else 15.0
    riser = float(args[args.index("--riser") + 1]) if "--riser" in args else 2.2
    os.makedirs(out, exist_ok=True)
    p = lambda n: os.path.join(out, n)

    # Low drone: three detuned partials of A1 with a slow swell, lowpassed.
    ff(f"(0.5*sin(2*PI*55*t)+0.3*sin(2*PI*82.6*t)+0.22*sin(2*PI*110.3*t)+0.12*sin(2*PI*164.9*t))"
       f"*(0.75+0.25*sin(2*PI*0.18*t))*min(1,t/1.5)*min(1,({bed}-t)/0.4)*0.9",
       bed, p("bed.wav"), "lowpass=f=900")
    # Riser: chirp 180 Hz -> 2.2 kHz plus noise, swelling to the end.
    ff(f"(0.5*sin(2*PI*(180*t+((2200-180)/(2*{riser}))*t*t))+0.35*(random(0)*2-1))*pow(t/{riser},2.2)*0.8",
       riser, p("riser.wav"), "highpass=f=150")
    # Sub hit: pitch-dropping sine with click transient.
    ff("(0.9*sin(2*PI*(62*t-18*t*t))*exp(-3.2*t)+0.5*(random(0)*2-1)*exp(-60*t))*0.9",
       1.8, p("hit.wav"), "lowpass=f=4000")
    # Tick: 3 kHz blip.
    ff("sin(2*PI*3000*t)*exp(-90*t)*0.6", 0.12, p("tick.wav"))
    # Whoosh: band-passed noise with a bell envelope.
    ff("(random(0)*2-1)*pow(sin(PI*t/0.5),2)*0.7", 0.5, p("whoosh.wav"),
       "bandpass=f=1400:width_type=o:w=2")
    for n in ("bed", "riser", "hit", "tick", "whoosh"):
        print(p(n + ".wav"))


if __name__ == "__main__":
    main()
