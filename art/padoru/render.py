#!/usr/bin/env python3
"""Renders the Chrysaki Padoru theme images.

Commands:
  scene             Draw scene.svg and render it to themes/chrysaki-padoru.webp.
  theme             Build art/padoru/chrysaki-padoru.template.json from chrysaki-padoru.css and
                    the palette below. The JSON holds a marker, not the Padoru image.
  prepare SOURCE    Cut the Padoru image out of its background and shrink it to
                    local-art/padoru/padoru.webp, for the install script.

The repo ships no Padoru art. The prepare command reads an image that the user
saves in local-art/padoru/, and it writes only into that ignored folder.

Needs resvg and ImageMagick 7 (magick) on the PATH.
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import scene
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SCENE_WEBP = ROOT / "themes" / "chrysaki-padoru.webp"
LOCAL_DIR = ROOT / "local-art" / "padoru"
PADORU_WEBP = LOCAL_DIR / "padoru.webp"

# The install script embeds the image in the theme CSS, which holds at most
# 100,000 characters. 200 px high keeps the image near 15 KB.
PADORU_HEIGHT = 200
SCENE_QUALITY = 86
SIZE_CAP = 4 * 1024 * 1024
THEME_JSON = ROOT / "art" / "padoru" / "chrysaki-padoru.template.json"
CSS_SOURCE = HERE / "chrysaki-padoru.css"
# The install script needs room for the Padoru data URL, which is near 17,000 characters.
CSS_BUDGET = 70_000
PADORU_MARKER = "/* @@PADORU@@ */"
SEED = 1225

PALETTE = {
    "canvas": "#0b1430", "chrome": "#0a1229", "toolbar": "#0e1938", "toolbarForeground": "#f5f7fc",
    "toolbarBorder": "#22325e", "toolbarControl": "#152246", "toolbarControlForeground": "#f5f7fc",
    "toolbarControlHover": "#1d2c58", "surface": "#111c3e", "surfaceRaised": "#152246",
    "surfaceOverlay": "#1b2a54", "text": "#f5f7fc", "textMuted": "#b6c2dc", "border": "#2a3c6e",
    "input": "#13204a", "focus": "#f2c14e", "accent": "#d3263b", "accentForeground": "#f5f7fc",
    "secondary": "#152246", "secondaryForeground": "#f5f7fc", "muted": "#111c3e",
    "mutedForeground": "#b6c2dc", "placeholder": "#8492b4", "secondaryLabel": "#b6c2dc",
    "iconMuted": "#8a97ba", "error": "#ff6b7a", "errorForeground": "#ffa3ad", "errorSurface": "#3d1424",
    "warning": "#f2c14e", "warningForeground": "#f8d98a", "warningSurface": "#3a2c12",
    "update": "#7fb4f0", "updateForeground": "#b5d4f8", "updateSurface": "#13284f",
    "accentSurface": "#5a1a2c", "accentSurfaceForeground": "#f5f7fc", "messageSurface": "#5a1a2c",
    "messageForeground": "#f5f7fc", "messageAction": "#7a2438", "messageActionForeground": "#f5f7fc",
    "messageActionHover": "#93304a", "codeBackground": "#080f26", "codeForeground": "#e9edf7",
    "searchMatchBackground": "#c79a2e", "searchMatchForeground": "#0b1430",
    "searchMatchActiveBackground": "#f2c14e", "searchMatchActiveForeground": "#0b1430",
    "sidebar": "#0e1938", "sidebarForeground": "#f5f7fc", "sidebarMutedForeground": "#b6c2dc",
    "sidebarControlSurface": "#152246", "sidebarRowHover": "#1a2850", "sidebarRowActive": "#22305c",
    "sidebarRowSelected": "#5a1a2c", "sidebarBorder": "#1f2d58", "terminalBackground": "#080f26",
    "terminalForeground": "#e9edf7", "terminalCursor": "#f2c14e", "terminalSelection": "#5a1a2c",
    "terminalScrollbar": "#2a3c6e", "terminalScrollbarHover": "#8a97ba",
}


def need(tool: str) -> None:
    if shutil.which(tool) is None:
        sys.exit(f"render.py: {tool} is not on the PATH. Install it and run again.")


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def render_scene() -> None:
    need("resvg")
    need("magick")
    svg = HERE / "scene.svg"
    svg.write_text(scene.build())
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "scene.png"
        run(["resvg", str(svg), str(png)])
        run(["magick", str(png), "-quality", str(SCENE_QUALITY), "-define", "webp:method=6", str(SCENE_WEBP)])
    size = SCENE_WEBP.stat().st_size
    if size > SIZE_CAP:
        sys.exit(f"render.py: {SCENE_WEBP.name} is {size} bytes. The cap is {SIZE_CAP} bytes.")
    print(f"wrote {SCENE_WEBP.relative_to(ROOT)} ({size} bytes)")


def prepare(source: Path) -> None:
    """Clears the flat background from the four corners, trims, and shrinks."""
    need("magick")
    if not source.is_file():
        sys.exit(f"render.py: {source} does not exist.")
    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    w, h = subprocess.run(["magick", "identify", "-format", "%w %h", f"{source}[0]"],
                          check=True, capture_output=True, text=True).stdout.split()
    right, bottom = int(w) - 1, int(h) - 1
    corners = [f"color {x},{y} floodfill" for x, y in ((0, 0), (right, 0), (0, bottom), (right, bottom))]
    cmd = ["magick", f"{source}[0]", "-alpha", "set", "-fuzz", "8%", "-fill", "none"]
    for corner in corners:
        cmd += ["-draw", corner]
    cmd += ["-trim", "+repage", "-resize", f"x{PADORU_HEIGHT}", "-quality", "88",
            "-define", "webp:alpha-quality=90", str(PADORU_WEBP)]
    run(cmd)
    print(f"wrote {PADORU_WEBP.relative_to(ROOT)} ({PADORU_WEBP.stat().st_size} bytes)")


def data_url(svg: str) -> str:
    return 'url("data:image/svg+xml,' + quote(svg, safe=" =:/,.-#()") + '")'


def snow_tile() -> str:
    """Draws one 360 px snow tile. Flakes near an edge repeat on the far edge, so the tile wraps."""
    rng = random.Random(SEED)
    flakes = []
    for _ in range(34):
        x, y = rng.uniform(0, 360), rng.uniform(0, 360)
        r = rng.choice((0.9, 1.1, 1.3, 1.6, 2.1, 2.6))
        a = round(rng.uniform(0.45, 0.95), 2)
        for dx in (-360, 0, 360):
            for dy in (-360, 0, 360):
                cx, cy = x + dx, y + dy
                if -4 <= cx <= 364 and -4 <= cy <= 364:
                    flakes.append(f"<circle cx='{cx:.0f}' cy='{cy:.0f}' r='{r}' fill-opacity='{a}'/>")
    body = "".join(flakes)
    return data_url(f"<svg xmlns='http://www.w3.org/2000/svg' width='360' height='360' fill='white'>{body}</svg>")


def twinkle_layer() -> str:
    """Draws four-point glints in a 100 by 55 box that the CSS stretches over the sky."""
    rng = random.Random(SEED + 1)
    glints = []
    for i in range(16):
        x, y = rng.uniform(3, 97), rng.uniform(3, 50)
        s = rng.choice((0.5, 0.7, 0.9))
        colour = "#f2c14e" if i % 3 == 0 else "#ffffff"
        glints.append(f"<path transform='translate({x:.1f} {y:.1f}) scale({s})' fill='{colour}' "
                      "d='M0-2.4L.35-.35 2.4 0 .35.35 0 2.4-.35.35-2.4 0-.35-.35z'/>")
    body = "".join(glints)
    return data_url(f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 55' preserveAspectRatio='none'>{body}</svg>")


def build_theme() -> None:
    css = CSS_SOURCE.read_text()
    if css.count(PADORU_MARKER) != 1:
        sys.exit(f"render.py: {CSS_SOURCE.name} must hold the marker {PADORU_MARKER} exactly once.")
    css = css.replace("@@SNOW@@", snow_tile()).replace("@@TWINKLE@@", twinkle_layer())
    if "@@" in css.replace(PADORU_MARKER, ""):
        sys.exit("render.py: the CSS holds a token that the theme command does not fill.")
    if len(css) > CSS_BUDGET:
        sys.exit(f"render.py: the CSS is {len(css)} characters. The budget is {CSS_BUDGET}.")
    theme = {"name": "Chrysaki Padoru", "appearance": "dark", "canvas": PALETTE["canvas"],
             "accent": PALETTE["accent"], "colors": PALETTE, "css": css}
    THEME_JSON.write_text(json.dumps(theme, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {THEME_JSON.relative_to(ROOT)} (css {len(css)} characters)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("scene")
    sub.add_parser("theme")
    prep = sub.add_parser("prepare")
    prep.add_argument("source", type=Path)
    args = parser.parse_args()
    if args.command == "scene":
        render_scene()
    elif args.command == "theme":
        build_theme()
    else:
        prepare(args.source)


if __name__ == "__main__":
    main()
