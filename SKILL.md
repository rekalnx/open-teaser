---
name: teaser
description: Make a short product teaser film (10-30 s, vertical 9:16 or horizontal 16:9) as HTML rendered with HyperFrames - one-idea concept, concealment, motion and sound measured from brand teasers, a hard-cut end card, and a QA pass on the rendered file. Use for teaser, coming-soon, launch, countdown or short promo videos for a product, app, event or drop.
version: 1.0.0
author: rekalnx
license: MIT
platforms: [linux, macos, windows]
prerequisites:
  commands: [node, npx, ffmpeg, ffprobe, python3]
metadata:
  hermes:
    tags: [creative, video, teaser, launch, promo, motion-graphics, hyperframes, gsap]
    related_skills: [hyperframes]
    category: creative
    requires_toolsets: [terminal]
---

# Teaser

A teaser sells curiosity, not features: one idea, very few words, the product half-hidden, the name and date landing at the very end. This skill is the teaser layer on top of HyperFrames. HyperFrames owns the render contract and the CLI; this skill owns the concept, the beat structure, the design limits, the motion and sound numbers, and the QA gates.

Built and verified with HyperFrames CLI 0.10.56: the template passes `check`, renders, and passes `scripts/qa.py`; a second, independent 20 s build from these instructions alone passed too. Run step 0 first on a new machine.

## When to use

- "Make a teaser / coming-soon / launch video / promo for <product>"
- A short film that announces something: a product, an app, a feature, an event, a drop, a date.

Not for explainers (dense information), tutorials, or anything longer than ~45 s: use the `hyperframes` skill's own types for those.

## Step 0 - before anything (every session)

1. Load the installed `hyperframes` skill and follow **its** contract and command names. Versions differ: newer ones use `check` (older `lint`), `<template>` scene files, and `--quality draft|looks|delivery` (older `draft|standard|high`). Where this skill and the installed `hyperframes` skill disagree on syntax, the installed one wins. If no `hyperframes` skill is installed, the template already follows the 0.10.56 contract; `npx hyperframes docs <topic>` (compositions, data-attributes, gsap, rendering, troubleshooting) answers the rest.
2. `node --version` must be >= 22.19 (HyperFrames 0.10.56 requires it; distro packages are often older: install Node 22 LTS from nodesource or nvm). Then `npx hyperframes doctor` once: ffmpeg, ffprobe and Chrome must be ok. On a machine without a GPU, render with `--no-browser-gpu` if the auto probe stalls.
3. Never run telemetry, account or usage commands (`events`, `usage`, `memory`, `share`, `publish`) unless the person asks.

## Procedure

1. **Brief** - `references/brief.md`. Pick the **mode**: PRE-RELEASE (product concealed) or RELEASE (real product shown). Collect logo file, colours, date or CTA, assets, aspect (default 9:16) and length (default 15 s). Ask once, in one message; with no answer, use the defaults there and list every placeholder in the delivery note.
2. **Concept** - `references/concept.md`. Write three one-line concepts, each a single visual idea tied to the product's one key trait, plus the concealment device. Pick one (or let the person pick if they are answering). If a concept needs a sentence with "and" to explain, it is two ideas: cut one.
3. **Beat sheet** - `references/structure.md`. Write `BEATS.md` in the project: every beat with start/end seconds, what is on screen, the words (max 5 per screen in 9:16, 8 in 16:9), the move and its ease, and the sound. Every adjective becomes a number.
4. **Build** - copy the template and generate placeholder sound:
   ```bash
   cp -r ${HERMES_SKILL_DIR}/templates/vertical-15s ./<project>
   python3 ${HERMES_SKILL_DIR}/scripts/sfx.py ./<project>/assets/audio --bed <end-card cut minus 0.4> --riser <hero move length>
   ```
   Replace the template's art, copy and timing with the beat sheet. Follow `references/design.md` and `references/motion.md`. For another length, take the times from the percentage table in `structure.md`; do not stretch the 15 s timings. Change the copy variables, add or remove fragments and their word elements, and delete `#end-cta` when the person gave no call to action. Every `<audio>` slot (`data-duration`) must equal its file's length.
   **16:9:** the template is 9:16. Change `data-resolution="landscape"`, the viewport meta, `html, body` size and the root's `data-width`/`data-height` to 1920x1080; re-centre every positioned element on (960, 540); use the 16:9 sizes and the title-safe box in `design.md`; take the times from sheet B or C in `structure.md`.
5. **Check** - `npx hyperframes check --json` (or `lint` on older versions). The stdout mixes progress lines; the full report is the newest JSON in `.hyperframes/artifacts/checks/`: read every section (lint, runtime, layout, motion, contrast, craft, audio), not only lint. Fix every error. Expected and fine: `nested_structure_needs_subcomposition` and `timeline_track_too_dense` (single-file design), and info-level `panel_out_of_canvas` / `container_overflow` on deliberate macro crops. Must fix: `outside_safe_zone`, `line_unread`, `text_over_line`, `clip_media_fit`. Snapshot one frame per beat with `npx hyperframes snapshot --at <beat times, comma-separated>` and look at them.
6. **Render draft and QA** -
   ```bash
   npx hyperframes render --quality draft -o out/draft.mp4
   python3 ${HERMES_SKILL_DIR}/scripts/qa.py out/draft.mp4 --cuts <cut times from BEATS.md, comma-separated>
   ```
   Fix every FAIL, weigh every WARN, then open the contact sheet it writes and look at every frame against `references/qa.md`. Repeat until clean.
7. **Final render and delivery** - `npx hyperframes render -o out/<name>.mp4` (default quality), run `qa.py` once more, stop the preview server if you started one (`npx hyperframes preview --stop`), then send the file. On Telegram, put `[[as_document]]` on the last line of the reply so it keeps full quality. The delivery note says: length, aspect, concept in one line, and every placeholder still in it (synthetic sound, type-only wordmark, invented date).

## Teaser laws (from 10 measured brand teasers; evidence in the references)

1. **One idea.** One visual metaphor carries the film. Not a feature list.
2. **Conceal.** PRE-RELEASE never shows the whole product: macro crops, silhouette, light, a fragment, the outline as a shape. RELEASE holds the whole product back too, until ~85%, and shows it only from real assets; never invent UI, specs or a product render.
3. **Few words.** 1-5 words per screen in 9:16. No captions of a voiceover. One accent colour on one word at a time.
4. **Name and date last.** The wordmark or logo arrives by a **hard cut** at 85-95% of the length, with date or CTA, and holds dead still for at least 2 s to the last frame.
5. **Sound frames the reveal.** Sound drops away 0.3-0.5 s before the end card; then one hit, or quiet.
6. **Arrive slow, leave fast.** Shots enter already moving and decelerate; they leave accelerating into the cut. The one exception is the hero move: `power3.inOut` for 2-2.5 s, starting on its cut. Fades are linear 0.5-0.75 s. No bounce. Text appears and swaps instantly.
7. **Restraint.** Neutral ground, one accent, lots of empty space, small type for everything except one hero word.
8. **Real brand assets only.** Logo from the file the person gives. Without one, set the name in type and say so. Never redraw a logo from memory.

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

## Files

| File | What |
|---|---|
| `references/brief.md` | Intake questions, modes, defaults |
| `references/concept.md` | One-idea method, concealment devices, banned clichés |
| `references/structure.md` | Beat sheets for 15 s 9:16, 20 s and 30 s 16:9, release mode |
| `references/design.md` | Palette, type, sizes, layout, safe zones, using product images |
| `references/motion.md` | Eases and durations graded by evidence, GSAP snippets |
| `references/sound.md` | Sound structure, placeholder SFX, mix targets |
| `references/qa.md` | Gates before delivery |
| `templates/vertical-15s/` | Working 15 s 9:16 pre-release teaser (fictional brand NOCTA) |
| `scripts/sfx.py` | Placeholder sound design from ffmpeg (bed, riser, hit, tick, whoosh) |
| `scripts/qa.py` | Measures the rendered file and writes a contact sheet |
