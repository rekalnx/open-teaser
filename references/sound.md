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

- Use only a track they supplied and are licensed to use.
- Mark it `data-timeline-role="music"`; `npx hyperframes beats <project> --json` gives beat times. Place the end-card cut and the reveal start on strong beats or a phrase change; leave the rest of the cuts where the picture wants them.
- Make the drop: end the music (`data-fade-out` 0.3 s) 0.3-0.5 s before the end card, or duck it with a `data-automation` volume lane, and let the hit land on the cut.

## Mix targets (checked by `qa.py`)

- Integrated loudness about -14 LUFS (accept -16 to -9).
- Sample peak at or below -1 dBFS.
- At least 6 dB lower in the 0.35 s before the end card than in the 2 s before that.

The template's volumes (bed 1.0, whoosh 0.5, hits 0.45/0.9, riser 0.55) measured -13.5 LUFS, peak -2.1 dBFS with the placeholder files. Loudness numbers can shift slightly between ffmpeg versions.
