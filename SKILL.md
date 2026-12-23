---
name: open-teaser
description: Make product teaser, launch, coming-soon and promo videos from the product's own clips or photos, vertical with sound (6-180 s) or 16:9 (up to 24 s).
license: MIT
compatibility: Any agent that can run shell commands, read and write files, and look at images. Needs Python 3 with numpy, scipy, opencv and pillow, plus ffmpeg; the HyperFrames composer also needs Node 22.19 or newer and internet. Linux, macOS, Windows.
metadata:
  version: "5.4.0"
  author: rekalnx
  hermes:
    tags: [creative, video, teaser, launch, promo, motion-graphics, hyperframes, gsap]
    related_skills: [hyperframes]
    category: creative
    requires_toolsets: [terminal]
---

# Teaser

A teaser sells curiosity, not features: one idea, very few words, the product half-hidden, the name and date landing at the very end. It is made of **pictures**: the product's own photos or video, cut at a new scale on every beat, graded into one film, with type that is part of the design.

## Before the first command, in any agent

- **`SKILL_DIR`** in the commands of this skill stands for the folder this SKILL.md is in. Write its absolute path instead; with a space in it, quotes go round the whole script path: `python3 "/my skills/open-teaser/scripts/film.py" list`. On Windows the command may be `python`. Hermes fills it in here: `${HERMES_SKILL_DIR}`; Claude Code here: `${CLAUDE_SKILL_DIR}`. If neither shows a real path, take the folder you read this file from. File names such as `references/film.md` are relative to it too.
- **Work outside it.** The person's clips, `film.json` and the films go into a folder of their own.
- **You must be able to look at pictures** (`prep.jpg`, the stills, the contact sheets). If you cannot open an image, say so and have the person check each sheet.
- **Long commands**: renders take minutes. If your shell stops a command after a while, start it in the background, write its output to a file, and look in.
- **Closed-off shells**: if installing, writing a file or going online is refused, ask the person for that permission instead of working around it.

## 60 pictures a second, always

**Every film that goes to the person has 60 fps**: every length, every style, both engines. Nobody has to ask for it, and it is never lowered to save time, memory or file size; for those there are fewer workers, a shorter film, or a smaller copy that also has 60.

- `film.py final` renders 60 and stops with FAIL on anything else. The composer's pages carry `data-fps="60"`, and `scripts/qa.py` fails a film below it.
- `film.py draft` is a sketch with 15 pictures a second, for order, words and sound. Say so when you send it, and never hand it over as the film.
- Making a smaller copy or converting it (`ffmpeg`)? Keep the rate: no `-r 30`, no `fps=30`. Check with `ffprobe -v error -select_streams v:0 -show_entries stream=avg_frame_rate -of csv=p=0 FILE`: it must say `60/1`.
- Clips may come with 24, 25 or 30: both engines make the pictures between them. Clips filmed with 60 look best, so ask for that setting when somebody still has to film.
- Grain or a texture you add yourself changes in every picture too. If it stands still for a few, the encoder holds slow movement with it, and the film looks like 30.

## Which engine

| The person has | Use |
|---|---|
| Real footage or photos of the product, and wants a vertical teaser (**the default**) | **Film engine**: `scripts/film.py`, any length, 9:16. Read `references/film.md` and follow its steps; read `references/cuts.md` to cut freely. Everything from the heading "The composer" on belongs to the other engine: skip it |
| A 16:9 film, or a product that must stay hidden (10-24 s) | **Composer**: the procedure below |
| No pictures at all | Hand-built `templates/vertical-15s/`; say it is the low-ceiling version |

Film engine, first time on a machine: it needs ffmpeg and four Python packages (ask before installing). Debian, Ubuntu, Kali: `sudo apt install ffmpeg python3-numpy python3-scipy python3-opencv python3-pil`. macOS, Windows, other Linux: ffmpeg from the system's package manager (`brew install ffmpeg`, `winget install ffmpeg`), then `python3 -m pip install numpy scipy opencv-python-headless pillow`, in a virtual environment if pip says the system is externally managed. Then `python3 SKILL_DIR/scripts/test_film.py` must print PASS. Start it in the background: two minutes on a desktop, much longer on a small laptop (`test_film.py shapes` runs one part). Node is not needed.

**Create, do not fill in.** The styles are starting points. Decide the idea first, plan a film, then change the shot list until it could only be this product's film: another opening, another light at the lift, a tempo of its own. Offer two or three directions that differ in kind, not in colour. The person's wish for length, mood or music always wins over a style.

```bash
python3 SKILL_DIR/scripts/film.py list                     # styles, music, lights, shots, cuts, moves, tempos, type, looks, grounds, fonts
python3 SKILL_DIR/scripts/film.py show film.json lights    # the same as pictures on this product (also looks, type, shots, cuts)
python3 SKILL_DIR/scripts/film.py plan film.json --model velocity --length 47
```

Both engines: **no placeholder and no name from an example may reach the film.** Every word on screen comes from the person or was approved by them.

## The composer

A **skill + bank**:

- `bank/styles/` holds edit recipes. Each is a complete look: palette and grade, typefaces, the shot sequence with its transitions, camera moves, type animations, effects, end card and the kind of music. Two teasers from the same pack in two styles should look like two different agencies cut them.
- `bank/kit/` is the engine the styles call: transitions, camera moves, type effects, overlays and end cards.
- `bank/music/` and `bank/sfx/` hold music beds with beat grids and sound effects, CC0 or CC BY with credits.
- `scripts/build.py` composes a style, the pack, the copy and a track into a HyperFrames project. It snaps every cut to a beat, grades bright photos into dark styles, fits type to the safe zone, and times the sound around the end card.

HyperFrames owns the render contract and the CLI. This skill owns the method, the styles and the QA gates.

## When to use this skill

- "Make a teaser / coming-soon / launch video / promo for <product>"
- A short film that announces something: a product, an app, a feature, an event, a drop, a date.

Not for explainers (dense information) or tutorials: use the `hyperframes` skill for those.

## Step 0 - before the composer (every session)

Set `HYPERFRAMES_NO_TELEMETRY=1` and `DO_NOT_TRACK=1` in the shell before any `npx hyperframes` command.

1. `node --version` must be >= 22.19 (HyperFrames 0.10.56 requires it; distro packages are often older: install Node 22 LTS from nodesource or nvm). Then `npx hyperframes doctor` once: ffmpeg, ffprobe and Chrome must be ok. On a machine without a GPU, render with `--no-browser-gpu` if the auto probe stalls.
2. If a `hyperframes` skill is installed, its command names win where they differ from this file (`check` vs older `lint`).
3. Never run telemetry, account or usage commands (`events`, `usage`, `memory`, `share`, `publish`) unless the person asks.

## Procedure (composer)

1. **Brief** - `references/brief.md`. Ask once, in one message: what the product is and its one key trait, brand name, date or CTA, the pictures or video (as *files*, not chat photos: chat apps compress them), logo file, accent colour, aspect (default 9:16), length (default 20 s). PRE-RELEASE (product concealed) or RELEASE (product shown). Missing answers take the defaults there; list every placeholder in the delivery note.
2. **Pack** - `references/assets.md`. Put what arrived in a folder and look at every file. Assign files to slots by what they show: `hero` (the whole product), `detail-a` and `detail-b` (close-ups of the material), `alt` (a second angle), `silhouette` (rim-lit, dark), `clip-a` (something moving), `logo`.
   **Video instead of photos:** run `python3 SKILL_DIR/scripts/scan_video.py <video> <folder>` on each video. It prints shot changes and per-second brightness, motion and sharpness, and writes a contact sheet with timestamps. Look at the sheet and give every slot its own moment and crop from the video (see the `teaser.json` below). One good product video can fill every slot.
3. **Concept and style** - `references/craft.md` rules 1-9 first: write the concept down (name, trait, device, verb), pick the mode (tease or reveal) and the shape the pack can carry (a thin pack cannot carry a fast montage). `references/concept.md` has worked ideas. Then pick a style: `python3 SKILL_DIR/scripts/build.py --list` prints every style with a one-line summary and every music track. Pick the style whose summary fits the product and the idea, or set `"style": "auto"` with `product` and `traits` and the composer ranks them (`--seed 2` and `--seed 3` give the next best). Make two or three different ones when the person wants options.
4. **teaser.json** - write it next to the pack (paths are relative to it):
   ```json
   {"style": "noir-macro", "format": "9:16", "length": 20,
    "product": "wireless speaker", "traits": ["quiet", "precise"],
    "brand": "<brand name>", "date": "08.08", "accent": "#FF7A2F",
    "copy": {"hook": "Listen closely.", "word": "QUIET", "tag": "Machined aluminium", "line": "Sound, distilled.", "cta": ""},
    "assets": {"hero": "pack/hero.jpg", "detail-a": "pack/macro.jpg",
               "detail-b": {"src": "pack/demo.mp4", "from": 6.0, "zoom": 2.0, "focus": [50, 60]},
               "clip-a": {"src": "pack/demo.mp4", "from": 2.0}, "logo": "pack/logo.svg"},
    "music": "auto"}
   ```
   - Copy: `hook` 1-4 words, `word` one word, `tag` 2-3 words, `line` 2-4 words. Max 5 words on a 9:16 screen.
   - An asset is a path, or `{"src", "from", "zoom", "focus"}`: start second in a video, crop zoom (2 = the middle half), crop centre in percent. Missing slots are fine: shots fall back or drop.
   - `music`: `"auto"` picks a bank track for the style's mood; or a bank id from `--list`; or the person's own file. Their own file needs a `<name>.beats.json` beside it: run `npx hyperframes beats <file>` and save its beat times there.
   - `accent`: the product's own colour or light. A style that owns its accent overrides it.
5. **Build** - `python3 SKILL_DIR/scripts/build.py teaser.json out/<name>`. Read its output: a `warning: ... enlarged N x` line means that slot will look soft; lower its `zoom`, use another file, or ask for a sharper one.
6. **Check** - in the project: `npx hyperframes check`. Fix every error. Expected and fine: `nested_structure_needs_subcomposition`, `timeline_track_too_dense`, info-level `container_overflow`. Must fix when reported as errors (info-level lines from a style's own dissolves are fine; look at the frame): `outside_safe_zone`, `text_below_floor`, `text_occluded`, `page_error`, `console_warning` (shorten the copy, or change the shot's `size`/`pos` in a copy of the style).
7. **Render and QA** -
   ```bash
   npx hyperframes render --fps 60 --quality draft -o out.mp4
   python3 SKILL_DIR/scripts/qa.py out.mp4      # reads the cuts from build.json
   ```
   Fix every FAIL, weigh every WARN, then **look at the contact sheet** it writes, every frame, against `references/qa.md`, the template tells at the end of `references/craft.md` and "The bar" in `bank/styles/README.md`. Do the three-frame test (first frame, densest frame, end card: one film, one idea?). A frame that reads as a slideshow, a blown-out photo, unreadable type or an empty frame is a fail even when qa.py passes. To fix: another `--seed`, another style, or a copy of the style JSON with the shot changed: keep the copy next to `teaser.json` and set `"style": "my-style.json"` (move it into `bank/styles/` only if it clears the bar).
8. **Final render and delivery** - `npx hyperframes render --fps 60 --crf 20 -o <name>.mp4` (20 s at `--crf 20` is about 15-40 MB; use `--crf 23` if that is more than the chat app takes, 50 MB for a Telegram bot), run `qa.py` once more, then hand over the file: its full path, or in a chat app as a document, not as a chat video, which gets squeezed (Hermes on Telegram: `[[as_document]]` on the last line). The delivery note says: length, aspect, style and concept in one line, the music credit from the project's `CREDITS.md` to paste into the caption when the track is CC BY, and every placeholder still in it (type-only wordmark, invented date, soft slots).

## Teaser laws (composer; from 10 measured brand teasers and published practice; numbers and grades in `references/craft.md`)

1. **One idea.** One visual metaphor carries the film. Not a feature list.
2. **Conceal.** PRE-RELEASE never shows the whole product lit: macro crops, silhouette, light, a fragment. Leave `hero` out of the pack: the shots that need it drop out, and the composer spreads the rest over the beats. RELEASE holds the whole product back until late too. Never invent UI, specs or a product render.
3. **Few words.** 1-5 words per screen in 9:16. One accent colour on one word at a time. The date is a plain line, never a countdown.
4. **Name and date last.** An info card with name and date arrives at about 80 %, keeps moving, then a hard cut to the name alone, which holds still to the last frame. The composer does this; in styles whose card carries nothing but name and date, that card is the last cut.
5. **Sound frames the reveal.** The music stops 0.35 s before the end card; one hit lands with it. The composer does this.
6. **Pictures carry it, never on loop.** The product's own lit pictures fill the frame, at a new scale on every cut. A picture shows at most twice; a thin pack makes fewer, longer shots (the composer does this). Every shot moves.
7. **Big changes land on sound.** Segment changes, the reveal and the name each get a hit or a drop. Ordinary cuts need not sit on beats; the composer places them near beats anyway.
8. **Real brand assets only.** Logo from the file the person gives. Without one, the name is set in type: say so. Never redraw a logo. Never use another company's product footage or logo as the person's.

## Pitfalls

- Photos from a phone are often small and bright. Under 1080 px on the short side, macros go soft: crop less (`zoom` 1-1.3). Bright photos in a dark style are graded down and lit like a spotlight automatically; check the frames anyway.
- A 16:9 video in a 9:16 film is already enlarged 1.8x by the crop; add `zoom` only on a 4K source.
- `qa.py` measures, it does not see. Always look at the contact sheet.
- Dates: show exactly what the person gave ("06.06" stays "06.06"); never add a year or a weekday.
- Commands say `python3`; on Windows it is `python`.
- The project loads GSAP from a CDN: the render needs internet, or vendor `gsap.min.js` into `assets/` and point the script tag at it.
- Old laptop: `--quality draft` while iterating, `--workers 2` if memory is short.

## Hand-built teasers (no composer)

When the person wants something no style does, build by hand from a template and the references: `templates/product-20s/` (a 20 s teaser from a photo pack, cut to music, every value commented) or `templates/vertical-15s/` (type and shapes only, for when there are no pictures at all; tell the person it is the low-ceiling version). `references/structure.md`, `design.md`, `motion.md` and `sound.md` hold the measured numbers, and the TK engine in `bank/kit/` can be loaded by a hand-built page too.

## Files

| File | What |
|---|---|
| `scripts/film.py`, `references/film.md` | Film engine (`prep`, `list`, `show`, `plan`, `stills`, `draft`, `final`) and its guide |
| `scripts/director.py`, `scripts/cuts.py`, `references/cuts.md` | Writes a shot list from a style; the vocabulary of a shot list; the book on cutting freely |
| `scripts/test_film.py` | Self-check of the film engine on made-up material |
| `scripts/test_build.py` | Self-check of the composer: every style, thin packs, phone clips |
| `bank/film/` | The film engine's styles, music with lift times and feel, typefaces and credits |
| `bank/styles/*.json`, `README.md` | Edit styles; the style format, every transition, move and type effect, and the bar a style must clear |
| `bank/kit/teaser-kit.js`, `.css` | The engine (TK): transitions, camera moves, type fx, overlays, end cards |
| `bank/music/`, `bank/sfx/` | Music beds with beat grids, sound effects, `index.json`, `CREDITS.md` |
| `scripts/build.py` | Composer: style + pack + copy + music -> HyperFrames project (`--list`, `--seed`) |
| `scripts/scan_video.py` | Maps a product video: shot changes, brightness, motion, sharpness, timestamped contact sheet |
| `scripts/qa.py` | Measures the rendered file and writes a contact sheet |
| `scripts/music.py` | Finds more CC0 / CC BY music on Openverse, cuts it, writes the credit |
| `scripts/sfx.py` | Placeholder sound design from ffmpeg, for hand-built teasers |
| `references/` | brief, assets, concept, craft (rules with numbers and evidence grades), structure, design, motion, sound, qa |
| `templates/` | Hand-built teasers: `product-20s`, `vertical-15s`; `asset-builder` renders a product pack in three.js for simple turned shapes (own or fictional products only) |
