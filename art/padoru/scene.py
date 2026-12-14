#!/usr/bin/env python3
"""Draws the Chrysaki Padoru winter scene as one layered SVG.

The scene is a still: a navy sky with fixed stars and a moon, snowy hills, a
lit cabin, pine trees and a large tree with a gold star. The theme CSS adds
the falling snow and the star twinkle, so reduced motion can stop them.
The scene has no character.

render.py turns the SVG into themes/chrysaki-padoru.webp.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
W, H = 1920, 1200
SEED = 1225

INK = "#0e1630"
SKY_TOP = "#070d24"
SKY_MID = "#0e1a42"
SKY_LOW = "#1d2c5e"
SNOW = "#eef3fb"
SNOW_SHADE = "#b9c7e4"
SNOW_FAR = "#8fa2cf"
SNOW_FAR_SHADE = "#6f84b8"
MOUNTAIN = "#24346a"
MOUNTAIN_SHADE = "#1b2856"
PINE = "#18455a"
PINE_SHADE = "#0f3043"
PINE_FAR = "#203a63"
RED = "#d3263b"
RED_SHADE = "#951530"
GOLD = "#f2c14e"
GOLD_SHADE = "#c0841c"
GOLD_LIGHT = "#fff3c4"
WOOD = "#6b3b2a"
WOOD_SHADE = "#4a271c"
WINDOW = "#ffd77a"


def stars(rng: random.Random) -> str:
    """Fixed stars. Most are small and white. A few are gold with a soft halo."""
    out = []
    for _ in range(240):
        x, y = rng.uniform(0, W), rng.uniform(0, H * 0.62) ** 1.0
        r = rng.choice([0.8, 0.9, 1.0, 1.1, 1.3, 1.6])
        o = rng.uniform(0.35, 0.95) * (1 - y / (H * 0.9))
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#f5f7fc" opacity="{o:.2f}"/>')
    for _ in range(14):
        x, y = rng.uniform(60, W - 60), rng.uniform(30, H * 0.42)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{GOLD}" opacity="0.12"/>'
                   f'<path d="{sparkle(x, y, 7.5, 1.4)}" fill="{GOLD_LIGHT}" opacity="0.85"/>')
    return f'<g id="stars">{"".join(out)}</g>'


def sparkle(cx: float, cy: float, r: float, w: float) -> str:
    """A four-point star."""
    return (f"M{cx},{cy-r} Q{cx+w*0.6},{cy-w*0.6} {cx+r},{cy} Q{cx+w*0.6},{cy+w*0.6} {cx},{cy+r} "
            f"Q{cx-w*0.6},{cy+w*0.6} {cx-r},{cy} Q{cx-w*0.6},{cy-w*0.6} {cx},{cy-r} Z")


def star_path(cx: float, cy: float, r1: float, r2: float, n: int = 5) -> str:
    pts = []
    for i in range(n * 2):
        r = r1 if i % 2 == 0 else r2
        a = math.radians(-90 + i * 180 / n)
        pts.append(f"{cx + r*math.cos(a):.1f},{cy + r*math.sin(a):.1f}")
    return "M" + " L".join(pts) + " Z"


def moon() -> str:
    cx, cy, r = 330, 230, 62
    return (f'<g id="moon"><circle cx="{cx}" cy="{cy}" r="{r*3.2}" fill="url(#moonGlow)"/>'
            f'<mask id="crescent"><circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff"/>'
            f'<circle cx="{cx+28}" cy="{cy-16}" r="{r*0.88}" fill="#000"/></mask>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fbf1d2" mask="url(#crescent)"/>'
            f'<circle cx="{cx-30}" cy="{cy+18}" r="7" fill="#efdfb4" opacity="0.8"/>'
            f'<circle cx="{cx-40}" cy="{cy-12}" r="4.5" fill="#efdfb4" opacity="0.8"/></g>')


def ridge(rng: random.Random, base: float, amp: float, step: int, rough: float) -> list[tuple[float, float]]:
    pts = []
    phase = rng.uniform(0, 6.28)
    for x in range(-40, W + 80, step):
        y = base + amp * math.sin(x / 260 + phase) + amp * 0.45 * math.sin(x / 97 + phase * 2) + rng.uniform(-rough, rough)
        pts.append((x, y))
    return pts


def smooth(pts: list[tuple[float, float]]) -> str:
    """A closed band from a ridge line down to the bottom edge, with smooth curves."""
    d = [f"M{pts[0][0]},{H+10} L{pts[0][0]:.1f},{pts[0][1]:.1f}"]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        d.append(f"Q{x0:.1f},{y0:.1f} {mx:.1f},{my:.1f}")
    d.append(f"L{pts[-1][0]:.1f},{pts[-1][1]:.1f} L{pts[-1][0]},{H+10} Z")
    return " ".join(d)


def mountains() -> str:
    peaks = [(-60, 740), (180, 560), (420, 690), (640, 520), (900, 650), (1180, 500), (1450, 640), (1700, 540), (1990, 700)]
    body = f"M-80,{H} " + " ".join(f"L{x},{y}" for x, y in peaks) + f" L2000,{H} Z"
    caps = []
    for (x0, y0), (x1, y1), (x2, y2) in zip(peaks, peaks[1:], peaks[2:]):
        if y1 < y0 and y1 < y2:
            lx, ly = x1 + (x0 - x1) * 0.32, y1 + (y0 - y1) * 0.32
            rx, ry = x1 + (x2 - x1) * 0.32, y1 + (y2 - y1) * 0.32
            caps.append(f"M{lx:.0f},{ly:.0f} L{x1},{y1} L{rx:.0f},{ry:.0f} "
                        f"L{rx-18:.0f},{ry+10:.0f} L{x1+12},{y1+28} L{x1-6},{y1+18} L{lx+16:.0f},{ly+12:.0f} Z")
    shade = " ".join(f"M{x1},{y1} L{x2},{y2} L{x2},{H} L{x1},{H} Z"
                     for (x1, y1), (x2, y2) in zip(peaks, peaks[1:]) if y2 > y1)
    return (f'<g id="mountains"><path d="{body}" fill="{MOUNTAIN}"/>'
            f'<path d="{shade}" fill="{MOUNTAIN_SHADE}" clip-path="url(#mtClip)"/>'
            f'<path d="{" ".join(caps)}" fill="{SNOW_FAR}"/></g>')


def pine(x: float, y: float, h: float, fill: str, shade: str, snow: str | None, line: bool) -> str:
    """A layered pine. Three tiers, each a triangle with a snow lip."""
    w = h * 0.46
    out = [f'<rect x="{x-h*0.04:.1f}" y="{y-h*0.08:.1f}" width="{h*0.08:.1f}" height="{h*0.1:.1f}" fill="{WOOD_SHADE}"/>']
    for top, bot, half in ([(0.0, 0.42, 0.55), (0.22, 0.7, 0.8), (0.45, 0.94, 1.0)]):
        ty, by, hw = y - h + top * h, y - h + bot * h, w * half
        tri = f"M{x:.1f},{ty:.1f} L{x+hw:.1f},{by:.1f} L{x-hw:.1f},{by:.1f} Z"
        stroke = f' stroke="{INK}" stroke-width="2" stroke-linejoin="round"' if line else ""
        out.append(f'<path d="{tri}" fill="{fill}"{stroke}/>')
        out.append(f'<path d="M{x:.1f},{ty:.1f} L{x+hw:.1f},{by:.1f} L{x+hw*0.1:.1f},{by:.1f} Z" fill="{shade}"/>')
        if snow:
            lip = (f"M{x-hw*0.98:.1f},{by-1:.1f} Q{x-hw*0.5:.1f},{by-h*0.05:.1f} {x:.1f},{by-h*0.02:.1f} "
                   f"Q{x+hw*0.5:.1f},{by-h*0.06:.1f} {x+hw*0.98:.1f},{by-1:.1f} Q{x:.1f},{by+h*0.025:.1f} {x-hw*0.98:.1f},{by-1:.1f} Z")
            out.append(f'<path d="{lip}" fill="{snow}"/>')
    return "".join(out)


def big_tree() -> str:
    """The Christmas tree on the right, with ornaments, a garland and a gold star."""
    x, y, h = 1610, 1010, 560
    parts = [pine(x, y, h, PINE, PINE_SHADE, SNOW, True)]
    rng = random.Random(SEED + 7)
    w = h * 0.46
    # A gold garland swoops across each tier.
    for top, bot, half in [(0.0, 0.42, 0.55), (0.22, 0.7, 0.8), (0.45, 0.94, 1.0)]:
        by = y - h + bot * h
        hw = w * half
        parts.append(f'<path d="M{x-hw*0.75:.1f},{by-h*0.12:.1f} Q{x:.1f},{by-h*0.02:.1f} {x+hw*0.72:.1f},{by-h*0.16:.1f}" '
                     f'fill="none" stroke="{GOLD}" stroke-width="4" stroke-linecap="round" stroke-dasharray="2 9"/>')
        for _ in range(int(5 + half * 6)):
            t = rng.uniform(0.12, 0.92)
            yy = y - h + (top + (bot - top) * t) * h
            span = w * half * ((yy - (y - h + top * h)) / ((bot - top) * h)) * 0.85
            xx = x + rng.uniform(-span, span)
            col, sh = rng.choice([(RED, RED_SHADE), (GOLD, GOLD_SHADE), ("#3f8fd8", "#285f9c")])
            parts.append(f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="9" fill="{col}" stroke="{INK}" stroke-width="2"/>'
                         f'<path d="M{xx+2:.1f},{yy-8:.1f} a9,9 0 0 1 0,17 a6,9 0 0 0 0,-17 Z" fill="{sh}"/>'
                         f'<circle cx="{xx-3:.1f}" cy="{yy-3:.1f}" r="2.4" fill="#fff" opacity="0.85"/>')
    sy = y - h - 8
    parts.append(f'<circle cx="{x}" cy="{sy}" r="90" fill="url(#starGlow)"/>'
                 f'<path d="{star_path(x, sy, 42, 18)}" fill="{GOLD}" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>'
                 f'<path d="{star_path(x - 4, sy - 4, 20, 9)}" fill="{GOLD_LIGHT}" opacity="0.8"/>')
    # Wrapped gifts under the tree.
    gifts = [(x - 150, 52, RED, GOLD), (x - 92, 40, GOLD, RED), (x + 104, 46, "#3f8fd8", GOLD), (x + 156, 34, RED, SNOW)]
    for gx, s, box, ribbon in gifts:
        gy = y + 8 - s
        parts.append(f'<rect x="{gx-s/2:.0f}" y="{gy:.0f}" width="{s}" height="{s}" rx="3" fill="{box}" stroke="{INK}" stroke-width="2.4"/>'
                     f'<rect x="{gx-4:.0f}" y="{gy:.0f}" width="8" height="{s}" fill="{ribbon}"/>'
                     f'<path d="M{gx-12:.0f},{gy-8:.0f} Q{gx:.0f},{gy+4:.0f} {gx+12:.0f},{gy-8:.0f}" fill="none" stroke="{ribbon}" stroke-width="5" stroke-linecap="round"/>')
    return f'<g id="tree">{"".join(parts)}</g>'


def cabin() -> str:
    """A small cabin with warm windows and chimney smoke, on the left hill."""
    x, y = 250, 905
    wall = f'<rect x="{x-80}" y="{y-80}" width="160" height="90" fill="{WOOD}" stroke="{INK}" stroke-width="3"/>'
    logs = "".join(f'<path d="M{x-80},{y-80+k*18} L{x+80},{y-80+k*18}" stroke="{WOOD_SHADE}" stroke-width="3"/>' for k in range(1, 5))
    roof = (f'<path d="M{x-104},{y-74} L{x},{y-160} L{x+104},{y-74} Z" fill="{RED_SHADE}" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>'
            f'<path d="M{x-110},{y-70} Q{x-60},{y-112} {x},{y-164} Q{x+60},{y-112} {x+110},{y-70} Q{x+40},{y-88} {x-110},{y-70} Z" fill="{SNOW}" stroke="{INK}" stroke-width="2.5"/>')
    chimney = (f'<rect x="{x+40}" y="{y-170}" width="26" height="60" fill="{WOOD_SHADE}" stroke="{INK}" stroke-width="3"/>'
               f'<rect x="{x+36}" y="{y-178}" width="34" height="12" rx="5" fill="{SNOW}" stroke="{INK}" stroke-width="2.5"/>')
    smoke = "".join(f'<circle cx="{x+54+k*14}" cy="{y-196-k*30}" r="{12+k*4}" fill="#c9d3ea" opacity="{0.35-k*0.07:.2f}"/>' for k in range(4))
    win = (f'<rect x="{x-58}" y="{y-58}" width="40" height="36" rx="3" fill="{WINDOW}" stroke="{INK}" stroke-width="3"/>'
           f'<path d="M{x-38},{y-58} L{x-38},{y-22} M{x-58},{y-40} L{x-18},{y-40}" stroke="{INK}" stroke-width="2.5"/>'
           f'<rect x="{x+12}" y="{y-58}" width="36" height="68" rx="3" fill="{WOOD_SHADE}" stroke="{INK}" stroke-width="3"/>'
           f'<circle cx="{x+40}" cy="{y-22}" r="3" fill="{GOLD}"/>'
           f'<circle cx="{x-38}" cy="{y-40}" r="70" fill="url(#windowGlow)"/>')
    wreath = (f'<circle cx="{x+30}" cy="{y-42}" r="9" fill="none" stroke="#2f7a4f" stroke-width="5"/>'
              f'<circle cx="{x+30}" cy="{y-33}" r="3" fill="{RED}"/>')
    return f'<g id="cabin">{smoke}{chimney}{roof}{wall}{logs}{win}{wreath}</g>'


def build() -> str:
    rng = random.Random(SEED)
    defs = (f'<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{SKY_TOP}"/><stop offset="0.55" stop-color="{SKY_MID}"/><stop offset="1" stop-color="{SKY_LOW}"/></linearGradient>'
            '<radialGradient id="moonGlow"><stop offset="0" stop-color="#fbf1d2" stop-opacity="0.35"/><stop offset="1" stop-color="#fbf1d2" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="starGlow"><stop offset="0" stop-color="{GOLD}" stop-opacity="0.55"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="windowGlow"><stop offset="0" stop-color="{WINDOW}" stop-opacity="0.4"/><stop offset="1" stop-color="{WINDOW}" stop-opacity="0"/></radialGradient>'
            '<radialGradient id="aurora" cx="0.6" cy="0.25" r="0.6"><stop offset="0" stop-color="#3a7bd5" stop-opacity="0.16"/><stop offset="1" stop-color="#3a7bd5" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="mtClip"><rect width="{W}" height="{H}"/></clipPath>')
    layers = [f'<rect width="{W}" height="{H}" fill="url(#sky)"/>', f'<rect width="{W}" height="{H}" fill="url(#aurora)"/>',
              stars(rng), moon(), mountains()]
    # Far hills with a far pine line.
    far = ridge(rng, 800, 26, 60, 3)
    layers.append(f'<path d="{smooth(far)}" fill="{SNOW_FAR}"/>')
    trees = []
    for x in range(-20, W + 40, 34):
        yy = 800 + 26 * math.sin(x / 260) - 4 + rng.uniform(-6, 10)
        trees.append(pine(x + rng.uniform(-8, 8), yy, rng.uniform(46, 78), PINE_FAR, MOUNTAIN_SHADE, SNOW_FAR_SHADE, False))
    layers.append(f'<g id="far-pines" opacity="0.9">{"".join(trees)}</g>')
    # Mid hill.
    mid = ridge(rng, 905, 34, 60, 2)
    layers.append(f'<path d="{smooth(mid)}" fill="{SNOW_SHADE}"/>')
    layers.append(cabin())
    near_pines = "".join(pine(x, 940 + rng.uniform(-6, 6), rng.uniform(120, 190), PINE, PINE_SHADE, SNOW, True)
                         for x in (60, 470, 560, 1330, 1880))
    layers.append(f'<g id="mid-pines">{near_pines}</g>')
    # Near snow field with a cel shade band and a stroke on top.
    near = ridge(rng, 1010, 18, 80, 1)
    nd = smooth(near)
    layers.append(f'<path d="{nd}" fill="{SNOW}" stroke="{INK}" stroke-width="2.5"/>')
    layers.append(f'<path d="{smooth([(x, y + 70) for x, y in near])}" fill="{SNOW_SHADE}" opacity="0.55"/>')
    layers.append(big_tree())
    # Fence posts along the near field.
    posts = "".join(f'<rect x="{x}" y="{1000 + 18*math.sin(x/260):.0f}" width="10" height="44" rx="2" fill="{WOOD}" stroke="{INK}" stroke-width="2"/>'
                    f'<rect x="{x-2}" y="{996 + 18*math.sin(x/260):.0f}" width="14" height="8" rx="4" fill="{SNOW}"/>'
                    for x in range(640, 1120, 80))
    rail = f'<path d="M640,{1012} L1120,{1012}" stroke="{WOOD_SHADE}" stroke-width="5"/>'
    layers.append(f'<g id="fence" opacity="0.85">{rail}{posts}</g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f'<title>Chrysaki Padoru winter scene</title><defs>{defs}</defs>{"".join(layers)}</svg>')


def main() -> None:
    out = HERE / "scene.svg"
    out.write_text(build())
    print(out)


if __name__ == "__main__":
    main()
