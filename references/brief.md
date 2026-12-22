# Brief

Ask once, in one message. Short questions, numbered, so the person can answer "1 yes, 2 ..." on a phone.

## The questions

1. **Product** - name, and what it is in one line.
2. **The one trait** - the single thing people should feel (quieter, faster, lighter, warmer...). If they list five, ask which one.
3. **Mode** - is the product secret until launch (PRE-RELEASE) or already public (RELEASE)?
4. **Date or call to action** - launch date, "pre-order now", a URL, a handle.
5. **Logo** - an SVG or transparent PNG file. "None" means the name is set in type.
6. **Colours** - brand hex codes, or "take them from the logo/site" (then extract them: the `design-dna` skill if installed, or read the SVG fills).
7. **Pictures** - the most important answer. Ask them to send pictures as files, not as chat photos (those arrive compressed). Ask for: one photo of the whole product, two close-ups of the material, one from another angle (from above for round things), one dark one with only the edges lit, a 3-6 s clip of something moving, and the logo. Anything is better than nothing (`assets.md`).
8. **Format** - 9:16 (Reels, TikTok, Shorts) or 16:9 (YouTube, web), and length. Default 9:16; 30 s with the film engine, 20 s with the composer.
9. **Copy language** - English, Bahasa Indonesia, other.
10. **Music** - a track they have the rights to, or "find one" (CC0 / CC BY from Openverse, credited), or the template's own track.

## Modes

| | PRE-RELEASE | RELEASE |
|---|---|---|
| Goal | curiosity, a date to remember | desire, an action now |
| Product on screen | never whole: fragments, silhouette, light, outline | yes, from real assets only |
| Words | hook line + 1-3 single words + name + date | hook + 1 benefit word per shot + name + CTA |
| Information | name/date mostly in the last quarter | benefits through the film, whole product ~85%, price/CTA last |
| Measured examples | 5/5 pre-release teasers hid the product | release films showed it in context |

RELEASE with no product assets is not possible honestly: say so and offer PRE-RELEASE (a teaser can hide what you do not have).

## Defaults when nobody answers

- Mode: with product photos and a date, RELEASE (the whole product shown once, late). PRE-RELEASE only when the person says the product is secret.
- With pictures or video of the real product: the film engine (`scripts/film.py`, 9:16, 30 s). For 16:9, or a product that must stay hidden: the composer (`scripts/build.py`, 20 s). Without pictures: the fallback ladder in `assets.md`; the last rung is `templates/vertical-15s` (PRE-RELEASE, 15 s, type and shapes only).
- Name set in type (Inter 700, letter-spaced caps), colours: ground `#07080A`, ink `#EDEDE8`, one accent picked from the product's world (and named in the note).
- Date: "Coming soon" instead of inventing a date. A partial date ("06.06") is shown exactly as given: never add a year. Ambiguous (DD.MM vs MM.DD) or past dates: keep as given, flag in the delivery note.
- Call to action: none unless given. Delete the template's `#end-cta` element rather than inventing one.
- Sound: a CC0 / CC BY track (`scripts/music.py`) or the template's track, plus HyperFrames' bundled sound effects; `scripts/sfx.py` only when neither is reachable.
- Copy language: the language the person wrote to you in. Write it as a native ad line, not a translation: short, concrete, 2-4 words for the hook, one word for the material (it may be longer than in English: the template shrinks it to fit).

List every default you used in the delivery note, so the person knows what to replace.

## Never

- Invent a launch date, price, spec, quote or customer.
- Use another brand's logo, product photo, music or film frames.
- Put the person's personal data (phone, address) on screen unless they asked.
