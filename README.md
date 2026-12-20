# teaser

A skill for AI agents (Hermes Agent, or any agent that reads `SKILL.md`) that makes short product teasers: 10-30 s, 9:16 or 16:9, written as HTML and rendered to MP4 with [HyperFrames](https://github.com/heygen-com/hyperframes).

It covers the whole job: the brief, a one-idea concept, a beat sheet, the build, sound, and a QA pass on the rendered file. The timings and eases come from frame-by-frame measurements of brand teasers and launch films.

## What's inside

```
SKILL.md                    the procedure and the rules
references/                 brief, concept, structure, design, motion, sound, QA
templates/vertical-15s/     a working 15 s 9:16 teaser (fictional brand)
scripts/sfx.py              placeholder sound design from ffmpeg
scripts/qa.py               checks a rendered teaser and makes a contact sheet
```

## Install (Hermes Agent)

```bash
git clone https://github.com/rekalnx/teaser-skill ~/.hermes/skills/creative/teaser
```

Then ask the agent for a teaser, or test it:

```bash
hermes chat --toolsets skills -q "Use the teaser skill to make a 15 s vertical teaser for a product called NOCTA"
```

## Requirements

Node 22.19+ with `npx`, ffmpeg and ffprobe, Python 3 (standard library only). HyperFrames downloads a headless Chrome on first use. Tested with HyperFrames CLI 0.10.56.

## Try the template by hand

```bash
cp -r templates/vertical-15s my-teaser
python3 scripts/sfx.py my-teaser/assets/audio --bed 12.4 --riser 2.2
cd my-teaser
npx hyperframes render --quality draft -o out/draft.mp4
python3 ../scripts/qa.py out/draft.mp4 --cuts 3.6,5.4,7.2,9.0,12.8
```

## Notes

- The sound from `sfx.py` is synthetic placeholder audio. Swap in licensed music and effects for anything you publish.
- Use only brand assets you have the rights to. The skill never redraws a logo; without a logo file it sets the name in type.

## License

MIT
