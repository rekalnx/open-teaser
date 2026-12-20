# Design

## Palette

- Neutral ground plus 1-2 accents (9 of 10 measured teasers). Default: near-black ground, warm off-white ink, one accent.
- The accent marks meaning: the newest word, the product mark, the date. Never decoration everywhere.
- Light grounds work too (off-white with dark ink and one accent); pick from the brand.
- Avoid pure `#000` / `#fff` large fills: use `#07080A`-ish and `#EDEDE8`-ish so compression banding and glare stay low.
- Keep the product's own meaningful colours (a status colour, a signature finish) when it has them.

## Type

- One family for everything plus one monospace for meta (date, codes, small labels). Bundled in HyperFrames: Inter (400/700/900), Space Mono, JetBrains Mono, Montserrat, Outfit, Oswald and others; any other family needs `@font-face` to a file in `assets/fonts/`.
- Sizes at 1080x1920: hero single word 110-140 px bold (250 px when filled with a picture), tight tracking (-0.04em); line over a picture 64 px semibold with a soft shadow (48-60 px regular on a plain ground); meta 32-44 px mono, tracking 0.2-0.32em caps; type-only wordmark 100-120 px bold caps, tracking ~0.34em.
- At 1920x1080: hero 120-180 px; quiet line 40-52 px; meta 26-34 px; type-only wordmark 110-140 px. Root `data-resolution="landscape"` (9:16 is `portrait`).
- Nothing meant to be read under 28 px (9:16) or 26 px (16:9).
- 1-5 words per screen (9:16), up to 8 (16:9). No captions, no paragraphs.

## Pictures first

- The product's own pictures fill the frame (`assets.md`). A frame that is mostly empty ground with a small graphic is the flat look that read as boring next to brand teasers.
- **Change the shot scale on every cut**: macro (texture fills the frame), medium (a part of the product), wide (the whole product with room around it), plus one type-only shot. Use at least three scales in a 15-20 s film. The template runs macro, macro, type, macro clip, medium, wide silhouette, wide hero, end card.
- Plates are 3:4 stills shown "cover" on 9:16 (1440x1920, centred, sides cropped). A move needs spare pixels: scale 1.0-1.18 for a push or pull, 1.3-1.45 to spin a macro without showing the corners. Mask round products with `clip-path: circle()` before turning them.
- **One big word** can carry the material: a 250 px black-weight word filled with a macro (`background-clip: text`), the material drifting inside the letters. Use it once per film.
- **Light is the accent**: a glow in the product's own light colour (`mix-blend-mode: screen`, blurred radial gradient) follows light in the footage. A soft white sweep (a 100-degree linear gradient, about 20% white, `screen`) crosses a still once.
- **Finish**: film grain (a 512 px noise PNG, `overlay`, 12-16% opacity, offset 12 times a second) and a vignette (radial, 55% black at the corners) over every shot. Both are verified in the render and make stills read as filmed.
- Grade stills with CSS `filter` on the `<img>` (verified in the render): lift a dark macro until its texture reads.

## Grade from the trait

The trait the person names should be visible in the colour, not only in the words. `product-20s` has two variables for it: `tint` (a soft-light colour wash over every shot) and `ground` (the type shot and the end card).

| Trait | tint | ground | Also |
|---|---|---|---|
| warm, cozy, natural | `#FF9A50` | `#120C08` | accent from the product's warm light or wood or leather |
| cool, precise, clean | `#7FB2FF` | `#06080C` | steel and glass macros, white sweep |
| bold, energetic | none | `#050506` | saturated accent, more cuts on the busy part of the track |
| calm, quiet, premium | none | `#050506` | longer shots, fewer words (the example) |

Tested in the render: warm tint plus warm ground turned the example's blue-grey film amber without washing the blacks. A tint never replaces the product's real colour: check the hero still matches the photo.

## Layout

- One subject per frame. Text over imagery: 64 px semibold with a soft shadow (smaller reads as a caption on a phone). The one big word sits over a blurred, darkened plate of the texture, so the type shot stays in the same film.
- `product-20s` keeps its text boxes at x 192-888 (inside the safe zone below, and centred on 540) and shrinks any line that would overflow, so long names and words in other languages fit.
- 9:16 safe zone (HyperFrames `check` warns on it): text inside x 120-888 between y 288-840, and inside x 300-780 (keep it centred) between y 840-1248. Below 1248 px and on the right rail only texture or decoration.
- 16:9: text inside the 80% title-safe box (x 192-1728, y 108-972).
- Keep the hero word and the art apart: SVG strokes crossing text trigger `text_over_line` and hurt reading.
- The end card: name centred, date under it, CTA lower; nothing else, no corner logo during the film.

## Product images: preparing them

The full intake is in `assets.md`. Two older recipes:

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

- Depth comes from the pictures: lit material, soft shadow, focus fall-off. Without pictures, a soft radial gradient behind the subject is the floor, not the goal.
- No 3D-tilted UI, no drop-shadow stacks, no glass.
