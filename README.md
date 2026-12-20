# teaser

A skill for AI agents (Hermes Agent, or any agent that reads `SKILL.md`) that makes short product teasers: 10-30 s, 9:16 or 16:9, written as HTML and rendered to MP4 with [HyperFrames](https://github.com/heygen-com/hyperframes).

It works from the product's own pictures: hand it a few photos and a short clip, and it cuts them like a brand film. Shot scales change on every cut, the stills get light sweeps and focus pulls, one word is filled with the product's material, every cut sits on the music's beat, and the name lands on a hard-cut end card. The timings and eases come from frame-by-frame measurements of brand teasers and launch films.

## What's inside

```
SKILL.md                    the procedure and the rules
references/                 brief, assets, concept, structure, design, motion, sound, QA
templates/product-20s/      a 20 s 9:16 teaser built from an asset pack (fictional speaker, music included)
templates/vertical-15s/     a 15 s 9:16 type-only teaser for when there are no pictures
templates/asset-builder/    renders a product pack in three.js for simple shapes
scripts/music.py            finds CC0 / CC BY music on Openverse and writes the credit
scripts/sfx.py              placeholder sound design from ffmpeg
scripts/qa.py               checks a rendered teaser and makes a contact sheet
```

## Install (Hermes Agent)

```bash
git clone https://github.com/rekalnx/teaser-skill ~/.hermes/skills/creative/teaser
```

Then send the agent your product photos and ask for a teaser.

## Requirements

Node 22.19+ with `npx`, ffmpeg and ffprobe, Python 3 (standard library only). HyperFrames downloads a headless Chrome on first use. Tested with HyperFrames CLI 0.10.56.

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

- The template's music is "78 PULSE" by kjartan_abel (CC BY 4.0). Credit it when you publish a video that uses it. See `templates/product-20s/CREDITS.md`.
- Use only brand assets you have the rights to. The skill never redraws a logo; without a logo file it sets the name in type.

## License

MIT for the skill. The bundled music and sound effects keep their own licences (see `CREDITS.md`).
