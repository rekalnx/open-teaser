#!/usr/bin/env python3
"""Turn a HyperFrames path-traced example into a product asset builder, and write one comp per shot.

  npx hyperframes init <dir> --example path-traced-3d --non-interactive
  python3 setup.py <dir>                      copies scene.js in, patches the example's assets/render.js
  python3 setup.py <dir> comp <name> <shot> <w> <h> <seconds> [colorway]
                                              writes <dir>/comp-<name>.html for one shot

The example's own files stay the example's (Apache-2.0, HyperFrames); this script only edits your local copy.
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def patch(d):
    shutil.copy(os.path.join(HERE, "scene.js"), os.path.join(d, "assets", "scene.js"))
    p = os.path.join(d, "assets", "render.js")
    s = open(p, encoding="utf-8").read()
    if "colorway" in s:
        print("render.js already patched")
        return
    edits = [
        ('const bounces = Math.max(1, Math.round(Number(variables.bounces) || 4));',
         'const bounces = Math.max(1, Math.round(Number(variables.bounces) || 4));\n'
         'const shot = variables.shot || "hero";\n'
         'const transparent = variables.transparent === true || variables.transparent === "true";\n'
         'const colorway = variables.colorway || "graphite";'),
        ('new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });',
         'new THREE.WebGLRenderer({ canvas, antialias: true, alpha: transparent, preserveDrawingBuffer: true });\n'
         'if (transparent) renderer.setClearColor(0x000000, 0);'),
        ('createScene(THREE, { aspect: width / height }),',
         'createScene(THREE, { aspect: width / height, shot, transparent, colorway }),'),
    ]
    for a, b in edits:
        if a not in s:
            sys.exit(f"render.js changed upstream; patch by hand: look for {a[:50]}...")
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="\n").write(s)
    print("patched", p)


def comp(d, name, shot, w, h, dur, colorway="graphite"):
    v = {"shot": shot, "renderer": "raster", "samples": "128", "bounces": "5", "transparent": "false", "colorway": colorway}
    decl = json.dumps([{"id": k, "type": "string", "label": k, "default": x} for k, x in v.items()])
    html = f"""<!doctype html>
<html lang="en" data-composition-variables='{decl}'>
<head><meta charset="UTF-8" /><meta name="viewport" content="width={w}, height={h}" />
<style>*{{margin:0;padding:0;box-sizing:border-box}}html,body{{width:{w}px;height:{h}px;overflow:hidden;background:transparent}}
#root{{position:relative;width:100%;height:100%}}#pt-canvas{{position:absolute;inset:0;width:100%;height:100%;display:block}}</style></head>
<body><div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="{w}" data-height="{h}" data-no-timeline>
<canvas id="pt-canvas" class="clip" data-start="0" data-duration="{dur}" data-track-index="1"></canvas></div>
<script type="module" src="assets/render.js"></script></body></html>
"""
    open(os.path.join(d, f"comp-{name}.html"), "w", encoding="utf-8", newline="\n").write(html)
    print("wrote", f"comp-{name}.html")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 1:
        patch(a[0])
    elif len(a) >= 7 and a[1] == "comp":
        comp(a[0], a[2], a[3], int(a[4]), int(a[5]), float(a[6]), *(a[7:8]))
    else:
        print(__doc__)
