# The film engine

`scripts/film.py` makes one thing: a **30 s vertical film (1080x1920, 30 fps, with sound)** from real footage or photos of a product. It relights the footage, finds the product's outline, sets type behind the product, and lands the cuts on the music. No browser, no HTML.

Use it first whenever the person has pictures of the real product and wants a vertical teaser. For 16:9, another length, a hidden product, or no pictures at all, use the composer (`scripts/build.py`).

## The three models

| Model | What it feels like | Fits |
|---|---|---|
| `calm` | about 10 cuts, long moves; circles and slats open one shot into the next; a thin ring draws itself round the product; dust in the light | perfume, skincare, watches, interiors |
| `rhythm` | about 20 cuts on the bar; three panels slide in; the product holds still while its world changes behind it, one word per world | drinks, sneakers, audio, anything with materials or flavours |
| `editorial` | a magazine page on grey paper; monochrome with one colour kept; frames slide like turning pages, then open to the full screen | fashion, design objects, jewellery, cosmetics |

Not sure: make drafts of two and let the person choose.

## How each film is built

All three hold back, then open. This is what separates a brand film from a slideshow, so do not brief against it.

- **Before the lift** (9 to 12 s): `calm` and `rhythm` sit in a dark room. A small lamp draws the product's edge, a narrow light crosses it, the camera stays close, and the light only grows. The person sees a shape, a cap, a material, and one dim view of the whole. `editorial` holds back on bright paper instead: the frames show materials and close details, never the whole product.
- **The lift**: the light opens from the outline to full sun in about a second, on the music's own lift. Now the whole product is there.
- **After it**: close, wide and material shots take turns, each with its own light. The product sits nearer than the wall behind it and moves more, so a locked-off clip gets depth.
- **The end**: one long pull back from a close view to the whole product, then the name on it for the last four seconds (`editorial` sets the name on its own page first).
- **Sound follows the picture**: a breath of air on every circle, slat and slide, a low touch when a picture lands on the beat, a deep hit at the lift and the name. The engine reads them off the edit, so they cannot drift, and takes them from `bank/sfx`.

## What to collect

- **Product, 1-6 clips or photos.** Three to five angles make a good film. With one, the engine fills in with close details, and the film looks thinner: say so. The first clip is the lead: it opens, returns, and carries the name at the end, so it should show the whole product with air above it.
- **Textures, 0-3 clips.** What the product is made of, smells of, or is used on: stone, wood, skin, fabric, water. **Texture 1 belongs to word 1, texture 2 to word 2, texture 3 to word 3**, so pick the words and the pictures together. No other product may be visible in them.
- **Air, 0-1 clip.** Smoke, mist, light on a wall, water.
- Portrait clips at 1080 wide or more, at least 4 s, locked-off or slow. Landscape works; it is enlarged about 1.8x.
- Missing material: free stock footage (Pexels, Pixabay) is fine for textures and air. Ask before downloading. Never pass off another company's product as the person's.

## film.json

Put it beside the clips; paths are relative to it.

```json
{"model": "rhythm",
 "brand": "<brand name>", "date": "<date, or empty>", "kind": "Eau de parfum",
 "word": "breathe", "line": "a scent in three notes",
 "notes": ["stone", "vetiver", "cold air"], "note_label": "NOTE", "accent": "#5FBFA0",
 "product": [{"src": "a.mp4", "from": 1, "box": [39, 40.5, 80.5, 64.8], "stand": [28, 64, 82.5, 70.6]},
             {"src": "b.mp4", "from": 1, "box": [44.5, 21, 66.5, 61.8]}],
 "textures": [{"src": "rock.mp4", "from": 3, "focus": [52, 74], "zoom": 1.9}, {"src": "branch.mp4"}, {"src": "ice.mp4", "cool": true}],
 "air": {"src": "smoke.mp4", "from": 0.5},
 "music": "auto"}
```

| Field | Meaning |
|---|---|
| `word` | one verb or mood, up to 8 letters, lower case |
| `line` | 3-5 words; opens `editorial` |
| `notes` | exactly three short words, one per texture |
| `note_label` | the small caption over each word: NOTE, LAYER, PART, STEP |
| `accent` | the product's own colour, read off the footage; `editorial` keeps only this colour. Leave out for pure black and white |
| `from` | second to start at; 8 s are used |
| `box` | the product alone, `[left, top, right, bottom]` in percent of the frame, tight to its edges |
| `stand` | optional box round what the product stands on or the hand that holds it. Give it for a held product, or the hand is cut away in `rhythm` |
| `outline` | optional: `false` to switch the outline off, or `[[x, y], ...]` in percent to draw it by hand |
| `focus`, `zoom` | textures and air: crop centre in percent, and crop size |
| `cool`, `exposure` | textures and air: `"cool": true` takes out warmth and half the colour. Any clip: `exposure` brightens or darkens it (1 = as measured) |
| `font` | a `.ttf` for other alphabets or the brand's own face (check its licence) |
| `music` | `"auto"`, or `{"src": "track.mp3", "lift": 62.5, "credit": "..."}` where `lift` is the second the track opens up; left out, it is measured |

## Steps

1. Write `film.json` without boxes, then `python3 film.py prep film.json`. It writes `prep.jpg`: every clip with a 10 % grid.
2. **Look at `prep.jpg`**, read each product's box off the grid, add the boxes, run `prep` again. The outline now shows bright on a dark frame. It must hug the product: no missing cap, no piece of wall. The edge light follows this line, so a mistake here is drawn in light. If not: tighten the box, add `stand`, draw `outline`, or set it to `false`.
3. `python3 film.py stills film.json` makes one sheet with a frame per shot (about a minute). **Look at every frame**: product whole and lit, words readable and not cut by the product, no other brand, no frame that says nothing. Fix the brief and repeat. `stills film.json 9.5 26.8` shows chosen seconds.
4. `python3 film.py draft film.json`: the whole film at half size with sound, for the person to approve.
5. `python3 film.py final film.json`. It ends with its own checks (black frames, loudness). Both must say PASS. A WARN about a dark second after the lift names the second: raise `exposure` on the clip that plays there.
6. Deliver the file with the caption credit it prints. The three bundled tracks are CC BY: **the credit is required**.

`--model editorial` tries another model on the same brief. A final film takes about 6 minutes with 10 workers on a desktop, a draft about 2, and far longer on an old laptop: approve on stills and the draft, run the final once, in the background. Each worker peaks near 0.7 GB of memory; the engine picks a number, `--workers 2` lowers it. `scripts/qa.py` is for the composer's films, not for these.

## What keeps it good

- Restraint: cuts, slides, circles, slats. No mirrors, no flashes, no stutter, no glass effects.
- Dark is not black: before the lift the edge of the product is always visible. No black screen, and no drop in the music in the middle.
- Every shot moves, and neighbours differ in size and angle.
- The name arrives in the last four seconds on the product itself, and the film ends moving.
- Music with space, strings or piano, and one clear lift. No dance, trap or rock for a premium product.
- Not heard yet is not approved: the engine measures sound, it does not listen. Ask the person to listen.
