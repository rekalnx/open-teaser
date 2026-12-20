# Brief

Ask once, in one message. Short questions, numbered, so the person can answer "1 yes, 2 ..." on a phone.

## The questions

1. **Product** - name, and what it is in one line.
2. **The one trait** - the single thing people should feel (quieter, faster, lighter, warmer...). If they list five, ask which one.
3. **Mode** - is the product secret until launch (PRE-RELEASE) or already public (RELEASE)?
4. **Date or call to action** - launch date, "pre-order now", a URL, a handle.
5. **Logo** - an SVG or transparent PNG file. "None" means the name is set in type.
6. **Colours** - brand hex codes, or "take them from the logo/site" (then extract them: the `design-dna` skill if installed, or read the SVG fills).
7. **Assets** - product photos, renders, screenshots, footage. Say what you will do with them (macro crop, silhouette, UI fragment).
8. **Format** - 9:16 (Reels, TikTok, Shorts) or 16:9 (YouTube, web), and length. Default 9:16, 15 s.
9. **Copy language** - English, Bahasa Indonesia, other.
10. **Music** - a licensed track file, or synthetic placeholder sound.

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

- Mode PRE-RELEASE, 9:16, 15 s, the template's beat structure.
- Name set in type (Inter 700, letter-spaced caps), colours: ground `#07080A`, ink `#EDEDE8`, one accent picked from the product's world (and named in the note).
- Date: "Coming soon" instead of inventing a date. A partial date ("06.06") is shown exactly as given: never add a year. Ambiguous (DD.MM vs MM.DD) or past dates: keep as given, flag in the delivery note.
- Call to action: none unless given. Delete the template's `#end-cta` element rather than inventing one.
- Sound: `scripts/sfx.py` placeholders.
- Copy language: the language the person wrote to you in.

List every default you used in the delivery note, so the person knows what to replace.

## Never

- Invent a launch date, price, spec, quote or customer.
- Use another brand's logo, product photo, music or film frames.
- Put the person's personal data (phone, address) on screen unless they asked.
