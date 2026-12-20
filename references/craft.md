# Craft rules

How the best launch teasers are made, as rules with numbers. Each rule says how sure it is:
**M** measured frame by frame on ten official brand teasers (Samsung, Nothing, Vercel, Raycast, Linear, Figma, Arc, Apple),
**S** a published spec or platform document, **P** working practitioners, **I** inference.
All ten measured films are landscape tech films: the vertical and luxury rules below are **not** measured, treat them as defaults.

Rules marked *composer* are already done by `scripts/build.py`. The rest are yours to decide before you build.

## Before the build (your decisions)

1. **One concept, written down.** Before choosing a style, write `{name in <= 4 words, the product trait, the visual device, the device's verb}`.
   The device shows in at least 3 beats (hook, build, reveal) and grows each time. Examples: Samsung's dot of light that turns out to be the dot of an "i";
   Nothing's dot-matrix screen told as a party game; Linear's branching line as a metaphor for release flow. **P/I**
2. **One message.** One message for 20 s or less, two at most for 30 s. Swap test: if a line still works with a competitor's name in it, rewrite it. **P**
3. **Pick the mode and stop there.** `tease` never shows the whole product and ends on name + date. `reveal` shows the whole product once, at 80-85 %
   of the length. Pre-release brand teasers never showed the full product (5 of 5); release films showed it at 84-85 %. **M**
4. **Pick the archetype from the concept and the pack.** The measured films fall into five shapes:
   - one continuous gesture, 0-1 cuts (Samsung);
   - 4-6 segments joined through black (Vercel, Linear);
   - a montage of footage or renders, 1.3-3.0 s per shot (Arc, Nothing, Apple);
   - product UI as proof, then a fast list of feature labels (Raycast);
   - moving type on full colour blocks (Figma).

   A montage needs pictures: with fewer than about `length / 1.8` different usable pictures, choose a style built on few long shots or on type.
   **M** (shapes, shot lengths) / **I** (threshold)
5. **Length.** 13-15 s for a tease, 20-30 s for a reveal; vertical films 30 s or less. **M/S/P**
6. **Three-frame test.** Before the final render, look at three frames from the contact sheet: the first, the densest, the end card.
   If they do not read as one film with one idea, change the style or the copy. **P**
7. **Words.** 1-5 words per screen in 9:16 (up to 8 in 16:9), at most `0.6 x length` read words in the whole film, every read line on screen at least
   `max(0.9 s, characters / 15)` and no longer than 42 characters. No word-by-word captions. **M/P**
8. **The date is a plain line, never a countdown.** It shows once, at secondary size. No ticking digits. **M** (no countdown in any measured film)
9. **The brand early, the logo late.** A distinctive brand asset (the accent colour, a glyph, the product's silhouette) can show in the first 2 s;
   the logo lockup lands at 85-95 % of the length. **S/M**

## What the composer already does

10. **No picture three times.** A picture shows at most twice, the second time at a tighter crop and moving the other way; extra shots drop
    and the rest get longer. *composer* **I/P**
11. **Long shots move.** Pictures push, pull, pan or drift for their whole duration; flat type cards float. *composer* **M**
12. **Hard cut is the default join.** No light leaks, film burns or bokeh. Dissolves only where a style asks for one. *composer* **M/P**
13. **Two-event ending.** An info card (name and date) arrives and keeps moving, then a hard cut to name and date alone (the line and CTA drop), which holds still:
    2.0 s. The date stays readable to the last frame. The end card never dissolves in. *composer* **M**
14. **Sound drops before the name.** Music stops 0.35 s before the end card; one hit lands with it. *composer* **M**
15. **No letterbox bars in 9:16.** Bars inside a vertical frame read as a mistake. *composer* **S/I**
16. **Exposure per picture, product colour untouched.** *composer* **P**
17. **Type over a busy picture gets a soft dark band behind it, never a box.** *composer* **I**

## Motion numbers (for hand-built shots and style edits)

| What | Value | Grade |
|---|---|---|
| Opacity fade | `ease: "none"`, 0.5-0.75 s | M (6 fades, 3 films) |
| Shot that arrives | starts moving on the cut frame, scale 1.5-3x down to 1x, `power4.out`, 1.0-2.9 s (only if the source is sharp enough) | M (3 moves, 2 films) |
| Hero move, pull back into the end card | `power3.inOut` to `power4.inOut`, 2.1-4.5 s | M |
| Drift on a still | background 1.00-1.04, product 1.00-1.08, macro up to 1.15, `ease: "none"`; never the same zoom on two shots in a row | P/I |
| Text changes | instant swap or 1-frame pop on a fixed clock | M |
| Typewriter | 12 characters per second | M (Linear) |
| Word pop | 0.27 s apart, newest word in the accent for 0.33 s | M (Figma) |
| Flash list | 0.40 s per item, same position, 9 items at most | M (Raycast) |
| Whip | 8-10 frames around the cut | P |
| Fade through black | out 0.65 s, black 0.2 s, in 0.6 s, linear | M |
| Bounce, back, elastic | never, on camera or type | M (none in any fitted move) / S (Apple springs default to no bounce) |

## Type and look

- Type sits on the picture or the ground. One reveal style per film, at most two typefaces: mono for technical, clean sans for premium-neutral,
  serif for editorial and luxury. **M/P**
- 9:16 sizes: main line 64-96 px (one display word may be larger), secondary 40-48 px, never under 36 px; contrast at least 4.5:1. **P/I**
- Neutral ground with one accent, used on one word, glyph or CTA. **M** (9 of 10)
- A plain colour field never stands alone: it carries grain, a soft gradient or light falloff, and something moving. **M/P**
- One thing to look at per frame, with room around it. **P**

## Sound

- Big changes land on sound: segment changes, the reveal and the logo each get a hit, an entry or a drop. Ordinary cuts do not need to sit on beats:
  in the measured films cuts landed on musical onsets no more often than chance (0 of 6). **M**
- A sound hit lands on its picture or up to one frame before it, never more than 45 ms early. **S**
- At most one whoosh per three cuts, one big impact (at the reveal). **P**
- Master around -14 LUFS integrated, true peak at or below -1 dBTP. **S/P**

## What makes a teaser look like a template

Uniformity, more than any single effect: every shot the same length, every word animated a different way, every cut with a whoosh,
the same picture on loop, a countdown bigger than the product, preset overlays (light leak, bokeh, VHS, glitch) with no concept behind them,
boxes and pills behind every line, flat untextured colour cards. Check the contact sheet for these before delivery.
