# QA gates

Run `scripts/qa.py <video>` on the draft and on the final (it reads the cuts from the project's `build.json`; pass `--cuts` only for a hand-built teaser). Then look at the contact sheet frame by frame against the checklist (frames are about every 0.5 s; one may already show the next shot). Fix, re-render, re-check. Only `smooth`, `frame0` (9:16 only; INFO for 16:9) and `end hold` FAIL; every WARN still needs a reason before delivery.

## Measured by qa.py

| Gate | Pass |
|---|---|
| length | 8-45 s (teasers 10-30) |
| size | short side >= 1080 px |
| smooth | 60 fps; anything below FAILs |
| frame 0 | 9:16: a visible subject or word (detail contrast >= 30 above the median; an empty gradient scores ~12); black or an empty gradient fails |
| end card | last cut at 85-95% of the length |
| end hold | >= 2.0 s after the last cut |
| end still | the last >= 1.5 s frozen (landed end card does not move) |
| loudness | -16 to -9 LUFS integrated |
| peak | <= -1 dBFS |
| drop | >= 6 dB quieter (or silent) in the 0.35 s before the end card |
| cut check | every `--cuts` time shows a picture change (catches typos) |
| imagery | WARN below 3% of a typical frame lit: small graphics on black. Brand teasers measured 3.8-100%, icon-on-black builds 1.3-1.6%, `product-20s` 20.6%. Low is fine only for a deliberately dark film (one brand teaser sat at 3.8%) |

## Looked at on the contact sheet

- [ ] Frame 0 already carries the hook (9:16) and would work as a thumbnail.
- [ ] One idea, readable without sound. Could you say the concept in one line from the frames alone?
- [ ] PRE-RELEASE: the whole product is never visible before the end card.
- [ ] RELEASE: everything that claims to be the product is the real product.
- [ ] Max 5 words per screen (9:16) / 8 (16:9). No sentence on screen longer than the hook.
- [ ] One accent colour; it marks meaning. The accent matches the product's own light or finish (a glow that does not match the clip's light reads as fake).
- [ ] At least three shot scales (macro, medium, wide); macros fill the frame; no shot is a small object floating on black.
- [ ] The trait shows in the grade (warm reads warm, not blue-grey), and the hero still matches the real product colour.
- [ ] The silhouette shows an outline (not a black frame); the reveal line does not touch the product.
- [ ] Every plate covers the frame through its whole move (no edge or corner shows on a spin or pull-back).
- [ ] All text inside the safe zone; nothing under the app UI band.
- [ ] No text crossed by lines or covered by art.
- [ ] Every shot enters moving and settles; no element pops in late or jumps at a cut.
- [ ] Pictures do not breathe or pulse; landed titles are still. Flat type cards drift slowly, by design.
- [ ] End card: name, date or CTA, nothing else; arrives on a cut, not a fade.
- [ ] Logo is the brand's file, or the name is set in type (never a redrawn logo).
- [ ] No invented date, price, spec or claim.

## Before sending

- Final render with `--fps 60 --crf 20` (not draft). For Telegram (bots send at most 50 MB): `--crf 20` gave 28-41 MB for 20 s of 1080x1920 picture-heavy film, `--crf 23` ~13 MB; the default came out at 62 MB.
- `npx hyperframes preview --stop` if a preview ran.
- The reply: file, length, aspect, the concept in one line, the placeholders still in it. In a chat app send it as a document (Hermes on Telegram: last line `[[as_document]]`).
