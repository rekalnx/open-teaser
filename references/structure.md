# Structure and beat sheets

Shape: **hook (mystery) -> build -> reveal -> end card**. Measured on 10 brand teasers:

- Logo or wordmark at 85-95% of the length (8/10). Date or URL at 49-93%, mostly in the last quarter.
- End card held, then the film ends (often to black in 16:9).
- Pre-release teasers: 12-39 s (two invitation teasers ~13 s, three ~30-39 s). Release films: 30-48 s.
- Release films too kept the whole product back: it appeared whole only at 84-85% in 3 of 5; before that, details, silhouettes or a story.
- 9:16 rules (HyperFrames vertical guide, not measured here: all 10 measured films were horizontal): frame 0 is the thumbnail and the hook, never black; a new beat every 2-4 s; shots 1-2 s.

## Any length, 9:16 PRE-RELEASE (percent of length)

| Beat | Share | Rule |
|---|---|---|
| Hook | 0-20% (24% at 15 s) | analogue visible at frame 0, first word at frame 0; hook line holds 0.5 s + 0.3 s/word once complete |
| Build | 24-60% (15 s) to 20-64% (20-30 s) | fragments of 1.8-2.5 s each; one word each; vary each entry |
| Reveal | to 85-87% | hero move 2.2-2.5 s from the reveal's cut; quiet line; sound gap 0.3-0.5 s before the end card |
| End card | 85-87% to 100% | hard cut; hold >= 2 s |

Worked out: 15 s -> sheet A. 20 s -> hook 0-4.0, build 4.0-12.8 (4 x 2.2 s), reveal 12.8-17.4, end card 17.4-20 (cuts `4.0,6.2,8.4,10.6,12.8,17.4`). 30 s -> hook 0-5.0, build 5.0-19.0 (6 x ~2.3 s, or 5 + a 2 s pause shot), reveal 19.0-25.8, end card 25.8-30.

The template has three build words (`word1-3`); for more fragments, add a variable, a section and a word element per fragment.

Seconds below are for the stated length.

## A. 9:16, 15 s, PRE-RELEASE (the template)

| Beat | Time | On screen | Words | Motion | Sound |
|---|---|---|---|---|---|
| Hook | 0-3.6 | analogue already visible at frame 0; it starts its one motion | hook line, <=5 words, word by word from 0.3 s | ring draws linear 1.6 s; words pop 0.27 s apart; complete line holds 0.5 s + 0.3 s/word; erase right-to-left 0.07 s/word; exit `power4.in` 0.6 s into the cut | bed fades in |
| Build 1 | 3.6-5.4 | fragment 1 | one word | enter scale 1.6->1 `power4.out` 1.0 s; exit `power3.in` 0.45 s into cut | whoosh 0.3 s before cut, hit on 3.6 |
| Build 2 | 5.4-7.2 | fragment 2 | one word | same pattern, different exit direction | whoosh |
| Build 3 | 7.2-9.0 | fragment 3 | one word, accent | same + light sweep | whoosh |
| Reveal | 9.0-12.8 | the analogue, pulled back from inside it to whole | quiet line (e.g. "Coming soon") fades in late | hero pull-back `power3.inOut` 2.2 s from 9.0; quiet line linear 0.6 s from 11.3 | riser 9.0-11.2 across the pull-back; bed fades out 12.05-12.4; silence 12.4-12.8 |
| End card | 12.8-15 | wordmark/logo, date, CTA | name + date + CTA | hard cut, then dead still | hit on 12.8 |

Cuts for `qa.py`: `3.6,5.4,7.2,9.0,12.8`.

## B. 16:9, 20 s, PRE-RELEASE (16:9 only: it may open near-black; 9:16 uses the percent table above)

| Beat | Time | Notes |
|---|---|---|
| Open | 0-1.0 | near-black with the first sound, or the analogue small in the frame (16:9 only: 9:16 never opens black) |
| Hook | 1.0-5.0 | the analogue and its motion; one line of <=8 words |
| Build | 5.0-13.0 | 3-4 fragments of 2-2.7 s; one slow continuous camera drift (linear) can run under all of them |
| Reveal | 13.0-17.2 | hero move `power3.inOut` 2.2-2.5 s ending ~0.5 s before the end card; turn of the analogue |
| End card | 17.4-20 | hard cut at 87%; name + date; hold >= 2.4 s; optional cut to black for the last 0.3 s |

## C. 16:9, 30 s, PRE-RELEASE

As B, with a tension beat: Build 5-18 (5 fragments), **Pause** 18-20 (sound thins out to near-silence, one slow shot), Reveal 20-25.8, End card 26-30 (87%).

## D. RELEASE film, 20-30 s (either aspect)

| Beat | Share of length | Notes |
|---|---|---|
| Hook | 0-12% | the product's result, a situation, or a striking detail crop; no logo |
| Proof | 12-80% | 2-4 shots, one benefit each told through a situation or a real detail (real UI, real product parts), one word or short phrase each |
| Hero | 80-88% | the real product whole for the first time, one hero move (measured: whole product at 84-85%) |
| Name + CTA | 88-100% | name/logo by hard cut, then price or date or "available now" + where; hold >= 2 s |

## E. 9:16, 20 s, product teaser from pictures (`templates/product-20s`)

Cut to its music's beats (104 bpm: 0.01, 0.55, 1.05, 1.56, 2.13, 2.71, 3.31, 3.88, 4.45, 5.01, 5.58, 6.17, 6.71, 7.21, 7.72, 8.29, 8.86, 9.39, 9.97, 10.56, 11.15, 11.73, 12.31, 12.80, 13.29, 13.86, 14.43, 15.02, 15.59, 16.16, 16.75, 17.32, 17.89, 18.48, 18.95, 19.43). With another track, keep the shape and move every cut to the nearest beat of the new track.

| Beat | Time | Scale | On screen | Words | Sound |
|---|---|---|---|---|---|
| Hook | 0-3.31 | macro | texture fills the frame, light sweep | hook line from frame 0, 0.27 s apart | music in |
| Build 1 | 3.31-5.01 | macro | machined detail spins, focus pulls in | none | whoosh-fast 0.15 s before the cut |
| Build 2 | 5.01-6.71 | type | one word filled with the material | one word | whoosh-fast |
| Build 3 | 6.71-9.39 | macro, moving | clip: the product's light comes on, glow follows | none | impact-subdrop when the light peaks |
| Build 4 | 9.39-11.73 | medium | top view turns and settles | none | riser-sweep starts 11.5, peaks on the reveal (13.86) |
| Conceal | 11.73-13.86 | wide, dark | silhouette, rim light only | none | |
| Reveal | 13.86-17.32 | wide | the light comes up, hero pull-back 2.2 s | tag line from 15.02 | music ends 17.0 (the drop) |
| End card | 17.32-20 | | wordmark, accent ring, date | name + date | impact-subdrop on the cut |

Cuts for `qa.py`: `3.31,5.01,6.71,9.39,11.73,13.86,17.32`. The end card lands at 87% and holds 2.68 s.

## Timing rules

- A line the viewer must read holds about 0.5 s + 0.3 s per word (HyperFrames); the last line >= 2 s.
- Deliberate rapid lists (labels swapped every 0.40 s, measured) are a texture, not reading: only for words the viewer does not need to read individually.
- Leave 0.3-0.75 s of hold before the payoff; the payoff plays at normal speed.
- A held end state must land before its clip ends: a clip shows over `[start, start + duration)`. An exit that accelerates into the cut may run up to the cut, because its end state is never meant to be seen.
