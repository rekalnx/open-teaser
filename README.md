<p align="center"><img src="docs/banner.webp" alt="open-teaser: a soda can, a small robot and a film set in toy form" width="100%"></p>

<h1 align="center">open-teaser</h1>

<p align="center">Give your AI agent a few clips of your product. Get back a teaser that is cut like a brand film.</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#films-made-with-it">Films</a> ·
  <a href="#what-is-in-the-box">What is in the box</a> ·
  <a href="references/cuts.md">How the cutting works</a> ·
  <a href="LICENSE">MIT</a>
</p>

<p align="center">
  <a href="https://github.com/rekalnx/open-teaser/releases/download/v5.2.0/open-teaser-promo.mp4"><img src="docs/promo.webp" alt="Moments from the three minute tour: a can whose teaser is dull meets a robot with a recipe book" width="300"></a><br>
  <sub>The three minute tour, narrated in Indonesian. Click for the whole video with sound.</sub>
</p>

## Films made with it

Every film below was cut from a handful of ordinary stock clips. The skill relit them, moved the camera, set the type behind the product and cut them to the music. No image or video generation is involved. Click one for the whole film with sound.

| | | |
|:---:|:---:|:---:|
| [![velocity](docs/velocity.webp)](https://github.com/rekalnx/open-teaser/releases/download/v5.2.0/velocity.mp4) | [![noir](docs/noir.webp)](https://github.com/rekalnx/open-teaser/releases/download/v5.2.0/noir.mp4) | [![street](docs/street.webp)](https://github.com/rekalnx/open-teaser/releases/download/v5.2.0/street.mp4) |
| **velocity**, 47 s | **noir**, 60 s | **street**, 30 s |
| [![neon](docs/neon.webp)](https://github.com/rekalnx/open-teaser/releases/download/v5.2.0/neon.mp4) | [![drop](docs/drop.webp)](https://github.com/rekalnx/open-teaser/releases/download/v5.2.0/drop.mp4) | [![sunlit](docs/sunlit.webp)](https://github.com/rekalnx/open-teaser/releases/download/v5.2.0/sunlit.mp4) |
| **neon**, 24 s | **drop**, 37 s, its own shot list | **sunlit**, 24 s |

## How it goes

1. **You send clips or photos** of the product to your agent and say what you want: the feeling, the length, the date.
2. **The agent reads the skill**, proposes two or three different ideas, and writes a shot list for the one you pick.
3. **The film engine renders it** on your own computer: light, camera, type, cuts on the beat, music, sound. You see stills first, then a draft, then the film.

The styles are starting points. The shot list is a plain JSON file, and every shot in it can be rewritten.

## What is in the box

**38 lights**, drawn over your own footage

![The same bottle under 38 different lights](docs/lights.jpg)

**28 cuts**, from soft to fast

![28 ways to get from one shot to the next](docs/cuts.jpg)

**25 looks**

![The same shot in 25 colour grades](docs/looks.jpg)

**Type that belongs to the picture**: 26 ways for a word to arrive, 11 drawn marks

![A word set behind the bottle in different ways](docs/type.jpg)

**23 kinds of shot**, from a plain close-up to a contact sheet the camera dives into

![One bottle in 23 kinds of shot](docs/shots.jpg)

Also: 12 camera moves, 25 coloured grounds, 7 tempos, 27 edit styles, 7 typefaces, 46 pieces of music with their lift and beat already measured, and a book on [cutting your own way](references/cuts.md). Any length from 6 to 180 seconds, 9:16.

## Install

For [Hermes Agent](https://github.com/NousResearch/hermes-agent):

```bash
git clone https://github.com/rekalnx/open-teaser ~/.hermes/skills/creative/open-teaser
sudo apt install ffmpeg python3-numpy python3-scipy python3-opencv python3-pil
python3 ~/.hermes/skills/creative/open-teaser/scripts/test_film.py     # must end with PASS
```

Any other agent that reads a `SKILL.md` and can run commands works too: put the folder where it looks for skills.

Then send it your footage:

> /open-teaser Make a teaser for our new perfume from these clips. Name: ..., out on 12 March. Dark and quiet at first, then fast. 30 seconds.

If it saves you an evening in an editing program, a star helps other people find it.

## Make a film by hand

Write a `film.json` beside your clips (see `references/film.md`), then:

```bash
python3 scripts/film.py prep film.json     # look at prep.jpg, add the product boxes, run again
python3 scripts/film.py list styles
python3 scripts/film.py plan film.json --model velocity --length 47     # writes cut.json; change it, add "cut": "cut.json" to film.json
python3 scripts/film.py stills film.json
python3 scripts/film.py final film.json
```

## The second engine: the composer

`scripts/build.py` makes 10 to 24 second teasers in 9:16 or 16:9 as HTML, rendered to MP4 with [HyperFrames](https://github.com/heygen-com/hyperframes). It is the one for wide films and for products that must stay hidden. It needs Node 22.19+ with `npx`; HyperFrames downloads a headless Chrome on first use (tested with HyperFrames CLI 0.10.56). To try a finished template:

```bash
cp -r templates/product-20s my-teaser
cd my-teaser
npx hyperframes render --quality draft -o out/draft.mp4
npx hyperframes render --quality draft --variables '{"brand":"KORU","word":"CALM","accent":"#3DD6FF"}' -o out/koru.mp4
python3 ../scripts/qa.py out/draft.mp4 --cuts 3.31,5.01,6.71,9.39,11.73,13.86,17.32
```

Swap the files in `assets/img/` and `assets/clip/` for your own product's pictures, keeping the same names.

## Files

```
SKILL.md                    the procedure and the rules
references/                 film (the film engine), cuts (cutting freely), brief, assets, concept, structure, design, motion, sound, QA
scripts/film.py             film engine: prep, list, show, plan, stills, draft, final
scripts/director.py         writes a shot list from a style, a length and a track
scripts/cuts.py             what a shot list can say: lights, moves, shots, joins, type, looks
scripts/test_film.py        its self-check, about three minutes
scripts/test_build.py       the composer's self-check, about a minute
scripts/build.py            composer: style + pack + copy + music -> HyperFrames project
docs/                       the pictures of this page
bank/                       edit styles, engine kit, music, sound effects, the film engine's 27 styles, 46 tracks and 7 typefaces
templates/product-20s/      a 20 s 9:16 teaser built from an asset pack (fictional speaker, music included)
templates/vertical-15s/     a 15 s 9:16 type-only teaser for when there are no pictures
templates/asset-builder/    renders a product pack in three.js for simple shapes
scripts/music.py            finds CC0 / CC BY music on Openverse and writes the credit
scripts/sfx.py              placeholder sound design from ffmpeg
scripts/qa.py               checks a rendered teaser and makes a contact sheet
```

## Notes

- The film engine's music is by Scott Buckley (CC BY 4.0). The credit line it prints must go in the caption. See `bank/film/CREDITS.md`.
- The template's music is "78 PULSE" by kjartan_abel (CC BY 4.0). Credit it when you publish a video that uses it. See `templates/product-20s/CREDITS.md`.
- The bottles in the example films are stock footage from Pexels; SERAC and VELLE are invented names. Music in the tour: "Origami" by Scott Buckley (www.scottbuckley.com.au), CC BY 4.0; its robot, can and scenes are drawn in code with [three.js](https://github.com/mrdoob/three.js). Music in the films: "Red", "Nightfall", "Effervescence", "Electric Dreams" and "Within Our Nature" by Scott Buckley (www.scottbuckley.com.au), CC BY 4.0.
- Use only brand assets you have the rights to. The skill never redraws a logo; without a logo file it sets the name in type.

## License

MIT for the skill. The bundled music and sound effects keep their own licences (see `CREDITS.md`).
