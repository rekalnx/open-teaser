# Cutting freely

`references/film.md` gets a film out of a brief. This page is for making it yours: any length from 6 to 180 seconds, any mix of shots, light, type and tempo. A film is a list of shots in a JSON file. The director writes a first version, you change it.

```bash
python3 SKILL_DIR/scripts/film.py list                                  # every shelf in words (or: list lights, list music ...)
python3 SKILL_DIR/scripts/film.py show film.json lights                 # a shelf as pictures, on this product: lights, looks, type, shots, cuts
python3 SKILL_DIR/scripts/film.py plan film.json --model noir --length 47 --seed 3      # writes cut.json and prints the shot list
```

Put `"cut": "cut.json"` in `film.json`, change `cut.json`, and look at `stills` after every round. It also prints notes: words too short to read, close-ups larger than the clip is sharp, parts of the brief that no shot shows. `--model`, `--length` and `--seed` on the command line ignore the cut and plan afresh.

## Three ways to work

1. **Style and length.** `--model sunlit --length 20`. Another `--seed` gives another cut of the same style. Good for a first round: plan two or three styles, send the sheets, let the person point.
2. **Plan, then edit.** The normal way. Keep the skeleton (dark opening, lift, name), replace the shots that say nothing, move a length, change three lights. Ten minutes here are worth more than ten seeds.
3. **From an empty list.** When the idea has its own shape: one single take, a film made only of close-ups, a page that never leaves paper. Write the shots yourself; the engine checks every name and number and answers in sentences.

A style is a recipe (`bank/film/styles/*.json`), not a rule. Copy one, change it, and name the copy in `model`; the file name is the style's name.

## Before the first shot: the idea

Write three lines and keep them beside the cut:

- **What does the product do to a person?** One verb. That is `word`.
- **What does the film hold back, and when does it give it?** The held-back thing arrives at the lift.
- **What is the one move people will remember?** A lamp drawing the outline, the world changing behind a still bottle, the frame that opens. Use it once at full size, not five times.

A shot that serves none of the three goes out, however good it looks.

## The file

```json
{"length": 47, "lift": 12.48, "name": 41.28, "music": "red-machine", "look": "bleach", "pulse": 0.02, "glow": 0.09,
 "font": "tight", "label_font": "mono",
 "shots": [
  {"t": 0, "shot": "product", "clip": "near", "size": [1550, 1400], "at": ["top", "shoulder"], "light": "whisper", "move": "drift"},
  {"t": 2.4, "shot": "material", "clip": 0, "level": "low", "move": "rush", "speed": "ramp-up"},
  {"t": 12.48, "shot": "product", "clip": "lead", "size": [820, 700], "light": "dawn", "hit": true,
   "type": [{"text": "$word", "style": "rise", "place": "behind", "size": 250, "in": 0.3, "out": "cut"}]},
  {"t": 37.8, "shot": "product", "clip": "lead", "size": [1700, 500], "at": ["top", "heart"], "move": "pull", "land": 3.4, "light": "sun",
   "type": [{"text": "$brand", "label": "$date", "style": "track", "place": "behind", "size": 322, "in": 3.5}]}
 ]}
```

(Shortened: a real one has 15 to 40 shots.)

| Top level | Meaning |
|---|---|
| `length`, `lift`, `name` | seconds. A shot must start at the lift; `name` is the moment the brand comes, so `t` of its shot plus its `in`, and it stays at least 1.5 s |
| `music` | a track from `list music`; the engine lays its lift on yours. A `music` other than `"auto"` in `film.json` wins over this one |
| `beat` | seconds per beat of that track, for your own arithmetic; the engine does not read it. `list music` gives the bpm: 60 / bpm |
| `look` | the grade of the whole film |
| `pulse`, `glow` | how much the camera and the light breathe with the track's low notes. 0 is off, 0.02 and 0.09 are a lot |
| `ticks` | light touches of sound on the cuts |
| `finish` | `"fade"` (normal), or `"stroke"`: the music stays full to its last strong beat after the name and only the echo goes on. For tracks with a firm beat, and only after someone has listened to it. The name needs about three seconds for it |

| A shot | Meaning |
|---|---|
| `t` | second it starts; it lasts until the next one |
| `shot` | what kind; `list shots` says what each takes |
| `clip` | product shots: a number from 0, or `"lead"`, `"near"`, `"wide"`. `material`: the number of a texture; a number past your last texture gives a macro of the product |
| `from` | second inside the clip where the shot starts (0 to 8); `prep.jpg` shows eight moments of every clip. Use it to take two different shots from one clip |
| `size` | product shots: height of the product on screen in px, from and to, 150 to 2600. 1500 is a macro, 1000 close, 650 the whole, 480 far. A slender product is drawn up to a third larger than the number, so that it does not look lost |
| `zoom` | `material`: enlargement from and to; 1 fills the frame |
| `at` on a `material` | `[x, y]` from 0 to 1 of the whole picture as it was sent, or two to travel between. It replaces the `focus` of the brief. With `zoom` 1.5 a second look at the same clip becomes another picture |
| `level` | `material`: `"low"` before the lift, `"full"` (normal) after it |
| `y` | px from the top (of 1920) where the `at` point sits; about 1000 is the middle, more leaves room for a word above. Where the footage would end inside the frame the engine moves the picture as far as it must, most often at small sizes |
| `at` | the point of the product in the middle of the screen, one or two to travel between (`list points`, or `[x, y]` from 0 to 1 inside its box). The box is read once: if the product travels through the clip, choose `from` near the moment you framed |
| `light`, `side` | `list lights`; the side it comes from |
| `move`, `speed`, `slide`, `sway` | camera curve (`list moves`), clip speed (`list speeds`), px of sideways travel, px of hand-held drift |
| `in`, `in_time`, `center` | how it arrives (`list cuts`), and in how many seconds; for `iris` the point it opens from, `[x, y]` from 0 to 1 of the screen |
| `land`, `dust` | for `pull`: seconds until the camera stands; specks in the light, 0 to 1 |
| `focus`, `turn`, `hit` | seconds to come sharp; `[from, to]` degrees of roll; a low sound on its first frame |
| `sound` | `{"src": "cap.wav", "at": 0.2, "level": 0.6}`: a sound the picture asks for (a cap, a pour, a drop on glass), `at` seconds into the shot, `level` against the music there (0.3 is under it, 0.6 is heard, 1 is in front). It plays to its own end, also past the shot: trim the file when it is long. A file beside the brief or a name from `bank/sfx`. At most three in a film |
| `parts`, `base`, `picture`, `fill` | shots inside shots, for `worlds`, `split`, `grid`, `reel`, `panels`, `inset`, `page`, `card`, `compare`, `collage`, `contact`, `arch`, `slot` |
| `ground` | the colour of the wall or the paper: a name from `list grounds`, `accent`, `accent-dark` or `#RRGGBB` |
| `type` | a list of words and drawn lines: `text`, `style`, `size`, `x`, `y`, `in`, `out`, `place`, `above`, `label`. `"y": "auto"` finds the calmest band of the picture that the word reads on, round the other words of the shot (look at the still: calm can also be a lid or a label, and beside a name that arrives late in the shot it may pick the same place: then give a number); `"place": "behind"` stands the word on the product's top edge and holds the clip still for that shot (light and camera go on), so not on the shot where something happens; `above` lifts it off that edge by so many px (letters with a tail, g p y, are lifted by themselves) |

A `label` is a caption over its word, about 30 px high: fine for NOTE 01, too small for a date people must remember. Give that one its own entry. An end card with everything on it: the name with `"place": "behind"`, then `{"text": "$date", "style": "track", "size": 100, "y": 1470, "in": 4.1}` and `{"text": "$kind", "style": "label", "size": 40, "y": 1585, "in": 4.5}` when the name comes at 3.5. With something bright under the product, stones or a hand, put the date above the name instead, about 180 px higher.

In `type`, `x` is the middle of the word and `y` its base line, in px on 1080 x 1920; `in` and `out` are seconds from the start of the shot. `"out": "cut"` lets the word go in the last 0.35 s before the cut; without `out` it stays on the cut itself. Words are light on pictures, dark on light grounds and before a bright wall; for a word in colour use a `card` or `stage` with `"ground": "accent"`.

Shots inside shots are written like any other, without `t`:

```
{"t": 20, "shot": "grid", "parts": [{"shot": "material", "clip": 0}, {"clip": 0, "size": [1000, 1080], "light": "dusk"},
                                    {"clip": 1, "size": [1200, 1120], "light": "dusk"}, {"shot": "material", "clip": 1, "from": 3}]}
```

The film closes with a fade over its last 0.8 s; a dark last frame is meant.

Text comes from the brief: `$brand $word $line $date $kind $note1 $label1`. Other words may be typed in, if the person approved them.

## Kinds of shot with a job of their own

`list shots` says what each one takes. These eleven do one thing, so use one or two of them in a film, a third only in a film over 40 s, once each:

| Shot | Use it for | Mind |
|---|---|---|
| `callouts` | saying which part is what: `"marks": [{"at": "top", "text": "$note1"}, {"at": [0.82, 0.58], "text": "steel"}]`. Without `marks` it takes the first three notes | 2.6 s for three words. A mark in the upper half sends its word up, one in the lower half down. Spread them left and right, up and down. Under an even light (`halo`, `clean`), never under a pattern. No other word in the shot |
| `loupe` | detail and whole at once: a dial, a label, stitching | the path has to cross something; on a smooth surface the glass is empty |
| `compare` | two states of one framing: `"parts"` with the same `clip`, `size`, `at` and `y`, only the `light` (or the state) differs | two different framings break the product at the line |
| `lineup` | a family or a series; `parts` with three or five product clips | one clip five times is a pattern, not a family. `step` is one beat |
| `plinth`, `float` | the product with a place, and the product without weight | both need an outline, and a pale or strong `ground`. `float` not for what never leaves the floor |
| `shadow` | the first shot of all: its shape before the product | for a telling outline; a plain box stays a plain box |
| `arch` | calm films: a view through a thick wall. `"form"`: arch, circle, pill. With `"open": 1.2` it grows to the full screen | the opening is about 700 px wide |
| `slot` | tension just before a turn: a narrow band travels, then `open` shows it all, on the beat | the band needs a second to travel |
| `collage` | materials, food, travel, craft: prints on a table, the last one large | three really different pictures, or it repeats itself |
| `contact` | many tries, one choice: a pen marks the first part and the camera dives into it | 2.2 s or more |

## Tempo: what makes a cut feel alive

Lively is contrast, not speed. We measured ten brand teasers frame by frame: in the ones that cut a lot, the rate peaks at 0.8 to 1.3 cuts a second, in four of five between 40 and 70 % of the film, and between the bursts one shot stays for 4 to 10 seconds. The median shot is only 0.4 to 0.8 of the average one. The last 20 to 30 % hardly cuts at all.

- **Burst, then hold.** Four shots of half a second mean nothing without the three seconds after them. `list tempos` has seven patterns; `"tempo": "gallop"` in `film.json` changes the pattern of a style.
- **On the beat, or on purpose off it.** `cut.json` gives the length of a beat. Bursts sit on the half beat, holds on whole bars. For a track with no firm beat (`bpm` 0) cut on the breath of the picture instead.
- **Enter late, leave early.** Start a shot when its movement is already under way, cut before it stops. `rush` leaves accelerating and `settle` lands decelerating: put them on either side of a cut and the move runs through it.
- **Carry direction.** If one shot leaves to the left, the next arrives from the right (`slide` with the same sign). Break this only where the film should stumble.
- **Change two things at a cut, keep one.** Size and light change, the product's place on screen stays; or the place jumps and the light stays. If all three change it is noise, if none does it is a mistake.
- **Give one breath** to a film over 40 s: a slow wide shot or smoke, about halfway between the lift and the name, before the second climb.
- **Ramps** (`ramp-up`, `ramp-down`) need footage with movement in it: a pour, smoke, a hand. On a locked-off bottle use the camera move.

## Camera

- Sizes tell the story: detail, whole, detail, far. Never two neighbours within 25 % of each other in `size`.
- A move has one reason: `pull` reveals, `surge` insists, `drift` waits, `swing` looks around, `steady` is a machine.
- Macro shots travel along an edge (`"at": ["top", "shoulder"]`). A macro that stands in the middle of a surface shows nothing. On a black, flat product aim at a corner: `"at": [[0.94, 0.06], [0.62, 0.05]]`.
- `sway` 3 to 10 px gives a hand to calm films. Zero for technical products.
- `late` and `lean` leave with a decision, `brake` lands like a machine, `step` looks twice, `breathe` goes nowhere on purpose: for a single long shot.
- `reverse` and `wake` are for footage with one clear movement: a drop that rises, a hand that begins to move. `dip` slows the middle of any moving clip.
- A product wider than the frame (a car, a shoe) stands on a `stage` whenever it is shown whole; a `product` shot of it is for close views.

## Light

- Before the lift: `whisper`, `strip`, `scan`, `silhouette`, `eclipse`, `moon`, `candle`, or a light with a story: `torch` finds it, `door` opens on it, `headlights` pass, a `pendant` swings, a `screen` flickers. The edge of the product stays visible: dark is not black. `whisper`, `silhouette` and `eclipse` draw the outline: not on a product in a hand, where it runs across the fingers.
- At the lift: `dawn`, or the style's own bright light. `climb`, `louvres`, `showroom` and `flood` are made for this moment too: they begin dark and take 1.3 to 1.6 s, so give that shot two seconds, let the word come with the light (`"in"` about 1), and never use them in a run. This is the biggest change of light in the film; nothing before it may be as bright.
- After it: two or three lights in turn, not eight. Repeating one (always the blinds on the wide shot) makes a place out of it.
- A `material` is lit more flatly than a product: the same light gives it another colour, and `level: low` alone is warm. Between two cold shots give it a cold `light` too, and look.
- **A product that makes its own light** (a candle, a lamp, a screen): the light in the picture is part of it. Keep our light low and even round it (`moon`, `dusk`, `whisper`), and do not raise `exposure`: that washes out what is round the flame before the flame gets brighter.
- `leaves`, `palms`, `branches`, `window`, `blinds`, `arches`, `fan` and `water` bring a world without showing it; `curtain`, `horizon` and `rays` bring an hour of the day. `gels`, `city` and `prism` belong to the night. One world per film.
- Keep the patterned ones off faces and away from small words. A pale product on a pale wall disappears under a hard pattern (`branches` above all), and in a one-colour look (`duotone`, `chrome`, `cyanotype`) sooner still: take `half`, `halo` or `sun`.
- A black product shows better under `pendant` or `headlights` than under `torch`, `door` or `climb`.
- The name shot gets the light people should remember the product in.

## Joining shots

Nine of ten joins are plain cuts. A visible one marks a turn in the film: the lift, the start of the words, the last shot.

| For | Take |
|---|---|
| time passing, softness | `mix`, `focus`, `melt`, `mist`, `ink`, `leak` |
| a chapter | `cover`, `doors`, `frame`, `wall`, `print`, `fall-back` |
| speed | `whip`, `whip-up`, `lean`, `passer`, `push-side`, `push-up`, `bands` |
| the product itself opens the next picture | `outline`, `iris`, `through` |
| light carries it over | `wipe`, `shutters`, `slit`, `light-bar` |
| time, measured | `dial` |

At most three kinds in one film, and never two shots in a row that both arrive with one. An `arch` or `slot` that opens counts as one.

## Words

- Keep words between about 300 and 1590 px from the top: above and below, the buttons and captions of the apps lie over the film. A word `behind` the product stands on its top edge: with `size` up to 700 and `y` about 1100 it stays inside.
- One word on screen at a time, up to three short words in it. The `$line` is longer: it goes over the name as its `label`, or alone on a calm shot of 2.5 s or more (`"style": "track", "size": 64`); `plan` says so when a cut has no place for it. A word needs its entrance, then half a second whole, then a quarter to leave: about 1 s with `stamp`, 1.1 with `type`, 1.4 to 1.6 with `halves`, `rise`, `track`, `wipe` and `settle`, 1.7 to 2 with `tall`, `between`, `echo`, `tag`, `dots` and `circle`, 2.3 with `pour`, 2.8 with `gleam`; for a sentence of 25 letters 1.8 with `lines`, 2.5 with `read`, 1.5 with `block`; figures 1 with `count`, 2.2 with `roll` (measured). The director never goes below that. When the film is too short for all words it says which ones it left out: tell the person, and offer a longer film or a style with `stamp`. Two words that must both be there can be one note.
- Words live in the picture: behind the product (only where `prep` found its outline: without one the shot falls back to another clip), on its edge, in the calmest band. A caption in the middle of everything is a slide. On a bright, warm wall a word behind the product turns weak: leave out `place` and it stands in front, clean.
- One entrance for all the words of a film, another one only for the name.
- `ghost`, `side`, `count` and `line` are second voices; use one of them, small or once.
- A whole sentence takes `lines`, `read` (it lights up at reading speed) or `block` (a poster). They grow upwards from `y`, the last line, so they take no `label`. `swap` shows words in turn, one a second: `"text": "$note1 / $note2 / $note3"`.
- `tag` cuts the letters out of a bar: on a dark or coloured picture, not on a pale wall. `tall`, `echo`, `block` and `marquee` are loud: one of them per film.
- Drawn marks (`rule`, `ring`, `box`, `corners`, `ticks`, `dial`, `brackets`, `pointer`, `cross`, `ripples`, `wave`) must point at something. `pointer` needs a camera that stands still.

## Colour

- One look for the film. `cinema`, `tungsten`, `forest`, `violet` and `chrome` keep the dark opening dark. `polar`, `champagne`, `rose` and `holiday` are bright, so the lift needs a darker shot before it; under `milk` hardly any dark is left: for films that are light from the first second.
- `sepia`, `cyanotype` and `duotone` leave one colour. Two products that differ only in colour become the same product. `chrome` is for metal and glass, not for skin.
- Every strong look also changes the product: under `chrome`, `duotone`, `mono`, `violet` and `holiday` an orange bottle is no longer orange. Not for a product that is sold by its colour.
- Two or three grounds that belong together, not the whole shelf: `clay` `butter` `blush`, `lilac` `sage` `sky`, `cobalt` `ochre` `coral`, `espresso` `emerald` `wine`. The product has to stand out from every one of them.

## Music and sound

- Choose the track before the cut. `list music` gives feel, beat and how many seconds it runs before and after its lift.
- The lift at 25 to 40 % of the length. The measured films open up between 20 and 42 %.
- The engine adds the sound of moves by itself. Add `hit` to at most three shots besides the lift and the name.
- No holes: the track never drops out in the middle; `final` fails if it does. When a film is longer than its track the engine goes back to an earlier passage at the place where the two sound most alike, and prints the second. Listen there. Over about 70 s the person's own track is the better answer.
- The name comes on a beat when the track has one. If you move it, count from the lift: lift + a whole number of `beat`.
- **Own sounds** only where the picture shows the very thing that makes them, to the frame. The recording of the real product (its cap, its zip, its spray, held close to the phone) beats anything from a library. The bank has none of these yet, so ask for them.
- The bank is one composer: cinematic, electronic, strings, piano; `electric-drums`, `effervescence-beat`, `origami-groove`, `resonance-bare` and the `climb` tracks have the firmest beat. For sneakers, drinks or a night out louder drums sell better: `python3 SKILL_DIR/scripts/music.py` finds free tracks (look at the licence, listen for one clear lift), or ask for the person's own, and give it as `"music": {"src": "track.mp3", "lift": 62.5, "bpm": 96, "credit": "..."}`.

## Lengths

| Length | Shape |
|---|---|
| 6 to 10 s | one dark detail, the lift with the word, one quick picture, name. 3 to 6 shots, and no notes |
| 15 s | two details, lift with the word, one note in a slow style, two or three in a quick one, name |
| 20 to 35 s | the full arc: fragments, word, lift, notes, a run, name |
| 45 to 60 s | the same with a breath and a second, quicker run. Needs six or more different pictures |
| over 60 s | chapters: write it by hand, each chapter with its own light and tempo. Bundled tracks run about 45 s after their lift, then a passage comes back; use the person's own music |

A longer film needs more pictures, not longer shots. Count about 9 s for each different picture: with one photo that is a film of 9 to 12 s. Say why.

## Things that happen

A film of light passing over a thing that stands still is pretty and forgettable. In the measured brand films something happens: a device comes apart, a hand puts it down and heads turn. Give every film one.

| Recipe | How |
|---|---|
| **What happens opens the film's light** | the clip with the `moment` just before the lift, `from` = moment minus 0.7 of the shot's length, `iris` at the lift from the place where it happens, then its result in full light, then the product. The director does this when a clip has a `moment` |
| **One framing, other rooms** | three or more product clips, the same `size` ([1000, 1060]), `at`, `y`, `light` and `side`, only `clip` changes, each half a beat to a beat, then a hold of two seconds. The product stands still and its world jumps. Never with fewer than three clips, once per film |
| **The word that stays** | the same word in the same place over three shots: the first without `out`, the others with `"in": -1.1` and no entrance to see. The picture changes, the word does not |
| **Two of a kind** | two `stage` shots side by side in a `split`, the same size, two grounds: two colours, or before and after |
| **Before and after** | two states of one product (shut and open, unlit and lit, empty and full): mark every clip that shows the second one with `"after": true` in the brief. The plan keeps those out until the lift and opens on one of them. Same `size`, `at` and `y` on both sides of the lift, and only the state changes |
| **Three fragments** | a fast film may open on three shots of half a beat each, then a hold of two seconds |
| **Same place, other part** | a material comes back with another `at`, `zoom` 1.5 and a later `from`. If it cannot carry that (small file), show the product instead |

How often a picture may come back before the name: the whole product three times, one material three times, each time another part of it. Over 45 s once more. If you run out, hold a shot longer; do not repeat.

## Starting points

| Product | Try | Because |
|---|---|---|
| perfume, spa | `calm`, `tidal`, `dream`, `heritage`, `sundown` | time and air |
| skincare, food, tea, coffee | `sunlit`, `rhythm`, `garden`, `tideline` | daylight, materials |
| watch, leather, spirits | `atelier`, `noir`, `heritage`, `vault` | one lamp, metal and grain |
| phone, gadget, tool, app | `studio`, `velocity`, `gallery`, `anatomy`, `duet` | clean ground, exact moves, what is what |
| audio, gaming, night | `neon`, `velocity`, `noir`, `afterdark` | beat and coloured light |
| sneakers, streetwear, drinks | `street`, `rhythm`, `velocity`, `poster` | pictures in pictures, flat colour |
| sport, car, launch | `sprint`, `velocity` | everything leans forward |
| outdoor, boots, knives | `woodland`, `atelier` | wet woods, a torch |
| interior, ceramics, design | `pavilion`, `gallery` | rooms of plain colour |
| fashion, camera, jewellery | `couture`, `editorial`, `gallery`, `darkroom` | pages, prints and white space |

`sundown`, `poster`, `pavilion` and `duet` live on their coloured walls: they need a product that `prep` could cut out, not one in a hand.

Then break one thing on purpose: a watch in `street`, sneakers in `atelier`. The surprise is worth more than the fit, as long as the person sees both.

## Look before you render

On the `stills` sheet (seconds after the file name pick the frames; `--out other.jpg` keeps the earlier sheet):

1. Cover the first row. Is the lift obvious?
2. Any two neighbours alike? Change size, light or side.
3. Any frame without product, material or word? Out.
4. Is the product, or the light on it, there in the first second? A film that starts on almost nothing is scrolled away.
5. The whole product: how often, and is the size ever the same twice? Three times is plenty before the name.
6. Is every word readable at the size of a phone in the hand?
7. Would you know which brand this is with the name covered? If not, one light, colour or move must come back more often.

Then the `draft`, with sound, twice: once for the picture, once with eyes closed (or ask the person to listen). Where the eye wanders the shot is too long; where it cannot follow, the burst needs a hold behind it.

## Never

Mirrored halves, glass bars, white flashes, stuttering frames, black screens in the middle, music that drops away, a name that stands for more than four seconds, someone else's logo, a word nobody approved.
