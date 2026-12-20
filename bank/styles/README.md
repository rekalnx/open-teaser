# Styles

A style is one complete edit recipe in a JSON file: look, typefaces, the shot sequence with its transitions,
camera moves, kinetic type and effects, the end card and the kind of music. `scripts/build.py` turns a style plus
an asset pack, copy and a music track into a HyperFrames project. Two teasers built from the same pack with two
styles should look like two different agencies cut them.

```
python3 scripts/build.py --list                      # styles and music in the bank
python3 scripts/build.py teaser.json out/ --seed 3   # build; --seed picks between listed alternatives
```

## File

```json
{
  "id": "noir-macro", "name": "Noir Macro",
  "summary": "one sentence a person can choose from",
  "fits": ["tech", "audio", "premium"],
  "music": {"mood": ["cinematic", "electronic"], "energy": "low|mid|high", "stop": "at_end|ring", "volume": 1},
  "look": {"ground": "#050506", "ink": "#EDEDE8", "accent": "#hex (only if the style owns its accent)",
           "grain": 0.12, "vignette": 1 (0 = off), "letterbox": false (16:9 only; ignored in 9:16), "leak": "#hex", "bokeh": "#hex",
           "grade": {"tint": "#7FB2FF", "level": 0.2, "over_product": false}, "plate_filter": "brightness(1.2) contrast(1.1)"},
  "type": {"display": {"family": "Inter", "weight": 900, "tracking": "-0.04em", "italic": false},
           "body": {...}, "mono": {...}},
  "roles": {"hook": {"face": "display", "size": "l", "case": "upper|lower|none", "color": "ink|accent|ground|#hex", "cls": "tk-shadow"}},
  "sequence": [ shot, shot, ... ],
  "end": {...}
}
```

### Fonts
Only these resolve by name (HyperFrames bundles them): Inter (400/700/900), Montserrat, Outfit, Nunito, Oswald,
League Gothic, Archivo Black, Space Mono, IBM Plex Mono, JetBrains Mono, EB Garamond, Playfair Display, Source Code Pro,
Roboto, Open Sans, Lato, Poppins. Condensed faces (League Gothic, Oswald) let one word fill the frame.

### Shot
```json
{"slot": "detail-a", "units": 2.4, "in": "whip", "in_opts": {"dir": "up"}, "in_d": 0.4,
 "move": "spin", "move_opts": {"from": -18, "to": 4}, "filter": "brightness(1.4)",
 "text": [{"role": "hook", "fx": "slam", "pos": "upper", "size": "xl", "stack": true, "leading": 0.9, "step": 0.12,
           "color": "accent", "fill": "detail-b", "lift": 1.6, "delay": 0.1, "exit": "outScatter", "opts": {"stagger": 0.05}}],
 "fx": ["punch@0.4", "shake@0.4", "streak@0.3", "leak@0.1", "bokeh", "strobe@0.5", "flash@0.5"],
 "needs": ["word"], "fallback": "alt"}
```
- `slot`: a pack picture (`detail-a`, `detail-b`, `hero`, `alt`, `silhouette`), the moving clip `clip-a`, `blur:<slot>`
  (the picture blurred and dimmed, a ground for type), `solid:accent|ink|ground|#hex`, `grad:#hex,#hex[,#hex]`
  (colour names allowed), `glow` (accent glow on ground). A missing pack slot uses `fallback` or the shot is dropped.
- `units`: relative length. The composer spreads the shots over the body and snaps every cut to a beat of the track.
- `in`: transition into this shot; a list means "pick one by seed". The first shot always starts on a cut.
- `move`: camera move on the picture (on `solid:`/`grad:`/`glow` cards it moves the colour field).
- `fx`: rig punches, shakes and overlays at a fraction of the shot. `"flash@0.4"`, or an object to pass options:
  `{"fx": "flash", "at": 0.4, "color": "accent", "peak": 0.9}`, `{"fx": "streak", "at": 0.3, "y": 700}`,
  `{"fx": "leak", "at": 0.1, "color": "#FF7AD9"}`. On a flat card, punch and shake move the type too.
- `text`: copy roles `hook`, `word`, `tag`, `line` (and `brand`, `date`, `cta`), or `"literal": "..."` with any role.
  `pos`: `top|upper|center|lower|low` or a pixel top. `size`: `fill|xxl|xl|l|m|s|xs` (`fill` = as large as the column
  allows). `stack`: one line per word, fitted to one size. `fill`: letters cut out of a pack picture.
  `needs`: skip the shot when that copy role or slot is missing.

### Functions (bank/kit/teaser-kit.js)
- transitions `in`: cut, whip (dir left|right|up|down), push (dir), cover (dir up|down), zoomThrough (scale, flash),
  pullBack, iris (x, y in %), wipe (dir) with a light edge, slant, doors (dir v|h), shutter (n), bands (n), dip (color),
  flash (color, peak), dissolve, spin (deg), stretch (axis x|y), glitch,
  typeMask (text: the next shot seen through a growing word), cardOut
- moves: push (from, to, ease), pull, ramp (fast settle from `from`), hero (power3.inOut reveal, len), drift (scale, x, y),
  pan (dir, amt), rise (amt), spin (from, to, s0, s1), rack (focus pull), tilt (3D), still
- type `fx`: pop, rise, riseChars, slam, cascade, blurIn, track (spread), stretch, flip, split, stamp, glow, scramble,
  typewriter (cps), highlight (color; a bar behind type: only where the bar is the idea and the type needs it to read), fillIn, count (from, to), swap (words, gap); exits: outUp, outBlur, outErase, outScatter
- end `fn`: rise, track, slam, glow, line, split, outline, flip, scramble (logo files always use `logo`)

### End card
```json
"end": {"in": "cut", "fn": "slam", "bg": "ground|accent|ink|blur:<slot>", "color": "ink|accent|#hex", "face": "display",
        "size": "m", "tracking": "0.2em", "case": "upper|none", "ring": false, "line": true, "show_line": false,
        "hold": 2.6, "sfx": "impact", "riser": true}
```
The card lands within 0.6 s of its cut and then holds still. Music stops on the cut (`stop: at_end`) with a hit.

Left out on purpose (a blind review against brand teasers read them as stock template): `bokeh` and `leak` fx are
skipped, `leak` and `burn` transitions become `dissolve` and `dip`. Brightness in `filter`/`plate_filter` is replaced
by auto exposure from each picture's luma (set `look.exposure` for a darker or brighter target); `hue-rotate` is
dropped unless `look.keep_hue` is true, so the product keeps its own colours.

`grade` tints the whole frame, product included, so the composer applies it only when `"over_product": true`
(styles whose idea is the tint, like a CRT cast). Otherwise the product keeps its own colour.

## The bar
Measured on brand teasers (Samsung, Apple, Nothing, Figma, Vercel, Linear, Raycast, Arc). A style ships only if:
1. Something moves in most frames: transitions that carry motion across the cut, moves on every still, type that animates.
2. The palette is held: ground + ink + at most one or two accents. Grade and grain make every shot one film.
3. Type is a design element, not a caption: either very large (fills the column) or very small and deliberate.
4. One idea carries it (a word made of the material, colour blocks against product, a signal glitch...).
5. Cuts land on beats; at least one hit point (punch, flash, slam) per 4-5 s; the end card lands on the last strong beat.
6. Nothing reads as a slideshow: no shot is just a still with a fade.
7. No two styles in the bank look alike at a glance: different type, palette treatment, rhythm and transitions.
8. `npx hyperframes check` shows no `outside_safe_zone`, `text_below_floor`, `page_error` or `console_warning`.
