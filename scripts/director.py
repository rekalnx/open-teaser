"""The director: from a style, a length, a track and what the pack holds, it writes a shot list (see cuts.py). Same seed, same cut.

It works the way the measured brand films do: hold back in the dark, open on the music's lift, take turns between near and far,
quicken towards three quarters, then one long shot for the name. The result is plain JSON for the agent to change at will.
"""
import json
import math
import random

clip = lambda x, a, b: max(a, min(b, x))
r3 = lambda x: round(float(x), 3)


def track_for(sp, st, tracks, L, r):
    """the style's own tracks first, then any that carries this length"""
    mu = sp.get("music", "auto")
    if isinstance(mu, dict):
        return dict(id=None, bpm=mu.get("bpm", 0), before=mu.get("lift", 30), after=1e3)
    if mu != "auto":
        t = next((t for t in tracks if t["id"] == mu), None)
        return t or dict(id=mu, bpm=0, before=30, after=1e3)        # an unknown name is reported where the music is read
    want = st.get("lift", .33) * L
    ok = lambda t: t["after"] + 1 >= L - min(want, t["before"]) and t["before"] >= min(want, 12) - .6 and not t.get("fixed")
    own = [t for t in tracks if t["id"] in st["music"]]
    good = [t for t in own if ok(t)] or [t for t in tracks if ok(t)] or [t for t in own if t["before"] >= 20] or own         # none is long enough: the style's own music, which the mix makes longer
    return r.choice(good)


ENTER = {"stamp": (.13, 0), "count": (.20, 0), "halves": (.56, 0), "type": (.02, .06), "wipe": (.57, 0), "rise": (.45, .027), "settle": (.48, .035), "track": (.50, .02), "label": (.45, 0),
         "tall": (.70, .044), "gleam": (1.95, 0), "between": (.9, 0), "pour": (1.45, 0), "dots": (1.1, 0), "tag": (.87, 0), "echo": (.85, 0), "roll": (1.01, .068), "lines": (.75, .007), "read": (.5, .043),
         "block": (.33, .009), "swap": (.62, 0), "marquee": (.65, 0), "circle": (1.1, 0)}      # seconds until a word is whole: fixed, and per letter (measured)


def reading(style, text, start=.06):
    """the shortest shot in which a word comes in, stands whole for half a second and leaves before the cut"""
    a, n = ENTER.get(style, (.75, 0))
    return start + a + n * len(text) + .5 + .27


def pictures(shot):
    """every picture in a shot, for counting: ("whole",) for a view of the whole product, ("tex", clip, place) for a material"""
    k = shot.get("shot", "product")
    if k == "shadow":
        return
    if k in ("worlds", "callouts", "loupe", "compare", "lineup", "plinth", "float") or k in ("product", "stage") and max(shot.get("size", [700])) <= 900:
        yield ("whole",)
    if k in ("compare", "lineup"):          # the same view twice, or a row of it: one picture
        return
    if k == "material":
        yield ("tex", shot.get("clip", 0), str(shot.get("at", "")))
    if k == "worlds":           # two worlds in a row made of the same picture are one
        seen = [p for x in shot.get("parts", []) for p in pictures(x)]
        yield from (p for i, p in enumerate(seen) if i == 0 or p != seen[i - 1])
        return
    for x in [*shot.get("parts", []), *[shot[y] for y in ("base", "picture", "fill") if isinstance(shot.get(y), dict)]]:
        yield from pictures(x)


class Cut:
    def __init__(self, sp, st, r, products, textures, air, outlines, grid, facts=None):
        self.sp, self.st, self.r, self.np, self.nt, self.air, self.lines, self.g = sp, st, r, products, textures, air, outlines, grid
        self.shots, self.seen, self.n, self.flow = [], {}, {}, r.choice([1, -1])
        self.f = (facts or {}).get("product") or [dict(src=str(i), wide=False, black=False, dim=[], px=900., tall=1., stand=False, held=False, mask=outlines) for i in range(products)]
        self.t = (facts or {}).get("texture") or [dict(src=str(i), zoom=1., enlarged=1., focus=[.5, .5]) for i in range(textures)]
        self.cap = max(3, round(float(sp["length"]) / 15))       # how often one picture may come back: three times, a little more in a long film
        self.near, self.long = 0, clip(2.5 * st.get("pace", [2.4, 1.3])[1], 2.2, 4.)         # close views in a row; the longest hold
        self.used, self.ways = {}, set()
        self.free = [i for i, f in enumerate(self.f) if f["mask"] and not f["stand"]]        # the clips a coloured ground can carry, in the order "stage" counts them
        lead = next((i for i, f in enumerate(self.f) if f["mask"]), 0)
        self.names = (facts or {}).get("names") or {"lead": lead, "wide": lead, "near": max(range(len(self.f)), key=lambda i: self.f[i]["tall"])}
        self.later = next((i for i, f in enumerate(self.f) if f.get("after")), None)          # a clip that shows the product afterwards: lit, open, poured

    def which(self, clip):
        return self.names.get(clip, clip) if isinstance(clip, str) else clip % len(self.f)

    def fitted(self, s, before):
        """a product wider than the frame: its set cannot show it whole, so whole views stand on a coloured ground; close ones stay in the footage"""
        for k in ("parts", "base", "picture", "fill"):
            if k in s:
                s = {**s, k: [self.fitted(x, before) for x in s[k]] if k == "parts" else self.fitted(s[k], before)}
        if before and s.get("shot") == "material" and s["clip"] < self.nt and self.t[s["clip"]].get("after"):       # not yet
            other = next((i for i, x in enumerate(self.t) if not x.get("after")), None)
            s = {k: v for k, v in s.items() if k != "at"} | {"clip": other} if other is not None else {**self.macro(2., True), **{k: s[k] for k in ("type", "in", "center") if k in s}}
        if s.get("shot") != "product":
            return s
        happens, i = s.get("happens"), self.which(s.get("clip", 0))
        if happens:            # what happens is in this clip and in this light, however dark it is
            s = {k: v for k, v in s.items() if k != "happens"}
        else:
            s, i = self.shown(s, i, before)
        if self.f[i]["held"] and s.get("light") in ("whisper", "silhouette", "eclipse"):       # they draw the outline, and that one runs across fingers
            s = {**s, "light": ["strip", "moon"][self.turn("held", 2)]}
        if happens or not self.f[i]["wide"] or i not in self.free or (max(s["size"]) > 1200 and s.get("move") != "pull"):
            return s
        s = {k: v for k, v in s.items() if k not in ("dust", "sway", "from")}
        return {**s, "shot": "stage", "size": [min(v, 900) for v in s["size"]], "clip": i, "ground": "ink" if before else self.fresh("wide ground", [g for g in self.st.get("grounds", []) if g not in ("ink", "night")] + ["stone"])}

    def shown(self, s, i, before):
        """the shot on a clip that can be seen at this point of the film, in a light that shows it"""
        now = [k for k, f in enumerate(self.f) if not f.get("after")]
        if before and i not in now and now:
            i = now[self.turn("not yet", len(now))]
            s = {**s, "clip": i}
        light = [k for k, f in enumerate(self.f) if not f["black"]]
        light = [k for k in light if k in now] or light if before else light
        if self.f[i]["black"] and light:            # before the lift as well: its rim alone is a black picture with a thread in it
            i = light[self.turn("light", len(light))]
            s = {**s, "clip": i, **({"at": self.seen_points(i, [("top", "shoulder"), ("left", "heart"), ("base", "low")])[0]} if s.get("at") and max(s["size"]) > 1200 else {})}
        if before and self.f[i].get("own", 1) < .012 and not self.f[i]["held"]:          # a black product in a light room shows as a shape before a glowing wall
            s = {**s, "light": ["silhouette", "eclipse"][self.turn("ink", 2)]}
        elif before and self.f[i].get("own", 1) < .05 and s.get("light") == "whisper":      # and a dark one needs a lamp that tells more
            s = {**s, "light": "glimpse"}
        return s, i

    def seen_points(self, clip, ways):
        """close-ups that show something: a flat black product has it at its corners only"""
        dim = self.f[self.which(clip)]["dim"]
        ok = [w for w in ways if not any(p in dim for p in ([w] if isinstance(w, str) else w))] if self.f[self.which(clip)].get("own", 1) >= .012 else []
        return ok or ([(.94, .08), (.06, .92)] if isinstance(ways[0], str) else [((.94, .06), (.62, .05)), ((.06, .94), (.07, .60)), ((.94, .94), (.93, .62))])

    def fresh(self, key, pool):
        """something from the pool that was not used the last few times"""
        last = self.seen.setdefault(key, [])
        c = [x for x in pool if x not in last[-min(4, len(set(pool)) - 1):]] if len(set(pool)) > 1 else pool
        last.append(self.r.choice(c))
        return last[-1]

    def turn(self, key, n):
        """0, 1, 2 ... round and round; where it starts is the seed's choice"""
        self.n[key] = self.n.get(key, -1 if key in ("before", "camera") else self.r.randrange(max(1, n)) - 1) + 1
        return self.n[key] % max(1, n)

    def camera(self, dur, slide):
        """movement carries over the cut: one shot leaves gathering speed, the next lands from the same side"""
        k = self.turn("camera", 2)
        if k == 0:
            m = self.fresh("land", [x for x in self.st["moves"] if x in ("settle", "swing", "drift", "brake")] or ["settle"])
        else:
            self.flow = -self.flow          # turned here, so the shot that leaves and the one that lands after it go the same way
            m = self.fresh("leave", [x for x in self.st["moves"] if x in ("rush", "surge", "steady", "drift", "lean", "late")] or ["drift"])
        sp = self.st.get("speeds", ["normal"])
        v = "ramp-down" if k == 0 and "ramp-down" in sp else "ramp-up" if k and "ramp-up" in sp and dur > 1 else self.r.choice([x for x in sp if x[:4] != "ramp"] or ["normal"])
        return dict(move=m, speed=v, slide=int(self.flow * slide), **({"sway": self.st["sway"]} if self.st.get("sway") else {}))

    def light(self, before):
        return dict(light=self.fresh("dark" if before else "bright", self.st["dark" if before else "bright"]), side=self.r.choice(["left", "right"]))

    # --- the kinds of shot
    def macro(self, dur, before=False):
        clip = "near" if self.np > 2 and self.r.random() < .5 else self.turn("near", self.np)
        ways = lambda c: [w for w in self.seen_points(c, [("top", "shoulder"), ("shoulder", "corner"), ("left", "heart"), ("corner", "right"), ("low", "heart"), ("base", "low")]) if (self.which(c), w) not in self.ways]
        clip = next((c for c in [clip, *range(self.np)] if ways(c)), None)
        if clip is None:                    # every detail of every clip was on screen: start again
            self.ways, clip = set(), self.turn("near", self.np)
        a, b = self.fresh("way", ways(clip))
        self.ways.add((self.which(clip), (a, b)))
        T = self.r.randint(1420, 1680)
        if not before:          # in full light: long enough to look at, no larger than its pixels carry; in a flash, right up to it
            T = int(max(1250, min(T, 2.2 * self.f[self.which(clip)]["px"]))) if dur > 1.1 else self.r.randint(1500, 1900)
        c = self.camera(dur, 0)
        c.pop("slide")
        return dict(shot="product", clip=clip, size=[T, int(T * self.r.choice([.90, .93, 1.07]))],
                    at=[a, b], y=960, **c, **{"from": r3(self.r.uniform(0, 3))}, **{**self.light(before), **({} if isinstance(a, str) else {"side": "left" if a[0] > .5 else "right"})})      # a corner: the lamp starts on its side

    def close(self, dur, before=False):
        T, clip = self.r.randint(920, 1090), self.turn("mid", self.np)
        if self.f[clip]["wide"]:            # any smaller and it is the whole product again
            T = self.r.randint(1220, 1340)
        return dict(shot="product", clip=clip, size=[T, int(T * self.r.choice([.90, 1.08]))], at=self.fresh("mid at", self.seen_points(clip, ["shoulder", "heart", "top", "low"])),
                    **self.camera(dur, 110), **{"from": r3(self.r.uniform(0, 3))}, **self.light(before))

    def left(self, what):
        """may this picture come once more?"""
        return self.used.get(what, 0) < self.cap

    def whole(self, dur, before=False):
        if not before and not self.left("whole"):
            return self.close(dur) if self.r.random() < .5 else self.macro(dur)
        T = self.r.randint(600, 740)
        return dict(shot="product", clip=self.turn("far", self.np), size=[T, int(T * self.r.choice([.90, 1.09]))], y=self.r.choice([980, 1040]), dust=self.st.get("dust", 0),
                    **self.camera(dur, 130), **{"from": r3(self.r.uniform(0, 3))}, **self.light(before))

    def wide(self, dur, before=False):
        if not before and not self.left("whole"):
            return self.close(dur)
        T = self.r.randint(460, 540)
        return dict(shot="product", clip="wide", size=[int(T * 1.12), T], y=1080, dust=self.st.get("dust", 0), **self.camera(dur, 60), **self.light(before))

    def place(self, i):
        """a material that comes back shows another part of itself, or, without the pixels for that, another second. None: it has been seen enough"""
        n, x = self.used.get(("tex", i), 0), self.t[i]
        room = 2.5 / x["enlarged"]
        if n >= (self.cap if room >= 1.45 else 2):
            return None
        self.used["tex", i] = n + 1
        if n == 0 or room < 1.45:
            return dict(zoom=None, **{"from": 0. if n == 0 else 3.})
        d = .26 if x["zoom"] <= 1.3 else .10 / x["zoom"]        # a crop chosen by hand hides something: stay near it
        (dx, dy), (ex, ey) = [((-d, -d), (d * .4, -d * .2)), ((d, d), (-d * .3, d * .4)), ((d, -d), (d * .2, d * .5)), ((-d, d), (-d * .5, -d * .3))][(n + self.n.setdefault("corner", self.r.randrange(4))) % 4]
        fx, fy = x["focus"]
        z = self.r.uniform(1.45, min(room, 1.9))
        return dict(zoom=[r3(z), r3(z * .92)], at=[[r3(clip(fx + dx, 0, 1)), r3(clip(fy + dy, 0, 1))], [r3(clip(fx + ex, 0, 1)), r3(clip(fy + ey, 0, 1))]], **{"from": r3(1.7 * n)})

    def mat(self, dur, before=False, i=None):
        z = self.r.uniform(1.05, 1.5)
        c = self.camera(dur, 0)
        own = i is None
        i = self.turn("mat", max(self.nt, 2)) if own else i
        if i >= self.nt:            # no such material: a detail of the product stands in, one that shows something
            return self.macro(dur, before)
        spot = self.place(i) if i < self.nt else {}
        if spot is None and own:
            i = next((k for k in range(self.nt) if (spot := self.place(k)) is not None), None)
            if i is None:
                return self.close(dur, before) if self.r.random() < .4 else self.macro(dur, before)
        d = dict(shot="material", clip=i, zoom=[r3(z), r3(z * self.r.choice([.88, 1.14]))], move=c["move"], speed=c["speed"], side=self.r.choice(["left", "right"]))
        d.update({k: v for k, v in (spot or {}).items() if v})
        if not own and "at" in d:           # chosen for its word: the camera ends on what the word names
            d["at"] = [d["at"][1], [r3(v) for v in self.t[i]["focus"]]]
        if i < self.nt and self.t[i].get("moment") is not None and self.used.get(("tex", i)) == 1:
            d.update(self.timed(self.t[i], dur, .5))
        if before:
            d["level"] = "low"
        elif self.r.random() < .5:
            d["light"] = self.fresh("mat light", [x for x in self.st["bright"] if x in ("leaves", "water", "window", "blinds", "sun", "clean", "dusk", "gels", "palms", "arches", "curtain", "rays", "horizon", "prism", "fan")] or ["sun"])
        return d

    def more(self):
        """is there a material left that has not been seen enough?"""
        return any(self.used.get(("tex", i), 0) < (self.cap if 2.5 / x["enlarged"] >= 1.45 else 2) for i, x in enumerate(self.t))

    def breath(self):
        n = self.used["air"] = self.used.get("air", 0) + 1
        z = self.r.uniform(1.1, 1.5)
        return dict(shot="air", zoom=[r3(z), r3(z * 1.12)], light=self.fresh("air light", ["sun", "clean", "dusk"]), side=self.r.choice(["left", "right"]), **{"from": r3(2.2 * n)})

    def next(self, k, dur):
        """the next picture of the run, or None: nothing new is left, so the shot before it stays longer. Two close views of the product in a row are enough"""
        last = self.shots[-1]
        air = self.air and self.used.get("air", 0) < 2 and last["shot"] != "air"
        if k == "mat" and not self.more():
            k = "air" if air else "macro"
        if k in ("whole", "wide") and not self.left("whole"):
            k = "close"
        if k in ("macro", "close") and self.near >= 2:
            k = "mat" if self.more() else "air" if air else "wide" if self.left("whole") else None
            if k is None and self.now - last["t"] + dur > self.long:         # held long enough: two details side by side, or one more
                k = "macro" if dur < 1.1 or last["shot"] == "split" else "split"
        if k is None:
            return None, ""
        self.near = self.near + 1 if k in ("macro", "close") else 0
        if k == "split":
            return self.special(k, dur), k
        return self.breath() if k == "air" else getattr(self, k)(dur), {"macro": "near", "close": "nearer", "whole": "the whole", "wide": "far", "mat": "material", "air": "air"}[k]

    def timed(self, x, dur, share):
        """the clip second at which the shot must start for its moment to fall after this share of the shot; never so late that the clip runs out, for then it plays backwards"""
        slow = x["moment"] < share * dur * .8          # so early in the clip that at normal speed it would be over long before
        return {"speed": "slow" if slow else "normal", "from": r3(max(0, min(x["moment"] - share * dur * (.5 if slow else .9), x.get("long", 8.) - dur * (.5 if slow else .9))))}

    def event(self, dur, share=.72):
        """the clip in which something happens, timed so that it happens just before the cut (share 1 is the cut itself)"""
        i = next((i for i, x in enumerate(self.t) if x.get("moment") is not None), None)
        if i is not None:
            d = {**self.mat(dur, True, i), **self.timed(self.t[i], dur, share), "move": "drift", "zoom": [1.02, 1.12]}
            return {k: v for k, v in d.items() if k != "at"}
        i = next(i for i, x in enumerate(self.f) if x.get("moment") is not None)
        size, at, y = ([1240, 1320], "heart", 960) if self.f[i]["wide"] else ([1000, 1080], "top", 900)         # what happens is in the footage: no cut-out on a ground
        return dict(shot="product", clip=i, happens=True, size=size, at=at, y=y, move="drift", **{**self.timed(self.f[i], dur, share), **self.light(True)})

    def stage(self, dur, ground=None):
        T = self.r.randint(700, 860)
        c = self.camera(dur, 150)
        c.pop("sway", None)
        return dict(shot="stage", clip="lead", size=[T, int(T * self.r.choice([.92, 1.08]))], ground=ground or self.fresh("ground", self.st.get("grounds", ["bone", "stone"])),
                    light=self.fresh("stage light", self.st.get("stage_light", ["clean", "sun", "window"])), side=self.r.choice(["left", "right"]), **c)

    def special(self, kind, dur, before=False):
        """a shot made of shots"""
        g = {"ground": self.st.get("grounds", ["ink"])[0]}
        if kind == "split":
            return dict(shot="split", way=self.fresh("split", ["rows", "columns"]), parts=[self.macro(dur), self.mat(dur)][::self.r.choice([1, -1])], **g)
        if kind == "grid":
            return dict(shot="grid", step=r3(max(.14, min(self.g / 2, dur / 7))), parts=[self.macro(dur), self.mat(dur), self.whole(dur), self.macro(dur)], **g)
        if kind == "reel":
            return dict(shot="reel", parts=[self.mat(dur), self.macro(dur), self.whole(dur)], **g)
        if kind == "inset":
            return dict(shot="inset", parts=[self.mat(dur), self.close(dur)])
        if kind == "panels":
            return dict(shot="panels", step=r3(max(.24, dur / 5)), base=self.macro(dur, before), parts=[self.mat(dur, before), self.macro(dur, before), self.mat(dur, before)])
        wall = lambda: {"ground": self.fresh("ground", self.st.get("grounds", ["bone", "stone"]))}
        if kind == "arch":
            return dict(shot="arch", form=self.fresh("form", ["arch", "pill", "circle"]), picture=self.mat(dur), **wall())
        if kind == "slot":
            return dict(shot="slot", way=self.fresh("slot", ["rows", "columns"]), open=r3(clip(.35 * dur, .5, .9)), picture=self.close(dur), **wall())
        if kind == "collage":
            return dict(shot="collage", step=r3(clip(self.g / 2, .2, dur / 6)), parts=[self.mat(dur), self.macro(dur), self.mat(dur), self.whole(dur)], **g)
        if kind == "contact":
            return dict(shot="contact", parts=[self.whole(dur), self.mat(dur), self.macro(dur)], ground="paper")
        i = "lead" if self.later is None else self.later
        x = self.f[self.which(i)]
        if kind in ("loupe", "compare") and self.left("whole") and not (x["wide"] or x["black"]):
            if kind == "loupe":
                return dict(shot="loupe", clip=i, **self.light(False))
            p = dict(shot="product", clip=i, size=[800, 760], y=1000, move="drift")
            return dict(shot="compare", way=self.fresh("compare", ["columns", "rows"]), parts=[{**p, "light": "moon"}, {**p, **self.light(False)}])
        if kind in ("lineup", "plinth", "float") and self.left("whole") and self.free:
            k = self.which(i)
            s = dict(shot=kind, clip=k if k in self.free else self.free[self.turn("cut out", len(self.free))], light=self.fresh("stage light", self.st.get("stage_light", ["clean", "sun", "window"])), side=self.r.choice(["left", "right"]), **wall())
            return {**s, "step": r3(self.g)} if kind == "lineup" else s
        return self.stage(dur) if self.left("whole") else self.special("split", dur)

    def rooms(self, room):
        """the same framing of the product in every set it was filmed in, a beat or less each: it stands still and its world jumps. Then a hold.
        Only with three sets or more, and once: with two it is a stutter"""
        d = self.g / 2 if self.g / 2 >= .45 else self.g
        sets = list({f["src"]: i for i, f in reversed(list(enumerate(self.f))) if not (f["black"] or f["wide"] or "shoulder" in f["dim"])}.values())[::-1]
        k = self.r.randrange(max(1, len(sets)))
        sets = (sets[k:] + sets[:k])[:6]
        if len(sets) < 3 or len(sets) * d + 2 * self.g > room:
            return []
        same = dict(at="shoulder", y=1000, slide=int(self.flow * 130), **self.light(False))
        return [(d, dict(shot="product", clip=i, size=[1000, 1060], move=["rush", "settle"][n % 2], speed="normal", **{"from": .5}, **same)) for n, i in enumerate(sets)]

    def add(self, t, shot, why, glue=None, dur=9., before=False):
        """glue: None picks a transition by the style's weights; short shots and neighbours of a transition stay plain"""
        shot = self.fitted(shot, before)
        self.used["whole"] = self.used.get("whole", 0) + sum(x[0] == "whole" for x in pictures(shot))
        if glue is None:
            w = self.st.get("cuts", {})
            prev = self.shots[-1].get("in") if self.shots else None
            glue = "cut" if dur < 1.1 or prev or not w else self.r.choices(list(w), list(w.values()))[0]
        self.shots.append({"t": r3(t), **shot, **({"in": glue} if glue != "cut" and self.shots else {}), "note": why})


# --- tempo: how shot lengths follow each other. Measured brand films do not cut evenly fast: they burst, then hold.
TEMPO = {
    "climb": ([1.3, 1.1, 1., .85, .75, .6, .6, .5, .5], "every shot a little shorter than the last"),
    "burst": ([.5, .5, .5, .5, 2.2], "four quick shots, then one long one"),
    "breathe": ([1.7, .6, .7, 1.5, .6, .6], "long, short, short, like a breath"),
    "halving": ([1.9, .95, .5, .5], "each shot half the one before, then the pattern starts again"),
    "stairs": ([1.4, 1.4, .9, .9, .5, .5, .5, .5], "pairs that step down, ending in a run"),
    "gallop": ([.55, .55, 1.3], "short, short, long"),
    "steady": ([1.], "even lengths, for quiet films"),
}


def slots(r, room, grid, pace, tempo, turn=0):
    """shot lengths on the beat that fill `room` seconds in the given tempo"""
    p = TEMPO[tempo][0]
    k = sum(p) / len(p)
    out, t = [], 0.
    while room - t > .3 * grid:
        want = pace / k * p[(turn + len(out)) % len(p)]
        fine = grid / 2 if want < grid * .8 and grid > .56 else grid        # a run may fall on the half beat
        d = max(fine, round(want / fine) * fine, .30)
        if room - t - d < max(grid * .6, .34):
            d = room - t
        out.append(d)
        t += d
    return out or [room]


def plan(sp, st, tracks, products, textures, air, outlines, facts=None):
    """facts: what the pack holds, clip by clip (cuts.facts); without it every clip counts as another picture of an upright product"""
    L = float(sp["length"])
    r = random.Random(f'{st["name"]} {sp.get("seed", 1)}')
    tr = track_for(sp, st, tracks, L, r)
    g = 60 / tr["bpm"] if tr["bpm"] else .75
    while g < .44:
        g *= 2
    while g > .9:
        g /= 2
    clash = {k for x in (facts or {}).get("product", []) for k in x.get("clash", [])}
    if clash and st.get("grounds"):         # a red car on a red wall is a pair of wheels
        st = {**st, "grounds": [k for k in st["grounds"] if k not in clash] or st["grounds"]}
    c = Cut(sp, st, r, products, textures, air, outlines, g, facts)
    short = L < 10                                  # room for one dark detail, the word at the lift, a quick picture and the name
    lift = max(1.5, min(.25 * L, tr["before"])) if short else clip(st.get("lift", .33) * L, min(3., L * .3, tr["before"]), min(tr["before"], L * .45))
    hold = clip(.07 * L + 1.2, 2.0, 3.5)           # how long the name stays, fade included: enough to read, never a still end card
    land = clip(.10 * L + .4, 1.4, 3.6)
    way = st.get("word", "rise")
    way = "rise" if short and ENTER.get(way, (.75,))[0] > .8 else way           # no time for a slow entrance
    word = dict(text="$word", style=way, place="behind", size=250, **{"in": .15 if short else .3, "out": "cut"})
    said = math.ceil(reading(word["style"], sp["word"], word["in"]) / g * 2 - .1) * g / 2
    end = lift + max(2, round((L - hold - land - lift) / g), math.ceil(said / g - .1)) * g       # the last shot starts on the beat
    name = L - hold
    if tr["bpm"]:                                   # on the beat, counted from the lift
        on = [n for n in (lift + k * g for k in range(int(L / g) + 1)) if max(L - 3.5, end + .5) <= n <= L - (1.6 if short else 2.)]
        name = min(on, key=lambda n: abs(n - name), default=name)
    land = clip((name - end) / .82, 1., 4.4)        # the camera is all but still when the name comes
    notes, how = len(sp["notes"]), st.get("notes", "worlds")
    if how == "worlds" and not textures and c.free:            # its worlds would be made of the product itself, blurred behind the product
        how = "stage"
    nl = max(2, round(clip(1.45 * st.get("pace", [2, 1.3])[1] / 1.3, 1.05, 2.) / g)) * g
    if notes * nl > .5 * (end - lift):              # a short film: quicker words, but never too quick to read
        nl = max(1, round(.5 * (end - lift) / notes / g)) * g
    nl = max(nl, math.ceil(max(reading("label" if how == "pages" else st.get("note_type", "rise"), n, .2 if how == "pages" else .06) for n in sp["notes"] or [""]) / g * 2 - .1) * g / 2)
    pace = st.get("pace", [2.4, 1.3])
    tempo = sp.get("tempo") or st.get("tempo", "burst")
    lead = c.f[c.names["lead"]]
    happens = any(x.get("moment") is not None for x in [*c.f, *c.t])
    story = "event" if happens and r.random() < .7 else "reveal"        # what happens causes the lift; else the light alone opens it

    def front(x):
        """a word stands behind the product only where its outline is known; without one the shot would fall back to another clip"""
        return x if c.later is None or c.f[c.later]["mask"] else {**{k: v for k, v in x.items() if k != "place"}, "y": "auto"}

    # --- before the lift: near, dark, in pieces
    early = lift >= 6.5 and st.get("word_at", "before") == "before" and story == "reveal"
    wl = max(max(2, round(clip(.30 * lift, 2.2, 3.4) / g)) * g, said) if early else 0
    if story == "event":
        wl = max(2, round(clip(.35 * lift, 1.6, 2.8) / g)) * g
        wl = lift if lift - wl < 1.2 else wl            # a very short film opens on the event
    run = 3 * max(.4, g / 2) if pace[0] < 1.6 and lift - wl > 4.5 and r.random() < .4 else 0            # a quick film may open on three fragments
    first = [run / 3] * 3 * bool(run) + sorted(slots(r, lift - wl - run, g, pace[0], st.get("tempo_in", "stairs")), reverse=True) * (lift - wl > .1)      # longest first: it tightens towards the word
    dusk = next((i for i in c.free if not c.f[i].get("after")), None) if st.get("open") == "shadow" and L >= 10 and not (happens and story == "reveal") else None
    while first and (L < 20 or dusk is not None) and first[0] > 3:            # nobody waits three seconds for a short film to begin, or for a shadow
        first[:1] = [first[0] / 2] * 2
    rest = [max(1, round(d / g * 2)) * g / 2 for d in first[1:]]        # the music's grid hangs from the lift: what does not fit it goes into the first shot
    if first and .4 <= lift - wl - sum(rest) <= (first[0] + g if L >= 20 else 3):
        first = [lift - wl - sum(rest)] + rest
    t = 0.
    for i, d in enumerate(first):
        kind = "macro" if i == 0 else ["mat", "macro", "air", "close"][c.turn("before", 4)]
        if i == 0 and st.get("open") == "material":
            kind = "mat"
        if kind == "air" and not air:
            kind = "mat"
        if i == 0 and dusk is not None:
            s, why = dict(shot="shadow", clip=dusk, ground=st.get("wall", "clay"), side=c.r.choice(["left", "right"])), "not the product yet: only its shadow"
        elif i == 0 and happens and story == "reveal":
            s, why = c.event(d, .1), "already moving: something happens at once"
        elif i == 1 and st.get("open") == "panels" and d >= 1.2:
            s, why = c.special("panels", d, True), "pieces arriving on the beat"
        elif kind == "air":
            s, why = {"shot": "air"}, "a breath"
        else:
            s, why = getattr(c, kind)(d, True), "only an edge, a piece" if kind != "mat" else "what it is made of, hardly lit"
        if i == 0 and st.get("line_at") == "open" and d >= reading(st.get("line", "track"), sp["line"], .5) - .2:
            s["type"] = [dict(text="$line", style=st.get("line", "track"), size=64, y="auto" if s["shot"] == "product" and c.f[c.which(s["clip"])]["held"] else 1560, **{"in": .5, "out": "cut"})]
        c.add(t, s, why, dur=d, before=True)
        t += d
    if early:
        s = c.whole(wl, True)
        s.update(clip="lead", light=st.get("word_light", "glimpse"))
        s.pop("slide")
        if lead["wide"] or not lead["mask"]:
            s.update(size=[640, 590], y=1050, type=[word])
        elif lead["held"]:              # a hand reaches above it: the word goes in front, where the picture is calm
            s.update(size=[1180, 1090], at="heart", y=960, type=[{**{k: v for k, v in word.items() if k != "place"}, "y": "auto"}])
        else:                           # near enough to hold the whole product back for later
            s.update(size=[1350, 1250], at="top", y=900, type=[word])
        c.add(lift - wl, s, "its top, dim, with the word", dur=wl, before=True)
    if story == "event":
        c.add(lift - wl, c.event(wl), "it happens", "cut", dur=wl, before=True)

    # --- the lift
    t, stop = lift, end
    opening = max(2, round(clip(pace[1] * 1.7, 1.5, 2.8) / g)) * g
    if not early:
        opening = max(said, opening if L >= 16 else 0)
    k = next((i for i, x in enumerate(c.t) if x.get("moment") is not None), None)
    centre = {"center": [r3(v) for v in c.t[k].get("spot", (.5, .5))]} if k is not None else {}
    if story == "event" and k is not None and k + 1 < textures and t + 3 * g < end - g:         # what came of it, in full light, then the product that did it
        d = max(said, round(1.7 / g) * g)
        s = {**c.mat(d, i=k + 1), **centre, "light": "clean", "move": "settle", "type": [{**{a: b for a, b in word.items() if a != "place"}, "y": "auto"}]}
        c.add(t, s, "what it does, and the music opens", "iris")
        t, centre = t + d, {}
        early = True                    # the word has been said
        opening = max(opening, 2 * g)
    if not early or t + opening < end - g:
        opening = opening if t + opening < end - .3 * g else end - t
        s = c.stage(opening) if st.get("lift_shot") == "stage" else {**c.special("plinth", opening), "light": st.get("lift_light", "clean")} if st.get("lift_shot") == "plinth" and c.free else {**c.whole(opening), "clip": "lead", "light": st.get("lift_light", "dawn"), "size": [800, 700]}
        if c.later is not None and (s["shot"] == "product" or c.later in c.free):
            s["clip"] = c.later
        if not early:
            s["type"] = [front(word)]
        if story == "event" and t == lift:
            s.update(centre)
        c.add(t, s, "the music opens and so does the light", "iris" if story == "event" and t == lift else "cut")
        t += opening

    # --- the words
    nt = st.get("note_type", "rise")
    room = stop - t
    if how in ("list", "callouts"):         # all of them in one shot
        notes = min(notes, 3) if how == "callouts" else notes
        notes = notes if room > (3 * g if how == "list" else 1.3 + .4 * notes) and not short else 0
    else:                   # as many as can be read, the first ones first; a word nobody can read is worse than none
        notes = 0 if short else min(notes, int((room - (2 * g if L >= 20 else 0)) / nl + .01))
    names = [f"$note{i+1}" for i in range(notes)]
    if notes:
        if how == "worlds":
            z = [r3(x) for x in (1.08, 1.22, 1.34, 1.1, 1.3)]
            ps = [dict(shot="material", clip=i % max(1, textures or 3), zoom=[z[(i + j) % 5], r3(z[(i + j) % 5] * (.92 if j else 1.08))], side=["left", "right"][(i + j) % 2], move="settle") for i in range(notes) for j in (0, 1)]
            for j, p in enumerate(ps):          # the second look at a material is another part of it; seen enough, it simply stays
                spot = c.place(p["clip"]) if textures else {}
                p.update(ps[j - 1] if spot is None and j % 2 else {k: v for k, v in (spot or {}).items() if v})
            c.add(t, dict(shot="worlds", clip="lead", parts=ps, type=[dict(text=n, label=f"$label{i+1}", style=nt, place="behind", size=330, **{"in": r3(i * nl + .02), "out": r3((i + 1) * nl - .32)}) for i, n in enumerate(names)]),
                  "the product holds still, its world changes on the beat", "cut")
            t += notes * nl
        elif how == "list":
            d = min(max(3, round(2.8 / g)) * g, room)
            s = c.wide(d)
            s["type"] = [dict(text=f"{i+1:02d}   " + sp["notes"][i], style="label", y=300 + 74 * i, size=40, **{"in": r3(.25 + .22 * i), "out": "cut"}) for i in range(notes)] + [dict(style="rule", y=300 + 74 * notes - 20, size=240, **{"in": .7, "out": "cut"})]
            c.add(t, s, "the words as a list over a wide shot", "cut")
            t += d
        elif how == "callouts":
            d = min(max(3, round((1.6 + .5 * notes) / g)) * g, room)
            k = "lead" if c.later is None else c.later
            if c.f[c.which(k)]["black"]:
                k = next((i for i, x in enumerate(c.f) if not x["black"]), k)
            c.add(t, dict(shot="callouts", clip=k, light="halo", side=c.r.choice(["left", "right"])), "what is what: a thin line from the product to each word", "cut")
            t += d
        else:
            for i, n in enumerate(names):
                big = dict(text=n, label=f"$label{i+1}", style=nt, size=300, **{"in": .06, "out": "cut"})
                if how == "stage":
                    s = {**c.stage(nl, st.get("grounds", ["bone", "stone", "sand"])[i % len(st.get("grounds", "abc"))]), "type": [{**big, "place": "behind"}]}
                    if i % 2 or not c.left("whole"):            # every other one close, so the same picture does not come three times
                        if lead["wide"]:
                            s = {**c.close(nl), "type": [{**big, "y": "auto"}]}
                        else:
                            s.update(size=[1180, 1240], at="top", y=1000)
                elif how == "cards":
                    if i % 3 == 0:          # the first word on its picture, so the flat colours after it hit harder
                        c.add(t, {**c.mat(nl, i=i), "type": [{**big, "y": "auto"}]}, f"word {i+1}", "cut")
                        t += nl
                        continue
                    s = dict(shot="card", ground=st.get("grounds", ["ink"])[i % len(st.get("grounds", ["ink"]))], fill={k: v for k, v in c.mat(nl, i=i).items() if k != "light"}, type=[{**{k: v for k, v in big.items() if k != "out"}, "size": 420, "y": 1060, "room": 900, "in": 0}])
                elif how == "pages":
                    s = dict(shot="page", ground=st.get("grounds", ["paper"])[0], picture=c.mat(nl, i=i), type=[dict(text=n, style="label", x=300, y=1525, size=40, **{"in": .2}), dict(text=f"{i+1:02d} / {notes:02d}", style="label", x=880, y=1525, size=30, **{"in": .3}), dict(style="rule", y=1457, size=860, **{"in": .15})])
                elif how == "split":
                    s = dict(shot="split", way="rows", parts=[c.mat(nl, i=i), c.macro(nl)][::1 if i % 2 else -1], ground=st.get("grounds", ["ink"])[0], type=[{**big, "y": 1040}])
                else:
                    s = {**c.mat(nl, i=i), "type": [{**big, "y": "auto"}]}
                c.add(t, s, f"word {i+1}", "push-side" if how == "pages" and i else "cut")
                t += nl

    # --- the run to the end: near and far in turn, quicker and quicker, one breath in a long film
    order = st.get("order", ["macro", "whole", "mat", "close", "special", "wide", "macro", "mat"])
    k = r.randrange(len(order))
    order = order[k:] + order[:k]
    if how != "worlds" and pace[1] < 1.9 and not short and r.random() < .7:
        for d, s in c.rooms(min(stop - t, 15)):
            c.add(t, s, "one framing, another room", "cut", dur=d)
            t, c.near = t + d, 2
    if stop - t > .3 * g:
        parts = [(t, stop, False)]
        if stop - t > 15:
            m = t + round((stop - t) * .46 / g) * g
            b = max(3, round(3.0 / g)) * g
            parts = [(t, m, False), (m, m + b, True), (m + b, stop, False)]
        for a, z, breath in parts:
            if breath:
                s = c.wide(z - a) if c.left("whole") and (r.random() < .6 or not air) else c.breath() if air and c.shots[-1]["shot"] != "air" else c.mat(z - a)
                if s["shot"] != "air":
                    s.update(move="drift", speed="slow")
                c.near = 0
                c.add(a, s, "a breath: one slow shot before the last climb", "mix" if "mix" in st.get("cuts", {}) else "cut")
                continue
            ds = slots(r, z - a, g, pace[1], tempo)
            while ds:
                d, k = ds.pop(0), order[c.turn("order", len(order))] if not short else "mat"
                if k == "special":
                    sk = c.fresh("special", st.get("special", ["split", "inset"]))
                    need = {"reel": 2.0, "grid": 1.5, "panels": 1.5, "loupe": 2.0, "compare": 2.2, "lineup": 2 * g + .9, "plinth": 1.6, "float": 1.5, "slot": 1.5, "collage": 1.8, "contact": 2.2}.get(sk, 1.1)
                    while d < need and ds:          # pictures made of pictures need time to be read: it takes the next slot too
                        d += ds.pop(0)
                    if d < need:
                        k = "close"
                c.now = a
                if k == "special":
                    s, why, c.near = c.special(sk, d), sk, 0
                else:
                    s, why = c.next(k, d)
                if s:
                    c.add(a, s, why, dur=d)
                a += d

    # --- the name
    d, how = L - end, st.get("end", "hero")
    if how == "hero" and L >= 10 and r.random() < .25:
        how = "near"                    # now and then the camera comes closer instead of pulling back
    at = r3(name - end)
    last = "lead" if c.later is None else c.later
    title = dict(text="$brand", label="$date" if sp.get("date") or len(sp["line"]) > 30 else "$line", style=st.get("name_type", "track"), place="behind", size=322, **{"in": at})
    title = front(title)
    if how == "page":
        s = dict(shot="page", ground=st.get("grounds", ["paper"])[0], box=[110, 970, 220, 1190], picture=dict(shot="product", clip=last, size=[1300, 480], at=["shoulder", "heart"], y=980, move="pull", land=r3(land), light=st.get("end_light", "dawn")),
                 type=[dict(text="$brand", style=title["style"], y=1450, size=250, **{"in": at}), dict(text="$date", style="label", y=1590, size=40, **{"in": r3(at + .4)})])
    elif how == "stage":
        s = {**c.stage(d, st.get("grounds", ["bone"])[0]), "size": [900, 620], "move": "settle", "y": 1120, "slide": 0, "type": [title], **({"clip": last} if last in c.free else {})}
    elif how == "near":
        s = dict(shot="product", clip=last, size=[470, 640], y=1090, move="drift", light=st.get("end_light", "halo"), dust=.7, type=[title])
    else:
        s = dict(shot="product", clip=last, size=[1700, 500], at=["top", "heart"], y=1010, move="pull", land=r3(land), light=st.get("end_light", "dawn"), dust=.7, type=[title], **{"from": 1.0})
    if s["shot"] == "product" and s["move"] == "pull" and c.f[c.which(last)].get("own", 1) < .012:         # a close-up of its top would open the shot on black
        s.update(size=[620, 500], at="heart", light="halo" if s["light"] == "dawn" else s["light"])
    if textures == 0 and products == 1:
        s.pop("in", None)
    c.add(end, s, "one long shot to the whole product, and the name", st.get("end_cut", "cut"))
    out = dict(style=st["name"], length=L, lift=r3(lift), name=r3(name), music=tr["id"] or "own", beat=r3(g), look=st.get("look", "natural"), tempo=tempo, story=story, pulse=st.get("pulse", .010), glow=st.get("glow", .05), ticks=st.get("ticks", False))
    for k in ("font", "label_font"):
        if st.get(k):
            out[k] = st[k]
    if notes < len(sp["notes"]):
        out["left_out"] = sp["notes"][notes:]
    for k in ("line", "kind"):
        if sp.get(k) and f'"${k}"' not in json.dumps(c.shots):
            out["no_" + k] = True
    return {**out, "shots": c.shots}
