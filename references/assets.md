# Assets: the pictures carry the teaser

What made the first version of this skill look cheap next to brand teasers was not motion or timing. It was the picture. Brand frames show a lit product with material and depth, at several scales. Small vector shapes on black look like a slideshow, however well they are timed. `qa.py` measures this as **imagery**: the median share of a frame that holds a lit picture. Ten brand teasers scored 3.8-100%, three icon-on-black builds 1.3-1.6%, and the product template 20.6%.

So the teaser is built from a **pack** of the product's own pictures. The skill's job is to cut those pictures like a brand film.

## The pack

| Slot | What it shows | Spec | Used for |
|---|---|---|---|
| `img/hero.jpg` | the whole product, 3/4 view, lit, on a clean ground | 3:4 or 4:5, >= 1440x1920 | the reveal, after a silhouette |
| `img/detail-a.jpg` | a texture macro (fabric, grain, knurl, print, skin of the material) | >= 1440x1920 | the hook: fills the frame from frame 0 |
| `img/detail-b.jpg` | a macro that reads when it turns (machined metal, a dial, a lens, a ring) | >= 1440x1920 | spin + focus pull; fills the one big word |
| `img/top.jpg` (slot `alt`) | a second angle; a round product seen from above works best | square, >= 1400 | turn and settle, accent glow |
| `img/silhouette.jpg` | the product rim-lit on black, no front light | 3:4 | concealment before the reveal |
| `clip/clip-a.mp4` | 3-6 s of something moving: a light turning on, a mechanism, a pour | 9:16 or larger | the one moving-footage shot |
| logo | SVG or transparent PNG | | the end card (else the name in type) |

Fewer files still work. Re-time the cuts to the beat list and drop the shot. Never fill a slot with a drawn stand-in for the product. More files also work. Add a shot per strong beat, and keep a new shot scale on each cut.

## Intake

1. Ask for the pack in the brief (question 7). Name the slots in plain words: "one photo of the whole product, two close-ups of the material, one from above, one dark one with only the edges lit, a short clip of something moving, your logo".
2. List what arrived:
   ```bash
   for f in assets/in/*; do echo "$f $(ffprobe -v error -select_streams v:0 -show_entries stream=width,height:format=duration -of csv=p=0:s=x "$f" | tr '\n' ' ')"; done
   ```
3. Look at every file and assign it to a slot by what it shows, not by its name. Read pictures directly when you can see images. Otherwise make a contact sheet: `ffmpeg -i assets/in/x.jpg -vf scale=400:-1 sheet-x.jpg`, or `npx hyperframes snapshot` on a draft.
4. Note each file's ground (dark or light). Keep one ground through the film, and pick the template's ground to match the pack.

## Check what arrived first

- **Size.** Look at the short side. 1440 px or more is fine. Under 1080 px, every macro will be soft, so crop less and push less (scale 1.0-1.08), and say so in the delivery note. Photos sent through a chat app as *photos* arrive compressed (often 1280 px or less). Ask for them as *files* or documents.
- **Format.** Names lie: a `.jpg` can be WebP or HEIC (`file assets/in/*`). ffmpeg reads both. The resize recipes below re-encode everything to real JPEG.
- **Ground.** Phone photos are usually bright: a white wall, a pale table. The template is dark, so use the bright-pack recipe below rather than a CSS tint (a tint over white only gives a grey wall).

## A video instead of photos

Product videos (a turntable spin, a hand demo, a light sweep, a phone-made clip) work for every slot. Each slot takes its own moment and crop from the video, so one clip gives the hook macro, the turning detail, the hero and the moving shot.

1. Map it: `python3 scripts/scan_video.py demo.mp4 scan/`. It prints the shot changes and, per second, brightness (Y), motion and sharpness, and writes `scan/demo-sheet.jpg` with the time on each frame.
2. Look at the sheet and pick:
   - `hero`: the steadiest, sharpest moment with the whole product.
   - `detail-a`, `detail-b`: a close moment, or a wide one with `"zoom": 2` and `"focus"` on the part that matters (logo-free).
   - `clip-a`: the moment with the most motion (a turn, a light sweep across a surface).
   - `silhouette`: a dark moment, or a dark part of the frame.
3. Write each as `{"src": "pack/demo.mp4", "from": 6.0, "zoom": 2.0, "focus": [50, 60]}` in `teaser.json`. Different `from` times keep the shots from repeating.

Watch the size: the composer prints `warning: <slot> is enlarged N x` past 2x. A 1080p 16:9 clip in a 9:16 film is already 1.8x; zoom on top of that turns soft. Use 4K sources for macros, or keep `zoom` at 1.
A video that shows a recognisable product of another company (a logo, a known shape) is not the person's product: do not use it for their teaser.

## Making the slots from what you have

```bash
# resize a still to the plate size (3:4 cover for 9:16)
ffmpeg -i in.png -vf "scale=1440:1920:force_original_aspect_ratio=increase,crop=1440:1920" -q:v 3 assets/img/hero.jpg
# a macro from a big hero photo: crop a region (keep >= 1080 px wide after the crop)
ffmpeg -i hero_4000px.jpg -vf "crop=1500:2000:1800:900,scale=1440:1920" -q:v 3 assets/img/detail-a.jpg
# a silhouette from the hero: darken until only the outline and rim read. One curve does not fit every product:
#   light or mid-tone product:  curves=all='0/0 0.5/0.05 0.85/0.3 1/0.75'   (measured: luma 11 on a sand product)
#   dark product on a dark ground: no curve works (measured: luma 2-4, a black frame). Ask for a rim-lit photo,
#   or use the hero itself as the silhouette slot (copy hero.jpg to silhouette.jpg) and let the crossfade do the reveal.
ffmpeg -i hero.jpg -vf "curves=all='0/0 0.5/0.05 0.85/0.3 1/0.75',eq=saturation=0.6" -q:v 3 assets/img/silhouette.jpg
# check it: mean luma should land at 8-30 (below 5 the frame reads black), then look at it
ffmpeg -i assets/img/silhouette.jpg -vf signalstats,metadata=print:key=lavfi.signalstats.YAVG -f null - 2>&1 | grep YAVG
# a still turned into a short clip is not a clip: use the still with a move instead (template header: "No clip")

# bright or small phone photo -> dark, warm plate: denoise BEFORE the upscale (else compression blocks become banding),
# pull the highlights down, add fine grain back. Tested on a 683x1024 photo against a white wall.
ffmpeg -i in.jpg -vf "hqdn3d=3:2:4:4,scale=1440:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1440:1920,curves=all='0/0 0.6/0.35 1/0.85',noise=alls=6:allf=t" -q:v 3 assets/img/hero.jpg
# then warm it with the template's tint/ground variables, or add colorbalance=rs=0.08:gs=0.02:bs=-0.08 to the chain
```

- Grade with CSS `filter` on the `<img>` (`brightness`, `contrast`, `saturate`). It is verified in the render. Lift a dark macro until the texture reads (`brightness(1.5-1.8)`), and stop before the blacks turn grey. HyperFrames' own `npx hyperframes media-treatment --capability presets --json` has a "Product Polish" preset for photographic footage.
- `npx hyperframes remove-background` is trained on people (`u2net_human_seg`). Do not trust it on objects. Ask for a cutout, or use the photo on its own ground.
- Keep the person's colours. Do not stylize product photos (no LUT looks, no glitch) unless asked.

## No pack: the fallback ladder

1. **The person's own pictures** in any form: phone photos on a plain table work once they are cropped, graded and moved.
2. **Their own site**: `npx hyperframes capture <their url>` saves the page's images and screenshots. Only use this with their say-so, and only for their own brand.
3. **Build a pack in 3D** with `templates/asset-builder/`. It works for products that are simple turned or extruded shapes (speakers, bottles, cups, lamps, pucks, cans). It is for the person's own or fictional products only, never a real company's product. Each path-traced still takes about 1.5 min on a laptop GPU. Without a GPU, render raster stills and clips only. Raster is fine for metal and glow, but flat on fabric.
4. **Type and shape only** (`templates/vertical-15s/`). Tell the person plainly that this is the low-ceiling version: it will read like a motion graphic, not a brand film.

## Never

- Use a real brand's footage, product photos or logo that the person did not give you.
- Render or generate a real company's product as if it were theirs.
- Present a 3D render as a photograph of a real product. In the delivery note, say what was rendered.
