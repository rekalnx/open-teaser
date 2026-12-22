"""The director: from a style, a length, a track and what the pack holds, it writes a shot list (see cuts.py). Same seed, same cut.

It works the way the measured brand films do: hold back in the dark, open on the music's lift, take turns between near and far,
quicken towards three quarters, then one long shot for the name. The result is plain JSON for the agent to change at will.
"""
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
    good = [t for t in own if ok(t)] or [t for t in tracks if ok(t)] or [max(tracks, key=lambda t: t["before"] + t["after"])]
    return r.choice(good)


class Cut:
    def __init__(self, sp, st, r, products, textures, air, outlines, grid, facts=None):
        self.sp, self.st, self.r, self.np, self.nt, self.air, self.lines, self.g = sp, st, r, products, textures, air, outlines, grid
        self.shots, self.seen, self.n, self.flow = [], {}, {}, r.choice([1, -1])
        self.f = (facts or {}).get("product") or [dict(src=str(i), wide=False, black=False, dim=[], px=900., tall=1., stand=False, mask=outlines) for i in range(products)]
        self.free = [i for i, f in enumerate(self.f) if f["mask"] and not f["stand"]]        # the clips a coloured ground can carry, in the order "stage" counts them
        lead = next((i for i, f in enumerate(self.f) if f["mask"]), 0)
        self.names = {"lead": lead, "wide": lead, "near": max(range(len(self.f)), key=lambda i: self.f[i]["tall"])}

    def which(self, clip):
        return self.names.get(clip, clip) if isinstance(clip, str) else clip % len(self.f)

    def fitted(self, s, before):
        """a product wider than the frame: its set cannot show it whole, so whole views stand on a coloured ground; close ones stay in the footage"""
        for k in ("parts", "base", "picture", "fill"):
            if k in s:
                s = {**s, k: [self.fitted(x, before) for x in s[k]] if k == "parts" else self.fitted(s[k], before)}
        if s.get("shot") != "product":
            return s
        i = self.which(s.get("clip", 0))
        light = [k for k, f in enumerate(self.f) if not f["black"]]
        if not before and self.f[i]["black"] and light:
            i = light[self.turn("light", len(light))]
            s = {**s, "clip": i, **({"at": self.seen_points(i, [("top", "shoulder"), ("left", "heart"), ("base", "low")])[0]} if s.get("at") and max(s["size"]) > 1200 else {})}
        if not self.f[i]["wide"] or i not in self.free or (max(s["size"]) > 1200 and s.get("move") != "pull"):
            return s
        s = {k: v for k, v in s.items() if k not in ("dust", "sway", "from")}
        return {**s, "shot": "stage", "size": [min(v, 900) for v in s["size"]], "clip": self.free.index(i), "ground": "ink" if before else self.fresh("wide ground", [g for g in self.st.get("grounds", []) if g not in ("ink", "night")] + ["stone"])}

    def seen_points(self, clip, ways):
        """close-ups that show something: a flat black product has it at its corners only"""
        dim = self.f[self.which(clip)]["dim"]
        ok = [w for w in ways if not any(p in dim for p in ([w] if isinstance(w, str) else w))]
        return ok or ([(.94, .08), (.06, .92)] if isinstance(ways[0], str) else [((.94, .06), (.62, .05)), ((.06, .94), (.07, .60)), ((.94, .94), (.93, .62))])

    def fresh(self, key, pool):
        """something from the pool that was not used the last few times"""
        last = self.seen.setdefault(key, [])
        c = [x for x in pool if x not in last[-min(4, len(set(pool)) - 1):]] if len(set(pool)) > 1 else pool
        last.append(self.r.choice(c))
        return last[-1]

    def turn(self, key, n):
        """0, 1, 2 ... round and round"""
        self.n[key] = self.n.get(key, -1) + 1
        return self.n[key] % max(1, n)

    def camera(self, dur, slide):
        """movement carries over the cut: one shot leaves gathering speed, the next lands from the same side"""
        k = self.turn("camera", 2)
        if k == 0:
            self.flow = -self.flow
            m = self.fresh("land", [x for x in self.st["moves"] if x in ("settle", "swing", "drift")] or ["settle"])
        else:
            m = self.fresh("leave", [x for x in self.st["moves"] if x in ("rush", "surge", "steady", "drift")] or ["drift"])
        sp = self.st.get("speeds", ["normal"])
        v = "ramp-down" if k == 0 and "ramp-down" in sp else "ramp-up" if k and "ramp-up" in sp and dur > 1 else self.r.choice([x for x in sp if x[:4] != "ramp"] or ["normal"])
        return dict(move=m, speed=v, slide=int(self.flow * slide), **({"sway": self.st["sway"]} if self.st.get("sway") else {}))

    def light(self, before):
        return dict(light=self.fresh("dark" if before else "bright", self.st["dark" if before else "bright"]), side=self.r.choice(["left", "right"]))

    # --- the kinds of shot
    def macro(self, dur, before=False):
        clip = "near" if self.np > 2 and self.r.random() < .5 else self.turn("near", self.np)
        a, b = self.fresh("way", self.seen_points(clip, [("top", "shoulder"), ("shoulder", "corner"), ("left", "heart"), ("corner", "right"), ("low", "heart"), ("base", "low")]))
        T = self.r.randint(1420, 1680)
        c = self.camera(dur, 0)
        c.pop("slide")
        return dict(shot="product", clip=clip, size=[T, int(T * self.r.choice([.90, .93, 1.07]))],
                    at=[a, b], y=960, **c, **{"from": r3(self.r.uniform(0, 3))}, **self.light(before))

    def close(self, dur, before=False):
        T, clip = self.r.randint(940, 1180), self.turn("mid", self.np)
        return dict(shot="product", clip=clip, size=[T, int(T * self.r.choice([.90, 1.08]))], at=self.fresh("mid at", self.seen_points(clip, ["shoulder", "heart", "top", "low"])),
                    **self.camera(dur, 110), **{"from": r3(self.r.uniform(0, 3))}, **self.light(before))

    def whole(self, dur, before=False):
        T = self.r.randint(600, 740)
        return dict(shot="product", clip=self.turn("far", self.np), size=[T, int(T * self.r.choice([.90, 1.09]))], y=self.r.choice([980, 1040]), dust=self.st.get("dust", 0),
                    **self.camera(dur, 130), **{"from": r3(self.r.uniform(0, 3))}, **self.light(before))

    def wide(self, dur, before=False):
        T = self.r.randint(460, 540)
        return dict(shot="product", clip="wide", size=[int(T * 1.12), T], y=1080, dust=self.st.get("dust", 0), **self.camera(dur, 60), **self.light(before))

    def mat(self, dur, before=False, i=None):
        z = self.r.uniform(1.05, 1.5)
        c = self.camera(dur, 0)
        d = dict(shot="material", clip=self.turn("mat", max(self.nt, 2)) if i is None else i, zoom=[r3(z), r3(z * self.r.choice([.88, 1.14]))], move=c["move"], speed=c["speed"], side=self.r.choice(["left", "right"]))
        if before:
            d["level"] = "low"
        elif self.r.random() < .5:
            d["light"] = self.fresh("mat light", [x for x in self.st["bright"] if x in ("leaves", "water", "window", "blinds", "sun", "clean", "dusk", "gels")] or ["sun"])
        return d

    def stage(self, dur, ground=None):
        T = self.r.randint(700, 860)
        c = self.camera(dur, 150)
        c.pop("sway", None)
        return dict(shot="stage", clip="lead", size=[T, int(T * self.r.choice([.92, 1.08]))], ground=ground or self.fresh("ground", self.st.get("grounds", ["bone", "stone"])),
                    light=self.fresh("stage light", self.st.get("stage_light", ["clean", "sun", "window"])), side=self.r.choice(["left", "right"]), **c)

    def special(self, kind, dur):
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
            return dict(shot="panels", step=r3(max(.24, dur / 5)), base=self.macro(dur), parts=[self.mat(dur), self.macro(dur), self.mat(dur)])
        return self.stage(dur)

    def add(self, t, shot, why, glue=None, dur=9., before=False):
        """glue: None picks a transition by the style's weights; short shots and neighbours of a transition stay plain"""
        shot = self.fitted(shot, before)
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
    c = Cut(sp, st, r, products, textures, air, outlines, g, facts)
    lift = clip(st.get("lift", .33) * L, min(3., L * .3), min(tr["before"], L * .45))
    hold = clip(.07 * L + 1.2, 2.0, 3.5)           # how long the name stays, fade included: enough to read, never a still end card
    land = clip(.10 * L + .4, 1.4, 3.6)
    end = lift + max(2, round((L - hold - land - lift) / g)) * g       # the last shot starts on the beat
    name = L - hold
    land = clip((name - end) / .82, 1., 4.4)        # the camera is all but still when the name comes
    notes, how = len(sp["notes"]), st.get("notes", "worlds")
    nl = max(2, round(clip(1.45 * st.get("pace", [2, 1.3])[1] / 1.3, 1.05, 2.) / g)) * g
    if notes * nl > .5 * (end - lift):              # a short film: quicker words
        nl = max(1, round(.5 * (end - lift) / notes / g)) * g
    pace = st.get("pace", [2.4, 1.3])
    tempo = sp.get("tempo") or st.get("tempo", "burst")
    word = dict(text="$word", style=st.get("word", "rise"), place="behind", size=250, **{"in": .3, "out": "cut"})

    # --- before the lift: near, dark, in pieces
    early = lift >= 6.5 and st.get("word_at", "before") == "before"
    wl = max(2, round(clip(.30 * lift, 2.2, 3.4) / g)) * g if early else 0
    first = sorted(slots(r, lift - wl, g, pace[0], st.get("tempo_in", "stairs")), reverse=True)      # longest first: it tightens towards the word
    t = 0.
    for i, d in enumerate(first):
        kind = "macro" if i == 0 else ["mat", "macro", "air", "close"][c.turn("before", 4)]
        if i == 0 and st.get("open") == "material":
            kind = "mat"
        if kind == "air" and not air:
            kind = "mat"
        if i == 1 and st.get("open") == "panels" and d >= 1.2:
            s, why = {**c.special("panels", d), "base": c.macro(d, True), "parts": [c.mat(d, True), c.macro(d, True), c.mat(d, True)]}, "pieces arriving on the beat"
        elif kind == "air":
            s, why = {"shot": "air"}, "a breath"
        else:
            s, why = getattr(c, kind)(d, True), "only an edge, a piece" if kind != "mat" else "what it is made of, hardly lit"
        if i == 0 and st.get("line_at") == "open":
            s["type"] = [dict(text="$line", style=st.get("line", "track"), size=64, y=1560, **{"in": .5, "out": "cut"})]
        c.add(t, s, why, dur=d, before=True)
        t += d
    if early:
        s = c.whole(wl, True)
        s.update(clip="lead", light=st.get("word_light", "glimpse"), size=[640, 590], y=1050, type=[word])
        s.pop("slide")
        c.add(lift - wl, s, "the whole, dim, with the word", dur=wl, before=True)

    # --- the lift
    t, stop = lift, end
    if how in ("worlds", "stage") and not early and L < 16:
        opening = 0
    else:
        opening = max(2, round(clip(pace[1] * 1.7, 1.5, 2.8) / g)) * g
    if opening and t + opening < end - g:
        s = c.stage(opening) if st.get("lift_shot") == "stage" else {**c.whole(opening), "clip": "lead", "light": st.get("lift_light", "dawn"), "size": [800, 700]}
        if not early:
            s["type"] = [word]
        c.add(t, s, "the music opens and so does the light", "cut")
        t += opening

    # --- the words
    names = [f"$note{i+1}" for i in range(notes)]
    nt = st.get("note_type", "rise")
    room = stop - t
    if notes * nl <= room - g * 2 or how == "list":
        if how == "worlds":
            z = [r3(x) for x in (1.08, 1.22, 1.34, 1.1, 1.3)]
            ps = [dict(shot="material", clip=i % max(1, textures or 3), zoom=[z[(i + j) % 5], r3(z[(i + j) % 5] * (.92 if j else 1.08))], side=["left", "right"][(i + j) % 2], move="settle") for i in range(notes) for j in (0, 1)]
            c.add(t, dict(shot="worlds", clip="lead", parts=ps, type=[dict(text=n, label=f"$label{i+1}", style=nt, place="behind", size=330, **{"in": r3(i * nl + .02), "out": r3((i + 1) * nl - .32)}) for i, n in enumerate(names)]),
                  "the product holds still, its world changes on the beat", "cut")
            t += notes * nl
        elif how == "list":
            d = max(3, round(2.8 / g)) * g
            s = c.wide(d)
            s["type"] = [dict(text=f"{i+1:02d}   " + sp["notes"][i], style="label", y=300 + 74 * i, size=40, **{"in": r3(.25 + .22 * i), "out": "cut"}) for i in range(notes)] + [dict(style="rule", y=300 + 74 * notes - 20, size=240, **{"in": .7, "out": "cut"})]
            c.add(t, s, "the words as a list over a wide shot", "cut")
            t += d
        else:
            for i, n in enumerate(names):
                big = dict(text=n, label=f"$label{i+1}", style=nt, size=300, **{"in": .06, "out": "cut"})
                if how == "stage":
                    s = {**c.stage(nl, st.get("grounds", ["bone", "stone", "sand"])[i % len(st.get("grounds", "abc"))]), "type": [{**big, "place": "behind"}]}
                elif how == "cards":
                    s = dict(shot="card", ground=st.get("grounds", ["ink"])[i % len(st.get("grounds", ["ink"]))], fill=c.mat(nl, i=i), type=[{**{k: v for k, v in big.items() if k != "out"}, "size": 420, "y": 1060, "room": 900, "in": 0}])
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
    if stop - t > .3 * g:
        parts = [(t, stop, False)]
        if stop - t > 15:
            m = t + round((stop - t) * .46 / g) * g
            b = max(3, round(3.0 / g)) * g
            parts = [(t, m, False), (m, m + b, True), (m + b, stop, False)]
        for a, z, breath in parts:
            if breath:
                s = c.wide(z - a) if r.random() < .6 or not air else {"shot": "air"}
                if s["shot"] == "product":
                    s.update(move="drift", speed="slow")
                c.add(a, s, "a breath: one slow shot before the last climb", "mix" if "mix" in st.get("cuts", {}) else "cut")
                continue
            ds = slots(r, z - a, g, pace[1], tempo)
            while ds:
                d, k = ds.pop(0), order[c.turn("order", len(order))]
                if k == "special":
                    sk = c.fresh("special", st.get("special", ["split", "inset"]))
                    need = {"reel": 2.0, "grid": 1.5, "panels": 1.5}.get(sk, 1.1)
                    while d < need and ds:          # pictures made of pictures need time to be read: it takes the next slot too
                        d += ds.pop(0)
                    if d < need:
                        k = "close"
                s, why = (c.special(sk, d), sk) if k == "special" else (getattr(c, k)(d), {"macro": "near", "close": "nearer", "whole": "the whole", "wide": "far", "mat": "material"}[k])
                c.add(a, s, why, dur=d)
                a += d

    # --- the name
    d, how = L - end, st.get("end", "hero")
    at = r3(name - end)
    title = dict(text="$brand", label="$date", style=st.get("name_type", "track"), place="behind", size=322, **{"in": at})
    if how == "page":
        s = dict(shot="page", ground=st.get("grounds", ["paper"])[0], box=[110, 970, 300, 1290], picture=dict(shot="product", clip="lead", size=[1300, 480], at=["shoulder", "heart"], y=980, move="pull", land=r3(land), light=st.get("end_light", "dawn")),
                 type=[dict(text="$brand", style=title["style"], y=1560, size=250, **{"in": at}), dict(text="$date", style="label", y=1650, size=40, **{"in": r3(at + .4)})])
    elif how == "stage":
        s = {**c.stage(d, st.get("grounds", ["bone"])[0]), "size": [900, 620], "move": "settle", "y": 1120, "slide": 0, "type": [title]}
    elif how == "near":
        s = dict(shot="product", clip="wide", size=[470, 640], y=1090, move="drift", light=st.get("end_light", "halo"), dust=.7, type=[title])
    else:
        s = dict(shot="product", clip="lead", size=[1700, 500], at=["top", "heart"], y=1010, move="pull", land=r3(land), light=st.get("end_light", "dawn"), dust=.7, type=[title], **{"from": 1.0})
    if textures == 0 and products == 1:
        s.pop("in", None)
    c.add(end, s, "one long shot to the whole product, and the name", st.get("end_cut", "cut"))
    out = dict(style=st["name"], length=L, lift=r3(lift), name=r3(name), music=tr["id"] or "own", beat=r3(g), look=st.get("look", "natural"), tempo=tempo, pulse=st.get("pulse", .010), glow=st.get("glow", .05), ticks=st.get("ticks", False))
    for k in ("font", "label_font"):
        if st.get(k):
            out[k] = st[k]
    return {**out, "shots": c.shots}
