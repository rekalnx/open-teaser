---
name: teaser
description: Make a short product teaser film (10-30 s, vertical 9:16 or horizontal 16:9) from the product's own pictures, as HTML rendered with HyperFrames - one-idea concept, concealment, shot-scale variety, motion and sound measured from brand teasers, cuts on the music's beats, a hard-cut end card, and a QA pass on the rendered file. Use for teaser, coming-soon, launch, countdown or short promo videos for a product, app, event or drop.
version: 2.0.0
author: rekalnx
license: MIT
platforms: [linux, macos, windows]
prerequisites:
  commands: [node, npx, ffmpeg, ffprobe, python3]   # on Windows the Python command is `python`
metadata:
  hermes:
    tags: [creative, video, teaser, launch, promo, motion-graphics, hyperframes, gsap]
    related_skills: [hyperframes]
    category: creative
    requires_toolsets: [terminal]
---

# Teaser

A teaser sells curiosity, not features: one idea, very few words, the product half-hidden, the name and date landing at the very end. And it is made of **pictures**. Next to brand teasers, a film of small shapes on black looks cheap however well it is timed. Brand frames show a lit product with material and depth, at a new scale on every cut, cut to music. So this skill starts from an asset pack of the product's own photos and clips, and its job is to cut them like a brand film.

HyperFrames owns the render contract and the CLI. This skill owns the pictures-first method, the concept, the beat structure, the design limits, the motion and sound numbers, and the QA gates.

Built and verified with HyperFrames CLI 0.10.56: both templates pass `check`, render, and pass `scripts/qa.py`. Run step 0 first on a new machine.

## When to use

- "Make a teaser / coming-soon / launch video / promo for <product>"
- A short film that announces something: a product, an app, a feature, an event, a drop, a date.

Not for explainers (dense information), tutorials, or anything longer than ~45 s: use the `hyperframes` skill's own types for those.

## Step 0 - before anything (every session)

1. Load the installed `hyperframes` skill and follow **its** contract and command names. Versions differ: newer ones use `check` (older `lint`), `<template>` scene files, and `--quality draft|looks|delivery` (older `draft|standard|high`). Where this skill and the installed `hyperframes` skill disagree on syntax, the installed one wins. If no `hyperframes` skill is installed, the template already follows the 0.10.56 contract; `npx hyperframes docs <topic>` (compositions, data-attributes, gsap, rendering, troubleshooting) answers the rest.
2. `node --version` must be >= 22.19 (HyperFrames 0.10.56 requires it; distro packages are often older: install Node 22 LTS from nodesource or nvm). Then `npx hyperframes doctor` once: ffmpeg, ffprobe and Chrome must be ok. On a machine without a GPU, render with `--no-browser-gpu` if the auto probe stalls.
3. Never run telemetry, account or usage commands (`events`, `usage`, `memory`, `share`, `publish`) unless the person asks.

## Procedure

1. **Brief** - `references/brief.md`. Pick the **mode**: PRE-RELEASE (product concealed) or RELEASE (real product shown). Collect the pictures (the most important answer), logo file, colours, date or CTA, music, aspect (default 9:16) and length (default 20 s with pictures). Ask once, in one message. With no answer, use the defaults there and list every placeholder in the delivery note.
2. **Assets** - `references/assets.md`. Sort what arrived into the pack slots (hero, two macros, a second angle, a silhouette, a moving clip, logo) by looking at each file. Make missing slots from what you have (crops, a silhouette from the hero). With no pictures at all, walk the fallback ladder there and tell the person which rung you are on.
3. **Concept** - `references/concept.md`. Write three one-line concepts, each a single visual idea tied to the product's one key trait, plus the concealment device. Pick one (or let the person pick if they are answering). If a concept needs a sentence with "and" to explain, it is two ideas: cut one.
4. **Sound and beat sheet** - `references/sound.md`, then `references/structure.md`. Get the music first (the person's track, `scripts/music.py`, or the template's) and its beat times (`npx hyperframes beats`). Write `BEATS.md` in the project: every beat with start/end seconds on a music beat, the shot scale, what is on screen, the words (max 5 per screen in 9:16, 8 in 16:9), the move and its ease, and the sound. Every adjective becomes a number. With `product-20s` and its own track kept, sheet E is the beat sheet: write `BEATS.md` only for what you change.
5. **Build** - copy the template that fits:
   ```bash
   cp -r ${HERMES_SKILL_DIR}/templates/product-20s ./<project>     # with pictures (the normal case)
   cp -r ${HERMES_SKILL_DIR}/templates/vertical-15s ./<project>    # no pictures: type and shapes only
   ```
   **product-20s**: replace the files in `assets/img/` and `assets/clip/` with the pack (same names, same roles), then set the copy and accent with variables (`npx hyperframes render --variables '{"brand":"...","hook":"...","word":"...","tag":"...","date":"...","accent":"#..."}'`), or edit the defaults. Make the accent the product's own light or finish colour, and set `ground` and `tint` from the trait (`design.md`, "Grade from the trait"). Then work through the **TUNE PER PACK** list at the top of the template: its brightness, glow position and mask values were set for the example pictures. A clip longer than its slot plays from its start: set `data-media-start` to begin later. A slot the pack cannot fill: delete the shot and move the following cuts to the next beats. Replace the music only together with its cut times. Keep or update `CREDITS.md`.
   **vertical-15s**: generate its placeholder sound first (`python3 ${HERMES_SKILL_DIR}/scripts/sfx.py ./<project>/assets/audio --bed <end-card cut minus 0.4> --riser <hero move length>`), then replace the template's art, copy and timing with the beat sheet. Follow `references/design.md` and `references/motion.md`. For another length, take the times from the percentage table in `structure.md`; do not stretch the 15 s timings. Change the copy variables, add or remove fragments and their word elements, and delete `#end-cta` when the person gave no call to action. Every `<audio>` slot (`data-duration`) must equal its file's length.
   **16:9:** the template is 9:16. Change `data-resolution="landscape"`, the viewport meta, `html, body` size and the root's `data-width`/`data-height` to 1920x1080; re-centre every positioned element on (960, 540); use the 16:9 sizes and the title-safe box in `design.md`; take the times from sheet B or C in `structure.md`.
6. **Check** - `npx hyperframes check --json` (or `lint` on older versions). The stdout mixes progress lines; the full report is the newest JSON in `.hyperframes/artifacts/checks/`: read every section (lint, runtime, layout, motion, contrast, craft, audio), not only lint. Fix every error. Expected and fine: `nested_structure_needs_subcomposition` and `timeline_track_too_dense` (single-file design), info-level `panel_out_of_canvas` / `container_overflow` on plates bigger than the frame, and the 9 lint warnings the render prints for those. `product-20s` ships with no other warning. Must fix: `outside_safe_zone`, `line_unread`, `text_over_line`, `clip_media_fit`. Snapshot one frame per beat with `npx hyperframes snapshot --at <beat times, comma-separated>` and look at them.
7. **Render draft and QA** -
   ```bash
   npx hyperframes render --quality draft -o out/draft.mp4
   python3 ${HERMES_SKILL_DIR}/scripts/qa.py out/draft.mp4 --cuts <cut times from BEATS.md, comma-separated>
   ```
   Fix every FAIL, weigh every WARN, then open the contact sheet it writes and look at every frame against `references/qa.md`. Repeat until clean.
8. **Final render and delivery** - `npx hyperframes render --crf 20 -o out/<name>.mp4` (picture-heavy 20 s films measured 62 MB at the default quality, 28-41 MB at `--crf 20`; Telegram bots send at most 50 MB; use `--crf 23` if still too big), run `qa.py` once more, stop the preview server if you started one (`npx hyperframes preview --stop`), then send the file. On Telegram, put `[[as_document]]` on the last line of the reply so it keeps full quality. The delivery note says: length, aspect, concept in one line, the music credit to paste into the caption (CC BY), what was rendered rather than photographed, and every placeholder still in it (synthetic sound, type-only wordmark, invented date).

## Teaser laws (from 10 measured brand teasers; evidence in the references)

1. **One idea.** One visual metaphor carries the film. Not a feature list.
2. **Conceal.** PRE-RELEASE never shows the whole product lit: macro crops, silhouette, light, a fragment, the outline as a shape. RELEASE holds the whole product back too, until late (brand films: ~85%; `product-20s`: 69%), and shows it only from real assets; never invent UI, specs or a product render. `product-20s` is RELEASE-shaped; for PRE-RELEASE delete its `#hero` so the silhouette carries the pull-back.
3. **Few words.** 1-5 words per screen in 9:16. No captions of a voiceover. One accent colour on one word at a time.
4. **Name and date last.** The wordmark or logo arrives by a **hard cut** at 85-95% of the length, with date or CTA, and holds dead still for at least 2 s to the last frame.
5. **Sound frames the reveal.** Sound drops away 0.3-0.5 s before the end card; then one hit, or quiet.
6. **Arrive slow, leave fast.** Shots enter already moving and decelerate; they leave accelerating into the cut. The one exception is the hero move: `power3.inOut` for 2-2.5 s, starting on its cut. Fades are linear 0.5-0.75 s. No bounce. Text appears and swaps instantly.
7. **Restraint.** Neutral ground, one accent, small type for everything except one hero word.
8. **Real brand assets only.** Logo from the file the person gives. Without one, set the name in type and say so. Never redraw a logo from memory.
9. **Pictures carry it.** The product's own lit pictures fill the frame. Change the shot scale on every cut (macro, medium, wide, plus one type shot), at least three scales in a film. `qa.py` warns when a typical frame is under 3% lit picture.
10. **Cut on the music.** With a rhythmic track, every cut sits on a beat, a sound effect's peak (not its start) lands on the big cuts, and the music ends 0.3 s before the end card.

## Pitfalls (each one hit while building the template)

- `fromTo`, never `from`, for anything the timeline revisits; add `immediateRender: false` to a later `fromTo` on an element that is already visible.
- Never tween `autoAlpha`, `visibility` or `display` on a `.clip`: animate a child. No CSS `transform` on an element GSAP transforms (centre with layout, not `translate(-50%)`).
- GSAP cannot read `var(--accent)` as a colour: read colours from `window.__hyperframes.getVariables()` into JS constants. SVG presentation attributes (`stroke="..."`) cannot use `var()` either: give SVG elements a CSS class and colour them in `<style>` (`.edge { stroke: var(--ink) }`), so the colour variables reach them.
- An element you split into word spans must not also carry `data-var-text`: the runtime would overwrite the spans. Read the text from the variables instead.
- 9:16 safe zone: y 288-840 -> text inside x 120-888; y 840-1248 -> inside x 300-780 (centred). Above 288 and below 1248 px only decoration: app UI covers them.
- No TextPlugin or SplitText assumptions: per-letter or per-word spans with `tl.set` work in every version.
- `qa.py` without `--cuts` detects instant text changes as cuts and misses motion-matched cuts; always pass the beat-sheet cut times (it warns if a listed time shows no picture change).
- A held end state must land before its clip ends (`[start, start + duration)`); an exit that accelerates into a cut may run right up to the cut.
- Dates: show exactly what the person gave ("06.06" stays "06.06"); never add a year or a weekday. If it is ambiguous (DD.MM or MM.DD) or looks past, keep it as given and flag it in the delivery note.
- Commands say `python3`; on Windows it is `python`.
- The template loads GSAP from a CDN: the render needs internet, or vendor `gsap.min.js` into `assets/` and point the script tag at it.
- Old laptop: keep `--quality draft` while iterating, `--workers 2` if memory is short, and never leave `preview` running.
- A `<video>` with `data-start` must sit at the top level of the root, not inside another timed element (lint error). Put overlays for it in a separate clip on a higher track.
- A rotating plate shows its corners: scale it to 1.3+ or mask it with `clip-path: circle()`.
- Openverse rate-limits anonymous searches (HTTP 429): search once, then use the template's track if blocked.

## Files

| File | What |
|---|---|
| `references/brief.md` | Intake questions, modes, defaults |
| `references/assets.md` | The asset pack, intake, preparing pictures, the fallback ladder |
| `references/concept.md` | One-idea method, concealment devices, banned clichés |
| `references/structure.md` | Beat sheets: 15 s 9:16, 20 s and 30 s 16:9, release mode, 20 s product teaser on beats |
| `references/design.md` | Palette, type, sizes, layout, safe zones, using product images |
| `references/motion.md` | Eases and durations graded by evidence, GSAP snippets |
| `references/sound.md` | Where music and sound effects come from, peak offsets, mix targets |
| `references/qa.md` | Gates before delivery |
| `templates/product-20s/` | 20 s 9:16 teaser built from an asset pack, cut to music (fictional speaker HALDE, credits inside) |
| `templates/vertical-15s/` | 15 s 9:16 type-and-shape teaser for when there are no pictures (fictional brand NOCTA) |
| `templates/asset-builder/` | Renders a product pack in three.js for simple turned shapes (own or fictional products only) |
| `scripts/music.py` | Finds CC0 / CC BY music on Openverse, cuts it, writes the credit |
| `scripts/sfx.py` | Placeholder sound design from ffmpeg (bed, riser, hit, tick, whoosh) |
| `scripts/qa.py` | Measures the rendered file and writes a contact sheet |
