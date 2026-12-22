# open-teaser

A skill for AI agents (Hermes Agent, or any agent that reads `SKILL.md`) that makes short product teasers from real footage and photos. It has two engines:

- **Film engine** (`scripts/film.py`): vertical films with sound, 6 to 180 seconds. It relights the footage, finds the product's outline, sets type behind it, lets the camera and the light follow the track, and lands the cuts on its beat. Fifteen edit styles plan a film at any length; the plan is a plain JSON shot list an agent can rewrite shot by shot. Python only.
- **Composer** (`scripts/build.py`): 10-24 s, 9:16 or 16:9, many edit styles, written as HTML and rendered to MP4 with [HyperFrames](https://github.com/heygen-com/hyperframes).

The composer works from the product's own pictures: hand it a few photos and a short clip, and it cuts them like a brand film. Shot scales change on every cut, the stills get light sweeps and focus pulls, one word is filled with the product's material, every cut sits on the music's beat, and the name lands on a hard-cut end card. The timings and eases come from frame-by-frame measurements of brand teasers and launch films.

## What's inside

```
SKILL.md                    the procedure and the rules
references/                 film (the film engine), cuts (cutting freely), brief, assets, concept, structure, design, motion, sound, QA
scripts/film.py             film engine: prep, list, show, plan, stills, draft, final
scripts/director.py         writes a shot list from a style, a length and a track
scripts/cuts.py             what a shot list can say: lights, moves, shots, joins, type, looks
scripts/test_film.py        its self-check, about two minutes
scripts/test_build.py       the composer's self-check, about a minute
scripts/build.py            composer: style + pack + copy + music -> HyperFrames project
bank/                       edit styles, engine kit, music, sound effects, the film engine's 15 styles, 34 tracks and 7 typefaces
templates/product-20s/      a 20 s 9:16 teaser built from an asset pack (fictional speaker, music included)
templates/vertical-15s/     a 15 s 9:16 type-only teaser for when there are no pictures
templates/asset-builder/    renders a product pack in three.js for simple shapes
scripts/music.py            finds CC0 / CC BY music on Openverse and writes the credit
scripts/sfx.py              placeholder sound design from ffmpeg
scripts/qa.py               checks a rendered teaser and makes a contact sheet
```

## Install (Hermes Agent)

```bash
git clone https://github.com/rekalnx/open-teaser ~/.hermes/skills/creative/open-teaser
```

Then send the agent your product footage or photos and ask for a teaser.

## Requirements

ffmpeg and ffprobe, Python 3.

Film engine: `sudo apt install python3-numpy python3-scipy python3-opencv python3-pil`, then `python3 scripts/test_film.py`.

Composer: Node 22.19+ with `npx`. HyperFrames downloads a headless Chrome on first use. Tested with HyperFrames CLI 0.10.56.

## Make a film by hand

Write a `film.json` beside your clips (see `references/film.md`), then:

```bash
python3 scripts/film.py prep film.json     # look at prep.jpg, add the product boxes, run again
python3 scripts/film.py list styles
python3 scripts/film.py plan film.json --model velocity --length 47     # writes cut.json; change it, add "cut": "cut.json" to film.json
python3 scripts/film.py stills film.json
python3 scripts/film.py final film.json
```

## Try the template by hand

```bash
cp -r templates/product-20s my-teaser
cd my-teaser
npx hyperframes render --quality draft -o out/draft.mp4
npx hyperframes render --quality draft --variables '{"brand":"KORU","word":"CALM","accent":"#3DD6FF"}' -o out/koru.mp4
python3 ../scripts/qa.py out/draft.mp4 --cuts 3.31,5.01,6.71,9.39,11.73,13.86,17.32
```

Swap the files in `assets/img/` and `assets/clip/` for your own product's pictures, keeping the same names.

## Notes

- The film engine's music is by Scott Buckley (CC BY 4.0). The credit line it prints must go in the caption. See `bank/film/CREDITS.md`.
- The template's music is "78 PULSE" by kjartan_abel (CC BY 4.0). Credit it when you publish a video that uses it. See `templates/product-20s/CREDITS.md`.
- Use only brand assets you have the rights to. The skill never redraws a logo; without a logo file it sets the name in type.

## License

MIT for the skill. The bundled music and sound effects keep their own licences (see `CREDITS.md`).
