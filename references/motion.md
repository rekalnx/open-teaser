# Motion

Evidence grades: **[M n]** measured frame by frame in the 10 brand teasers (n = how many measured moves/videos support it); **[HF]** from the HyperFrames `motion.md` craft rules; **[C]** convention, not measured. Weak patterns are marked weak. Where M and HF disagree, the "Teaser rule" column says which wins here.

## Table

| Element | Teaser rule | Evidence | Note |
|---|---|---|---|
| Fade (opacity) | linear (`ease: "none"`), 0.5-0.75 s | [M 6 fades, 3 videos] | no eased fades were measured |
| Hero move / pull-back to the reveal | `power3.inOut` (or `power4.inOut`), 2.1-2.5 s, starting on its cut | [M 2 strong + 1 weak, 2 videos] | the one shot that eases in as well as out; HF's 0.3-0.6 s "fast move" is for punch-ins and UI moves |
| Shot entry after a cut | already moving at frame 1, decelerating: `power4.out` 1.0-2.9 s (zoom) or `power2.out` | [M 3 moves, 2 videos] | the viewer never sees an object start from rest |
| Shot exit into a cut | accelerating into the cut: `power3.in` / `power4.in`, 0.45-1.0 s, cut at the fastest frame | [M weak: 1 clear case] + [HF "cut at the fastest frame"] | |
| Long background drift | linear, the whole segment | [M 3 videos, ease not measurable] | slow; a living background, never a moment |
| Text appear | instant (`tl.set` opacity 1), no slide | [M Figma, Raycast, Linear] | HF prefers blur-in words (0.13 s); teaser default is the instant pop, use one blur-in title per film at most for variety |
| Word-by-word | 0.27 s stagger, newest word in accent for 0.33 s then ink | [M Figma] | HF: words 60-120 ms apart; the measured teaser rhythm is slower and deliberate |
| Erase | words vanish right-to-left, ~0.07 s per word | [M AirPods] | |
| Typewriter | ~12 characters/s, first character 0.23 s after the cursor, cleared in one frame | [M Linear] | per-character spans + `tl.set`, not TextPlugin |
| Rapid label swap | a new label every 0.40 s, instant swap | [M Raycast] | texture, not reading |
| Text merge | letters/words slide together `power1.out` ~0.9 s | [M Raycast, 1 move] | |
| Logo / end card | hard cut (or instant swap), never a fade | [M 3/3] + [HF "performed rather than faded"] | sound drops before it [M]; a single hit on it is a choice [C], quiet also works [M] |
| Bounce / overshoot | none | [M none in any move that passed the fit] + [HF: no bounce on UI] | springs only for a character, never for type or UI |
| Landed title | dead still until it leaves | [HF] | no creeping scale, no float |
| Transition via the same element | an element of shot A shrinks or grows into shot B (tile -> icon, dot -> letter) | [M weak: 2 videos] + [HF "object becomes the world", "morph"] | best match for the "turn" in the concept |
| Selection steps (UI) | focus ring jumps tile to tile, 0.3-0.9 s hold, 1-2 frame change, ring colour follows the item | [M Raycast] | |
| Cut on beat | with a rhythmic music bed: cut on the beats `npx hyperframes beats` reports (the template does); with an ambient bed: put the big moments on sound events you place | [HF film.md "one clip per strong beat" on rhythmic sections] vs [M: only 1 of 6 brand teasers cut on the bar] | trust beat times only when the track is rhythmic (`bpmConfidence`); a move that lands on a hit starts 40-190 ms early [HF] |
| Motion blur | optional, only for whips and fast zooms; test render time | [M inconclusive] + [HF `data-motion-blur="on"`] | costs CPU on an old laptop; UI and text stay sharp |

## Moving still pictures (the 2.5D set the product template uses)

| Move | Values | Evidence |
|---|---|---|
| Settle on a macro | scale 1.14 -> 1.0 over the whole shot, `power1.out` | [HF film.md: calm sections, one slow push 1.0 -> 1.08] [C for the 1.14 start] |
| Light sweep over a still | soft white band, -60% -> 60% across, 2.0-2.6 s `power2.inOut`, once per shot | [C] |
| Spin a machined detail | rotation -6 -> 4 deg at scale 1.45 -> 1.32, `power2.out`, the length of the shot | [C] |
| Focus pull on the cut | `filter: blur(14px)` -> `blur(0px)` in 0.55 s `power2.out`, from the cut | [C] |
| Turn a round top view | rotation -12 -> 6 deg, scale 1.12 -> 1.0, `power2.out`; mask with `clip-path: circle()` | [C] |
| Silhouette push | scale 1.0 -> 1.06, linear, the length of the shot | [C] |
| The light comes up | hero still fades in over the silhouette, linear 0.9 s, during the hero pull-back (scale 1.18 -> 1.0, `power3.inOut` 2.2 s) | [M hero move] + [C crossfade] |
| Glow follows footage | accent glow opacity 0 -> 1, `power2.in`, timed to the light in the clip | [C] |
| Material inside a word | word scale 1.1 -> 1.0 and `background-position` drift, `power1.out`, the length of the shot | [C]; never tween `letter-spacing` (lint error: it snaps to whole pixels) |

## GSAP snippets (HyperFrames-safe)

Every snippet animates children of a `.clip`, uses `fromTo`, and avoids plugins.

```js
const tl = gsap.timeline({ paused: true });

// Fade, linear 0.6 s
tl.fromTo("#line", { opacity: 0 }, { opacity: 1, duration: 0.6, ease: "none", immediateRender: false }, 11.6);

// Hero pull-back from inside the mark, 2.2 s power3.inOut
tl.fromTo("#mark", { scale: 3.4 }, { scale: 1, duration: 2.2, ease: "power3.inOut", immediateRender: false }, 9.0);

// Shot enters already moving, decelerates (cut at t0)
tl.fromTo("#shot-art", { scale: 1.6, rotation: -8 }, { scale: 1, rotation: 0, duration: 1.0, ease: "power4.out", immediateRender: false }, t0);

// Shot leaves accelerating into the next cut at t1
tl.to("#shot-art", { scale: 1.35, rotation: 12, duration: 0.45, ease: "power3.in" }, t1 - 0.45);

// Words pop 0.27 s apart, newest in accent for 0.33 s (spans built once at init)
spans.forEach((s, i) => { const t = t0 + i * 0.27; tl.set(s, { opacity: 1, color: ACC }, t).set(s, { color: INK }, t + 0.33); });

// Erase right-to-left, 0.07 s per word
[...spans].reverse().forEach((s, i) => tl.set(s, { opacity: 0 }, tErase + i * 0.07));

// Typewriter, 12 chars/s (chars = per-character spans, all opacity 0 in CSS)
chars.forEach((c, i) => tl.set(c, { opacity: 1 }, t0 + 0.23 + i / 12));
tl.set(chars, { opacity: 0 }, tClear);              // clear in one frame

// Rapid label swap every 0.40 s (labels = stacked spans, one visible at a time)
labels.forEach((l, i) => { tl.set(l, { opacity: 1 }, t0 + i * 0.4); if (i < labels.length - 1) tl.set(l, { opacity: 0 }, t0 + (i + 1) * 0.4); });

// SVG stroke draw (pathLength="100", CSS: stroke-dasharray: 100 120; stroke-dashoffset: 110)
tl.to("#ring", { strokeDashoffset: 0, duration: 1.6, ease: "none", autoRound: false }, 0.4);

// Light sweep across a shape (gradient rect inside a clipPath)
tl.fromTo("#sweep", { x: 0 }, { x: 1160, duration: 1.2, ease: "power2.inOut", immediateRender: false }, t0);

// Mask reveal of the end card (instead of a fade), 0.5 s (render-tested)
tl.fromTo("#end-inner", { clipPath: "inset(0 50% 0 50%)" }, { clipPath: "inset(0 0% 0 0%)", duration: 0.5, ease: "power3.out", immediateRender: false }, tEnd);

window.__timelines["main"] = tl;   // register last
```

## Checking motion

- `npx hyperframes snapshot --range <a>,<b> --frames 8` around every cut: the outgoing and incoming states must not jump unintentionally.
- `npx hyperframes keyframes --json --selector '#id'` lists the eases and times actually in the file.
