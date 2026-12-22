#!/usr/bin/env python3
"""Find, fetch and cut a music bed for a teaser from Openverse (CC0 and CC BY only, no account).

  python3 music.py search "dark minimal pulse"            list candidates (id, seconds, licence, title)
  python3 music.py get <id> --out assets/audio/music.m4a --length 17.0 [--start 0]
                                                            download, cut, fade in 0.4 s / out 0.38 s,
                                                            and append the credit to ./CREDITS.md (run it from the
                                                            project folder; delete the template's old Music section)

Only search results between 12 s and 240 s are listed. Pick by ear when you can; otherwise prefer a track
whose title or tags say pulse, minimal, ambient or cinematic, and check it with `npx hyperframes beats`.
Openverse allows about 20 anonymous searches a minute: search once or twice, not in a loop.
"""
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.openverse.org/v1/audio/"
UA = {"User-Agent": "teaser-skill/1.0"}


def fetch_json(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            sys.exit("Openverse rate limit (HTTP 429): wait a few minutes, or use the template's music, "
                     "the person's own track, or a synthesized bed (sfx.py --bed)")
        raise
    except urllib.error.URLError as e:
        sys.exit(f"Openverse unreachable ({e.reason}): use the template's music or sfx.py --bed")


def search(query):
    q = urllib.parse.urlencode({"q": query, "license": "cc0,by", "page_size": 20})
    rows = []
    for r in fetch_json(f"{API}?{q}").get("results", []):
        secs = round((r.get("duration") or 0) / 1000)
        if 12 <= secs <= 240 and r.get("license") in ("cc0", "by"):
            rows.append((r["id"], secs, r["license"], (r.get("title") or "untitled")[:48], (r.get("creator") or "unknown")[:24]))
    for row in rows:
        print("%s  %4ss  %-3s  %s  (%s)" % row)
    if not rows:
        print("no usable results: try other words (cinematic, pulse, ambient, minimal, loop)")


def get(track_id, out, length, start):
    meta = fetch_json(f"{API}{track_id}/")
    if meta.get("license") not in ("cc0", "by"):
        sys.exit("refusing: licence is %s, only cc0 and by are allowed" % meta.get("license"))
    title, creator = meta.get("title") or "untitled", meta.get("creator") or "unknown"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    raw = out + ".download"
    with urllib.request.urlopen(urllib.request.Request(meta["url"], headers=UA), timeout=60) as r, open(raw, "wb") as f:
        f.write(r.read())
    have = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", raw], capture_output=True, text=True).stdout.strip()
    if re.fullmatch(r"[\d.]+", have):  # a track shorter than asked for still fades out at its own end
        length = round(min(length, float(have) - start), 2)
    if length <= 1:
        os.remove(raw)
        sys.exit(f"the track is only {have} s long: choose an earlier --start")
    fade_out = max(0.0, length - 0.38)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", raw, "-vn", "-t", str(length),
                    "-af", f"afade=t=in:d=0.4,afade=t=out:st={fade_out:.2f}:d=0.38", "-ar", "48000", out], check=True)
    os.remove(raw)
    lic = "CC0 1.0 (no attribution needed)" if meta["license"] == "cc0" else f"CC BY {meta.get('license_version', '4.0')}"
    credit = (f"\n## Music\n\n`{os.path.basename(out)}`: \"{title}\" by {creator}, "
              f"{length:g} s from {start:g} s.\nSource: {meta.get('foreign_landing_url')}\nLicence: {lic}, {meta.get('license_url')}\n")
    if meta["license"] == "by":
        credit += f"Caption credit: Music: \"{title}\" by {creator}, {lic}.\n"
    with open("CREDITS.md", "a", encoding="utf-8") as f:
        f.write(credit)
    print(f"wrote {out} ({length:g} s); credit appended to ./CREDITS.md (remove any older Music section there); licence {lic}")


def main(argv):
    if len(argv) >= 2 and argv[0] == "search":
        search(" ".join(argv[1:]))
    elif len(argv) >= 2 and argv[0] == "get":
        args = argv[1:]
        opt = lambda k, d: args[args.index(k) + 1] if k in args else d
        get(args[0], opt("--out", "assets/audio/music.m4a"), float(opt("--length", "17.0")), float(opt("--start", "0")))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
