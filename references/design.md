# Design

## Palette

- Neutral ground plus 1-2 accents (9 of 10 measured teasers). Default: near-black ground, warm off-white ink, one accent.
- The accent marks meaning: the newest word, the product mark, the date. Never decoration everywhere.
- Light grounds work too (off-white with dark ink and one accent); pick from the brand.
- Avoid pure `#000` / `#fff` large fills: use `#07080A`-ish and `#EDEDE8`-ish so compression banding and glare stay low.
- Keep the product's own meaningful colours (a status colour, a signature finish) when it has them.

## Type

- One family for everything plus one monospace for meta (date, codes, small labels). Bundled in HyperFrames: Inter (400/700/900), Space Mono, JetBrains Mono, Montserrat, Outfit, Oswald and others; any other family needs `@font-face` to a file in `assets/fonts/`.
- Sizes at 1080x1920: hero single word 110-140 px bold, tight tracking (-0.04em); quiet line 48-60 px regular; meta 32-44 px mono, tracking 0.2-0.32em caps; type-only wordmark 100-120 px bold caps, tracking ~0.34em.
- At 1920x1080: hero 120-180 px; quiet line 40-52 px; meta 26-34 px; type-only wordmark 110-140 px. Root `data-resolution="landscape"` (9:16 is `portrait`).
- Nothing meant to be read under 28 px (9:16) or 26 px (16:9).
- 1-5 words per screen (9:16), up to 8 (16:9). No captions, no paragraphs.

## Layout

- One subject, centred. Lots of empty space: in measured teasers the subject often fills a quarter of the frame.
- 9:16 safe zone (HyperFrames `check` warns on it): text inside x 120-888 between y 288-840, and inside x 300-780 (keep it centred) between y 840-1248. Below 1248 px and on the right rail only texture or decoration.
- 16:9: text inside the 80% title-safe box (x 192-1728, y 108-972).
- Keep the hero word and the art apart: SVG strokes crossing text trigger `text_over_line` and hurt reading.
- The end card: name centred, date under it, CTA lower; nothing else, no corner logo during the film.

## Product images (when the person gives them)

Prepare stills with ffmpeg before building (HyperFrames wants grades and treatments outside CSS):

```bash
# silhouette (keeps alpha, crushes colour to near-black)
ffmpeg -i product.png -vf "format=rgba,colorlevels=romax=0.06:gomax=0.06:bomax=0.06" assets/product_silhouette.png
# macro crop source: a sharp 2x upscale to push into
ffmpeg -i product.png -vf "scale=iw*2:ih*2:flags=lanczos" assets/product_2x.png
```

- Macro crop: put the image in a wrapper inside the clip and tween the wrapper's `scale` (2.5-6x) and `x`/`y`, never the clip.
- Silhouette with rim: the silhouette PNG over a slightly lighter ground, plus a thin light sweep (template frag 3) along its edge.
- Screens: real screenshots only; crop to one region; keep real labels.
- Never draw the product from imagination as if it were the real product. Abstract shapes (outline, pill, rings) are fine because they read as graphics.

## Texture and depth

- A soft radial gradient behind the subject is enough depth. Optional fine grain only if rendered through HyperFrames `media-treatment`, not CSS filters.
- No 3D-tilted UI, no drop-shadow stacks, no glass.
