#!/usr/bin/env python3
"""Generate the public profile section art from the illustration system.

Every file written here is composed only from ``visual_system`` tokens and
motifs in the "Circuit" direction: PCB traces routed at 45 and 90 degrees,
solder pads, vias, IC packages, chamfered panels, a scanline horizon and a
waveform, with constellation lines as a quiet secondary accent. The words on
each piece are kept identical to the reviewed copy they replace; only the
drawing changes.

The KC star LT signature inside the four banners is not drawn here. The banner
skeleton carries a placeholder and the signature generator's own
``update_banner_source`` inserts the canonical strokes, star and animation, so
``generate_signature_assets.py --check`` stays the authority for the mark. The
footer places the same mark, static, in its signature slot.

Usage::

    python tools/profile/generate_section_art.py          # write
    python tools/profile/generate_section_art.py --check  # fail on drift
"""

from __future__ import annotations

import argparse
import base64
import math
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import generate_signature_assets as signature  # noqa: E402
import visual_system as vs  # noqa: E402
from visual_system import Star, color, fmt  # noqa: E402

ROOT = vs.ROOT
ASSETS = ROOT / "assets"
PORTRAIT = ASSETS / "brand" / "kevin-avatar-cameo.png"

# Simple 24-unit line glyphs. They replace emoji, which render differently on
# every platform and cannot be recoloured to the palette.
GLYPHS = {
    "code": "M8 7 3 12l5 5M16 7l5 5-5 5M14 5l-4 14",
    "database": (
        "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3ZM4 6v12c0 1.7 3.6 3 8 3"
        "s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"
    ),
    "globe": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18ZM3 12h18M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18",
    "check": "M4 4h16v16H4ZM7.5 12.5l3 3 6-7",
    "bars": "M3 20h18M6 17v-6M10 17V6M14 17v-8M18 17v-5",
    "lock": "M6 11h12v9H6ZM8.5 11V8a3.5 3.5 0 0 1 7 0v3M12 14.5v2",
    "reason": "M4 5h16v10H10l-5 4v-4H4ZM8 9h8M8 12h5",
    "release": "M12 3v11M7.5 7.5 12 3l4.5 4.5M4 14v6h16v-6",
    "shield": "M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6ZM8.5 12l2.5 2.5 4.5-5",
    "mail": "M3 6h18v12H3ZM3 6l9 7 9-7",
    "branch": "M6 3v12M6 15a3 3 0 1 0 0 6a3 3 0 1 0 0-6ZM18 3a3 3 0 1 0 0 6a3 3 0 1 0 0-6ZM18 9v1c0 3-2 5-5 5H6",
}


def glyph(name: str, x: float, y: float, size: float, stroke: str, width: float = 2.2) -> str:
    scale = size / 24
    return (
        f'<path transform="translate({fmt(x)} {fmt(y)}) scale({fmt(scale)})" '
        f'd="{GLYPHS[name]}" fill="none" stroke="{stroke}" stroke-width="{fmt(width)}" '
        'stroke-linecap="square" stroke-linejoin="miter"/>'
    )


def tag(x: float, y: float, w: float, h: float, accent: str) -> str:
    """A sharp label plate (status tags, the demo-data notice)."""
    return (
        f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" rx="3" '
        f'fill="{color("night-800")}" stroke="{color(accent)}" stroke-width="1.6"/>'
    )


def badge(cx: float, cy: float, half: float, accent: str, inner: str, *, planned: bool = False) -> str:
    """Square component footprint holding a glyph or a pad."""
    dash = ' stroke-dasharray="5 4"' if planned else ""
    return (
        f'<rect x="{fmt(cx - half)}" y="{fmt(cy - half)}" width="{fmt(2 * half)}" '
        f'height="{fmt(2 * half)}" rx="4" fill="{color("night-800")}" '
        f'stroke="{color(accent)}" stroke-width="2"{dash}/>{inner}'
    )


def link(points, animated: bool, *, delay: float = 0.0, stroke: str = "cobalt-400", ends: bool = True) -> str:
    """A routed trace with solder pads on both ends and an optional signal pulse."""
    out = vs.trace(points, stroke=stroke, pulse=animated, delay=delay)
    if ends:
        out += vs.pad(*points[0], r=4.5) + vs.pad(*points[-1], r=4.5)
    return out


def pin_ring(cx: float, cy: float, r: float, count: int, start: float, end: float, length: float) -> str:
    """Radial pin ring around a round component (the portrait medallion)."""
    parts = []
    pads = []
    for index in range(count):
        angle = math.radians(start + (end - start) * index / (count - 1))
        x1, y1 = cx + r * math.cos(angle), cy + r * math.sin(angle)
        reach = length if index % 2 == 0 else length * 0.55
        x2, y2 = cx + (r + reach) * math.cos(angle), cy + (r + reach) * math.sin(angle)
        parts.append(f"M{fmt(x1)} {fmt(y1)}L{fmt(x2)} {fmt(y2)}")
        if index % 2 == 0:
            pads.append(vs.pad(x2, y2, r=3.2, stroke="cyan-400"))
    return (
        f'<path d="{"".join(parts)}" stroke="{color("cobalt-400")}" stroke-width="2.2"/>'
        + "".join(pads)
    )


# ---------------------------------------------------------------------------
# Banner
# ---------------------------------------------------------------------------


def portrait_uri() -> str:
    return "data:image/png;base64," + base64.b64encode(PORTRAIT.read_bytes()).decode("ascii")


def name_gradient() -> str:
    return (
        '<linearGradient id="ls-name" x1="0" y1="0" x2="1" y2="0">'
        f'<stop stop-color="{color("lily-50")}"/>'
        f'<stop offset=".55" stop-color="{color("cyan-200")}"/>'
        f'<stop offset="1" stop-color="{color("cyan-400")}"/></linearGradient>'
    )


SIGNATURE_DEFS_PLACEHOLDER = (
    '<linearGradient id="signatureInk"></linearGradient>'
    '<filter id="glow" x="-80%" y="-80%" width="260%" height="260%">'
    '<feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/>'
    '<feMergeNode in="SourceGraphic"/></feMerge></filter>'
)
SIGNATURE_GROUP_PLACEHOLDER = '<g stroke="url(#signatureInk)"></g>'


def portrait_component(cx: float, cy: float, r: float, size: float, animated: bool) -> str:
    """Portrait mounted like a round component: pin ring, frame and a signal on the rim."""
    parts = [
        pin_ring(cx, cy, r + 12, 11, -160, -20, 16),
        f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r + 12)}" fill="{color("night-850")}" '
        f'stroke="{color("cobalt-400")}" stroke-width="2.5"/>',
        f'<image x="{fmt(cx - size / 2)}" y="{fmt(cy - size / 2)}" width="{fmt(size)}" '
        f'height="{fmt(size)}" preserveAspectRatio="xMidYMid slice" '
        f'clip-path="url(#ls-portrait-clip)" href="{portrait_uri()}"/>',
        f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r)}" fill="none" '
        f'stroke="{color("cyan-400")}" stroke-width="3"/>',
    ]
    orbit_cls = ' class="m-orbit"' if animated else ' stroke-dashoffset="-62"'
    parts.append(
        f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r + 12)}" fill="none" pathLength="100" '
        f'stroke="{color("cyan-200")}" stroke-width="3.2" stroke-linecap="square" '
        f'stroke-dasharray="4 96"{orbit_cls}/>'
    )
    return "<g>" + "".join(parts) + "</g>"


def banner_desktop(animated: bool) -> str:
    width, height = 1200, 320
    horizon_defs, horizon = vs.horizon_grid(690, 246, 510, 74, rows=5, columns=16)
    defs = (
        name_gradient()
        + SIGNATURE_DEFS_PLACEHOLDER
        + horizon_defs
        + '<clipPath id="ls-portrait-clip"><circle cx="168" cy="126" r="78"/></clipPath>'
    )
    css = (
        f".b-role{{font:700 19px {vs.FONT_SANS}}}"
        f".b-alias{{font:700 23px {vs.FONT_SANS}}}"
    )
    wave_cls = "m-shimmer" if animated else ""
    circuit = "".join(
        [
            # top bus from the portrait crown to the IC package
            link([(292, 30), (600, 30), (616, 14), (880, 14), (896, 30), (1028, 30)], animated, delay=0),
            vs.via(640, 30),
            vs.via(760, 30),
            vs.ic_chip(1046, 20, 52, 40, pins=3, accent="cyan-400"),
            # IC -> plates -> horizon
            link([(1072, 69), (1072, 94)], animated, delay=6),
            link([(1072, 226), (1072, 246), (1096, 270), (1182, 270)], animated, delay=12),
            # left edge
            link([(18, 126), (54, 126)], False),
            vs.trace([(18, 126), (18, 296)], stroke="cobalt-400", opacity=0.55),
            vs.via(18, 296),
        ]
    )
    stars = [Star(1110, 296, 1.4), Star(1146, 284, 1.8), Star(1176, 302, 1.3)]
    sky = vs.constellation(stars, [(0, 1), (1, 2)], animated=animated, line_opacity=0.3)
    body = "\n".join(
        [
            f'  <g clip-path="url(#ls-canvas-clip)" opacity=".8">{horizon}</g>',
            f"  {circuit}",
            f"  {sky}",
            "  " + portrait_component(168, 126, 78, 156, animated),
            "  " + SIGNATURE_GROUP_PLACEHOLDER,
            '  <g transform="translate(300 72)">'
            + '<text x="0" y="56" class="t-display" fill="url(#ls-name)">Kevin Cusnir</text>'
            + f'<text x="2" y="96" class="b-alias" fill="{color("cobalt-200")}">'
            + "Lirioth Teltanion ✦ Creative engineering signature</text>"
            + f'<text x="2" y="136" class="b-role" fill="{color("lily-50")}">'
            + "Junior Frontend &amp; Full-Stack Developer</text>"
            + vs.text(2, 167, "React · TypeScript · Python · SQL · Accessible multilingual UX · Data honesty", "body", color("mist-300"))
            + vs.waveform(2, 196, 688, 11, bars=88, stroke_width=2.6, css=wave_cls)
            + vs.text(2, 233, "code.withPurpose()  ·  design.withPersonality()  ·  data.withHonesty()", "mono", color("cyan-200"))
            + "</g>",
            # the single, tiny crystal-lily accent of the profile
            "  " + vs.crystal_lily(1006, 271, 10),
            "  " + vs.panel(997, 94, 150, 60, "cyan-400", chamfer=10)
            + vs.text(1072, 118, "BASE", "caption", color("mist-400"), anchor="middle")
            + vs.text(1072, 140, "BEERSHEBA", "heading", color("cyan-200"), anchor="middle"),
            "  " + vs.panel(997, 166, 150, 60, "cobalt-400", chamfer=10)
            + vs.text(1072, 190, "LANGUAGES", "caption", color("mist-400"), anchor="middle")
            + vs.text(1072, 212, "ES · EN · HE", "heading", color("cobalt-200"), anchor="middle"),
        ]
    )
    return vs.document(
        width=width,
        height=height,
        ident="banner",
        title="Kevin Cusnir — Lirioth Teltanion developer banner",
        desc=(
            ("Animated" if animated else "Static")
            + " night-blue developer banner with Kevin's illustrated portrait mounted like a"
            " circuit component, the engraved KC star LT signature on a circuit-board underline"
            " with a small chip, PCB traces with solder pads, a waveform divider and frontend, full-stack, accessibility and"
            " data themes."
        ),
        body=body,
        kind="desktop",
        animated=animated,
        extra_defs=defs,
        extra_css=css,
    )


def banner_mobile(animated: bool) -> str:
    width, height = 720, 840
    horizon_defs, horizon = vs.horizon_grid(0, 600, 720, 240, rows=7, columns=14)
    defs = (
        name_gradient()
        + SIGNATURE_DEFS_PLACEHOLDER
        + horizon_defs
        + '<clipPath id="ls-portrait-clip"><circle cx="360" cy="126" r="84"/></clipPath>'
    )
    css = f".b-role{{font:700 27px {vs.FONT_SANS}}}"
    wave_cls = "m-shimmer" if animated else ""
    circuit = "".join(
        [
            link([(264, 126), (176, 126), (146, 96), (40, 96)], animated, delay=0),
            link([(456, 126), (544, 126), (574, 96), (680, 96)], animated, delay=8),
            link([(270, 168), (196, 168), (166, 198), (40, 198)], animated, delay=4),
            link([(450, 168), (524, 168), (554, 198), (680, 198)], animated, delay=12),
            vs.via(92, 96),
            vs.via(628, 96),
            # plates -> central package
            link([(203, 684), (203, 704), (233, 734), (316, 734)], animated, delay=2, ends=False),
            link([(517, 684), (517, 704), (487, 734), (404, 734)], animated, delay=10, ends=False),
        ]
    )
    stars = [Star(64, 270, 1.5), Star(100, 300, 1.2), Star(640, 280, 1.6), Star(612, 310, 1.3)]
    sky = vs.constellation(stars, [(0, 1), (2, 3)], animated=animated, line_opacity=0.3)
    body = "\n".join(
        [
            f'  <g clip-path="url(#ls-canvas-clip)" opacity=".55">{horizon}</g>',
            f"  {circuit}",
            f"  {sky}",
            "  " + portrait_component(360, 126, 84, 168, animated),
            "  " + SIGNATURE_GROUP_PLACEHOLDER,
            '  <g text-anchor="middle">'
            + '<text x="360" y="349" class="t-display" fill="url(#ls-name)">Kevin Cusnir</text>'
            + f'<text x="360" y="401" class="t-title" fill="{color("cobalt-200")}">Lirioth Teltanion ✦</text>'
            + f'<text x="360" y="452" class="b-role" fill="{color("lily-50")}">Junior Frontend &amp; Full-Stack Developer</text>'
            + f'<text x="360" y="491" class="t-body" fill="{color("mist-300")}">Creative technologist · product-minded builder</text>'
            + f'<text x="360" y="533" class="t-body" fill="{color("cyan-200")}">React · TypeScript · Python · SQL</text>'
            + f'<text x="360" y="565" class="t-body" fill="{color("cyan-200")}">Accessible multilingual UX · honest data</text>'
            + "</g>",
            "  " + vs.panel(58, 604, 290, 80, "cyan-400", chamfer=14)
            + vs.text(203, 635, "BASED IN", "caption", color("mist-400"), anchor="middle")
            + vs.text(203, 666, "BEERSHEBA, ISRAEL", "heading", color("cyan-200"), anchor="middle"),
            "  " + vs.panel(372, 604, 290, 80, "cobalt-400", chamfer=14)
            + vs.text(517, 635, "LANGUAGES", "caption", color("mist-400"), anchor="middle")
            + vs.text(517, 666, "ES · EN · HE", "heading", color("cobalt-200"), anchor="middle"),
            "  " + vs.waveform(60, 750, 160, 9, bars=22, css=wave_cls),
            "  " + vs.waveform(500, 750, 160, 9, bars=22, css=wave_cls),
            "  " + vs.ic_chip(338, 720, 44, 28, pins=2, accent="cyan-400"),
            '  <g text-anchor="middle">'
            + vs.text(360, 788, "code.withPurpose()", "mono", color("cyan-200"))
            + vs.text(360, 821, "design.withPersonality() · data.withHonesty()", "mono", color("cyan-200"))
            + "</g>",
        ]
    )
    return vs.document(
        width=width,
        height=height,
        ident="banner-mobile",
        title="Kevin Cusnir and Lirioth Teltanion mobile developer banner",
        desc=(
            ("Animated" if animated else "Static")
            + " mobile developer banner with Kevin's illustrated portrait mounted like a"
            " circuit component, the engraved KC star LT signature on a circuit-board underline,"
            " PCB traces, a waveform and his junior frontend and full-stack role."
        ),
        body=body,
        kind="mobile",
        animated=animated,
        extra_defs=defs,
        extra_css=css,
    )


def with_signature(path: Path, skeleton: str) -> str:
    """Let the signature generator insert the canonical mark, then prove stability."""
    source = signature.update_banner_source(path, skeleton)
    source = signature.update_banner_source(path, source)
    if signature.update_banner_source(path, source) != source:
        raise RuntimeError(f"Signature embedding is not stable for {path.name}")
    return source


# ---------------------------------------------------------------------------
# Engineering orbit
# ---------------------------------------------------------------------------

ORBIT_CARDS = (
    ("code", "cyan-400", "REACT · TYPESCRIPT", "accessible interfaces", "Accessible, responsive interfaces"),
    ("database", "cobalt-400", "PYTHON · SQLITE", "local tools and analytics", "Local tools and honest analytics"),
    ("globe", "cobalt-200", "ACCESSIBILITY · I18N", "EN · ES · HE · RTL", "English · Spanish · Hebrew · RTL"),
    ("check", "cyan-200", "TESTS · CI · DELIVERY", "reproducible evidence", "Reproducible engineering evidence"),
)


def orbit_desktop() -> str:
    animated = True
    parts = []
    stars = [Star(1120, 46, 1.6), Star(1160, 70, 1.3), Star(1084, 80, 1.2)]
    parts.append(vs.constellation(stars, [(0, 1), (0, 2)], animated=animated, line_opacity=0.3))
    parts.append(vs.text(48, 56, "Engineering orbit · products before isolated demos", "title", color("lily-50")))
    parts.append(
        vs.text(
            48, 84,
            "Frontend clarity, data integrity, local-first privacy, testing and delivery connected by one product mindset",
            "small", color("mist-300"),
        )
    )
    parts.append(
        vs.trace([(360, 400), (440, 400), (464, 376), (736, 376), (760, 400), (840, 400)],
                 stroke="cobalt-400", opacity=0.4, width=1.6)
    )
    parts.append(vs.via(600, 376, r=3))
    for index, (a, b) in enumerate(
        (((461, 214), (348, 160)), ((461, 290), (348, 342)), ((739, 214), (852, 160)), ((739, 290), (852, 342)))
    ):
        parts.append(link(vs.route(*a, *b), animated, delay=index * 4))
    parts.append(link([(507, 142), (507, 166)], animated, delay=2))
    parts.append(link([(693, 142), (693, 166)], animated, delay=10))
    parts.append(vs.ic_chip(470, 175, 260, 150, pins=6, accent="cyan-400"))
    parts.append(vs.waveform(506, 226, 188, 12, bars=30, stroke=color("cyan-400"), stroke_width=2.6, css="m-shimmer"))
    parts.append(vs.text(600, 278, "PRODUCT ENGINEERING", "heading", color("lily-50"), anchor="middle"))
    parts.append(vs.text(600, 303, "Build · verify · explain · ship", "small", color("mist-300"), anchor="middle"))
    positions = ((48, 118), (852, 118), (48, 300), (852, 300))
    for (icon, accent, head, detail, _mobile), (x, y) in zip(ORBIT_CARDS, positions):
        parts.append(vs.panel(x, y, 300, 84, accent, chamfer=12))
        parts.append(glyph(icon, x + 20, y + 30, 24, color(accent)))
        parts.append(vs.text(x + 60, y + 37, head, "heading", color("lily-50")))
        parts.append(vs.text(x + 60, y + 61, detail, "small", color("mist-300")))
    for icon, accent, label, cx in (("bars", "cyan-400", "DATA", 507), ("lock", "dawn-300", "PRIVACY", 693)):
        parts.append(vs.panel(cx - 64, 104, 128, 38, accent, chamfer=8, width=2))
        parts.append(glyph(icon, cx - 50, 113, 20, color(accent)))
        parts.append(vs.text(cx - 22, 129, label, "caption", color("lily-50")))
    parts.append(vs.waveform(48, 400, 300, 6, bars=40, stroke=color("cobalt-400"), stroke_width=1.8, css="m-shimmer"))
    parts.append(vs.waveform(852, 400, 300, 6, bars=40, stroke=color("cobalt-400"), stroke_width=1.8, css="m-shimmer"))
    return vs.document(
        width=1200,
        height=420,
        ident="orbit",
        title="Kevin Cusnir engineering orbit",
        desc=(
            "Frontend, Python, data, accessibility, privacy, testing and delivery connect by"
            " circuit traces to a product engineering core drawn as an IC package."
        ),
        body="  " + "\n  ".join(parts),
        kind="desktop",
        animated=animated,
    )


def orbit_mobile(animated: bool) -> str:
    parts = []
    parts.append(vs.text(360, 58, "Engineering orbit", "title", color("lily-50"), anchor="middle"))
    parts.append(vs.text(360, 92, "Products before isolated demos", "body", color("mist-300"), anchor="middle"))
    card_ys = (372, 497, 622, 747)
    parts.append(link([(71, 218), (36, 218), (36, 938), (60, 938)], animated, delay=0, ends=False))
    parts.append(link([(649, 218), (684, 218), (684, 938), (660, 938)], animated, delay=8, ends=False))
    for y in card_ys:
        parts.append(vs.trace([(36, y + 50), (60, y + 50)], stroke="cobalt-400"))
        parts.append(vs.pad(36, y + 50, r=4.5))
        parts.append(vs.trace([(684, y + 50), (660, y + 50)], stroke="cobalt-400"))
        parts.append(vs.pad(684, y + 50, r=4.5))
    parts.append(vs.pad(36, 938, r=4.5))
    parts.append(vs.pad(684, 938, r=4.5))
    parts.append(vs.ic_chip(80, 130, 560, 176, pins=4, accent="cyan-400"))
    parts.append(vs.waveform(220, 196, 280, 18, bars=40, stroke=color("cyan-400"), stroke_width=3.4,
                             css="m-shimmer" if animated else ""))
    parts.append(vs.text(360, 258, "PRODUCT ENGINEERING", "heading", color("lily-50"), anchor="middle"))
    parts.append(vs.text(360, 290, "Build · verify · explain · ship", "body", color("mist-300"), anchor="middle"))
    for (icon, accent, head, _detail, detail), y in zip(ORBIT_CARDS, card_ys):
        parts.append(vs.panel(60, y, 600, 100, accent, chamfer=18))
        parts.append(badge(112, y + 50, 28, accent, glyph(icon, 97, y + 35, 30, color(accent))))
        parts.append(vs.text(158, y + 43, head, "heading", color("lily-50")))
        parts.append(vs.text(158, y + 76, detail, "small", color("mist-300")))
    for (label, detail, accent, icon), x in zip(
        (("DATA", "Integrity first", "cyan-400", "bars"), ("PRIVACY", "Local-first care", "dawn-300", "lock")),
        (60, 375),
    ):
        parts.append(vs.panel(x, 890, 285, 96, accent, chamfer=18))
        parts.append(glyph(icon, x + 26, 914, 30, color(accent)))
        parts.append(vs.text(x + 74, 928, label, "heading", color("lily-50")))
        parts.append(vs.text(x + 74, 962, detail, "small", color("mist-300")))
    return vs.document(
        width=720,
        height=1040,
        ident="orbit-mobile",
        title=("Kevin Cusnir mobile engineering orbit" if animated else "Kevin Cusnir static mobile engineering orbit"),
        desc=(
            ("A mobile-readable" if animated else "A static reduced-motion")
            + " engineering map whose circuit buses connect React, TypeScript, Python, SQLite,"
            " accessibility, internationalization, testing, delivery, data and privacy to a"
            " product engineering core."
        ),
        body="  " + "\n  ".join(parts),
        kind="mobile",
        animated=animated,
    )


# ---------------------------------------------------------------------------
# Learning roadmap
# ---------------------------------------------------------------------------

ROADMAP = (
    ("1", "PROVEN NOW", "PORTFOLIO EVIDENCE", "cyan-400", False,
     ("React · TypeScript · Python", "a11y · i18n · tests · CI"),
     "React · TypeScript · Python · a11y · i18n · CI"),
    ("2", "DATA LAYER", "CURRENT LEARNING", "cobalt-200", True,
     ("PostgreSQL · migrations", "relational modeling"),
     "PostgreSQL · modeling · migrations · persistence"),
    ("3", "APPLICATION TRUST", "NEXT PRACTICE", "cobalt-400", True,
     ("auth · roles · validation", "integration and E2E tests"),
     "Auth · roles · validation · integration and E2E tests"),
    ("4", "PRODUCTION MILESTONE", "TARGET · PLANNED", "dawn-300", True,
     ("Docker · CI/CD · logs", "deployed demo account"),
     "Docker · CI/CD · logs · deployable demo account"),
)


def roadmap_desktop() -> str:
    animated = True
    parts = [
        vs.text(48, 56, "Current direction · from strong frontend evidence to full-stack delivery", "title", color("lily-50")),
        vs.text(48, 84, "Backend depth, durable persistence, application trust, integration testing and observable operations", "small", color("mist-300")),
    ]
    xs = (48, 344, 640, 936)
    y, w, h = 112, 264, 160
    for x1, x2 in ((312, 344), (608, 640), (904, 936)):
        parts.append(vs.trace([(x1, 192), (x2, 192)], stroke="cyan-400", pulse=animated, delay=x1 / 100))
    for (_num, head, status, accent, planned, lines, _mobile), x in zip(ROADMAP, xs):
        parts.append(vs.panel(x, y, w, h, accent, chamfer=14, planned=planned))
        parts.append(vs.pad(x, 192, r=5, filled=not planned, stroke=accent))
        parts.append(vs.pad(x + w, 192, r=5, filled=not planned, stroke=accent))
        parts.append(vs.text(x + 20, y + 39, head, "heading", color("lily-50")))
        tag_w = 24 + len(status) * 9.2
        parts.append(tag(x + 20, y + 52, tag_w, 24, accent))
        parts.append(vs.text(x + 20 + tag_w / 2, y + 68.5, status, "caption", color(accent), anchor="middle"))
        parts.append(vs.pad(x + w - 30, y + 64, r=9, filled=not planned, stroke=accent))
        parts.append(f'<path d="M{x + 20} {y + 90}H{x + w - 20}" stroke="{color(accent)}" stroke-opacity=".35"/>')
        parts.append(vs.text(x + 20, y + 116, lines[0], "small", color("mist-300")))
        parts.append(vs.text(x + 20, y + 140, lines[1], "small", color("mist-300")))
    parts.append(vs.pad(56, 304, r=6, filled=True))
    parts.append(vs.text(70, 309, "FILLED PAD = PROVEN EVIDENCE", "caption", color("mist-400")))
    parts.append(vs.pad(360, 304, r=6, filled=False))
    parts.append(vs.text(374, 309, "HOLLOW PAD = PLANNED GOAL", "caption", color("mist-400")))
    parts.append(vs.waveform(700, 304, 452, 5, bars=60, stroke=color("cobalt-400"), stroke_width=1.8, css="m-shimmer"))
    return vs.document(
        width=1200,
        height=330,
        ident="roadmap",
        title="Kevin Cusnir full-stack growth roadmap",
        desc=(
            "Current frontend strengths progress through data and application trust toward a"
            " production full-stack milestone. A filled solder pad marks proven evidence; a"
            " hollow pad and a dashed panel mark a planned goal."
        ),
        body="  " + "\n  ".join(parts),
        kind="desktop",
        animated=animated,
    )


def roadmap_mobile() -> str:
    animated = True
    parts = [
        vs.text(48, 60, "FULL-STACK GROWTH ROADMAP", "eyebrow", color("cyan-400")),
        vs.text(48, 106, "Evidence now, milestones next", "title", color("lily-50")),
        vs.text(48, 143, "Only stage one is proven portfolio evidence.", "small", color("mist-300")),
        vs.text(48, 172, "Stages two to four are explicit learning targets.", "small", color("mist-300")),
        vs.trace([(48, 195), (672, 195)], stroke="cobalt-400", opacity=0.45, width=1.6),
        vs.trace([(48, 999), (672, 999)], stroke="cobalt-400", opacity=0.45, width=1.6),
    ]
    for y1, y2 in ((386, 420), (586, 620), (786, 820)):
        parts.append(vs.trace([(114, y1), (114, y2)], stroke="cyan-400", width=3, pulse=animated, delay=y1 / 100))
    for (num, head, status, accent, planned, _lines, copy), y in zip(ROADMAP, (220, 420, 620, 820)):
        parts.append(vs.panel(58, y, 604, 166, accent, chamfer=20, planned=planned))
        parts.append(vs.pad(114, y, r=5, filled=not planned, stroke=accent))
        parts.append(vs.pad(114, y + 166, r=5, filled=not planned, stroke=accent))
        parts.append(
            badge(114, y + 56, 28, accent, vs.pad(114, y + 56, r=11, filled=not planned, stroke=accent), planned=planned)
        )
        parts.append(vs.text(163, y + 45, f"{num} · {head}", "heading", color("lily-50")))
        tag_w = 34 + len(status) * 11.4
        parts.append(tag(163, y + 61, tag_w, 34, accent))
        parts.append(vs.text(163 + tag_w / 2, y + 84, status, "caption", color(accent), anchor="middle"))
        parts.append(f'<path d="M86 {y + 112}H634" stroke="{color(accent)}" stroke-opacity=".35"/>')
        parts.append(vs.text(86, y + 145, copy, "small", color("mist-300")))
    parts.append(vs.text(360, 1030, "ROADMAP ITEMS ARE GOALS UNTIL VERIFIED ✦", "caption", color("mist-400"), anchor="middle"))
    return vs.document(
        width=720,
        height=1050,
        ident="roadmap-mobile",
        title="Kevin Cusnir full-stack learning roadmap",
        desc=(
            "A clearly labeled roadmap that separates proven frontend evidence, marked with a"
            " filled solder pad, from planned data-layer, application-trust and production"
            " milestones, marked with hollow pads and dashed panels."
        ),
        body="  " + "\n  ".join(parts),
        kind="mobile",
        animated=animated,
    )


# ---------------------------------------------------------------------------
# NovaFit trust system
# ---------------------------------------------------------------------------

TRUST = (
    ("globe", "cyan-400", "PROFILES + I18N", "INCLUSIVE ENTRY",
     ("Seeded demo profiles", "Locale switching", "RTL-aware interface checks"),
     ("Seeded demo profiles · locale switching", "RTL-aware interface checks")),
    ("reason", "cobalt-200", "QUALITY + REASON", "REVIEWABLE COACH",
     ("Explainable prompts", "Visible reasoning cues", "Non-medical product language"),
     ("Explainable prompts · visible reasoning", "Non-medical product language")),
    ("shield", "cobalt-400", "WORKSPACE CHECKS", "VERIFIED CHANGE",
     ("124 automated tests", "Version + asset checks", "Accessible visual review"),
     ("124 automated tests · source evidence", "Accessible visual review")),
    ("release", "dawn-300", "CLEAN RELEASE", "PUBLIC DELIVERY",
     ("Focused change history", "Windows + PWA · no private data", "Recruiter-readable outcome"),
     ("Windows + PWA · no private user data", "Recruiter-readable outcome")),
)


def trust_desktop() -> str:
    animated = True
    parts = [
        vs.text(52, 62, "NOVAFIT 4.2 / TRUST SYSTEM", "eyebrow", color("cyan-400")),
        vs.text(52, 104, "From inclusive setup to a clean release", "title", color("lily-50")),
        vs.text(52, 134, "Public product evidence organized as a transparent, reviewable delivery path.", "body", color("mist-300")),
        tag(930, 55, 218, 42, "cyan-400"),
        vs.text(1039, 81, "SEEDED DEMO DATA", "caption", color("cyan-200"), anchor="middle"),
        link([(1039, 97), (1039, 140), (1015, 164), (1015, 190)], animated, delay=3),
    ]
    xs = (40, 330, 620, 910)
    for x1, x2 in ((300, 330), (590, 620), (880, 910)):
        parts.append(link([(x1, 301), (x2, 301)], animated, delay=x1 / 100))
    for (icon, accent, head, tagline, lines, _mobile), x, w in zip(TRUST, xs, (260, 260, 260, 250)):
        y = 190
        parts.append(vs.panel(x, y, w, 222, accent, chamfer=16))
        parts.append(badge(x + 44, y + 49, 22, accent, glyph(icon, x + 33, y + 38, 22, color(accent))))
        parts.append(vs.text(x + 76, y + 43, head, "heading", color("lily-50")))
        parts.append(vs.text(x + 76, y + 65, tagline, "caption", color(accent)))
        parts.append(f'<path d="M{x + 24} {y + 92}H{x + w - 24}" stroke="{color(accent)}" stroke-opacity=".35"/>')
        for i, line in enumerate(lines):
            parts.append(vs.text(x + 24, y + 124 + 27 * i, line, "small", color("mist-300")))
        parts.append(vs.waveform(x + 24, y + 198, w - 48, 4, bars=28, stroke=color(accent), stroke_width=2.2, css="m-shimmer"))
    parts.append(
        vs.text(52, 468, "Profiles + localization → reasoned product guidance → workspace verification → release hygiene", "small", color("mist-300"))
    )
    parts.append(vs.text(1148, 468, "124 TESTS · 12 THEMES · TRUST ✦", "caption", color("cyan-200"), anchor="end"))
    return vs.document(
        width=1200,
        height=520,
        ident="trust",
        title="NovaFit 4.2 trust system",
        desc=(
            "An animated, reduced-motion-aware NovaFit 4.2 pipeline wired like a circuit, from"
            " seeded demo profiles and localization through reasoned coaching, 124 automated"
            " tests, and clean release practices."
        ),
        body="  " + "\n  ".join(parts),
        kind="desktop",
        animated=animated,
    )


def trust_mobile() -> str:
    animated = True
    parts = [
        vs.text(52, 60, "NOVAFIT 4.2 / TRUST SYSTEM", "eyebrow", color("cyan-400")),
        vs.text(52, 108, "Trust, visible at every step", "title", color("lily-50")),
        vs.text(52, 145, "A reviewable path from setup to release.", "small", color("mist-300")),
        vs.trace([(52, 171), (668, 171)], stroke="cobalt-400", opacity=0.45, width=1.6),
        vs.trace([(52, 1040), (668, 1040)], stroke="cobalt-400", opacity=0.45, width=1.6),
    ]
    for y1, y2 in ((382, 414), (598, 630), (814, 846)):
        parts.append(link([(116, y1), (116, y2)], animated, delay=y1 / 100))
    for index, ((icon, accent, head, tagline, _desktop, lines), y) in enumerate(zip(TRUST, (198, 414, 630, 846))):
        parts.append(vs.panel(58, y, 604, 184, accent, chamfer=20))
        parts.append(badge(116, y + 58, 30, accent, glyph(icon, 98, y + 40, 36, color(accent))))
        parts.append(vs.text(166, y + 48, f"{index + 1} · {head}", "heading", color("lily-50")))
        parts.append(vs.text(166, y + 78, tagline, "caption", color(accent)))
        parts.append(f'<path d="M86 {y + 105}H634" stroke="{color(accent)}" stroke-opacity=".35"/>')
        parts.append(vs.text(86, y + 139, lines[0], "small", color("mist-300")))
        parts.append(vs.text(86, y + 169, lines[1], "small", color("mist-300")))
    parts.append(tag(52, 1066, 268, 46, "cyan-400"))
    parts.append(vs.text(186, 1095, "SEEDED DEMO DATA", "caption", color("cyan-200"), anchor="middle"))
    parts.append(vs.text(665, 1095, "124 TESTS · 12 THEMES ✦", "caption", color("cyan-200"), anchor="end"))
    return vs.document(
        width=720,
        height=1150,
        ident="trust-mobile",
        title="NovaFit 4.2 mobile trust system",
        desc=(
            "A mobile NovaFit 4.2 trust path wired like a circuit, from seeded demo profiles and"
            " localization through reviewable coaching, 124 automated tests and a clean public"
            " release."
        ),
        body="  " + "\n  ".join(parts),
        kind="mobile",
        animated=animated,
    )


# ---------------------------------------------------------------------------
# Footer (retained library piece, rebuilt in the Circuit direction)
# ---------------------------------------------------------------------------

#: Slot of the KC star LT signature in the footer (x, y, width, height).
FOOTER_SIGNATURE_SLOT = (1030, 352, 300, 100)


def footer() -> str:
    animated = True
    width, height = 1400, 480
    horizon_defs, horizon = vs.horizon_grid(0, 380, 1400, 100, rows=4, columns=28)
    sx, sy, sw, sh = FOOTER_SIGNATURE_SLOT
    parts = [
        f'<g clip-path="url(#ls-canvas-clip)" opacity=".45">{horizon}</g>',
        vs.text(700, 94, "LET'S BUILD SOMETHING MEANINGFUL", "title", color("lily-50"), anchor="middle"),
        vs.text(700, 134, "Useful software · thoughtful interfaces · honest data · memorable identity", "body", color("mist-300"), anchor="middle"),
        link([(250, 172), (560, 172), (576, 156), (824, 156), (840, 172), (1150, 172)], animated, delay=0),
        vs.via(700, 156),
        vs.panel(145, 210, 1110, 110, "cobalt-400", chamfer=18),
        f'<path d="M700 226V304" stroke="{color("cobalt-400")}" stroke-width="2"/>',
        badge(214, 265, 26, "cyan-400", glyph("mail", 199, 250, 30, color("cyan-400"))),
        vs.text(262, 252, "EMAIL", "caption", color("mist-400")),
        vs.text(262, 286, "kevincusnir@gmail.com", "lead", color("cyan-200")),
        badge(770, 265, 26, "cobalt-200", glyph("branch", 755, 250, 30, color("cobalt-200"))),
        vs.text(818, 252, "GITHUB", "caption", color("mist-400")),
        vs.text(818, 286, "@LiriothTeltanion", "lead", color("cobalt-200")),
        link([(145, 265), (60, 265), (40, 285), (40, 360)], animated, delay=6),
        link([(1255, 265), (1340, 265), (1360, 285), (1360, 340)], animated, delay=12),
        vs.text(560, 384, "Kevin Cusnir · Lirioth Teltanion", "heading", color("lily-50"), anchor="middle"),
        vs.text(560, 414, "Keep building. Keep learning. Keep creating.", "body", color("mist-300"), anchor="middle"),
        vs.text(560, 444, "Beersheba, Israel · English · Spanish · Hebrew", "small", color("mist-400"), anchor="middle"),
        vs.waveform(80, 444, 200, 6, bars=28, stroke=color("cobalt-400"), stroke_width=2, css="m-shimmer"),
        # The default KC star LT mark (v3b) fills its slot: x 44-714 and y 33-256
        # of the mark's own space map onto the 300 x 100 slot at scale .448.
        signature.banner_signature(
            f"translate({fmt(sx - 44 * 0.448)} {fmt(sy - 33 * 0.448)}) scale(.448)", animated=False
        ),
    ]
    return vs.document(
        width=width,
        height=height,
        ident="footer",
        title="Professional contact footer for Kevin Cusnir",
        desc=(
            "Contact footer in the circuit style: an invitation to build something meaningful,"
            " Kevin's email and GitHub handle, his location and languages, and his engraved"
            " KC star LT signature on a circuit-board underline."
        ),
        body="  " + "\n  ".join(parts),
        kind="desktop",
        animated=animated,
        extra_defs=signature.banner_signature_defs(),
    )


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


def expected_outputs() -> dict[Path, str]:
    banners: dict[str, Callable[[], str]] = {
        "profile-banner-animated.svg": lambda: banner_desktop(True),
        "profile-banner-static.svg": lambda: banner_desktop(False),
        "profile-banner-mobile-animated.svg": lambda: banner_mobile(True),
        "profile-banner-mobile-static.svg": lambda: banner_mobile(False),
    }
    outputs: dict[Path, str] = {}
    for name, build in banners.items():
        path = ASSETS / name
        outputs[path] = with_signature(path, build())
    outputs[ASSETS / "engineering-orbit-animated.svg"] = orbit_desktop()
    outputs[ASSETS / "engineering-orbit-mobile.svg"] = orbit_mobile(True)
    outputs[ASSETS / "engineering-orbit-mobile-static.svg"] = orbit_mobile(False)
    outputs[ASSETS / "learning-roadmap-animated.svg"] = roadmap_desktop()
    outputs[ASSETS / "learning-roadmap-mobile.svg"] = roadmap_mobile()
    outputs[ASSETS / "novafit-trust-system-animated.svg"] = trust_desktop()
    outputs[ASSETS / "novafit-trust-system-mobile.svg"] = trust_mobile()
    outputs[ASSETS / "visuals" / "footer.svg"] = footer()
    governed = {ROOT / p for p in vs.GENERATED_FILES}
    if set(outputs) != governed:
        raise RuntimeError("generate_section_art outputs and GENERATED_FILES disagree")
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate profile section art.")
    parser.add_argument("--check", action="store_true", help="fail if any output is stale")
    args = parser.parse_args(argv)
    stale = []
    for path, content in expected_outputs().items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == content:
            continue
        if args.check:
            stale.append(path.relative_to(ROOT).as_posix())
        else:
            path.write_text(content, encoding="utf-8", newline="\n")
            print(f"wrote {path.relative_to(ROOT).as_posix()}")
    if stale:
        for name in stale:
            print(f"[STALE] {name}")
        print("Run: python tools/profile/generate_section_art.py")
        return 1
    if args.check:
        print(f"Verified {len(vs.GENERATED_FILES)} generated section art files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
