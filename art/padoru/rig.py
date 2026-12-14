#!/usr/bin/env python3
"""Draws the original Chrysaki Padoru character as layered SVG.

The character is one rig. Each pose sets a few angles and offsets, and the rig
draws every part from the same shapes, so the frames stay on model. Each part
is a two-tone cel: a base fill, then a shade shape clipped to that base, then
the line art on top.

Run this file to write the pose SVGs beside it. render.py turns them into WebP.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Palette. The theme JSON uses the same values.
INK = "#2a1424"
SKIN = "#ffe6d6"
SKIN_SHADE = "#f2b9a6"
BLUSH = "#ff8c9a"
HAIR = "#f3d27e"
HAIR_SHADE = "#d49b45"
HAIR_LIGHT = "#fff4cc"
RED = "#d3263b"
RED_SHADE = "#951530"
RED_LIGHT = "#f2545f"
FUR = "#fbf8f3"
FUR_SHADE = "#c5d0e8"
GOLD = "#f2c14e"
GOLD_SHADE = "#c0841c"
GOLD_LIGHT = "#fff3c4"
IRIS = "#23a3a6"
IRIS_DARK = "#0f4f63"
SACK = "#d1a877"
SACK_SHADE = "#9f7650"
ROPE = "#7a4f2e"
TIGHTS = "#3a2a4a"
TIGHTS_SHADE = "#241a33"
BOOT = "#5b2333"
BOOT_SHADE = "#3a1222"
WOOD = "#b0703e"
WOOD_SHADE = "#7a4626"
STEEL = "#dfe5ef"
STEEL_SHADE = "#8c97b0"
MOUTH = "#8a1b2e"
TONGUE = "#ff7d8c"

LINE = 2.0


@dataclass
class Svg:
    """Collects defs and layers for one SVG file."""

    defs: list[str] = field(default_factory=list)
    counter: int = 0

    def clip(self, shape: str) -> str:
        self.counter += 1
        cid = f"c{self.counter}"
        self.defs.append(f'<clipPath id="{cid}">{shape}</clipPath>')
        return cid


def cel(svg: Svg, d: str, base: str, shade: str | None = None, shade_d: str | None = None,
        light: str | None = None, light_d: str | None = None, line: float = LINE) -> str:
    """One cel part: base fill, clipped shade and highlight, then line art."""
    out = [f'<path d="{d}" fill="{base}"/>']
    if shade and shade_d:
        cid = svg.clip(f'<path d="{d}"/>')
        out.append(f'<path d="{shade_d}" fill="{shade}" clip-path="url(#{cid})"/>')
    if light and light_d:
        cid = svg.clip(f'<path d="{d}"/>')
        out.append(f'<path d="{light_d}" fill="{light}" clip-path="url(#{cid})"/>')
    if line:
        out.append(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{line}" '
                   'stroke-linejoin="round" stroke-linecap="round"/>')
    return "".join(out)


def g(content: str, tx: float = 0, ty: float = 0, rot: float = 0, sx: float = 1, sy: float = 1,
      layer: str | None = None) -> str:
    attrs = []
    tf = []
    if tx or ty:
        tf.append(f"translate({tx:.2f} {ty:.2f})")
    if rot:
        tf.append(f"rotate({rot:.2f})")
    if sx != 1 or sy != 1:
        tf.append(f"scale({sx:.3f} {sy:.3f})")
    if tf:
        attrs.append(f'transform="{" ".join(tf)}"')
    if layer:
        attrs.append(f'id="{layer}"')
    return f'<g {" ".join(attrs)}>{content}</g>'


# ---------------------------------------------------------------- head


@dataclass
class Face:
    turn: float = 0.0       # -1 faces left, 0 faces front, 1 faces right
    mouth: str = "open"     # open, smile
    blink: bool = False


def eye(svg: Svg, cx: float, cy: float, sx: float, blink: bool) -> str:
    if blink:
        return (f'<path d="M{cx-5.5*sx:.1f},{cy+1:.1f} Q{cx:.1f},{cy+5:.1f} {cx+5.5*sx:.1f},{cy+1:.1f}" '
                f'fill="none" stroke="{INK}" stroke-width="2.4" stroke-linecap="round"/>')
    rx, ry = 5.2 * sx, 7.4
    shape = f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}"/>'
    cid = svg.clip(shape)
    parts = [
        f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{IRIS}"/>',
        f'<g clip-path="url(#{cid})">'
        f'<rect x="{cx-8:.1f}" y="{cy-9:.1f}" width="16" height="7.5" fill="{IRIS_DARK}"/>'
        f'<ellipse cx="{cx:.1f}" cy="{cy+0.8:.1f}" rx="{2.4*sx:.1f}" ry="3.6" fill="{IRIS_DARK}"/>'
        f'<ellipse cx="{cx:.1f}" cy="{cy+5.5:.1f}" rx="{4*sx:.1f}" ry="2.2" fill="#7fe0d6" opacity="0.85"/>'
        '</g>',
        f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="none" stroke="{INK}" stroke-width="1.2"/>',
        # The upper lash line is thick. It is the main line of an anime eye.
        f'<path d="M{cx-rx-1.4:.1f},{cy-3.2:.1f} Q{cx:.1f},{cy-10.2:.1f} {cx+rx+1.6:.1f},{cy-3.6:.1f}" '
        f'fill="none" stroke="{INK}" stroke-width="2.8" stroke-linecap="round"/>',
        f'<circle cx="{cx-1.8*sx:.1f}" cy="{cy-2.6:.1f}" r="2.1" fill="#fff"/>',
        f'<circle cx="{cx+2*sx:.1f}" cy="{cy+2.6:.1f}" r="0.95" fill="#fff"/>',
    ]
    return "".join(parts)


def head(svg: Svg, face: Face, hood_swing: float = 0.0, hood_side: int = 1) -> str:
    """Head at its own origin, the face center. Height is about 70 units."""
    t = face.turn
    fx = 5.5 * t  # The features shift toward the turn.
    layers = []

    # Hood dome. The tip flops to one side and ends in a pom-pom. Side +1 is right.
    side = 1 if hood_side >= 0 else -1
    dome = "M-33,18 C-39,-12 -27,-47 0,-48 C27,-47 39,-12 33,18 Z"
    layers.append(g(cel(svg, dome, RED, RED_SHADE, "M12,-60 C34,-44 40,-10 36,30 L60,30 L60,-60 Z",
                        RED_LIGHT, "M-24,-34 C-16,-43 -6,-45 4,-45 C-6,-42 -16,-38 -24,-30 Z"), layer="hood"))
    sw = hood_swing
    tip_x, tip_y = 50 + 3 * sw, 8 - 8 * sw
    tip = (f"M10,-46 C30,-50 44,-36 {tip_x-2:.1f},{tip_y-23.5:.1f} C{tip_x:.1f},{tip_y-12:.1f} {tip_x+2:.1f},{tip_y-6:.1f} {tip_x:.1f},{tip_y:.1f} "
           f"C{tip_x-8:.1f},{tip_y-8:.1f} 38,-16 28,-28 Z")
    tip_svg = cel(svg, tip, RED, RED_SHADE, f"M20,-30 C34,-28 {tip_x-6:.1f},{tip_y-14:.1f} {tip_x+2:.1f},{tip_y:.1f} L80,40 L0,40 Z")
    pom = (f'<circle cx="{tip_x+1:.1f}" cy="{tip_y+3:.1f}" r="7.2" fill="{FUR}" stroke="{INK}" stroke-width="{LINE}"/>'
           f'<path d="M{tip_x-4:.1f},{tip_y+7:.1f} a7,7 0 0 0 11,-4 a5.5,5.5 0 0 1 -11,4 Z" fill="{FUR_SHADE}"/>')
    layers.append(g(tip_svg + pom, sx=side, layer="hood-tip"))

    # Hair behind the face: side locks.
    back_hair = (f"M-27,-4 C-31,10 -29,24 -22,32 C-19,26 -17,20 -16,14 L16,14 "
                 f"C17,20 19,26 22,32 C29,24 31,10 27,-4 Z")
    layers.append(g(cel(svg, back_hair, HAIR, HAIR_SHADE, "M-30,-10 L-14,-10 L-14,40 L-30,40 Z M14,-10 L30,-10 L30,40 L14,40 Z"),
                    tx=fx * 0.3, layer="hair-back"))

    # Face.
    face_d = "M-24,-8 C-25,10 -13,26 0,26.5 C13,26 25,10 24,-8 Z"
    layers.append(g(cel(svg, face_d, SKIN, SKIN_SHADE, "M-30,-12 L30,-12 L30,-2 C10,2 -10,2 -30,-2 Z"),
                    tx=fx * 0.25, layer="face"))

    # Features.
    near, far = (1.0, 1.0)
    if t > 0:
        far = 1 - 0.28 * t
    elif t < 0:
        near = 1 + 0.28 * t
    feats = [
        eye(svg, -10 + fx, 8, far if t > 0 else near, face.blink),
        eye(svg, 10 + fx, 8, near if t > 0 else far, face.blink),
        f'<ellipse cx="{-16+fx:.1f}" cy="{17:.1f}" rx="4.2" ry="2.2" fill="{BLUSH}" opacity="0.7"/>',
        f'<ellipse cx="{16+fx:.1f}" cy="{17:.1f}" rx="4.2" ry="2.2" fill="{BLUSH}" opacity="0.7"/>',
    ]
    mx = fx * 1.1
    if face.mouth == "open":
        feats.append(f'<path d="M{mx-4.6:.1f},{16.1:.1f} Q{mx:.1f},{17.1:.1f} {mx+4.6:.1f},{16.1:.1f} '
                     f'Q{mx+3:.1f},{23.5:.1f} {mx:.1f},{23.5:.1f} Q{mx-3:.1f},{23.5:.1f} {mx-4.6:.1f},{16.1:.1f} Z" '
                     f'fill="{MOUTH}" stroke="{INK}" stroke-width="1.3" stroke-linejoin="round"/>'
                     f'<path d="M{mx-2.6:.1f},{22.1:.1f} Q{mx:.1f},{19.5:.1f} {mx+2.6:.1f},{22.1:.1f} '
                     f'Q{mx:.1f},{23.7:.1f} {mx-2.6:.1f},{22.1:.1f} Z" fill="{TONGUE}"/>')
    else:
        feats.append(f'<path d="M{mx-3.6:.1f},{17.5:.1f} Q{mx:.1f},{21.1:.1f} {mx+3.6:.1f},{17.5:.1f}" '
                     f'fill="none" stroke="{INK}" stroke-width="1.5" stroke-linecap="round"/>')
    layers.append(g("".join(feats), layer="features"))

    # Bangs: pointed locks over the brow.
    b = fx * 0.4
    bangs = (f"M{-27+b:.1f},-6 C{-28+b:.1f},-20 {-18+b:.1f},-30 {0+b:.1f},-30 C{18+b:.1f},-30 {28+b:.1f},-20 {27+b:.1f},-6 "
             f"L{23+b:.1f},0 L{19.5+b:.1f},-7 L{15+b:.1f},-3 L{10+b:.1f},-9 L{4+b:.1f},-4 L{-1+b:.1f},-10 "
             f"L{-6+b:.1f},-4 L{-11+b:.1f},-9 L{-16+b:.1f},-3 L{-21+b:.1f},-7 L{-25+b:.1f},0 Z")
    bang_shade = "M-40,-40 L40,-40 L40,-24 C20,-19 10,-23 0,-19 C-10,-23 -20,-19 -40,-24 Z"
    bang_light = f"M{-14+b:.1f},-22 C{-6+b:.1f},-26 {6+b:.1f},-26 {14+b:.1f},-22 C{6+b:.1f},-23.5 {-6+b:.1f},-23.5 {-14+b:.1f},-22 Z"
    layers.append(g(cel(svg, bangs, HAIR, HAIR_SHADE, bang_shade, HAIR_LIGHT, bang_light), layer="bangs"))
    # Ahoge: one stray lock.
    layers.append(f'<path d="M{2+b:.1f},-30 C{0+b:.1f},-40 {8+b:.1f},-44 {12+b:.1f},-40 C{7+b:.1f},-40 {5+b:.1f},-36 {6+b:.1f},-30 Z" '
                  f'fill="{HAIR}" stroke="{INK}" stroke-width="1.6" stroke-linejoin="round"/>')

    # Fur trim along the hood opening. A dark stroke under a white stroke gives the line art.
    trim = "M-29,18 C-34,-10 -22,-34 0,-34.5 C22,-35 34,-10 29,18"
    fluff = "".join(
        f'<circle cx="{29*math.cos(a):.1f}" cy="{-10+25*math.sin(a):.1f}" r="3.4" fill="{FUR}"/>'
        for a in [math.radians(x) for x in range(-170, -5, 22)]
    )
    trim_svg = (f'<path d="{trim}" fill="none" stroke="{INK}" stroke-width="10.5" stroke-linecap="round"/>'
                f'<path d="{trim}" fill="none" stroke="{FUR}" stroke-width="7" stroke-linecap="round"/>'
                f'<path d="M-27,14 C-31,-8 -21,-30 -6,-32.5" fill="none" stroke="{FUR_SHADE}" stroke-width="2.4" stroke-linecap="round"/>'
                f'{fluff}')
    layers.append(g(trim_svg, layer="fur-trim"))
    return "".join(layers)


# ---------------------------------------------------------------- body parts


def capsule(x1: float, y1: float, x2: float, y2: float, w: float) -> str:
    """A rounded limb from one joint to the next, as a path."""
    ang = math.atan2(y2 - y1, x2 - x1)
    nx, ny = -math.sin(ang) * w / 2, math.cos(ang) * w / 2
    return (f"M{x1+nx:.2f},{y1+ny:.2f} L{x2+nx:.2f},{y2+ny:.2f} "
            f"A{w/2:.2f},{w/2:.2f} 0 0 0 {x2-nx:.2f},{y2-ny:.2f} "
            f"L{x1-nx:.2f},{y1-ny:.2f} A{w/2:.2f},{w/2:.2f} 0 0 0 {x1+nx:.2f},{y1+ny:.2f} Z")


def leg(svg: Svg, hx: float, hy: float, thigh: float, knee: float, far: bool = False,
        thigh_len: float = 11, shin_len: float = 11, facing: int = 1) -> str:
    """A leg from the hip. Angles are degrees from straight down. Positive is forward."""
    a1 = math.radians(thigh) * facing
    kx, ky = hx + math.sin(a1) * thigh_len, hy + math.cos(a1) * thigh_len
    a2 = math.radians(thigh - knee) * facing
    fx, fy = kx + math.sin(a2) * shin_len, ky + math.cos(a2) * shin_len
    base, shade = (TIGHTS_SHADE, TIGHTS_SHADE) if far else (TIGHTS, TIGHTS_SHADE)
    out = [cel(svg, capsule(hx, hy, kx, ky, 8.5), base, shade, f"M{hx-20},{hy} L{hx-1*facing},{hy-20} L{hx-1*facing},{hy+40} L{hx-20},{hy+40} Z"),
           cel(svg, capsule(kx, ky, fx, fy, 7.5), base, shade, f"M{kx-20},{ky} L{kx-1*facing},{ky-20} L{kx-1*facing},{ky+40} L{kx-20},{ky+40} Z")]
    # Boot: a rounded toe that points along the facing, with a fur cuff.
    boot_ang = math.degrees(a2) * 0.6
    boot = (f"M-4.5,-6 L4.5,-6 L5,2 C{8*facing+5:.1f},2 {11*facing:.1f},5 {10*facing:.1f},8 "
            f"L-5,8 C-6,4 -5.5,0 -4.5,-6 Z") if facing else ""
    boot_base, boot_shade = (BOOT_SHADE, BOOT_SHADE) if far else (BOOT, BOOT_SHADE)
    cuff = (f'<rect x="-6" y="-9" width="12" height="5.5" rx="2.6" fill="{FUR if not far else FUR_SHADE}" '
            f'stroke="{INK}" stroke-width="{LINE}"/>')
    out.append(g(cel(svg, boot, boot_base, boot_shade, "M-20,4 L20,4 L20,20 L-20,20 Z") + cuff,
                 tx=fx, ty=fy, rot=-boot_ang * 0.3))
    return "".join(out)


def arm(svg: Svg, sx: float, sy: float, upper: float, fore: float, far: bool = False,
        length: float = 10) -> tuple[str, tuple[float, float]]:
    """An arm in a red sleeve with a fur cuff and a hand. Returns the hand point."""
    a1 = math.radians(upper)
    ex, ey = sx + math.sin(a1) * length, sy + math.cos(a1) * length
    a2 = math.radians(upper + fore)
    hx, hy = ex + math.sin(a2) * length * 0.9, ey + math.cos(a2) * length * 0.9
    base = RED_SHADE if far else RED
    out = [cel(svg, capsule(sx, sy, ex, ey, 9), base, RED_SHADE, f"M{sx-30},{sy} L{sx+30},{sy+30} L{sx-30},{sy+60} Z"),
           cel(svg, capsule(ex, ey, hx, hy, 8), base, RED_SHADE, f"M{ex-30},{ey} L{ex+30},{ey+30} L{ex-30},{ey+60} Z")]
    cuff_x, cuff_y = ex + (hx - ex) * 0.78, ey + (hy - ey) * 0.78
    out.append(f'<circle cx="{cuff_x:.2f}" cy="{cuff_y:.2f}" r="5" fill="{FUR if not far else FUR_SHADE}" stroke="{INK}" stroke-width="{LINE}"/>')
    out.append(f'<circle cx="{hx:.2f}" cy="{hy:.2f}" r="4.2" fill="{SKIN if not far else SKIN_SHADE}" stroke="{INK}" stroke-width="{LINE}"/>')
    return "".join(out), (hx, hy)


def bell(svg: Svg, cx: float, cy: float, r: float = 5.5) -> str:
    d = (f"M{cx-r:.1f},{cy+r*0.7:.1f} C{cx-r:.1f},{cy-r*0.4:.1f} {cx-r*0.6:.1f},{cy-r:.1f} {cx:.1f},{cy-r:.1f} "
         f"C{cx+r*0.6:.1f},{cy-r:.1f} {cx+r:.1f},{cy-r*0.4:.1f} {cx+r:.1f},{cy+r*0.7:.1f} "
         f"L{cx+r*1.25:.1f},{cy+r:.1f} L{cx-r*1.25:.1f},{cy+r:.1f} Z")
    return (cel(svg, d, GOLD, GOLD_SHADE, f"M{cx+r*0.2:.1f},{cy-r*2} L{cx+r*3:.1f},{cy-r*2} L{cx+r*3:.1f},{cy+r*2} L{cx+r*0.2:.1f},{cy+r*2} Z",
                GOLD_LIGHT, f"M{cx-r*0.55:.1f},{cy-r*0.5:.1f} a{r*0.3:.1f},{r*0.55:.1f} 0 1 0 0.1,0 Z", line=1.6)
            + f'<circle cx="{cx:.1f}" cy="{cy+r*1.05:.1f}" r="{r*0.3:.1f}" fill="{INK}"/>'
            + f'<circle cx="{cx:.1f}" cy="{cy-r*1.1:.1f}" r="{r*0.28:.1f}" fill="none" stroke="{INK}" stroke-width="1.2"/>')


def sack(svg: Svg, cx: float, cy: float, s: float = 1.0) -> str:
    d = (f"M{cx-14*s:.1f},{cy+12*s:.1f} C{cx-20*s:.1f},{cy-2*s:.1f} {cx-14*s:.1f},{cy-12*s:.1f} {cx-5*s:.1f},{cy-15*s:.1f} "
         f"L{cx-7*s:.1f},{cy-21*s:.1f} C{cx-2*s:.1f},{cy-19*s:.1f} {cx+3*s:.1f},{cy-19*s:.1f} {cx+8*s:.1f},{cy-22*s:.1f} "
         f"L{cx+6*s:.1f},{cy-15*s:.1f} C{cx+16*s:.1f},{cy-11*s:.1f} {cx+20*s:.1f},{cy+1*s:.1f} {cx+15*s:.1f},{cy+12*s:.1f} "
         f"C{cx+6*s:.1f},{cy+16*s:.1f} {cx-6*s:.1f},{cy+16*s:.1f} {cx-14*s:.1f},{cy+12*s:.1f} Z")
    shade = f"M{cx+3*s:.1f},{cy-30*s:.1f} C{cx+12*s:.1f},{cy-4*s:.1f} {cx+4*s:.1f},{cy+10*s:.1f} {cx-20*s:.1f},{cy+30*s:.1f} L{cx+40*s:.1f},{cy+30*s:.1f} L{cx+40*s:.1f},{cy-30*s:.1f} Z"
    tie = (f'<path d="M{cx-6.5*s:.1f},{cy-15.5*s:.1f} Q{cx:.1f},{cy-13*s:.1f} {cx+6.5*s:.1f},{cy-15.5*s:.1f}" '
           f'fill="none" stroke="{ROPE}" stroke-width="{2.6*s:.1f}" stroke-linecap="round"/>')
    # A gold star badge sewn on the sack.
    st = star_path(cx - 2 * s, cy + 1 * s, 5 * s, 2.2 * s)
    badge = f'<path d="{st}" fill="{GOLD}" stroke="{GOLD_SHADE}" stroke-width="0.9" stroke-linejoin="round"/>'
    return cel(svg, d, SACK, SACK_SHADE, shade) + tie + badge


def star_path(cx: float, cy: float, r1: float, r2: float, n: int = 5) -> str:
    pts = []
    for i in range(n * 2):
        r = r1 if i % 2 == 0 else r2
        a = math.radians(-90 + i * 180 / n)
        pts.append(f"{cx + r*math.cos(a):.2f},{cy + r*math.sin(a):.2f}")
    return "M" + " L".join(pts) + " Z"


def cape(svg: Svg, cx: float, cy: float, flap: float = 0.0, lean: float = 0.0) -> str:
    """The capelet and coat skirt, from the neck at (cx, cy). Flap blows the hem back."""
    f = flap
    d = (f"M{cx-9:.1f},{cy:.1f} C{cx-14:.1f},{cy+6:.1f} {cx-20-4*f:.1f},{cy+19.5:.1f} {cx-23-9*f:.1f},{cy+30:.1f} "
         f"C{cx-14-5*f:.1f},{cy+34:.1f} {cx+14-3*f:.1f},{cy+34:.1f} {cx+21-2*f:.1f},{cy+29:.1f} "
         f"C{cx+19.5:.1f},{cy+19.5:.1f} {cx+13:.1f},{cy+6:.1f} {cx+9:.1f},{cy:.1f} Z")
    shade = f"M{cx-40},{cy+18} C{cx-10},{cy+24} {cx+10},{cy+22} {cx+40},{cy+14} L{cx+40},{cy+50} L{cx-40},{cy+50} Z"
    light = f"M{cx-6},{cy+4} C{cx-10},{cy+10} {cx-13},{cy+16} {cx-14},{cy+22} L{cx-10},{cy+22} C{cx-9},{cy+14} {cx-7},{cy+9} {cx-3},{cy+4} Z"
    hem = (f"M{cx-23-9*f:.1f},{cy+30:.1f} C{cx-14-5*f:.1f},{cy+34:.1f} {cx+14-3*f:.1f},{cy+34:.1f} {cx+21-2*f:.1f},{cy+29:.1f}")
    hem_svg = (f'<path d="{hem}" fill="none" stroke="{INK}" stroke-width="9.5" stroke-linecap="round"/>'
               f'<path d="{hem}" fill="none" stroke="{FUR}" stroke-width="6.5" stroke-linecap="round"/>')
    # The front seam of the coat with fur, down the middle.
    seam = (f'<path d="M{cx+lean:.1f},{cy+7:.1f} L{cx+lean*1.4:.1f},{cy+30:.1f}" stroke="{INK}" stroke-width="7.5" stroke-linecap="round"/>'
            f'<path d="M{cx+lean:.1f},{cy+7:.1f} L{cx+lean*1.4:.1f},{cy+30:.1f}" stroke="{FUR}" stroke-width="4.5" stroke-linecap="round"/>')
    return cel(svg, d, RED, RED_SHADE, shade, RED_LIGHT, light) + seam + hem_svg


def collar(svg: Svg, cx: float, cy: float) -> str:
    """A fur collar that hides the neck join."""
    d = f"M{cx-12:.1f},{cy+1:.1f} C{cx-8:.1f},{cy+7:.1f} {cx+8:.1f},{cy+7:.1f} {cx+12:.1f},{cy+1:.1f} C{cx+8:.1f},{cy-3:.1f} {cx-8:.1f},{cy-3:.1f} {cx-12:.1f},{cy+1:.1f} Z"
    return cel(svg, d, FUR, FUR_SHADE, f"M{cx-20},{cy+3} L{cx+20},{cy+3} L{cx+20},{cy+12} L{cx-20},{cy+12} Z")


# ---------------------------------------------------------------- poses


def wrap(svg: Svg, w: int, h: int, body: str, title: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            f"<title>{title}</title><defs>{''.join(svg.defs)}</defs>{body}</svg>")


CELL_W, CELL_H = 160, 136
HEAD_SCALE = 0.9


def idle(blink: bool = False) -> str:
    """Sits on a ledge with the legs over the edge. The ledge is at y = 102."""
    svg = Svg()
    cx, ledge = 80, 108
    parts = []
    # Sack beside her on the ledge, behind the body.
    parts.append(g(sack(svg, cx - 30, ledge - 14, 1.0), layer="sack"))
    # Legs hang over the ledge. The thighs point at the viewer, so only the shins show.
    parts.append(g(leg(svg, cx - 6, ledge - 3, -6, -8, far=False, thigh_len=4, shin_len=13, facing=1)
                   + leg(svg, cx + 6, ledge - 3, 8, 10, far=False, thigh_len=4, shin_len=13, facing=1), layer="legs"))
    # Coat.
    neck_y = ledge - 34
    parts.append(g(cape(svg, cx, neck_y, flap=0.0), layer="coat"))
    # Left arm rests on the sack. Right arm waves.
    a_left, _ = arm(svg, cx - 10, neck_y + 6, 40, 20)
    a_right, _ = arm(svg, cx + 10, neck_y + 6, 112, 40)
    parts.append(g(a_left, layer="arm-left"))
    parts.append(g(collar(svg, cx, neck_y) + bell(svg, cx, neck_y + 8, 5.2), layer="bell"))
    parts.append(g(head(svg, Face(turn=0.15, mouth="open", blink=blink), hood_swing=0.0),
                   tx=cx, ty=neck_y - 23, sx=HEAD_SCALE, sy=HEAD_SCALE, layer="head"))
    parts.append(g(a_right, layer="arm-right"))
    return wrap(svg, CELL_W, CELL_H, "".join(parts), "Chrysaki Padoru, idle")


# Run cycle, 8 frames. Each row: near thigh, near knee, far thigh, far knee, bob, near arm, far arm.
GAIT = [
    (42, 8, -34, 46, 0.0, -40, 40),
    (24, 24, -16, 78, -2.2, -20, 20),
    (2, 50, 10, 92, -3.4, 0, 0),
    (-22, 70, 32, 40, -1.8, 20, -20),
    (-34, 46, 42, 8, 0.0, 40, -40),
    (-16, 78, 24, 24, -2.2, 20, -20),
    (10, 92, 2, 50, -3.4, 0, 0),
    (32, 40, -22, 70, -1.8, -20, 20),
]


def sled(svg: Svg, x: float, y: float, tilt: float) -> str:
    """A small wooden sled with the sack on it. (x, y) is the front tip of the runner."""
    runner = (f"M{x-60:.1f},{y:.1f} L{x-6:.1f},{y:.1f} C{x+2:.1f},{y:.1f} {x+4:.1f},{y-6:.1f} {x-1:.1f},{y-9:.1f}")
    body = cel(svg, f"M{x-62:.1f},{y-12:.1f} L{x-6:.1f},{y-12:.1f} L{x-9:.1f},{y-6:.1f} L{x-60:.1f},{y-6:.1f} Z",
               WOOD, WOOD_SHADE, f"M{x-70:.1f},{y-9:.1f} L{x+10:.1f},{y-9:.1f} L{x+10:.1f},{y:.1f} L{x-70:.1f},{y:.1f} Z")
    struts = "".join(f'<path d="M{x-p:.1f},{y-6:.1f} L{x-p:.1f},{y:.1f}" stroke="{INK}" stroke-width="2.2"/>' for p in (50, 30, 14))
    runner_svg = (f'<path d="{runner}" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>'
                  f'<path d="{runner}" fill="none" stroke="{STEEL}" stroke-width="2.6" stroke-linecap="round"/>')
    load = sack(svg, x - 34, y - 26, 1.05)
    return g(struts + runner_svg + body + load, tx=0, ty=0, rot=0) if not tilt else \
        f'<g transform="rotate({tilt:.2f} {x-30:.1f} {y:.1f})">{struts}{runner_svg}{body}{load}</g>'


def run(i: int) -> str:
    """Runs to the right and pulls the sled on a rope. Ground is at y = 130."""
    svg = Svg()
    nt, nk, ft, fk, bob, na, fa = GAIT[i]
    ground = 130
    cx = 116
    hip_y = ground - 29 + bob
    neck_y = hip_y - 25
    lean = 4
    phase = i / len(GAIT) * 2 * math.pi
    parts = []
    # Sled bounces a little out of phase with her steps.
    sled_bob = -1.2 * max(0.0, math.sin(phase * 2 + 1.2))
    sx, sy = 66, ground + sled_bob
    parts.append(g(sled(svg, sx, sy, -1.5 * math.sin(phase * 2)), layer="sled"))
    # Far limbs first.
    far_arm, _ = arm(svg, cx - 2 + lean, neck_y + 6, 180 - 30 + fa * 0.6, -50, far=True)
    parts.append(g(far_arm, layer="arm-far"))
    parts.append(g(leg(svg, cx - 2, hip_y, ft, fk, far=True), layer="leg-far"))
    # The coat covers the top of both legs, so the near leg also goes under it.
    parts.append(g(leg(svg, cx + 2, hip_y, nt, nk, far=False), layer="leg-near"))
    parts.append(g(cape(svg, cx + lean, neck_y, flap=1.0 + 0.25 * math.sin(phase * 2), lean=1.5), layer="coat"))
    parts.append(g(collar(svg, cx + lean, neck_y) + bell(svg, cx + lean + 2, neck_y + 8, 5.0), layer="bell"))
    parts.append(g(head(svg, Face(turn=0.7, mouth="open"), hood_swing=0.4 + 0.35 * math.sin(phase * 2), hood_side=-1),
                   tx=cx + lean + 2, ty=neck_y - 23, rot=4, sx=HEAD_SCALE, sy=HEAD_SCALE, layer="head"))
    # Near arm reaches back and holds the rope.
    near_arm, hand = arm(svg, cx - 4 + lean, neck_y + 6, -55 + na * 0.25, -20)
    rope = (f'<path d="M{hand[0]:.1f},{hand[1]:.1f} Q{(hand[0]+sx)/2:.1f},{(hand[1]+sy)/2+6+sled_bob*2:.1f} {sx-1:.1f},{sy-9:.1f}" '
            f'fill="none" stroke="{INK}" stroke-width="3.6" stroke-linecap="round"/>'
            f'<path d="M{hand[0]:.1f},{hand[1]:.1f} Q{(hand[0]+sx)/2:.1f},{(hand[1]+sy)/2+6+sled_bob*2:.1f} {sx-1:.1f},{sy-9:.1f}" '
            f'fill="none" stroke="{ROPE}" stroke-width="1.8" stroke-linecap="round"/>')
    parts.insert(1, g(rope, layer="rope"))
    parts.append(g(near_arm, layer="arm-near"))
    # Snow puffs kick up behind the back foot on the contact frames.
    if i in (0, 4):
        puffs = "".join(f'<circle cx="{cx-18-k*6:.1f}" cy="{ground-2-k*2:.1f}" r="{3.2-k*0.7:.1f}" fill="{FUR}" opacity="{0.9-k*0.2:.2f}"/>' for k in range(3))
        parts.append(g(puffs, layer="snow-puff"))
    return wrap(svg, CELL_W, CELL_H, "".join(parts), f"Chrysaki Padoru, sled run frame {i+1}")


def main() -> None:
    (HERE / "padoru-idle.svg").write_text(idle(False))
    (HERE / "padoru-idle-blink.svg").write_text(idle(True))
    for i in range(len(GAIT)):
        (HERE / f"padoru-run-{i+1}.svg").write_text(run(i))
    print("wrote", 2 + len(GAIT), "pose files")


if __name__ == "__main__":
    main()
