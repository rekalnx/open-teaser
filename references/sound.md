# Sound

A teaser is half sound. What was measured in the brand teasers (from level and spectrum analysis, nobody listened):

- Big audio jumps sit on visual changes in 7 of 10 films (a bass hit on each segment change, a riser ending as a new section begins). Not tested against chance: treat as strong practice, not proof.
- Level drops before the logo: one film fell ~14 dB in the last 0.4 s before the logo cut; another cut the bass as the logo appeared; endings are quiet.
- One film opened on near-silence for 6 s, then a hit jumped ~25 dB.
- Cuts were not generally on the musical beat (only 1 of 6 films).

## Structure to build

| Moment | Sound |
|---|---|
| Hook | bed (drone or music) fades in over ~1.5 s |
| Each build cut | whoosh starting 0.3 s before the cut (it rides the accelerating exit); a soft hit on the first build cut |
| Reveal | riser across the hero move, ending where the move ends |
| 0.3-0.5 s before the end card | silence: bed fades out (`data-fade-out="0.35"`), nothing else plays |
| End card cut | one hit left to ring out [C], or stay quiet: measured logos mostly arrived in quiet |
| Optional | a tick on each popped word (quiet, 0.3-0.4 volume) |

## Where the sound comes from (in this order)

1. **The person's track**, one they have the rights to.
2. **A track of the bank**: `bank/music`, 15 tracks with their beats or strokes measured, sound effects in `bank/sfx`. Works offline. The composer picks one by itself; for a page made by hand, copy one. Its credit stands in `bank/music/CREDITS.md` and goes into the caption.
3. **A CC0 or CC BY track from Openverse** (no account):
   ```bash
   python3 ${HERMES_SKILL_DIR}/scripts/music.py search "dark minimal pulse"
   python3 ${HERMES_SKILL_DIR}/scripts/music.py get <id> --out assets/audio/music.m4a --length <end-card cut minus 0.32>
   ```
   Run it from the project folder: it cuts the track, adds the fades and appends the credit to `CREDITS.md` there (delete the template's old "78 PULSE" section). Tested: 17.0 s AAC 48 kHz out, credit written. A CC BY track must be credited in the post caption. Prefer rhythmic tracks around 90-120 bpm for a cut-on-beat film.
   The template's track is a 104 bpm pulse: it suits "precise", "bold", "premium". For a calm, soft or warm brief, find a slower track (search "ambient", "calm piano", "warm pad") and move each cut to the nearest beat:
   ```bash
   npx hyperframes beats .     # with the new track in the music slot; writes beats/assets/audio/music.m4a.json
   python3 -c "import json;b=[x['time'] for x in json.load(open('beats/assets/audio/music.m4a.json'))['beats']];print([min(b,key=lambda t:abs(t-c)) for c in (3.31,5.01,6.71,9.39,11.73,13.86,17.32)])"
   ```
   Then move each shot's `data-start`/`data-duration`, its tweens and the sound effects by the same shift. Keep the end card at 85-90% of the length.
4. **The product template's own track** ("78 PULSE", CC BY 4.0, credit in its `CREDITS.md`). It is cut to 17.0 s, with the beat list in `structure.md` sheet E.
5. **Synthesized placeholders** (`scripts/sfx.py`, below), only when nothing else is reachable. Say so in the delivery note.

Sound effects come from the library bundled with HyperFrames (Pixabay Content License, no attribution needed). It works offline:

```bash
npx hyperframes media-use resolve --type sfx --intent "impact-bass-1" --local-only --project .
```

It copies the file into `assets/sfx/`. Useful names: `impact-bass-1`, `impact-bass-2`, `riser`, `whoosh-cinematic`, `whoosh-short`. A sound's loudest moment is not its start. Place the file so its **peak** lands on the cut:

| File | Length | Peak after start | Use |
|---|---|---|---|
| impact-bass-1 | 2.12 s | 0.10 s | on a reveal or the end card: start 0.1 s early |
| impact-bass-2 | 2.59 s | 1.85 s | a slow swell into a hit |
| riser | 10.03 s | 3.0 s | trim, or start 3 s before the moment |
| whoosh-cinematic | 5.54 s | 2.9 s | start 2.9 s before the reveal |
| whoosh-short | 0.57 s | 0.15 s | start 0.15 s before a cut |

Then cut to the music: `npx hyperframes beats <project> --json` lists beat times when the audio clip is marked `data-timeline-role="music"`. Put every cut on a beat (the template's cuts are its track's beats 7, 10, 13, 18, 22, 26 and 32).

## Placeholder sound

```bash
python3 ${HERMES_SKILL_DIR}/scripts/sfx.py <project>/assets/audio --bed <end-card cut minus 0.4> --riser <hero move length>
```

Writes `bed.wav`, `riser.wav`, `hit.wav`, `tick.wav`, `whoosh.wav`, synthesized with ffmpeg. Set each `<audio>` clip's `data-duration` to its file's length (bed = `--bed`, riser = `--riser`, hit 1.8, whoosh 0.5, tick 0.12), or `check` warns `clip_media_fit`. The template does not use `tick.wav`; add it on popped words if wanted. They are functional placeholders, generated without anyone listening: say so in the delivery note and offer to swap in licensed audio.

Each one is an `<audio>` clip with an `id`:

```html
<audio id="sfx-bed" class="clip" src="assets/audio/bed.wav" data-start="0" data-duration="12.4" data-volume="1.0" data-fade-out="0.35" data-track-index="2"></audio>
<audio id="sfx-hit2" class="clip" src="assets/audio/hit.wav" data-start="12.8" data-duration="1.8" data-volume="0.9" data-track-index="4"></audio>
```

## With the person's music

- Use only a track they supplied and are licensed to use, or one from `music.py`.
- Mark it `data-timeline-role="music"`; `npx hyperframes beats <project> --json` gives beat times. Place the end-card cut and the reveal start on strong beats or a phrase change; leave the rest of the cuts where the picture wants them.
- Make the drop: end the music (`data-fade-out` 0.3 s) 0.3-0.5 s before the end card, or duck it with a `data-automation` volume lane, and let the hit land on the cut.

## Mix targets (checked by `qa.py`)

- Integrated loudness about -14 LUFS (accept -16 to -9).
- Sample peak at or below -1 dBFS.
- At least 6 dB lower in the 0.35 s before the end card than in the 2 s before that.

`vertical-15s` volumes (bed 1.0, whoosh 0.5, hits 0.45/0.9, riser 0.55) measured -13.5 LUFS and a -2.1 dBFS peak with the placeholder files. `product-20s` (music 0.9, whooshes 0.4/0.5, hits 0.45/0.9) measured -13.3 LUFS, a -1.4 dBFS peak and a 45.9 dB drop. Loudness numbers can shift slightly between ffmpeg versions.
