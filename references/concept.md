# Concept: one idea

What separated the best teasers measured was not effects but **one concept** that the whole film performs. Examples of the kind (described, not to copy): a point of light that turns out to be the dot of a letter; an invitation whose sticker peels off to show the date; a branching line as the metaphor for a release flow; a logo that forms out of the material instead of being placed.

## Method

1. **Trait** - the one feeling from the brief (quiet, fast, light, warm, precise, playful).
2. **Analogue** - a physical or visual thing that *is* that trait: a sound wave flattening, a footprint that never lands, steam, a seam closing, two dots merging before the eye catches up.
3. **One motion** - the analogue does one thing across the film (draws, shrinks, opens, merges, peels, rotates).
4. **Turn** - at the reveal, the analogue becomes part of the name, the logo, the date, or the product's outline (a match: same shape, same position, different meaning).
5. **Concealment** - which device keeps the product hidden until the turn (list below).

Write each candidate as one line: `trait -> analogue -> motion -> turn | device`.

Example (fictional earbuds "NOCTA", the template): `quiet -> a single point of sound -> a ring draws around it, the film pulls back -> the point and ring become the product mark before the name cuts in | fragments (grille dots, ear-cup arcs, light along a pill-shaped edge)`.

More fictional examples:
- Running shoe, "light": `light -> a footprint -> it fades before it fully lands, three times, faster -> the last print is the logo | sole-pattern macro crops`.
- Coffee, "first sip": `warm -> a steam line -> it draws one continuous stroke -> the stroke finishes the first letter of the name | cup rim and pour in silhouette`.
- Sync app, "instant": `instant -> two dots on two screens -> they merge before the counter can tick -> the merged dot is the app icon | UI fragments blurred, only the dots sharp`.

## Concealment devices

| Device | Built in HTML/GSAP as |
|---|---|
| Macro crop | the product image at 2.5-6x scale inside a clip, slow drift, never the whole outline |
| Silhouette / rim | a darkened product PNG (see `design.md`) with a thin light edge, against near-black |
| Fragment | 2-4 shots each showing one part (texture, edge, button, grille) |
| Outline as shape | the product's silhouette reduced to a stroke or pill and animated as abstract form (template frag 3) |
| Light sweep | a gradient band passing across an edge or surface |
| UI glimpse | real screenshots, heavily cropped or masked; one detail sharp |
| Sound first | black or near-black frame with one sound before any image (16:9 only; 9:16 never opens black) |
| Date code | the date as a code ("03.14", "Q2") that only makes sense at the end card |
| Peel / mask reveal | a `clip-path` or mask that opens on the end card |

## Banned (they make a teaser look generated)

- Three feature cards; a bullet list; a spec table.
- Typing into a prompt box as the opener.
- A title over a dimmed screenshot; an invented dashboard or UI.
- The logo docked in a corner for the whole film.
- Rainbow or neon gradient blobs, glassmorphism, lens flares, particles as filler.
- Breathing, floating or pulsing loops standing in for motion.
- "Coming soon" with no idea behind it.
- Every shot entering the same way.
- Recreating a frame, shot or sequence from a real brand's film.
