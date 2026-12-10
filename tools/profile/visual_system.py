#!/usr/bin/env python3
"""Lirioth Teltanion illustration system ("Circuit"): tokens, motifs and an SVG audit.

This module is the single source of truth for the profile's section art. It
holds the design tokens (palette, type, grid, radii, strokes, motion), the
reusable motifs (PCB circuit traces with 45/90-degree routing, solder pads,
vias and IC packages; a scanline horizon grid; a waveform; constellation lines
as a secondary accent; and a tiny crystal lily kept as a rare creative mark)
and a conservative audit for SVG files that GitHub renders through
``<img>``: no scripts, no external resources, no SMIL, an explicit
reduced-motion rule whenever CSS animation is present and a byte budget.

The generator in ``generate_section_art.py`` composes these pieces into the
public section SVGs. The written specification lives in
``docs/profile-maintenance/ILLUSTRATION_SYSTEM.md``.

Run ``python tools/profile/visual_system.py --audit`` to check the governed
SVG files and ``--tokens`` to print the tokens as JSON.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

ROOT = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------

#: Palette: name -> (hex, role). Kevin's anchors are night #071024, cobalt and
#: cyan #38E2FF. Violet is a subtle accent only. One warm "dawn" tone marks the
#: destination of a flow (a release, a planned milestone) and stays rare.
PALETTE: dict[str, tuple[str, str]] = {
    "night-950": ("#071024", "canvas base, darkest night"),
    "night-900": ("#0a1734", "canvas gradient middle"),
    "night-850": ("#0d1c40", "card surface"),
    "night-800": ("#13264f", "raised chip and inset surface"),
    "cobalt-600": ("#2a4fd6", "deep structure lines and frame"),
    "cobalt-400": ("#5b7cff", "structure accent, grid, secondary rule"),
    "cobalt-200": ("#b3c3ff", "cobalt text tint"),
    "cyan-400": ("#38e2ff", "primary signal: verified, current, live"),
    "cyan-200": ("#a8f2ff", "cyan text tint"),
    "violet-500": ("#7a62f0", "violet structure"),
    "violet-300": ("#c3b3ff", "subtle accent only: one detail per piece"),
    "dawn-300": ("#ffb4cb", "rare warm accent: destination of a flow"),
    "lily-50": ("#f2f7ff", "primary text and crystal highlight"),
    "mist-300": ("#b8c5e0", "secondary text"),
    "mist-400": ("#93a3c6", "captions and tertiary labels"),
}

#: GitHub's own page backgrounds, used for edge-contrast notes.
GITHUB_DARK = "#0d1117"
GITHUB_LIGHT = "#ffffff"

#: Text roles must reach WCAG AA on the surfaces they sit on.
TEXT_ROLES: dict[str, tuple[str, float]] = {
    "lily-50": ("primary text", 4.5),
    "mist-300": ("secondary text", 4.5),
    "mist-400": ("caption text", 4.5),
    "cyan-200": ("cyan text tint", 4.5),
    "cyan-400": ("signal labels", 4.5),
    "violet-300": ("identity labels", 4.5),
    "cobalt-200": ("cobalt labels", 4.5),
    "dawn-300": ("planned labels", 4.5),
}
TEXT_SURFACES = ("night-950", "night-900", "night-850", "night-800")

FONT_SANS = (
    "'Segoe UI', 'Helvetica Neue', Arial, 'Noto Sans', 'Noto Sans Hebrew', "
    "sans-serif"
)
FONT_MONO = "'Cascadia Code', Consolas, 'SFMono-Regular', Menlo, monospace"

#: Type scale in SVG user units. Desktop canvases are 1200 wide and render at
#: roughly 880 CSS px; mobile canvases are 720 wide and render near 360 CSS px.
TYPE_SCALE: dict[str, dict[str, tuple[int, int, float]]] = {
    # role: (size, weight, letter-spacing)
    "desktop": {
        "display": (54, 800, 0.0),
        "title": (29, 800, 0.0),
        "lead": (22, 700, 0.0),
        "eyebrow": (13, 800, 3.0),
        "heading": (15, 800, 0.6),
        "body": (16, 500, 0.0),
        "small": (14, 500, 0.0),
        "caption": (12, 800, 1.6),
        "mono": (15, 500, 0.0),
    },
    "mobile": {
        "display": (58, 800, 0.0),
        "title": (35, 800, 0.0),
        "lead": (32, 700, 0.0),
        "eyebrow": (18, 800, 3.0),
        "heading": (25, 800, 1.0),
        "body": (23, 500, 0.0),
        "small": (21, 500, 0.0),
        "caption": (17, 800, 1.5),
        "mono": (22, 500, 0.0),
    },
}

GRID = {"unit": 8, "margin_desktop": 48, "margin_mobile": 48, "gutter": 24, "trace_angles": (0, 45, 90)}
#: Sharp, engineered corners: cards are chamfered, radii stay small.
RADII = {"canvas": 16, "canvas_mobile": 20, "card": 6, "chip": 4, "chamfer": 12, "chamfer_mobile": 18}
STROKES = {"hairline": 1.25, "trace": 2.0, "emphasis": 2.5, "frame": 2.0, "ink": 4.0}

#: Motion: calm by default. Durations in seconds, all loops are slow and small.
MOTION = {
    "ease": "cubic-bezier(.45,0,.55,1)",
    "twinkle": 6.0,
    "breathe": 8.0,
    "flow": 16.0,
    "orbit": 24.0,
    "shimmer": 10.0,
    "max_translate_px": 4,
    "max_concurrent_families": 4,
}


def color(name: str) -> str:
    """Return the hex value of a palette token.

    >>> color("cyan-400")
    '#38e2ff'
    """
    return PALETTE[name][0]


def _channel(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_value: str) -> float:
    hex_value = hex_value.lstrip("#")
    r, g, b = (int(hex_value[i : i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG 2.x contrast ratio between two hex colours.

    >>> round(contrast_ratio("#ffffff", "#000000"), 1)
    21.0
    """
    a = relative_luminance(foreground)
    b = relative_luminance(background)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def contrast_table() -> list[tuple[str, str, float]]:
    """Every text role against every surface it may sit on."""
    rows = []
    for text in TEXT_ROLES:
        for surface in TEXT_SURFACES:
            rows.append((text, surface, contrast_ratio(color(text), color(surface))))
    return rows


def tokens_as_dict() -> dict[str, object]:
    return {
        "palette": {k: {"hex": v[0], "role": v[1]} for k, v in PALETTE.items()},
        "github_backgrounds": {"dark": GITHUB_DARK, "light": GITHUB_LIGHT},
        "fonts": {"sans": FONT_SANS, "mono": FONT_MONO},
        "type_scale": {
            kind: {
                role: {"size": s, "weight": w, "letter_spacing": ls}
                for role, (s, w, ls) in scale.items()
            }
            for kind, scale in TYPE_SCALE.items()
        },
        "grid": GRID,
        "radii": RADII,
        "strokes": STROKES,
        "motion": MOTION,
    }


# ---------------------------------------------------------------------------
# Shared document pieces
# ---------------------------------------------------------------------------


def fmt(value: float) -> str:
    """Compact, deterministic number formatting for SVG output.

    >>> fmt(3.0), fmt(2.50), fmt(-0.125)
    ('3', '2.5', '-0.12')
    """
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def type_css(kind: str) -> str:
    """CSS classes for one type scale (``desktop`` or ``mobile``)."""
    scale = TYPE_SCALE[kind]
    rules = []
    for role, (size, weight, spacing) in scale.items():
        family = FONT_MONO if role == "mono" else FONT_SANS
        tracking = f";letter-spacing:{fmt(spacing)}px" if spacing else ""
        rules.append(f".t-{role}{{font:{weight} {size}px {family}{tracking}}}")
    return "".join(rules)


def motion_css() -> str:
    """Shared calm motion vocabulary with a reduced-motion override.

    Only opacity and stroke-dashoffset move; nothing animates a placement
    transform, so the verifier's transform rule always holds.
    """
    ease = MOTION["ease"]
    return (
        f".m-twinkle{{animation:ls-twinkle {fmt(MOTION['twinkle'])}s {ease} infinite}}"
        f".m-breathe{{animation:ls-breathe {fmt(MOTION['breathe'])}s {ease} infinite}}"
        f".m-flow{{animation:ls-flow {fmt(MOTION['flow'])}s linear infinite}}"
        f".m-orbit{{animation:ls-orbit {fmt(MOTION['orbit'])}s linear infinite}}"
        f".m-shimmer{{animation:ls-shimmer {fmt(MOTION['shimmer'])}s {ease} infinite}}"
        "@keyframes ls-twinkle{0%,100%{opacity:.35}50%{opacity:.95}}"
        "@keyframes ls-breathe{0%,100%{opacity:.55}50%{opacity:1}}"
        "@keyframes ls-flow{to{stroke-dashoffset:-200}}"
        "@keyframes ls-orbit{to{stroke-dashoffset:-100}}"
        "@keyframes ls-shimmer{0%,100%{opacity:.7}50%{opacity:1}}"
        "@media (prefers-reduced-motion: reduce){*{animation:none !important}}"
    )


def base_defs(width: int, height: int) -> str:
    """Background, cobalt corner light, scanlines and the canvas clip."""
    return (
        '<linearGradient id="ls-night" x1="0" y1="0" x2="1" y2="1">'
        f'<stop stop-color="{color("night-950")}"/>'
        f'<stop offset=".6" stop-color="{color("night-900")}"/>'
        '<stop offset="1" stop-color="#0c1d4a"/></linearGradient>'
        '<radialGradient id="ls-cobalt" cx="1" cy="1" r=".85">'
        f'<stop stop-color="{color("cobalt-600")}" stop-opacity=".2"/>'
        f'<stop offset="1" stop-color="{color("night-950")}" stop-opacity="0"/></radialGradient>'
        '<linearGradient id="ls-signal" x1="0" y1="0" x2="1" y2="0">'
        f'<stop stop-color="{color("cyan-400")}"/>'
        f'<stop offset="1" stop-color="{color("cobalt-400")}"/></linearGradient>'
        '<pattern id="ls-scan" width="6" height="6" patternUnits="userSpaceOnUse">'
        f'<path d="M0 .5H6" stroke="{color("lily-50")}" stroke-opacity=".03"/></pattern>'
        f'<clipPath id="ls-canvas-clip"><rect width="{width}" height="{height}" '
        f'rx="{RADII["canvas"]}"/></clipPath>'
    )


def canvas_layers(width: int, height: int, radius: int) -> str:
    """Night background, cobalt corner light, scanlines and a confident frame.

    The frame keeps the card edge visible on GitHub dark, where the night base
    and the page background have nearly the same luminance.
    """
    return (
        f'<rect width="{width}" height="{height}" rx="{radius}" fill="url(#ls-night)"/>'
        f'<rect width="{width}" height="{height}" rx="{radius}" fill="url(#ls-cobalt)"/>'
        f'<rect width="{width}" height="{height}" rx="{radius}" fill="url(#ls-scan)"/>'
        f'<rect x="1" y="1" width="{width - 2}" height="{height - 2}" '
        f'rx="{radius - 1}" fill="none" stroke="{color("cobalt-400")}" '
        'stroke-opacity=".7" stroke-width="2"/>'
    )


def escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def document(
    *,
    width: int,
    height: int,
    ident: str,
    title: str,
    desc: str,
    body: str,
    kind: str,
    animated: bool,
    extra_defs: str = "",
    extra_css: str = "",
    radius: int | None = None,
) -> str:
    """Assemble one complete, self-contained SVG document."""
    if radius is None:
        radius = RADII["canvas_mobile"] if kind == "mobile" else RADII["canvas"]
    css = type_css(kind) + extra_css + (motion_css() if animated else "")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-labelledby="{ident}-title {ident}-desc">\n'
        f'  <title id="{ident}-title">{escape(title)}</title>\n'
        f'  <desc id="{ident}-desc">{escape(desc)}</desc>\n'
        f"  <defs>{base_defs(width, height)}{extra_defs}<style>{css}</style></defs>\n"
        f"  {canvas_layers(width, height, radius)}\n"
        f"{body}\n"
        "</svg>\n"
    )


def text(
    x: float,
    y: float,
    content: str,
    role: str,
    fill: str,
    *,
    anchor: str = "start",
    extra: str = "",
) -> str:
    anchor_attr = "" if anchor == "start" else f' text-anchor="{anchor}"'
    return (
        f'<text x="{fmt(x)}" y="{fmt(y)}" class="t-{role}" fill="{fill}"'
        f"{anchor_attr}{extra}>{escape(content)}</text>"
    )


# ---------------------------------------------------------------------------
# Motifs
# ---------------------------------------------------------------------------


def _rotate(point: tuple[float, float], degrees: float) -> tuple[float, float]:
    rad = math.radians(degrees)
    x, y = point
    return (x * math.cos(rad) - y * math.sin(rad), x * math.sin(rad) + y * math.cos(rad))


def _poly(points: Iterable[tuple[float, float]]) -> str:
    return " ".join(f"{fmt(x)},{fmt(y)}" for x, y in points)


# Side-view lily in a unit box: bloom base at (0, 16), centre petal tip at
# (0, -46). Each petal is two facets (lit, shaded) so it reads as cut crystal.
_LILY_BACK = (
    ((-2, 12), (-13, -22), (-27, -40)),
    ((-2, 12), (-27, -40), (-21, -14)),
    ((2, 12), (13, -22), (27, -40)),
    ((2, 12), (27, -40), (21, -14)),
)
_LILY_FRONT = (
    # centre petal
    ((0, 18), (-11, -10), (0, -46)),
    ((0, 18), (11, -10), (0, -46)),
    # left petal, recurved outward and down at the tip
    ((-1, 17), (-19, -20), (-45, -27)),
    ((-1, 17), (-45, -27), (-29, -3)),
    # right petal
    ((1, 17), (19, -20), (45, -27)),
    ((1, 17), (45, -27), (29, -3)),
)
_LILY_RIBS = ((0, 18, 0, -46), (-1, 17, -45, -27), (1, 17, 45, -27))
_LILY_STAMENS = ((-15, -24), (0, -31), (15, -24))


def crystal_lily(
    cx: float,
    cy: float,
    size: float,
    *,
    accent: str = "cyan-400",
    planned: bool = False,
    stamens: bool = True,
) -> str:
    """Lirioth's crystal lily emblem, drawn in side view.

    A tall centre petal, two recurved side petals and two violet back petals,
    each split into a lit and a shaded facet, with dawn-coloured stamens and a
    short stem. ``size`` is roughly the bloom's half-height in user units.
    ``planned`` draws the same lily as a dashed outline: in this system a solid
    crystal means verified evidence and an outline means a goal.
    """
    k = size / 46
    accent_hex = color(accent)
    stroke_w = 1.3 / k
    parts: list[str] = []
    # stem and leaf
    parts.append(
        f'<path d="M0 18V44M0 34L-12 26L-2 30Z" fill="{color("cobalt-400")}" '
        f'fill-opacity="{".2" if planned else ".7"}" stroke="{color("cobalt-400")}" '
        f'stroke-opacity="{".5" if planned else ".85"}" stroke-width="{fmt(stroke_w * 1.4)}" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    )
    if planned:
        outlines = (
            "M-2 12L-13 -22L-27 -40L-21 -14Z M2 12L13 -22L27 -40L21 -14Z",
            "M0 18L-11 -10L0 -46L11 -10Z M-1 17L-19 -20L-45 -27L-29 -3Z M1 17L19 -20L45 -27L29 -3Z",
        )
        parts.append(
            f'<path d="{outlines[0]}" fill="{color("night-850")}" stroke="{accent_hex}" '
            f'stroke-opacity=".5" stroke-width="{fmt(stroke_w)}" stroke-dasharray="{fmt(3 / k)} {fmt(2.5 / k)}" '
            'stroke-linejoin="round"/>'
        )
        parts.append(
            f'<path d="{outlines[1]}" fill="{color("night-850")}" stroke="{accent_hex}" '
            f'stroke-width="{fmt(stroke_w)}" stroke-dasharray="{fmt(3 / k)} {fmt(2.5 / k)}" '
            'stroke-linejoin="round"/>'
        )
    else:
        for index, tri in enumerate(_LILY_BACK):
            tone = color("violet-500") if index % 2 == 0 else color("violet-300")
            opacity = ".95" if index % 2 == 0 else ".6"
            parts.append(f'<polygon points="{_poly(tri)}" fill="{tone}" fill-opacity="{opacity}"/>')
        for index, tri in enumerate(_LILY_FRONT):
            tone = accent_hex if index % 2 == 0 else color("cobalt-400")
            opacity = ".95" if index % 2 == 0 else ".85"
            parts.append(f'<polygon points="{_poly(tri)}" fill="{tone}" fill-opacity="{opacity}"/>')
    ribs = "".join(f"M{x1} {y1}L{x2} {y2}" for x1, y1, x2, y2 in _LILY_RIBS)
    parts.append(
        f'<path d="{ribs}" stroke="{color("lily-50")}" stroke-opacity="{".3" if planned else ".6"}" '
        f'stroke-width="{fmt(stroke_w * 0.8)}"/>'
    )
    if stamens:
        for sx, sy in _LILY_STAMENS:
            parts.append(
                f'<path d="M0 10Q{fmt(sx * 0.4)} {fmt(sy * 0.4)} {sx} {sy}" fill="none" '
                f'stroke="{color("dawn-300")}" stroke-width="{fmt(stroke_w)}"/>'
                f'<ellipse cx="{sx}" cy="{sy}" rx="2.6" ry="1.6" fill="{color("dawn-300")}"/>'
            )
    return (
        f'<g transform="translate({fmt(cx)} {fmt(cy)}) scale({fmt(k)})">'
        + "".join(parts)
        + "</g>"
    )


def sparkle(cx: float, cy: float, r: float, fill: str, *, css: str = "", delay: float | None = None) -> str:
    """A slim four-point lens sparkle (taller than wide).

    It is intentionally different from the signature's star, which stays owned
    by the KC star LT generator.
    """
    w = r * 0.22
    h = r * 0.62
    d = (
        f"M{fmt(cx)} {fmt(cy - r)}L{fmt(cx + w)} {fmt(cy - w)}L{fmt(cx + h)} {fmt(cy)}"
        f"L{fmt(cx + w)} {fmt(cy + w)}L{fmt(cx)} {fmt(cy + r)}L{fmt(cx - w)} {fmt(cy + w)}"
        f"L{fmt(cx - h)} {fmt(cy)}L{fmt(cx - w)} {fmt(cy - w)}Z"
    )
    cls = f' class="{css}"' if css else ""
    style = f' style="animation-delay:{fmt(delay)}s"' if delay is not None else ""
    return f'<path d="{d}" fill="{fill}"{cls}{style}/>'


@dataclass(frozen=True)
class Star:
    x: float
    y: float
    r: float = 1.8


def constellation(
    stars: Sequence[Star],
    edges: Sequence[tuple[int, int]],
    *,
    line: str = "cobalt-400",
    dot: str = "cyan-200",
    animated: bool = False,
    line_opacity: float = 0.35,
) -> str:
    """Thin constellation lines with star dots; dots twinkle when animated."""
    path = "".join(
        f"M{fmt(stars[a].x)} {fmt(stars[a].y)}L{fmt(stars[b].x)} {fmt(stars[b].y)}"
        for a, b in edges
    )
    parts = [
        f'<path d="{path}" fill="none" stroke="{color(line)}" '
        f'stroke-opacity="{fmt(line_opacity)}" stroke-width="1"/>'
    ] if edges else []
    for index, star in enumerate(stars):
        cls = ' class="m-twinkle"' if animated else ""
        delay = f' style="animation-delay:-{fmt((index * 1.7) % MOTION["twinkle"])}s"' if animated else ""
        parts.append(
            f'<circle cx="{fmt(star.x)}" cy="{fmt(star.y)}" r="{fmt(star.r)}" '
            f'fill="{color(dot)}"{cls}{delay}/>'
        )
    return "<g>" + "".join(parts) + "</g>"


def horizon_grid(
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    rows: int = 7,
    columns: int = 13,
    ident: str = "ls-horizon",
) -> tuple[str, str]:
    """Synthwave perspective grid fading toward the horizon.

    Returns ``(defs, markup)``. Horizontal lines bunch toward the horizon at the
    top edge; vertical lines converge to a vanishing point above the centre.
    """
    vx = x + width / 2
    defs = (
        f'<linearGradient id="{ident}" x1="0" y1="{fmt(y)}" x2="0" y2="{fmt(y + height)}" '
        'gradientUnits="userSpaceOnUse">'
        f'<stop stop-color="{color("cobalt-400")}" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="{color("cobalt-400")}" stop-opacity=".34"/></linearGradient>'
        f'<clipPath id="{ident}-clip"><rect x="{fmt(x)}" y="{fmt(y)}" '
        f'width="{fmt(width)}" height="{fmt(height)}"/></clipPath>'
    )
    d = []
    for i in range(1, rows + 1):
        t = (i / rows) ** 2
        yy = y + height * t
        d.append(f"M{fmt(x)} {fmt(yy)}H{fmt(x + width)}")
    for j in range(columns + 1):
        bx = x - width * 0.5 + (2 * width) * j / columns
        d.append(f"M{fmt(vx)} {fmt(y)}L{fmt(bx)} {fmt(y + height)}")
    markup = (
        f'<path d="{"".join(d)}" fill="none" stroke="url(#{ident})" '
        f'stroke-width="1" clip-path="url(#{ident}-clip)"/>'
    )
    return defs, markup


def waveform(
    x: float,
    y: float,
    width: float,
    amplitude: float,
    *,
    bars: int = 64,
    stroke: str = "url(#ls-signal)",
    stroke_width: float = 2.2,
    css: str = "",
) -> str:
    """A deterministic audio waveform drawn as one path of rounded bars."""
    step = width / (bars - 1)
    d = []
    for i in range(bars):
        t = i / (bars - 1)
        envelope = math.sin(math.pi * t) ** 0.6
        signal = abs(
            0.55 * math.sin(i * 0.61)
            + 0.3 * math.sin(i * 1.73 + 1.1)
            + 0.15 * math.sin(i * 3.07 + 0.4)
        )
        h = max(1.0, amplitude * envelope * (0.25 + 0.75 * signal))
        bx = x + i * step
        d.append(f"M{fmt(bx)} {fmt(y - h)}V{fmt(y + h)}")
    cls = f' class="{css}"' if css else ""
    return (
        f'<path d="{"".join(d)}" fill="none" stroke="{stroke}" '
        f'stroke-width="{fmt(stroke_width)}" stroke-linecap="round"{cls}/>'
    )


def route(x1: float, y1: float, x2: float, y2: float, *, split: float = 0.5) -> list[tuple[float, float]]:
    """45/90-degree PCB routing between two points.

    The long axis is split into two straight legs joined by one 45-degree
    diagonal that absorbs the short axis.

    >>> route(0, 0, 100, 20)
    [(0, 0), (40.0, 0), (60.0, 20), (100, 20)]
    >>> route(0, 0, 0, 50)
    [(0, 0), (0, 50)]
    """
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 or dy == 0:
        return [(x1, y1), (x2, y2)]
    sx, sy = math.copysign(1, dx), math.copysign(1, dy)
    if abs(dx) >= abs(dy):
        leg = (abs(dx) - abs(dy)) * split
        a = (x1 + sx * leg, y1)
        b = (a[0] + sx * abs(dy), y2)
    else:
        leg = (abs(dy) - abs(dx)) * split
        a = (x1, y1 + sy * leg)
        b = (x2, a[1] + sy * abs(dx))
    return [(x1, y1), a, b, (x2, y2)]


def polyline_d(points: Sequence[tuple[float, float]]) -> str:
    head, *tail = points
    return f"M{fmt(head[0])} {fmt(head[1])}" + "".join(f"L{fmt(x)} {fmt(y)}" for x, y in tail)


def trace(
    points: Sequence[tuple[float, float]],
    *,
    stroke: str = "cobalt-400",
    width: float = STROKES["trace"],
    opacity: float = 0.85,
    pulse: bool = False,
    delay: float = 0.0,
) -> str:
    """A copper trace with mitred corners; ``pulse`` adds a travelling signal."""
    d = polyline_d(points)
    out = (
        f'<path d="{d}" fill="none" stroke="{color(stroke)}" stroke-opacity="{fmt(opacity)}" '
        f'stroke-width="{fmt(width)}" stroke-linejoin="miter" stroke-linecap="square"/>'
    )
    if pulse:
        out += (
            f'<path d="{d}" fill="none" pathLength="100" stroke="{color("cyan-400")}" '
            f'stroke-width="{fmt(width + 0.6)}" stroke-dasharray="6 94" stroke-linecap="square" '
            f'class="m-orbit" style="animation-delay:-{fmt(delay)}s"/>'
        )
    return out


def pad(x: float, y: float, *, r: float = 5.0, filled: bool = True, stroke: str = "cyan-400") -> str:
    """Solder pad. Filled means connected and verified; hollow means planned."""
    inner = (
        f'<circle cx="{fmt(x)}" cy="{fmt(y)}" r="{fmt(r * 0.45)}" fill="{color(stroke)}"/>'
        if filled
        else ""
    )
    return (
        f'<circle cx="{fmt(x)}" cy="{fmt(y)}" r="{fmt(r)}" fill="{color("night-950")}" '
        f'stroke="{color(stroke)}" stroke-width="{fmt(max(1.6, r * 0.38))}"/>{inner}'
    )


def via(x: float, y: float, *, r: float = 3.2, stroke: str = "cobalt-400") -> str:
    return (
        f'<circle cx="{fmt(x)}" cy="{fmt(y)}" r="{fmt(r)}" fill="none" '
        f'stroke="{color(stroke)}" stroke-width="1.6"/>'
    )


def chamfer_path(x: float, y: float, w: float, h: float, c: float) -> str:
    """Rectangle with two 45-degree cut corners (top-right, bottom-left)."""
    return (
        f"M{fmt(x)} {fmt(y)}H{fmt(x + w - c)}L{fmt(x + w)} {fmt(y + c)}V{fmt(y + h)}"
        f"H{fmt(x + c)}L{fmt(x)} {fmt(y + h - c)}Z"
    )


def panel(
    x: float,
    y: float,
    w: float,
    h: float,
    accent: str,
    *,
    chamfer: float = RADII["chamfer"],
    width: float = STROKES["emphasis"],
    planned: bool = False,
    fill: str = "night-850",
) -> str:
    """Chamfered card. Planned panels use a dashed edge."""
    dash = ' stroke-dasharray="8 6"' if planned else ""
    return (
        f'<path class="card" d="{chamfer_path(x, y, w, h, chamfer)}" fill="{color(fill)}" '
        f'stroke="{color(accent)}" stroke-width="{fmt(width)}" stroke-linejoin="miter"{dash}/>'
    )


def ic_chip(x: float, y: float, w: float, h: float, *, pins: int = 6, accent: str = "cyan-400") -> str:
    """A square IC package with pins on all four sides and a pin-one notch."""
    pin = 9.0
    parts = []
    for i in range(pins):
        px = x + w * (i + 1) / (pins + 1)
        py = y + h * (i + 1) / (pins + 1)
        parts.append(f"M{fmt(px)} {fmt(y - pin)}V{fmt(y)}M{fmt(px)} {fmt(y + h)}V{fmt(y + h + pin)}")
        parts.append(f"M{fmt(x - pin)} {fmt(py)}H{fmt(x)}M{fmt(x + w)} {fmt(py)}H{fmt(x + w + pin)}")
    return (
        f'<path d="{"".join(parts)}" stroke="{color("cobalt-200")}" stroke-width="2.4" stroke-linecap="square"/>'
        f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" rx="{RADII["chip"]}" '
        f'fill="{color("night-800")}" stroke="{color(accent)}" stroke-width="{STROKES["emphasis"]}"/>'
        f'<circle cx="{fmt(x + 12)}" cy="{fmt(y + 12)}" r="3.5" fill="{color(accent)}"/>'
    )


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

#: Files governed by the illustration system. Generated art must pass every
#: rule; the retained library is audited for safety and weight.
GENERATED_FILES: tuple[str, ...] = (
    "assets/profile-banner-animated.svg",
    "assets/profile-banner-static.svg",
    "assets/profile-banner-mobile-animated.svg",
    "assets/profile-banner-mobile-static.svg",
    "assets/engineering-orbit-animated.svg",
    "assets/engineering-orbit-mobile.svg",
    "assets/engineering-orbit-mobile-static.svg",
    "assets/learning-roadmap-animated.svg",
    "assets/learning-roadmap-mobile.svg",
    "assets/novafit-trust-system-animated.svg",
    "assets/novafit-trust-system-mobile.svg",
    "assets/visuals/footer.svg",
)

#: Byte budgets. Art with an embedded portrait gets a larger allowance.
BUDGET_DEFAULT = 64 * 1024
BUDGET_WITH_RASTER = 96 * 1024
BUDGET_LIBRARY = 128 * 1024

FORBIDDEN = (
    (re.compile(r"<script\b", re.I), "contains <script>"),
    (re.compile(r"<foreignObject\b", re.I), "contains <foreignObject>"),
    (re.compile(r"""(?:xlink:)?href\s*=\s*["'](?:https?:)?//""", re.I), "references an external URL"),
    (re.compile(r"url\(\s*['\"]?(?:https?:)?//", re.I), "references an external url()"),
    (re.compile(r"@import\b", re.I), "uses @import"),
    (re.compile(r"\son[a-z]+\s*=", re.I), "has an inline event handler"),
)
SMIL = re.compile(r"<(?:animate|animateMotion|animateTransform|set)\b", re.I)
CSS_ANIMATION = re.compile(r"@keyframes\b", re.I)
REDUCED = re.compile(
    r"@media\s*\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)\s*\{[^}]*animation\s*:\s*none\s*!important",
    re.I,
)
HEBREW = re.compile(r"[֐-׿]")
LATIN = re.compile(r"[A-Za-z]")
SVG_NS = "{http://www.w3.org/2000/svg}"


@dataclass(frozen=True)
class Finding:
    path: str
    message: str
    #: "fail" blocks the audit; "pending" records known debt in the retained
    #: library that a later wave must convert (it never applies to generated art).
    level: str = "fail"


def audit_svg(path: Path, *, generated: bool) -> list[Finding]:
    """Return the rule violations for one SVG file."""
    rel = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.name
    findings: list[Finding] = []
    raw = path.read_bytes()
    source = raw.decode("utf-8")
    has_raster = "data:image/" in source
    budget = (
        (BUDGET_WITH_RASTER if has_raster else BUDGET_DEFAULT) if generated else BUDGET_LIBRARY
    )
    if len(raw) > budget:
        findings.append(Finding(rel, f"is {len(raw)} bytes; budget is {budget}"))
    for pattern, message in FORBIDDEN:
        if pattern.search(source):
            findings.append(Finding(rel, message))
    if SMIL.search(source):
        findings.append(
            Finding(
                rel,
                "uses SMIL animation, which reduced motion cannot stop",
                "fail" if generated else "pending",
            )
        )
    if CSS_ANIMATION.search(source) and not REDUCED.search(source):
        findings.append(Finding(rel, "animates without a reduced-motion animation:none rule"))
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as error:
        findings.append(Finding(rel, f"is not valid XML: {error}"))
        return findings
    if generated:
        if root.get("role") != "img" or not root.get("aria-labelledby"):
            findings.append(Finding(rel, "needs role='img' and aria-labelledby"))
        if root.find(f"{SVG_NS}title") is None or root.find(f"{SVG_NS}desc") is None:
            findings.append(Finding(rel, "needs <title> and <desc>"))
        if not root.get("viewBox"):
            findings.append(Finding(rel, "needs a viewBox"))
    for node in root.iter(f"{SVG_NS}text"):
        content = "".join(node.itertext())
        if HEBREW.search(content) and not LATIN.search(content):
            if node.get("direction") != "rtl":
                findings.append(Finding(rel, f"Hebrew-only text without direction='rtl': {content!r}"))
    return findings


def audit(paths: Iterable[Path] | None = None) -> list[Finding]:
    """Audit generated art strictly and the retained section library safely."""
    findings: list[Finding] = []
    generated = {ROOT / p for p in GENERATED_FILES}
    if paths is None:
        library = sorted((ROOT / "assets" / "visuals").glob("*.svg"))
        paths = sorted(generated) + library
    for path in paths:
        findings.extend(audit_svg(path, generated=path in generated))
    return findings


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--audit", action="store_true", help="audit governed SVG files")
    parser.add_argument("--tokens", action="store_true", help="print tokens as JSON")
    parser.add_argument("--contrast", action="store_true", help="print the contrast table")
    args = parser.parse_args(argv)
    if args.tokens:
        print(json.dumps(tokens_as_dict(), indent=2))
    if args.contrast:
        for text_name, surface, ratio in contrast_table():
            print(f"{text_name:11} on {surface:10} {ratio:5.2f}:1")
        for name in PALETTE:
            print(
                f"{name:11} vs GitHub dark {contrast_ratio(color(name), GITHUB_DARK):5.2f}:1"
                f"  light {contrast_ratio(color(name), GITHUB_LIGHT):5.2f}:1"
            )
    if args.audit:
        findings = audit()
        failures = [f for f in findings if f.level == "fail"]
        for finding in findings:
            print(f"[{finding.level.upper()}] {finding.path}: {finding.message}")
        if failures:
            return 1
        pending = len(findings) - len(failures)
        print(f"Illustration audit passed ({pending} pending library item(s)).")
    if not (args.audit or args.tokens or args.contrast):
        parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
