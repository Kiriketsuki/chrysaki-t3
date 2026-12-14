#!/usr/bin/env python3
"""Builds the character sheet: idle pose, run frames and palette, as HTML.

render.py screenshots this page to a PNG with headless Chromium.
"""

from __future__ import annotations

from pathlib import Path

import rig

HERE = Path(__file__).resolve().parent

THEME_SWATCHES = [
    ("Canvas", "#0b1430", "winter navy"),
    ("Sidebar", "#0e1938", "winter navy"),
    ("Surface", "#152246", "raised card"),
    ("Accent", "#d3263b", "Santa red"),
    ("Selection", "#5a1a2c", "red wash"),
    ("Focus", "#f2c14e", "gold"),
    ("Needs you", "#f2c14e", "gold mark"),
    ("Text", "#f5f7fc", "snow white"),
    ("Muted text", "#b6c2dc", "frost"),
]

CHARACTER_SWATCHES = [
    ("Line", rig.INK), ("Skin", rig.SKIN), ("Skin shade", rig.SKIN_SHADE),
    ("Hair", rig.HAIR), ("Hair shade", rig.HAIR_SHADE), ("Hood", rig.RED),
    ("Hood shade", rig.RED_SHADE), ("Fur", rig.FUR), ("Fur shade", rig.FUR_SHADE),
    ("Bell", rig.GOLD), ("Bell shade", rig.GOLD_SHADE), ("Eyes", rig.IRIS),
    ("Sack", rig.SACK), ("Sled", rig.WOOD), ("Runner", rig.STEEL),
]


def inline(name: str, width: int) -> str:
    """Inlines one pose SVG at a display width. Each clip id gets a prefix, so ids do not clash."""
    text = (HERE / f"{name}.svg").read_text()
    prefix = name.replace("padoru-", "") + "-"
    text = text.replace('id="c', f'id="{prefix}c').replace("url(#c", f"url(#{prefix}c")
    height = round(width * rig.CELL_H / rig.CELL_W)
    return text.replace(f'width="{rig.CELL_W}" height="{rig.CELL_H}"', f'width="{width}" height="{height}"', 1)


def swatch(label: str, colour: str, note: str = "") -> str:
    return (f'<div class="sw"><span style="background:{colour}"></span>'
            f"<b>{label}</b><i>{colour}{' · ' + note if note else ''}</i></div>")


def build() -> str:
    run_frames = "".join(
        f'<figure>{inline(f"padoru-run-{i+1}", 190)}<figcaption>Run {i+1}</figcaption></figure>'
        for i in range(len(rig.GAIT))
    )
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Chrysaki Padoru character sheet</title>
<style>
  body {{ margin: 0; background: #0b1430; color: #f5f7fc; font: 14px/1.4 "Inter", "Noto Sans", sans-serif; }}
  main {{ width: 1840px; padding: 36px 40px 40px; }}
  h1 {{ margin: 0 0 4px; font-size: 28px; letter-spacing: 0.02em; }}
  h1 small {{ color: #f2c14e; font-size: 14px; margin-left: 12px; letter-spacing: 0.14em; }}
  h2 {{ margin: 28px 0 12px; font: 600 12px/1 ui-monospace, "JetBrains Mono", monospace; letter-spacing: 0.18em; color: #f2c14e; text-transform: uppercase; }}
  p.lead {{ margin: 0; color: #b6c2dc; max-width: 1200px; }}
  .row {{ display: flex; gap: 14px; align-items: flex-end; }}
  figure {{ margin: 0; background: #152246; border: 1px solid #2a3c6e; border-radius: 12px; padding: 8px 8px 6px; }}
  figcaption {{ font: 600 11px/1 ui-monospace, monospace; color: #b6c2dc; letter-spacing: 0.12em; text-align: center; padding-top: 6px; text-transform: uppercase; }}
  .ledge {{ position: relative; }}
  .ledge::after {{ content: ""; position: absolute; left: 8px; right: 8px; bottom: 33px; height: 3px; border-radius: 2px; background: linear-gradient(90deg, transparent, #f2c14e 20%, #d3263b 80%, transparent); opacity: 0.8; }}
  .mock {{ width: 640px; margin-top: 30px; background: #0b1430; border: 1px solid #2a3c6e; border-radius: 12px; padding: 18px 18px 22px; position: relative; }}
  .mock .composer {{ margin-top: 90px; height: 64px; border-radius: 10px; background: #121f42; box-shadow: 0 0 0 1px rgba(211, 38, 59, 0.5), 0 0 22px -8px rgba(242, 193, 78, 0.6); color: #8f9cbc; padding: 12px 14px; font-size: 13px; }}
  .mock .sit {{ position: absolute; right: 48px; top: 27px; }}
  .mock .runner {{ position: absolute; left: 60px; top: 11px; }}
  .note {{ color: #b6c2dc; font-size: 12px; margin-top: 8px; }}
  .sws {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px 18px; }}
  .sw {{ display: grid; grid-template-columns: 40px 1fr; grid-template-rows: auto auto; column-gap: 10px; align-items: center; }}
  .sw span {{ grid-row: span 2; width: 40px; height: 40px; border-radius: 8px; border: 1px solid rgba(245, 247, 252, 0.25); }}
  .sw b {{ font-size: 13px; }}
  .sw i {{ font: 11px/1.2 ui-monospace, monospace; color: #b6c2dc; font-style: normal; }}
  .cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 40px; }}
</style></head><body><main>
<h1>Chrysaki Padoru <small>CHARACTER SHEET · TASTE GATE</small></h1>
<p class="lead">Original chibi Santa drawn from scratch as layered SVG: red hood with a fur trim and pom-pom, red coat and cape, gold bell, a sack with a gold star, and a wooden sled. Cel style: clean line art, two-tone shading, eye highlights.</p>

<h2>Idle · sits on the composer edge and sways</h2>
<div class="row">
  <figure class="ledge">{inline("padoru-idle", 420)}<figcaption>Idle</figcaption></figure>
  <figure class="ledge">{inline("padoru-idle-blink", 420)}<figcaption>Idle, blink</figcaption></figure>
  <div>
    <div class="mock">
      <div class="sit">{inline("padoru-idle", 120)}</div>
      <div class="runner">{inline("padoru-run-1", 120)}</div>
      <div class="composer">Ask anything…</div>
    </div>
    <div class="note">Real size beside a composer: idle sits on the right edge. While a turn works, the sled run plays on the left.</div>
  </div>
</div>

<h2>Sled run · 8 frames while a turn works</h2>
<div class="row">{run_frames}</div>

<div class="cols">
  <div><h2>Theme palette</h2><div class="sws">{"".join(swatch(*s) for s in THEME_SWATCHES)}</div></div>
  <div><h2>Character palette</h2><div class="sws">{"".join(swatch(*s) for s in CHARACTER_SWATCHES)}</div></div>
</div>
</main></body></html>
"""


def main() -> None:
    out = HERE / "build" / "character-sheet.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(build())
    print(out)


if __name__ == "__main__":
    main()
