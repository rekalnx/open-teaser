# The film engine

`scripts/film.py` makes **vertical films (1080x1920, always 60 fps, with sound), 6 to 180 seconds long**, from real footage or photos of a product. It relights the footage, finds the product's outline, sets type behind the product, and lands the cuts on the music. No browser, no HTML.

Use it first whenever the person has pictures of the real product and wants a vertical teaser. For 16:9, a hidden product, or no pictures at all, use the composer (`scripts/build.py`).

## Two ways to a film

- **A style, at any length** (the normal way): `--model velocity --length 47`. The director writes a shot list for this product, this length and this track; you look at it and change what you like. `python3 SKILL_DIR/scripts/film.py list styles` shows all 27. **`references/cuts.md` is the book for this: tempo, light, camera, type, joins, and the whole vocabulary. Read it before you change a cut.**
- **The three fixed films** below: `calm`, `rhythm` and `editorial` at exactly 30 s are finished edits, frame by frame. Safe, and always the same. At any other length these names give a freshly planned film in the same spirit.

Whatever length the person asks for is fine: 15, 30, 47, 60. Asked for nothing: 30 for a launch, 15 for a story, and say that other lengths cost only another run.

## The three fixed films

| Model | What it feels like | Fits |
|---|---|---|
| `calm` | about 10 cuts, long moves; circles and slats open one shot into the next; a thin ring draws itself round the product; dust in the light | perfume, skincare, watches, interiors |
| `rhythm` | about 20 cuts on the bar; three panels slide in; the product holds still while its world changes behind it, one word per world | drinks, sneakers, audio, anything with materials or flavours |
| `editorial` | a magazine page on grey paper; monochrome with one colour kept; frames slide like turning pages, then open to the full screen | fashion, design objects, jewellery, cosmetics |

Not sure: send the `stills` sheets of three styles and let the person choose.

## How each film is built

Every film holds back, then opens. This is what separates a brand film from a slideshow, so do not brief against it.

- **Before the lift** (9 to 12 s in the fixed films, about a third of any other): `calm` and `rhythm` sit in a dark room. A small lamp draws the product's edge, a narrow light crosses it, the camera stays close, and the light only grows. The person sees a shape, a cap, a material, and one dim view of the whole. `editorial` holds back on bright paper instead: the frames show materials and close details, never the whole product.
- **The lift**: the light opens from the outline to full sun in about a second, on the music's own lift. Now the whole product is there.
- **After it**: close, wide and material shots take turns, each with its own light. The product sits nearer than the wall behind it and moves more, so a locked-off clip gets depth.
- **The end**: one long pull back from a close view to the whole product, then the name on it for the last two to four seconds (`editorial` sets the name on its own page first).
- **Sound follows the picture**: a breath of air on every circle, slat and slide, a low touch when a picture lands on the beat, a deep hit at the lift and the name. The engine reads them off the edit, so they cannot drift, and takes them from `bank/sfx`.

## What to collect

- **Product, 1-6 clips or photos.** Three to five angles make a good film. With one, the engine fills in with close details, and the film looks thinner: say so. The first clip is the lead: it opens, returns, and carries the name at the end, so it should show the whole product with air above it.
- **Textures, 0-3 clips (up to 5 in a planned film).** Everything that is not a portrait of the product goes here, people using it included. A plan may leave some out: put them in yourself. What the product is made of, smells of, or is used on: stone, wood, skin, fabric, water. **Texture 1 belongs to word 1, texture 2 to word 2, texture 3 to word 3**, so pick the words and the pictures together. No other product may be visible in them.
- **Air, 0-1 clip.** Smoke, mist, light on a wall, water.
- **One clip in which something happens.** This is what separates a teaser from a slideshow: a drop falls, a cap comes off, a hand sets it down, steam rises, a lid closes. Ask for it by name, in the person's own words for their product. Mark the second it happens with `moment`: the plan builds up to it, and its result opens the light. A clip of the product standing still is the second best.
- **One close-up shot really close** (4K, or the phone held near): a crop of a wide clip goes soft. For a film over 40 s ask for five textures; no picture comes back more than three times, so few clips mean longer shots.
- Portrait clips at 1080 wide or more, at least 4 s, locked-off or slow, filmed with 60 pictures a second if the camera can (25 and 30 work too). Landscape works; it is enlarged about 1.8x.
- **What some products need:**
  - *Wide (a car, a shoe lying down, a keyboard):* no upright picture of its set holds it whole. Whole views then stand on a coloured ground, close ones use the footage. This needs a clean outline, so ask for one side view on a plain background, or a photo with a transparent ground.
  - *A photo with a transparent ground (PNG):* use it as it is, without `box`. The engine trims it, gives it a grey sweep and takes the outline from the transparency.
  - *A phone, a laptop, an app:* a dark or white screen says nothing. Ask for a screen recording and give it as `screen` on a clip where the phone stands still or only drifts. The person's real interface only, never a made-up one, and never to hide another maker's label or logo: for that, choose another clip.
  - *A black product:* ask for a light ground or a light behind it. In a dark room only its rim shows, which on a phone is a black screen; the plan leaves such a clip out when there is a lighter one, and opens on the product as a dark shape before a glowing wall.
  - *A product that turns:* the outline follows it only while the same side is visible; `prep` says for how long. List the file a second time with a later `from` and its own `box` for the other side.
  - *Glass, or white on white:* the automatic outline often takes a bite out of it. Draw `outline` by hand with 12 to 16 points round the whole shape.
- **How to get clips to you**: on the same computer, the path of the folder is enough. Through a chat bot: as a file (not as a chat video, which gets squeezed), each under 20 MB, the most a Telegram bot can receive. 8 to 10 seconds at 1080p is enough, only 8 are used. A bigger clip: trim it on the phone, or copy it to a folder on the computer and send the path.
- iPhone clips: HDR video off in the camera settings, or the colours come out paler (`prep` says so).
- Missing material: free stock footage (Pexels, Pixabay) is fine for textures and air. Ask before downloading. Never pass off another company's product as the person's, and look for foreign names in the person's own clips too: a label on the bottle behind, a logo on a sleeve.
- Something short happens in a clip (a drop, a spark)? `prep.jpg` shows eight pictures per clip, too few to find it. Make a dense sheet: `ffmpeg -i clip.mp4 -vf "fps=8,scale=180:-1,tile=10x8" -frames:v 1 dense.jpg`; every picture is 0.125 s.

## film.json

Put it beside the clips; paths are relative to it.

```json
{"brand": "<brand name>", "date": "<date, or empty>", "kind": "Eau de parfum",
 "word": "breathe", "line": "a scent in three notes",
 "notes": ["stone", "vetiver", "cold air"], "note_label": "NOTE", "accent": "#5FBFA0",
 "product": [{"src": "a.mp4", "from": 1, "box": [39, 40.5, 80.5, 64.8], "stand": [28, 64, 82.5, 70.6]},
             {"src": "b.mp4", "from": 1, "box": [44.5, 21, 66.5, 61.8]}],
 "textures": [{"src": "rock.mp4", "from": 3, "focus": [52, 74], "zoom": 1.9}, {"src": "branch.mp4"}, {"src": "ice.mp4", "cool": true}],
 "air": {"src": "smoke.mp4", "from": 0.5},
 "model": "sunlit", "length": 24, "music": "auto"}
```

| Field | Meaning |
|---|---|
| `model`, `length`, `seed` | a style from `list styles` (or your own `.json` copy in `bank/film/styles/`), seconds, and which of its many cuts |
| `tempo` | optional: another pattern of shot lengths, from `list tempos` |
| `cut` | your own shot list, a file written by `plan` and changed by hand |
| `word` | one verb or mood, up to 8 letters, lower case. The person's own, or proposed to them. `plan` needs `word` and `line`; a brief with its own `cut` can leave out both, and `notes` |
| `line` | 3-5 words; opens `editorial`. In a planned film it stands over the name when there is no `date`, or where the style has a place for it; `plan` says when it has none |
| `notes` | three short words, one per texture. In a planned film two to five, with as many textures, or `[]` when the person gave none: do not invent any. Films under 10 s show none |
| `note_label` | the small caption over each word: NOTE, LAYER, PART, STEP. Left out, only the number stands there: 01, 02 |
| `kind` | what the product is, for a small line under the name. A planned film does not always have a place for it; `plan` says so and prints the entry that adds it |
| `accent` | the product's own colour, read off the footage; `editorial` keeps only this colour. Leave out for pure black and white |
| `from` | second to start at; 8 s are used |
| `box` | the product alone, `[left, top, right, bottom]` in percent of the frame, tight to its edges |
| `stand` | optional box round what the product stands on or the hand that holds it. Give it for a held product, or the hand is cut away in `rhythm` |
| `outline` | optional: `false` to switch the outline off, or `[[x, y], ...]` in percent to draw it by hand |
| `screen` | optional, on a product clip with a display: `{"src": "app.mp4", "quad": [[34.6, 33.5], [65.6, 33.5], [65.6, 71.8], [34.6, 71.8]]}`. The recording or picture to show, and the four corners of the display in percent of the frame, from top left clockwise. Give the corners the display would have if they were not rounded |
| `moment` | optional, on a product or texture clip: the second something happens in it, counted from `from` as `prep.jpg` prints it (eight pictures per clip, and `prep` names the second with the most movement). Look before you believe it: a camera shake is movement too. For a texture, put what comes of it (the skin after the drop, the filled glass) as the next texture, and `focus` on the place where it happens |
| `after` | optional, `true` on a clip or photo that shows the product afterwards: open, lit, poured, worn. A planned film shows it from the lift on and never before |
| `focus`, `zoom` | textures and air: crop centre in percent, and crop size |
| `cool`, `exposure` | textures and air: `"cool": true` takes out warmth and half the colour. Any clip: `exposure` brightens or darkens it (1 = as measured) |
| `font`, `label_font` | a bank name (`list fonts`), or a `.ttf` beside the brief for other alphabets or the brand's own face (check its licence) |
| `music` | `"auto"`, a track from `list music`, or `{"src": "track.mp3", "lift": 62.5, "credit": "..."}` where `lift` is the second the track opens up, 1.5 or later; left out, it is measured. The track needs as many seconds before its lift as the film has, and 15 after it; a passage comes back when it is shorter than the film. Only its first eight minutes are read. With `bpm` the cuts and the name fall on its beat |

## Steps

1. Write `film.json` without boxes, then `python3 SKILL_DIR/scripts/film.py prep film.json`. It writes `prep.jpg`, every clip with a 10 % grid, and ends with exit code 1 until every product has its `box`: that is step 2, not a failure.
2. **Look at `prep.jpg`**, read each product's box off the grid, add the boxes, run `prep` again. The outline now shows bright on a dark frame. `prep-outline.jpg` shows each product alone and large: **look at that too**. The line must hug the product: no missing cap, no piece of wall. "Found" means only that there is a line, not that it is right. The edge light follows it, so a mistake here is drawn in light. If not: tighten the box, add `stand`, draw `outline` (12 to 16 points; the engine lays a curve through them and keeps sharp corners; a lid that leans on the jar goes inside the same line), or set it to `false`. `prep` names the clips that have no outline.
   It also prints how large each clip stays sharp (`sharp up to size 930`: the `size` of a shot, in px on the finished film). `plan` marks the long shots that go far over it: choose another clip, a smaller `size`, or ask for a closer photo.
3. `python3 SKILL_DIR/scripts/film.py plan film.json --model noir --length 47` prints the shot list and writes `cut.json` (one that was there is kept as `cut.old-1.json`; `--out other.json` for a second version). Keep it, or change it (`references/cuts.md`) and add `"cut": "cut.json"` to the brief. Skip this step for a fixed film.
4. `python3 SKILL_DIR/scripts/film.py stills film.json` makes one sheet with a frame per shot (about a minute). **Look at every frame**: product whole and lit, words readable and not cut by the product, no other brand, no frame that says nothing. Fix the brief and repeat. `stills film.json 9.5 26.8` shows chosen seconds, large when they are four or fewer. The sheet never lands inside a join: ask for that second too.
5. `python3 SKILL_DIR/scripts/film.py draft film.json`: a sketch of the whole film with sound, half size and 15 pictures a second, for the person to approve. Tell them that it stutters and the film will not: that one has 60. **Start `draft`, `final` and `test_film.py` in the background**, with a notice when they end if your agent has that, and look in now and then: after the first frames they print how long they will take, then a line at least once a minute.
6. `python3 SKILL_DIR/scripts/film.py final film.json`. It ends with its own checks (60 pictures a second, black frames, loudness, holes in the sound). All must say PASS; a film that fails them is called `...-failed.mp4`. The film gets its name, `brand-style-length.mp4` (with a cut saved under another name than `cut.json`: `brand-thatname-length.mp4`), only when it is whole: a stopped run leaves an earlier film as it was. A WARN about a dark second after the lift names the second and the shot: put another clip there, or aim at an edge with light on it (`"at": [0.95, 0.08]`).
7. Deliver the file with the caption credit it prints. All bundled tracks are CC BY: **the credit is required**, exactly as printed. Up to 70 s the file stays under 50 MB, the most a Telegram bot may send; a longer film needs a link or a smaller copy.

`--model`, `--length` and `--seed` on the command line try something else on the same brief. Half a minute of final film takes about 6 minutes with 10 workers on a desktop, a draft about 1 (with 3 workers about 5); 10 s with 4 workers took 6 and 2 minutes, and far longer on an old laptop: approve on stills and the draft, run the final once, in the background. Each worker peaks near 0.7 GB of memory; the engine picks a number that fits the free memory, `--workers 1` is the safest. `scripts/qa.py` is for the composer's films, not for these.

`film-work`, beside the brief, holds the cut clips (some hundred MB). Delete it when the film is approved; the next run makes it again.

## What keeps it good

- Alive, not loud: bursts of quick shots with a long one behind them, moves that run through the cut. No mirrors, no flashes, no stutter, no glass effects.
- Dark is not black: before the lift the edge of the product is always visible. No black screen, and no drop in the music in the middle.
- Every shot moves, and neighbours differ in size and angle.
- The name arrives in the last two to four seconds on the product itself, and the film ends moving.
- Music with space and one clear lift, close to the product's own character: `list music` says what each track feels like.
- Not heard yet is not approved: the engine measures sound, it does not listen. Ask the person to listen.
