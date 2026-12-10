#!/usr/bin/env python3
"""Generate the canonical KC star LT signature assets and visual embeddings.

The public mark is intentionally built from explicit cubic Bezier strokes rather
than a font.  This keeps the four initials recognisable, the animation order
predictable, and every exported asset independent of installed typefaces.  A
separate four-point star marks the pen lift between KC and LT without changing
the eight canonical handwriting strokes.
"""

from __future__ import annotations

import argparse
import math
import re
import struct
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BRAND_DIR = ROOT / "assets" / "brand"
SOCIAL_DIR = ROOT / "assets" / "social"
BANNER_FILES = (
    ROOT / "assets" / "profile-banner-animated.svg",
    ROOT / "assets" / "profile-banner-static.svg",
    ROOT / "assets" / "profile-banner-mobile-animated.svg",
    ROOT / "assets" / "profile-banner-mobile-static.svg",
)
SOCIAL_FILES = tuple(sorted(SOCIAL_DIR.glob("*-social-preview.svg")))

INK_STOPS = ((0.0, "#155eef"), (0.52, "#0a6fc2"), (1.0, "#0b82e8"))
INK_RGB = ((21, 94, 239), (10, 111, 194), (11, 130, 232))
STAR_CORE = "#eff6ff"
STAR_MID = "#60a5fa"
STAR_OUTER = "#2563eb"
STAR_GLOW = "#3b82f6"
STAR_GLOW_OPACITY = 0.38


@dataclass(frozen=True)
class Stroke:
    name: str
    path: str
    duration: str
    delay: str


@dataclass(frozen=True)
class StarSpec:
    """Geometry and glow contract for one KC star LT export size."""

    center_x: float
    center_y: float
    width: float
    height: float
    blur: float


# The star behaves like the luminous punctuation point in KC.LT: centered in
# the pen lift, lowered toward the baseline, and large enough to survive the
# compact banner/social-card transforms without competing with the initials.
FULL_STAR = StarSpec(348, 148, 24, 28, 4.0)
COMPACT_STAR = StarSpec(180, 120, 16, 20, 2.6)


# Canonical full-size geometry.  KC and LT are two visually distinct pairs:
# the open C ends before the simple L begins, creating an intentional pen lift.
PRIMARY_STROKES = (
    Stroke("K stem", "M122 40C112 99 101 161 92 208", ".32s", "0s"),
    Stroke("K upper arm", "M110 116C141 94 169 67 199 39", ".26s", ".24s"),
    Stroke("K lower arm", "M111 119C139 145 166 171 198 190", ".28s", ".42s"),
    Stroke("C", "M323 76C300 45 255 46 231 79C205 115 210 165 240 185C269 204 307 187 326 155", ".52s", ".62s"),
    Stroke("L", "M397 42C386 98 375 151 365 187C391 190 420 183 447 169", ".34s", "1.24s"),
    Stroke("T stem", "M560 59C548 102 536 149 526 191", ".32s", "1.55s"),
    Stroke("T bar", "M477 70C530 52 592 52 649 66", ".28s", "1.82s"),
    Stroke("underline", "M66 232C185 214 314 216 430 223C520 229 602 225 666 207", ".55s", "2.05s"),
)


# Purpose-built small geometry.  It preserves the same letter construction but
# uses wider spacing and fewer inflections so it survives banner/share scaling.
COMPACT_STROKES = (
    Stroke("K stem", "M63 28C57 63 51 104 45 153", ".32s", "0s"),
    Stroke("K upper arm", "M55 84C76 68 90 51 106 34", ".26s", ".24s"),
    Stroke("K lower arm", "M55 87C74 104 91 121 108 133", ".28s", ".42s"),
    Stroke("C", "M165 62C153 45 129 46 116 65C103 86 105 115 121 129C137 141 156 131 166 112", ".52s", ".62s"),
    Stroke("L", "M209 36C203 70 196 106 190 136C206 138 223 133 238 123", ".34s", "1.24s"),
    Stroke("T stem", "M291 49C284 77 278 106 273 139", ".32s", "1.55s"),
    Stroke("T bar", "M249 55C276 45 308 45 337 53", ".28s", "1.82s"),
    Stroke("underline", "M28 169C92 153 157 156 216 161C265 165 311 159 344 145", ".55s", "2.05s"),
)


def gradient_markup(identifier: str = "ink", *, compact: bool = False) -> str:
    stops = "".join(
        f'<stop{f" offset=\"{offset:g}\"" if offset else ""} stop-color="{colour}"/>'
        for offset, colour in INK_STOPS
    )
    coordinates = (
        ('24', '169', '344', '28') if compact else ('48', '220', '650', '42')
    )
    return (
        f'<linearGradient id="{identifier}" x1="{coordinates[0]}" y1="{coordinates[1]}" '
        f'x2="{coordinates[2]}" y2="{coordinates[3]}" '
        f'gradientUnits="userSpaceOnUse">{stops}</linearGradient>'
    )


def path_markup(strokes: tuple[Stroke, ...], *, animated: bool) -> str:
    paths: list[str] = []
    for index, stroke in enumerate(strokes, start=1):
        animation = ""
        if animated:
            animation = (
                ' class="signature-stroke" pathLength="1" '
                f'style="--signature-duration:{stroke.duration};--signature-delay:{stroke.delay}"'
            )
        paths.append(f'    <path{animation} d="{stroke.path}"/>')
    return "\n".join(paths)


def star_path(width: float, height: float) -> str:
    """Return a centered four-point star path with the requested outer size."""

    half_width = width / 2
    half_height = height / 2
    inner_x = width * 0.14
    inner_y = height * 0.14
    return (
        f"M0 {-half_height:g}L{inner_x:g} {-inner_y:g}L{half_width:g} 0"
        f"L{inner_x:g} {inner_y:g}L0 {half_height:g}L{-inner_x:g} {inner_y:g}"
        f"L{-half_width:g} 0L{-inner_x:g} {-inner_y:g}Z"
    )


def star_filter_markup(identifier: str, blur: float) -> str:
    """Return a luminous blue halo that preserves the crisp three-tone star."""

    return (
        f'<filter id="{identifier}" x="-100%" y="-100%" width="300%" height="300%" '
        'color-interpolation-filters="sRGB">'
        f'<feGaussianBlur in="SourceGraphic" stdDeviation="{blur:g}" result="starBlur"/>'
        f'<feFlood flood-color="{STAR_GLOW}" flood-opacity="{STAR_GLOW_OPACITY:g}" '
        'result="starColour"/>'
        '<feComposite in="starColour" in2="starBlur" operator="in" result="starGlow"/>'
        '<feMerge><feMergeNode in="starGlow"/><feMergeNode in="SourceGraphic"/></feMerge>'
        '</filter>'
    )


def star_markup(
    spec: StarSpec,
    *,
    filter_id: str | None,
    monochrome: bool = False,
    wrapper_transform: str | None = None,
) -> str:
    """Render exactly one separate star group after the eight pen strokes."""

    path = star_path(spec.width, spec.height)
    outer_filter = f' filter="url(#{filter_id})"' if filter_id else ""
    if monochrome:
        shapes = f'<path d="{path}" fill="#0a6fc2"/>'
    else:
        shapes = (
            f'<path d="{path}" fill="{STAR_OUTER}"/>'
            f'<path d="{path}" fill="{STAR_MID}" transform="scale(.64)"/>'
            f'<path d="{path}" fill="{STAR_CORE}" transform="scale(.28)"/>'
        )
    star = (
        f'<g class="signature-star-placement" '
        f'transform="translate({spec.center_x:g} {spec.center_y:g})">'
        f'<g class="signature-star" aria-hidden="true"{outer_filter}>{shapes}</g></g>'
    )
    if wrapper_transform:
        return f'<g transform="{wrapper_transform}" aria-hidden="true">{star}</g>'
    return star


ANIMATION_CSS = """
      .signature-stroke{stroke-dasharray:1;stroke-dashoffset:1;animation:signatureDraw var(--signature-duration) cubic-bezier(.22,.72,.25,1) var(--signature-delay) both}
      .signature-star{opacity:0;animation:signatureStarReveal .32s ease-out 1.14s both}
      @keyframes signatureDraw{to{stroke-dashoffset:0}}
      @keyframes signatureStarReveal{from{opacity:0}to{opacity:1}}
      @media(prefers-reduced-motion:reduce){.signature-stroke{animation:none!important;stroke-dashoffset:0!important}.signature-star{animation:none!important;opacity:1!important}}
""".strip("\n")


def svg_document(kind: str) -> str:
    if kind == "compact":
        width, height, strokes, stroke_width = 360, 200, COMPACT_STROKES, 10.5
        star_spec = COMPACT_STAR
        title = "KC ✦ LT compact handwritten signature mark"
        desc = "A clear compact blue KC star LT handwritten mark with distinct K, C, L and T initials, a larger luminous four-point star lowered like a pen-dot and a low underline."
        paint = "url(#ink)"
        defs = gradient_markup(compact=True) + star_filter_markup("starGlow", star_spec.blur)
        animated = False
        monochrome = False
    else:
        width, height, strokes, stroke_width = 720, 260, PRIMARY_STROKES, 14
        star_spec = FULL_STAR
        animated = kind == "animated"
        monochrome = kind == "monochrome"
        titles = {
            "master": "KC ✦ LT handwritten signature logo",
            "animated": "Animated KC ✦ LT handwritten signature logo",
            "light": "KC ✦ LT light handwritten signature logo",
            "monochrome": "KC ✦ LT monochrome handwritten signature logo",
        }
        descriptions = {
            "master": "A transparent accessible-blue KC star LT pen signature with clearly separated initials, a larger lowered glowing four-point star and a low underline.",
            "animated": "A transparent accessible-blue KC star LT signature that draws eight pen strokes and reveals one larger lowered glowing four-point star once, with a static reduced-motion fallback.",
            "light": "A transparent light KC star LT signature for dark backgrounds, with clearly separated handwritten initials and a larger lowered glowing four-point star.",
            "monochrome": "A transparent single-blue KC star LT signature for print and restrained layouts, with clearly separated initials and one unblurred four-point star.",
        }
        title = titles[kind]
        desc = descriptions[kind]
        if kind in {"master", "animated"}:
            paint = "url(#ink)"
            defs = gradient_markup() + star_filter_markup("starGlow", star_spec.blur)
        elif kind == "light":
            paint = "url(#ink)"
            defs = (
                '<linearGradient id="ink" x1="48" y1="220" x2="650" y2="42" gradientUnits="userSpaceOnUse">'
                '<stop stop-color="#dbeafe"/><stop offset=".55" stop-color="#ffffff"/><stop offset="1" stop-color="#67e8f9"/>'
                "</linearGradient>"
            ) + star_filter_markup("starGlow", star_spec.blur)
        else:
            paint = "#0a6fc2"
            defs = ""

    style = f"\n    <style>\n{ANIMATION_CSS}\n    </style>" if animated else ""
    defs_block = f"\n  <defs>\n    {defs}{style}\n  </defs>" if defs or style else ""
    paths = path_markup(strokes, animated=animated)
    star = star_markup(
        star_spec,
        filter_id=None if monochrome else "starGlow",
        monochrome=monochrome,
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">\n'
        f'  <title id="title">{title}</title>\n'
        f'  <desc id="desc">{desc}</desc>{defs_block}\n'
        f'  <g class="signature-ink" fill="none" stroke="{paint}" stroke-width="{stroke_width:g}" '
        'stroke-linecap="round" stroke-linejoin="round">\n'
        f'{paths}\n'
        "  </g>\n"
        f"  {star}\n"
        "</svg>\n"
    )


def banner_group(*, mobile: bool, animated: bool) -> str:
    transform = "translate(260 195) scale(.54)" if mobile else "translate(94 196) scale(.42)"
    animation = animated
    filter_attr = ' filter="url(#glow)"' if animated else ""
    paths = path_markup(COMPACT_STROKES, animated=animation).replace("    ", "")
    return (
        f'<g class="signature-ink" transform="{transform}" fill="none" stroke="url(#signatureInk)" '
        f'stroke-width="10.5" stroke-linecap="round" stroke-linejoin="round"{filter_attr}>'
        f'{paths}</g>'
    )


STAR_EMBED_RE = re.compile(
    r"\s*<!-- KC_LT_STAR_START -->.*?<!-- KC_LT_STAR_END -->", re.DOTALL
)
STAR_FILTER_EMBED_RE = re.compile(
    r"\s*<!-- KC_LT_STAR_FILTER_START -->.*?<!-- KC_LT_STAR_FILTER_END -->",
    re.DOTALL,
)


def embedded_star_block(transform: str, *, filter_id: str = "signatureStarGlow") -> str:
    return (
        "\n  <!-- KC_LT_STAR_START -->\n  "
        + star_markup(
            COMPACT_STAR,
            filter_id=filter_id,
            wrapper_transform=transform,
        )
        + "\n  <!-- KC_LT_STAR_END -->"
    )


def embedded_star_filter_block(*, filter_id: str = "signatureStarGlow") -> str:
    return (
        "\n    <!-- KC_LT_STAR_FILTER_START -->"
        + star_filter_markup(filter_id, COMPACT_STAR.blur)
        + "<!-- KC_LT_STAR_FILTER_END -->"
    )


SIGNATURE_GROUP_RE = re.compile(
    r'<g (?=[^>]*stroke="url\(#signatureInk\)")[^>]*>.*?</g>', re.DOTALL
)
SIGNATURE_GRADIENT_RE = re.compile(
    r'<linearGradient id="signatureInk"[^>]*>.*?</linearGradient>', re.DOTALL
)
SIGNATURE_CSS_RE = re.compile(
    r'\s*/\* KC_LT_SIGNATURE_ANIMATION_START \*/.*?'
    r'/\* KC_LT_SIGNATURE_ANIMATION_END \*/',
    re.DOTALL,
)


SOCIAL_SIGNATURE_GROUP_RE = re.compile(
    r'<g (?P<attributes>[^>]*)>\s*<path d="'
    + re.escape(COMPACT_STROKES[0].path)
    + r'"/>.*?</g>',
    re.DOTALL,
)


def update_social_source(path: Path, source: str) -> str:
    """Embed the canonical compact star without altering each card's layout."""

    source = STAR_EMBED_RE.sub("", source)
    source = STAR_FILTER_EMBED_RE.sub("", source)
    match = SOCIAL_SIGNATURE_GROUP_RE.search(source)
    if match is None:
        raise ValueError(f"Could not find the compact signature group in {path.name}")
    attributes = match.group("attributes")
    if 'class="signature-ink"' not in attributes:
        attributes = 'class="signature-ink" ' + attributes
    transform_match = re.search(r'transform="([^"]+)"', attributes)
    if transform_match is None:
        raise ValueError(f"Could not find the signature transform in {path.name}")
    pen_paths = path_markup(COMPACT_STROKES, animated=False)
    pen_group = f'<g {attributes}>\n{pen_paths}\n  </g>'
    replacement = pen_group + embedded_star_block(transform_match.group(1))
    source = source[: match.start()] + replacement + source[match.end() :]
    source = source.replace(
        "</defs>", embedded_star_filter_block() + "\n  </defs>", 1
    )

    def enrich_description(description_match: re.Match[str]) -> str:
        description = description_match.group(1).strip()
        if "KC star LT" not in description:
            description = description.rstrip(".") + ". The card includes the KC star LT signature."
        return f'<desc id="desc">{description}</desc>'

    source = re.sub(
        r'<desc id="desc">(.*?)</desc>',
        enrich_description,
        source,
        count=1,
        flags=re.DOTALL,
    )
    source = source.replace("KC × LT", "KC ✦ LT")
    had_final_newline = source.endswith("\n")
    source = "\n".join(line.rstrip() for line in source.splitlines())
    return source + ("\n" if had_final_newline else "")


TOKEN_RE = re.compile(r"[MC]|-?\d+(?:\.\d+)?")


def flatten_path(path: str, steps_per_curve: int = 36) -> list[tuple[float, float]]:
    tokens = TOKEN_RE.findall(path)
    points: list[tuple[float, float]] = []
    index = 0
    current = (0.0, 0.0)
    command = ""
    while index < len(tokens):
        token = tokens[index]
        if token in {"M", "C"}:
            command = token
            index += 1
        if command == "M":
            current = (float(tokens[index]), float(tokens[index + 1]))
            points.append(current)
            index += 2
            command = ""
        elif command == "C":
            control1 = (float(tokens[index]), float(tokens[index + 1]))
            control2 = (float(tokens[index + 2]), float(tokens[index + 3]))
            end = (float(tokens[index + 4]), float(tokens[index + 5]))
            index += 6
            start = current
            for step in range(1, steps_per_curve + 1):
                t = step / steps_per_curve
                mt = 1.0 - t
                x = (
                    mt**3 * start[0]
                    + 3 * mt**2 * t * control1[0]
                    + 3 * mt * t**2 * control2[0]
                    + t**3 * end[0]
                )
                y = (
                    mt**3 * start[1]
                    + 3 * mt**2 * t * control1[1]
                    + 3 * mt * t**2 * control2[1]
                    + t**3 * end[1]
                )
                points.append((x, y))
            current = end
        else:
            raise ValueError(f"Unsupported path token sequence in: {path}")
    return points


def draw_disc(mask: bytearray, width: int, height: int, cx: float, cy: float, radius: float) -> None:
    left = max(0, int(math.floor(cx - radius)))
    right = min(width - 1, int(math.ceil(cx + radius)))
    top = max(0, int(math.floor(cy - radius)))
    bottom = min(height - 1, int(math.ceil(cy + radius)))
    radius_squared = radius * radius
    for y in range(top, bottom + 1):
        dy = y + 0.5 - cy
        row = y * width
        for x in range(left, right + 1):
            dx = x + 0.5 - cx
            if dx * dx + dy * dy <= radius_squared:
                mask[row + x] = 255


def raster_mask(
    width: int,
    height: int,
    strokes: tuple[Stroke, ...],
    stroke_width: float,
    supersample: int = 4,
) -> bytearray:
    high_width = width * supersample
    high_height = height * supersample
    mask = bytearray(high_width * high_height)
    radius = stroke_width * supersample / 2
    spacing = max(1.0, radius * 0.28)
    for stroke in strokes:
        points = flatten_path(stroke.path)
        scaled = [(x * supersample, y * supersample) for x, y in points]
        for start, end in zip(scaled, scaled[1:]):
            delta_x = end[0] - start[0]
            delta_y = end[1] - start[1]
            distance = math.hypot(delta_x, delta_y)
            steps = max(1, math.ceil(distance / spacing))
            for step in range(steps + 1):
                ratio = step / steps
                draw_disc(
                    mask,
                    high_width,
                    high_height,
                    start[0] + delta_x * ratio,
                    start[1] + delta_y * ratio,
                    radius,
                )

    alpha = bytearray(width * height)
    sample_area = supersample * supersample
    for y in range(height):
        for x in range(width):
            total = 0
            origin = y * supersample * high_width + x * supersample
            for sample_y in range(supersample):
                row = origin + sample_y * high_width
                total += sum(mask[row : row + supersample])
            alpha[y * width + x] = round(total / sample_area)
    return alpha


def interpolate_ink(x_ratio: float) -> tuple[int, int, int]:
    if x_ratio <= INK_STOPS[1][0]:
        local = x_ratio / INK_STOPS[1][0]
        start, end = INK_RGB[0], INK_RGB[1]
    else:
        local = (x_ratio - INK_STOPS[1][0]) / (1 - INK_STOPS[1][0])
        start, end = INK_RGB[1], INK_RGB[2]
    return tuple(round(a + (b - a) * local) for a, b in zip(start, end))


def star_polygon(spec: StarSpec, scale: float = 1.0) -> list[tuple[float, float]]:
    """Return absolute raster points for one scaled four-point star layer."""

    half_width = spec.width * scale / 2
    half_height = spec.height * scale / 2
    inner_x = spec.width * scale * 0.14
    inner_y = spec.height * scale * 0.14
    cx, cy = spec.center_x, spec.center_y
    return [
        (cx, cy - half_height),
        (cx + inner_x, cy - inner_y),
        (cx + half_width, cy),
        (cx + inner_x, cy + inner_y),
        (cx, cy + half_height),
        (cx - inner_x, cy + inner_y),
        (cx - half_width, cy),
        (cx - inner_x, cy - inner_y),
    ]


def point_in_polygon(point: tuple[float, float], polygon: list[tuple[float, float]]) -> bool:
    """Return whether a point is inside a simple polygon."""

    x, y = point
    inside = False
    previous = polygon[-1]
    for current in polygon:
        x1, y1 = previous
        x2, y2 = current
        if (y1 > y) != (y2 > y):
            intersection_x = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < intersection_x:
                inside = not inside
        previous = current
    return inside


def point_segment_distance(
    point: tuple[float, float],
    start: tuple[float, float],
    end: tuple[float, float],
) -> float:
    """Return the shortest distance from a point to a line segment."""

    delta_x = end[0] - start[0]
    delta_y = end[1] - start[1]
    length_squared = delta_x * delta_x + delta_y * delta_y
    if length_squared == 0:
        return math.hypot(point[0] - start[0], point[1] - start[1])
    ratio = (
        (point[0] - start[0]) * delta_x + (point[1] - start[1]) * delta_y
    ) / length_squared
    ratio = max(0.0, min(1.0, ratio))
    closest = (start[0] + delta_x * ratio, start[1] + delta_y * ratio)
    return math.hypot(point[0] - closest[0], point[1] - closest[1])


def composite_pixel(
    pixels: bytearray,
    offset: int,
    colour: tuple[int, int, int],
    alpha: int,
) -> None:
    """Alpha-composite one straight-alpha RGBA pixel."""

    if alpha <= 0:
        return
    source_alpha = alpha / 255
    destination_alpha = pixels[offset + 3] / 255
    output_alpha = source_alpha + destination_alpha * (1 - source_alpha)
    if output_alpha == 0:
        return
    for channel in range(3):
        destination = pixels[offset + channel]
        value = (
            colour[channel] * source_alpha
            + destination * destination_alpha * (1 - source_alpha)
        ) / output_alpha
        pixels[offset + channel] = round(value)
    pixels[offset + 3] = round(output_alpha * 255)


def paint_polygon(
    pixels: bytearray,
    width: int,
    height: int,
    polygon: list[tuple[float, float]],
    colour: tuple[int, int, int],
    supersample: int = 4,
) -> None:
    """Paint a small anti-aliased polygon onto a transparent RGBA canvas."""

    left = max(0, math.floor(min(point[0] for point in polygon)) - 1)
    right = min(width - 1, math.ceil(max(point[0] for point in polygon)) + 1)
    top = max(0, math.floor(min(point[1] for point in polygon)) - 1)
    bottom = min(height - 1, math.ceil(max(point[1] for point in polygon)) + 1)
    total_samples = supersample * supersample
    for y in range(top, bottom + 1):
        for x in range(left, right + 1):
            covered = 0
            for sample_y in range(supersample):
                for sample_x in range(supersample):
                    point = (
                        x + (sample_x + 0.5) / supersample,
                        y + (sample_y + 0.5) / supersample,
                    )
                    covered += point_in_polygon(point, polygon)
            alpha = round(255 * covered / total_samples)
            composite_pixel(pixels, (y * width + x) * 4, colour, alpha)


def paint_star(pixels: bytearray, width: int, height: int, spec: StarSpec) -> None:
    """Paint the three-tone punctuation star and its luminous blue halo."""

    outer = star_polygon(spec)
    glow_radius = spec.blur * 3
    left = max(0, math.floor(spec.center_x - spec.width / 2 - glow_radius))
    right = min(width - 1, math.ceil(spec.center_x + spec.width / 2 + glow_radius))
    top = max(0, math.floor(spec.center_y - spec.height / 2 - glow_radius))
    bottom = min(height - 1, math.ceil(spec.center_y + spec.height / 2 + glow_radius))
    edges = list(zip(outer, outer[1:] + outer[:1]))
    glow_colour = (59, 130, 246)
    for y in range(top, bottom + 1):
        for x in range(left, right + 1):
            point = (x + 0.5, y + 0.5)
            if point_in_polygon(point, outer):
                distance = 0.0
            else:
                distance = min(
                    point_segment_distance(point, start, end) for start, end in edges
                )
            alpha = round(
                255
                * STAR_GLOW_OPACITY
                * math.exp(-(distance * distance) / (2 * spec.blur * spec.blur))
            )
            composite_pixel(pixels, (y * width + x) * 4, glow_colour, alpha)

    paint_polygon(pixels, width, height, outer, (37, 99, 235))
    paint_polygon(pixels, width, height, star_polygon(spec, 0.64), (96, 165, 250))
    paint_polygon(pixels, width, height, star_polygon(spec, 0.28), (239, 246, 255))


def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + chunk_type
        + data
        + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
    )


def render_png(
    width: int,
    height: int,
    strokes: tuple[Stroke, ...],
    stroke_width: float,
    star_spec: StarSpec,
) -> bytes:
    alpha = raster_mask(width, height, strokes, stroke_width)
    pixels = bytearray(width * height * 4)
    colours = [interpolate_ink(x / max(1, width - 1)) for x in range(width)]
    for y in range(height):
        for x in range(width):
            pixel_alpha = alpha[y * width + x]
            offset = (y * width + x) * 4
            if pixel_alpha:
                red, green, blue = colours[x]
                pixels[offset : offset + 4] = bytes((red, green, blue, pixel_alpha))
    paint_star(pixels, width, height, star_spec)

    raw = bytearray()
    row_width = width * 4
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * row_width : (y + 1) * row_width])
    signature = b"\x89PNG\r\n\x1a\n"
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        signature
        + png_chunk(b"IHDR", header)
        + png_chunk(b"IDAT", zlib.compress(bytes(raw), level=9))
        + png_chunk(b"IEND", b"")
    )


# ---------------------------------------------------------------------------
# Signature v3 candidates (new brand files only).
#
# The v2 files above stay the README default.  Two bolder alternatives are
# generated next to them so one can be chosen later:
#   * v3a "Brush nib": a broad pen nib held at a fixed angle gives heavy
#     downstrokes and hairline upstrokes, tapered brush entries and exits, a
#     forward slant, K-C and L-T joins, a glossy sheen and an underline that
#     ends in a right-angle circuit trace with a solder pad.
#   * v3b "Engraved": the same skeleton cut into straight facets with chisel
#     ends and a light bevel, like engraved steel, over a circuit-trace
#     underline with three nodes.
# Both keep the eight canonical letter skeletons and the single four-point
# star at the pen lift.  Each comes as a static and an animated file in three
# inks: dual-theme (readable on GitHub dark and light), on-dark and on-light.
# The animation plays once and ends by 4.3 s (under the 5 s of WCAG 2.2.2);
# prefers-reduced-motion shows the finished signature, and the static file is
# the reduced-motion source for a <picture> element.
# ---------------------------------------------------------------------------

Point = tuple[float, float]
Cubic = tuple[Point, Point, Point, Point]

CYAN = "#38e2ff"
SHEEN = "#eafcff"
V3_BASELINE = 200.0

# Ink stops per theme.  Every stop keeps at least 3:1 against its canvases
# (dual: #0d1117 and #ffffff; on-dark: #0d1117; on-light: #ffffff).  Violet is
# only the faint first stop.
V3_INKS: dict[str, tuple[tuple[float, str], ...]] = {
    "dual": ((0.0, "#5b5cf0"), (0.5, "#3d6bff"), (1.0, "#168bd0")),
    "on-dark": ((0.0, "#8b8cff"), (0.5, "#5a8dff"), (1.0, CYAN)),
    "on-light": ((0.0, "#2a2a8f"), (0.5, "#1f45c8"), (1.0, "#0a5fae")),
}
# Trace colour, bevel overlay (colour, opacity) and pad core per theme.
V3_TRACE = {"dual": "#168bd0", "on-dark": CYAN, "on-light": "#0a5fae"}
V3_BEVEL = {"dual": (CYAN, 0.38), "on-dark": ("#c8f6ff", 0.42), "on-light": ("#9db8ff", 0.4)}

# Pen order: L, T bar, then T stem, so the pen lift after the C (star at 1.14 s)
# and the end of the letters (2.2 s) stay as in v2.
V3_TIMING = {"T stem": (".3s", "1.9s"), "T bar": (".28s", "1.6s"), "underline": (".44s", "2.16s")}
V3_LETTERS = tuple(
    Stroke(stroke.name, stroke.path, *V3_TIMING.get(stroke.name, (stroke.duration, stroke.delay)))
    for stroke in PRIMARY_STROKES
)
# Only K and C are joined.  An earlier L-T join curved up from the L foot into the
# foot of the T stem, and that hook turned the T into a J: the mark read "KCLJT".
# L and T now stay separate letters, so "KC ✦ LT" reads at a glance.
V3_JOINS = (Stroke("K-C join", "M198 190C217 203 241 204 262 195", ".14s", ".7s"),)


@dataclass(frozen=True)
class Pad:
    x: float
    y: float
    radius: float
    delay: str


@dataclass(frozen=True)
class Branch:
    """A thinner PCB trace that leaves the main underline trace."""

    path: str
    width: float
    duration: str
    delay: str


@dataclass(frozen=True)
class Chip:
    """A small IC package fed by the trace: body, pins, die and pin-1 dot."""

    x: float
    y: float
    size: float
    delay: str


@dataclass(frozen=True)
class Design:
    key: str
    label: str
    summary: str
    slant: float
    nib_angle: float
    nib_half: float
    join_scale: float
    faceted: bool
    trace: str
    trace_timing: tuple[str, str]
    pads: tuple[Pad, ...]
    star: StarSpec
    branches: tuple[Branch, ...] = ()
    smd_pads: tuple[Pad, ...] = ()
    chip: Chip | None = None


def skew_x(x: float, y: float, slant: float) -> float:
    return x + (V3_BASELINE - y) * slant


# v3a: the underline's own end (skewed 666,207) runs right, turns up at a
# right angle and stops on a solder pad.
V3A = Design(
    key="v3a",
    label="brush nib",
    summary=(
        "heavy broad-nib strokes with thick downstrokes and hairline upstrokes, slanted "
        "forward, K joined to C, a glowing four-point star and an underline "
        "that ends in a circuit trace and solder pad"
    ),
    slant=0.176,
    nib_angle=30.0,
    nib_half=12.0,
    join_scale=0.32,
    faceted=False,
    trace="M664.8 207H686V176.5",
    trace_timing=(".34s", "2.58s"),
    pads=(Pad(686, 169.5, 7.0, "2.88s"),),
    star=StarSpec(round(skew_x(348, 148, 0.176), 1), 148, 26, 30, 4.0),
)
# v3b "Cyborg Edition": the underline itself becomes a circuit trace with
# 45-degree bends, and a small PCB grows around it: vias on the main trace, a
# lead-in from the start pad, three 45-degree branch buses (two end on vias,
# one on a row of SMD pads) and an IC package fed from the terminal pad with a
# test point above it.  Everything stays below the letters or right of the T, so
# the initials keep their full space.
V3B = Design(
    key="v3b",
    label="engraved",
    summary=(
        "chiselled, angular strokes with sharp cuts and a steel bevel, slanted forward, "
        "K joined to C and L standing apart from T, a glowing four-point star and a "
        "circuit-board underline with vias, 45-degree branch traces, a row of SMD "
        "pads and a small chip"
    ),
    slant=0.14,
    nib_angle=26.0,
    nib_half=12.5,
    join_scale=0.34,
    faceted=True,
    trace="M70 236H292L304 224H546L558 212H658",
    trace_timing=(".48s", "2.12s"),
    pads=(
        Pad(63, 236, 7.0, "2.1s"),
        Pad(180, 236, 3.4, "2.2s"),
        Pad(425, 224, 4.6, "2.38s"),
        Pad(500, 224, 3.4, "2.44s"),
        Pad(665, 212, 7.0, "2.6s"),
        Pad(49.6, 206.6, 3.4, "2.34s"),
        Pad(303.4, 250, 3.4, "2.56s"),
        Pad(677.6, 111.6, 3.4, "3.2s"),
        Pad(483.4, 250, 3.4, "2.62s"),
    ),
    star=StarSpec(round(skew_x(348, 148, 0.14), 1), 148, 26, 30, 4.0),
    branches=(
        Branch("M63 229V220L52 209", 2.2, ".16s", "2.16s"),
        Branch("M180 236L194 250H300", 2.6, ".26s", "2.28s"),
        Branch("M425 224L451 250H480", 2.4, ".22s", "2.4s"),
        Branch("M500 224L514 238H601", 2.6, ".24s", "2.48s"),
        Branch("M672 212H683L692 203V190", 2.6, ".22s", "2.66s"),
        Branch("M692 150V126L680 114", 2.2, ".18s", "3.02s"),
    ),
    smd_pads=(Pad(604, 238, 3.0, "2.72s"), Pad(613, 238, 3.0, "2.78s"), Pad(622, 238, 3.0, "2.84s")),
    chip=Chip(692, 170, 26, "2.86s"),
)
V3_DESIGNS = (V3A, V3B)
#: The default mark of the profile since 2.13.0 (Cyborg Edition); v3a stays as an alternative.
V3_DEFAULT = V3B
V3_THEMES = ("dual", "on-dark", "on-light")
V3_MOTION_END_SECONDS = 4.3


def v3_fmt(value: float) -> str:
    return f"{round(value, 1):g}"


def v3_int(point: Point) -> str:
    return f"{round(point[0]):g} {round(point[1]):g}"


def v3_point(point: Point) -> str:
    return f"{v3_fmt(point[0])} {v3_fmt(point[1])}"


def parse_cubics(path: str) -> list[Cubic]:
    """Parse an absolute M/C path into its cubic segments."""

    values = [float(token) for token in TOKEN_RE.findall(path) if token not in {"M", "C"}]
    current = (values[0], values[1])
    cubics: list[Cubic] = []
    for index in range(2, len(values), 6):
        c1 = (values[index], values[index + 1])
        c2 = (values[index + 2], values[index + 3])
        end = (values[index + 4], values[index + 5])
        cubics.append((current, c1, c2, end))
        current = end
    return cubics


def bezier(cubic: Cubic, t: float) -> Point:
    mt = 1 - t
    a, b, c, d = mt**3, 3 * mt * mt * t, 3 * mt * t * t, t**3
    return (
        a * cubic[0][0] + b * cubic[1][0] + c * cubic[2][0] + d * cubic[3][0],
        a * cubic[0][1] + b * cubic[1][1] + c * cubic[2][1] + d * cubic[3][1],
    )


def lerp(a: Point, b: Point, t: float) -> Point:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def split_cubic(cubic: Cubic, start: float, end: float) -> Cubic:
    """Return the part of a cubic between two parameters (de Casteljau)."""

    def split_at(curve: Cubic, t: float) -> tuple[Cubic, Cubic]:
        p01, p12, p23 = lerp(curve[0], curve[1], t), lerp(curve[1], curve[2], t), lerp(curve[2], curve[3], t)
        p012, p123 = lerp(p01, p12, t), lerp(p12, p23, t)
        middle = lerp(p012, p123, t)
        return (curve[0], p01, p012, middle), (middle, p123, p23, curve[3])

    head = split_at(cubic, end)[0] if end < 1 else cubic
    if start <= 0:
        return head
    return split_at(head, start / end)[1]


def skewed_cubics(stroke: Stroke, slant: float) -> list[Cubic]:
    return [
        tuple((skew_x(x, y, slant), y) for x, y in cubic)  # type: ignore[misc]
        for cubic in parse_cubics(stroke.path)
    ]


def cubic_path(cubics: list[Cubic], digits: int = 1) -> str:
    def point(value: Point) -> str:
        return f"{round(value[0], digits):g} {round(value[1], digits):g}"

    path = f"M{point(cubics[0][0])}"
    for _, c1, c2, end in cubics:
        path += f"C{point(c1)} {point(c2)} {point(end)}"
    return path


def facet_points(cubics: list[Cubic]) -> list[Point]:
    """Cut each cubic into three straight facets (engraved letterforms)."""

    points = [cubics[0][0]]
    for cubic in cubics:
        points.extend(bezier(cubic, step / 3) for step in (1, 2, 3))
    return points


def nib_vector(design: Design, scale: float = 1.0) -> Point:
    radians = math.radians(design.nib_angle)
    half = design.nib_half * scale
    return (math.cos(radians) * half, -math.sin(radians) * half)


def taper(fraction: float) -> float:
    """Brush pressure: a quick entry and a longer flicked exit."""

    entry = 0.6 + 0.4 * min(1.0, fraction / 0.12)
    exit_ = 0.25 + 0.75 * min(1.0, (1 - fraction) / 0.2)
    return min(entry, exit_)


def taper_breaks(cubic_count: int) -> list[tuple[int, float, float]]:
    """Split points (cubic index, t0, t1) so the taper stays piecewise linear."""

    fractions = sorted({0.0, 0.12, 0.8, 1.0} | {index / cubic_count for index in range(cubic_count + 1)})
    pieces = []
    for start, end in zip(fractions, fractions[1:]):
        index = min(cubic_count - 1, int(start * cubic_count + 1e-9))
        t0 = start * cubic_count - index
        t1 = end * cubic_count - index
        pieces.append((index, t0, min(1.0, t1)))
    return pieces


def brush_outline(cubics: list[Cubic], nib: Point, tapered: bool) -> str:
    """Broad-nib outline: each edge is the centre cubic plus a varying nib offset.

    With a constant nib direction and a linear pressure ramp, B(t) + f(t) * n is
    itself a cubic whose control points are Pk + (f0 + (f1 - f0) k / 3) n, so the
    outline stays exact and compact.
    """

    count = len(cubics)
    pieces = []
    for index, t0, t1 in taper_breaks(count) if tapered else [(i, 0.0, 1.0) for i in range(count)]:
        f0 = taper((index + t0) / count) if tapered else 1.0
        f1 = taper((index + t1) / count) if tapered else 1.0
        pieces.append((split_cubic(cubics[index], t0, t1), f0, f1))

    def edge(piece: Cubic, f0: float, f1: float, sign: float) -> list[Point]:
        return [
            (
                point[0] + sign * nib[0] * (f0 + (f1 - f0) * k / 3),
                point[1] + sign * nib[1] * (f0 + (f1 - f0) * k / 3),
            )
            for k, point in enumerate(piece)
        ]

    left = [edge(piece, f0, f1, 1) for piece, f0, f1 in pieces]
    right = [edge(piece, f0, f1, -1) for piece, f0, f1 in pieces]
    path = f"M{v3_int(left[0][0])}"
    for _, c1, c2, end in left:
        path += f"C{v3_int(c1)} {v3_int(c2)} {v3_int(end)}"
    path += f"L{v3_int(right[-1][3])}"
    for start, c1, c2, _ in reversed(right):
        path += f"C{v3_int(c2)} {v3_int(c1)} {v3_int(start)}"
    return path + "Z"


def ribbon_points(points: list[Point], nib: Point, inner: float = -1.0) -> list[Point]:
    """Straight broad-nib ribbon between offsets +nib and inner*nib."""

    top = [(x + nib[0], y + nib[1]) for x, y in points]
    bottom = [(x + nib[0] * inner, y + nib[1] * inner) for x, y in points]
    return top + bottom[::-1]


def polyline_path(points: list[Point], closed: bool = False) -> str:
    head, *rest = points
    return f"M{v3_int(head)}" + "".join(f"L{v3_int(point)}" for point in rest) + ("Z" if closed else "")


def v3_gradient(stops: tuple[tuple[float, str], ...]) -> str:
    body = "".join(
        f'<stop{f" offset=\"{offset:g}\"" if offset else ""} stop-color="{colour}"/>'
        for offset, colour in stops
    )
    return (
        '<linearGradient id="ink" x1="60" y1="230" x2="690" y2="50" '
        f'gradientUnits="userSpaceOnUse">{body}</linearGradient>'
    )


V3_FILTERS = (
    '<filter id="padGlow" x="-50%" y="-50%" width="200%" height="200%">'
    '<feGaussianBlur in="SourceAlpha" stdDeviation="2.2" result="padBlur"/>'
    f'<feFlood flood-color="{CYAN}" flood-opacity=".75"/>'
    '<feComposite in2="padBlur" operator="in" result="padHalo"/>'
    '<feMerge><feMergeNode in="padHalo"/><feMergeNode in="SourceGraphic"/></feMerge>'
    "</filter>"
)
V3_INK_GLOW = (
    '<filter id="inkGlow" x="-10%" y="-20%" width="120%" height="140%">'
    '<feGaussianBlur in="SourceAlpha" stdDeviation="3" result="inkBlur"/>'
    f'<feFlood flood-color="{CYAN}" flood-opacity=".35"/>'
    '<feComposite in2="inkBlur" operator="in" result="inkHalo"/>'
    '<feMerge><feMergeNode in="inkHalo"/><feMergeNode in="SourceGraphic"/></feMerge>'
    "</filter>"
)
V3_MOTION_DEFS = (
    '<radialGradient id="glint"><stop stop-color="#fff"/>'
    f'<stop offset=".35" stop-color="{CYAN}"/>'
    f'<stop offset="1" stop-color="{STAR_OUTER}" stop-opacity="0"/></radialGradient>'
    '<filter id="nibGlow" x="-200%" y="-200%" width="500%" height="500%">'
    '<feGaussianBlur in="SourceAlpha" stdDeviation="2.6" result="nibBlur"/>'
    f'<feFlood flood-color="{CYAN}" flood-opacity=".9"/>'
    '<feComposite in2="nibBlur" operator="in" result="nibHalo"/>'
    '<feMerge><feMergeNode in="nibHalo"/><feMergeNode in="SourceGraphic"/></feMerge>'
    "</filter>"
)

# One timeline for both designs: letters 0-2.6 s, star at the pen lift 1.14 s,
# trace and pads up to 3.3 s, sheen 2.55-3.25 s, pad glint 3.05-3.65 s and the
# star glint 3.5-4.3 s.  Every animation fills "both" and ends on the static
# file's frame.
V3_ANIMATION_CSS = """
      .signature-stroke{stroke-dasharray:1 1.1;stroke-dashoffset:1.02;animation:signatureDraw var(--sd) linear var(--sl) both}
      .signature-star{opacity:0;animation:signatureStarReveal .32s ease-out 1.14s both}
      .signature-sheen{opacity:0;animation:signatureFadeIn .7s ease-out 2.55s both}
      .trace-line{stroke-dasharray:1 1.1;stroke-dashoffset:1.02;animation:signatureDraw var(--td) linear var(--tb) both}
      .pad-node{opacity:0;animation:padPop .42s cubic-bezier(.2,.8,.25,1.3) var(--d) both}
      .signature-glint{opacity:0;animation:signatureGlint .8s cubic-bezier(.2,.7,.3,1) 3.5s both}
      @keyframes signatureDraw{to{stroke-dashoffset:0}}
      @keyframes signatureStarReveal{from{opacity:0}to{opacity:1}}
      @keyframes signatureFadeIn{to{opacity:1}}
      @keyframes padPop{0%{opacity:0;transform:scale(.2)}100%{opacity:1;transform:scale(1)}}
      @keyframes signatureGlint{0%{opacity:0;transform:scale(.2) rotate(-24deg)}35%{opacity:1;transform:scale(1) rotate(0deg)}100%{opacity:0;transform:scale(.5) rotate(28deg)}}
      @media(prefers-reduced-motion:reduce){.signature-stroke,.trace-line{animation:none!important;stroke-dashoffset:0!important}.signature-star{animation:none!important;opacity:1!important}.signature-sheen,.pad-node{animation:none!important;opacity:1!important;transform:none!important}.signature-glint,.signature-nibs{display:none!important}}
""".strip("\n")


def v3_glint(center: Point, size: float, class_name: str) -> str:
    """A thin four-ray flare that blooms once over a point and fades away."""

    thin = size * 0.06
    vertical = f"M0 {v3_fmt(-size)}L{v3_fmt(thin)} 0L0 {v3_fmt(size)}L{v3_fmt(-thin)} 0Z"
    horizontal = f"M{v3_fmt(-size * 1.25)} 0L0 {v3_fmt(thin)}L{v3_fmt(size * 1.25)} 0L0 {v3_fmt(-thin)}Z"
    return (
        f'<g transform="translate({v3_point(center)})" aria-hidden="true">'
        f'<g class="{class_name}" filter="url(#starGlow)" fill="url(#glint)">'
        f'<path d="{vertical}"/><path d="{horizontal}"/>'
        f'<path d="{vertical}" transform="rotate(45) scale(.42)"/>'
        f'<path d="{vertical}" transform="rotate(-45) scale(.42)"/>'
        f'<circle r="{v3_fmt(size * 0.09)}" fill="#fff"/></g></g>'
    )


def smil_time(value: str) -> str:
    """SMIL clock values need a leading digit: '.24s' becomes '0.24s'."""

    return f"{float(value.removesuffix('s')):g}s"


def v3_nib(path_id: str, delay: str, duration: str) -> str:
    """A glowing nib: paced motion matches the linear dash reveal of its path."""

    begin, dur = smil_time(delay), smil_time(duration)
    return (
        '<circle r="4.2" opacity="0">'
        f'<animateMotion begin="{begin}" dur="{dur}">'
        f'<mpath href="#{path_id}"/></animateMotion>'
        f'<set attributeName="opacity" to="1" begin="{begin}" dur="{dur}"/></circle>'
    )


@dataclass(frozen=True)
class V3Geometry:
    centre_paths: tuple[tuple[Stroke, str], ...]
    ink_paths: tuple[str, ...]
    sheen_paths: tuple[str, ...]
    bevel_paths: tuple[str, ...]


def v3_geometry(design: Design) -> V3Geometry:
    """Centre lines (for the reveal mask and nib), ink outlines and highlights."""

    letters = V3_LETTERS if not design.faceted else V3_LETTERS[:-1]
    centre: list[tuple[Stroke, str]] = []
    ink: list[str] = []
    sheen: list[str] = []
    bevel: list[str] = []
    for stroke, scale in [(s, 1.0) for s in letters] + [(s, design.join_scale) for s in V3_JOINS]:
        cubics = skewed_cubics(stroke, design.slant)
        nib = nib_vector(design, scale)
        if design.faceted:
            points = facet_points(cubics)
            centre.append((stroke, polyline_path(points)))
            ink.append(polyline_path(ribbon_points(points, nib), closed=True))
            bevel.append(polyline_path(ribbon_points(points, nib, inner=0.0), closed=True))
        else:
            centre.append((stroke, cubic_path(cubics, 0)))
            ink.append(brush_outline(cubics, nib, tapered=True))
            if scale == 1.0:
                offset = [
                    tuple((x + nib[0] * 0.5, y + nib[1] * 0.5) for x, y in cubic)
                    for cubic in cubics
                ]
                sheen.append(cubic_path(offset, 0))  # type: ignore[arg-type]
    return V3Geometry(tuple(centre), tuple(ink), tuple(sheen), tuple(bevel))


def v3_title(design: Design, theme: str, animated: bool) -> tuple[str, str]:
    motion = "Animated " if animated else ""
    title = f"{motion}KC ✦ LT {design.label} signature logo"
    canvas = {
        "dual": "readable on dark and light backgrounds",
        "on-dark": "in bright cobalt and cyan ink for dark backgrounds",
        "on-light": "in deep night-cobalt ink for light backgrounds",
    }[theme]
    desc = f"KC star LT signature {canvas}: {design.summary}."
    if animated:
        desc += " A glowing nib writes it once in about four seconds; reduced motion shows it finished."
    return title, desc


def v3_pad_node(x: float, y: float, delay: str, animated: bool, shapes: str) -> str:
    """Place a pad-like part; the pop animation lives on an untransformed wrapper."""

    style = f' style="--d:{delay}"' if animated else ""
    return (
        f'<g transform="translate({v3_fmt(x)} {v3_fmt(y)})">'
        f'<g class="pad-node"{style}>{shapes}</g></g>'
    )


def v3_chip_shapes(chip: Chip, colour: str) -> str:
    """A small IC: three pins left and right, one on top, three below, a die and pin 1."""

    half, reach = chip.size / 2, chip.size / 2 + 7
    pins = "".join(
        f"M{v3_fmt(-reach)} {offset}H{v3_fmt(-half)}M{v3_fmt(half)} {offset}H{v3_fmt(reach)}"
        f"M{offset} {v3_fmt(half)}V{v3_fmt(reach)}"
        for offset in (-7, 0, 7)
    ) + f"M0 {v3_fmt(-half)}V{v3_fmt(-reach)}"
    return (
        f'<path d="{pins}" stroke-width="2"/>'
        f'<rect x="{v3_fmt(-half)}" y="{v3_fmt(-half)}" width="{v3_fmt(chip.size)}" '
        f'height="{v3_fmt(chip.size)}" rx="2.5" fill="{colour}" fill-opacity=".14" stroke-width="2.4"/>'
        f'<rect x="-6" y="-6" width="12" height="12" fill="{colour}" fill-opacity=".45" stroke="none"/>'
        f'<circle cx="{v3_fmt(-half + 5)}" cy="{v3_fmt(-half + 5)}" r="1.8" fill="{CYAN}" stroke="none"/>'
    )


def v3_circuit(design: Design, theme: str, animated: bool, *, ids: bool = True) -> str:
    """The underline trace with its branches, vias, SMD pads and chip.

    ``ids`` keeps the ``trace`` id that the animated nib follows; embeddings in
    larger documents turn it off so they never collide with the host's ids.
    """

    colour = V3_TRACE[theme]
    begin, duration = design.trace_timing[1], design.trace_timing[0]
    trace_id = ' id="trace"' if ids else ""
    motion = (
        f'{trace_id} class="trace-line" pathLength="1" style="--tb:{begin};--td:{duration}"'
        if animated
        else ""
    )
    traces = [f'<path{motion} d="{design.trace}" stroke-width="4"/>']
    for branch in design.branches:
        branch_motion = (
            f' class="trace-line" pathLength="1" style="--tb:{branch.delay};--td:{branch.duration}"'
            if animated
            else ""
        )
        traces.append(f'<path{branch_motion} d="{branch.path}" stroke-width="{v3_fmt(branch.width)}"/>')
    parts = [
        f'<g fill="none" stroke-linecap="round" stroke-linejoin="miter">{"".join(traces)}</g>'
    ]
    for pad in design.pads:
        ring = "" if pad.radius >= 4 else ' stroke-width="1.8"'
        parts.append(
            v3_pad_node(
                pad.x,
                pad.y,
                pad.delay,
                animated,
                f'<circle r="{v3_fmt(pad.radius)}"{ring}/>'
                f'<circle r="{v3_fmt(pad.radius * 0.45)}" fill="{CYAN}" stroke="none"/>',
            )
        )
    for pad in design.smd_pads:
        parts.append(
            v3_pad_node(
                pad.x,
                pad.y,
                pad.delay,
                animated,
                f'<rect x="{v3_fmt(-pad.radius)}" y="{v3_fmt(-pad.radius * 1.5)}" '
                f'width="{v3_fmt(pad.radius * 2)}" height="{v3_fmt(pad.radius * 3)}" '
                f'fill="{colour}" stroke="none"/>',
            )
        )
    if design.chip is not None:
        chip = design.chip
        parts.append(v3_pad_node(chip.x, chip.y, chip.delay, animated, v3_chip_shapes(chip, colour)))
    return (
        f'<g class="signature-trace" aria-hidden="true" filter="url(#padGlow)" fill="none" '
        f'stroke="{colour}" stroke-width="2.6">{"".join(parts)}</g>'
    )


def v3_document(design: Design, theme: str, animated: bool) -> str:
    geometry = v3_geometry(design)
    stops = V3_INKS[theme]
    defs = [v3_gradient(stops), star_filter_markup("starGlow", design.star.blur), V3_FILTERS]
    if theme == "on-dark":
        defs.append(V3_INK_GLOW)
    if geometry.sheen_paths:
        defs.append(
            '<clipPath id="inkClip">'
            + "".join(f'<use href="#s{i}"/>' for i in range(1, len(geometry.ink_paths) + 1))
            + "</clipPath>"
        )
    trace_begin, trace_duration = design.trace_timing[1], design.trace_timing[0]
    if animated:
        lines = "".join(
            f'<path id="c{index}" class="signature-stroke" pathLength="1" '
            f'style="--sd:{stroke.duration};--sl:{stroke.delay}" '
            f'd="{path}"/>'
            for index, (stroke, path) in enumerate(geometry.centre_paths, start=1)
        )
        defs.append(
            V3_MOTION_DEFS
            + '<mask id="reveal" maskUnits="userSpaceOnUse" x="0" y="0" width="720" height="260">'
            '<g fill="none" stroke="#fff" stroke-width="28" stroke-linecap="round" '
            f'stroke-linejoin="round">{lines}</g></mask>'
        )
        # The underline gets its own mask as well, so the wide reveal of the
        # letters above it never uncovers it before its own stroke starts.
        for stroke, path in geometry.centre_paths:
            if stroke.name == "underline":
                defs.append(
                    '<mask id="revealU" maskUnits="userSpaceOnUse" x="0" y="0" width="720" height="260">'
                    f'<path class="signature-stroke" pathLength="1" style="--sd:{stroke.duration};'
                    f'--sl:{stroke.delay}" d="{path}" fill="none" stroke="#fff" stroke-width="28" '
                    'stroke-linecap="round"/></mask>'
                )
    style = f"\n    <style>\n{V3_ANIMATION_CSS}\n    </style>" if animated else ""
    mask = ' mask="url(#reveal)"' if animated else ""

    join = "round" if not design.faceted else "miter"
    underline = next(
        (i for i, (stroke, _) in enumerate(geometry.centre_paths, start=1) if stroke.name == "underline"),
        0,
    )
    underline_mask = ' mask="url(#revealU)"'
    shapes = "\n".join(
        f'    <path id="s{index}"{underline_mask if animated and index == underline else ""} d="{path}"/>'
        for index, path in enumerate(geometry.ink_paths, start=1)
    )
    ink = (
        f'<g class="signature-ink" fill="url(#ink)" stroke="url(#ink)" stroke-width="2" '
        f'stroke-linejoin="{join}"{mask}>\n{shapes}\n  </g>'
    )
    if theme == "on-dark":
        ink = f'<g filter="url(#inkGlow)">\n  {ink}\n  </g>'
    layers = [ink]
    if geometry.sheen_paths:
        sheen = "".join(f'<path d="{path}"/>' for path in geometry.sheen_paths)
        layers.append(
            '<g clip-path="url(#inkClip)" opacity=".45" aria-hidden="true">'
            f'<g class="signature-sheen" fill="none" stroke="{SHEEN}" stroke-width="1.8" '
            f'stroke-linecap="round">{sheen}</g></g>'
        )
    if geometry.bevel_paths:
        colour, opacity = V3_BEVEL[theme]
        bevel = "".join(f'<path d="{path}"/>' for path in geometry.bevel_paths)
        layers.append(
            f'<g class="signature-bevel" aria-hidden="true" fill="{colour}" '
            f'fill-opacity="{opacity:g}"{mask}>{bevel}</g>'
        )
    layers.append(v3_circuit(design, theme, animated))
    layers.append(star_markup(design.star, filter_id="starGlow"))
    if animated:
        layers.append(v3_glint((design.star.center_x, design.star.center_y), 36, "signature-glint"))
        nibs = "".join(
            v3_nib(f"c{index}", stroke.delay, stroke.duration)
            for index, (stroke, _) in enumerate(geometry.centre_paths, start=1)
        )
        nibs += v3_nib("trace", trace_begin, trace_duration)
        layers.append(
            f'<g class="signature-nibs" aria-hidden="true" fill="{SHEEN}" '
            f'filter="url(#nibGlow)">{nibs}</g>'
        )

    title, desc = v3_title(design, theme, animated)
    body = "\n  ".join(layers)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="720" height="260" '
        'viewBox="0 0 720 260" role="img" aria-labelledby="title desc">\n'
        f'  <title id="title">{title}</title>\n'
        f'  <desc id="desc">{desc}</desc>\n'
        f"  <defs>\n    {''.join(defs)}{style}\n  </defs>\n"
        f"  {body}\n"
        "</svg>\n"
    )


def v3_file_name(design: Design, theme: str, animated: bool) -> str:
    parts = ["kc-lt-signature", design.key]
    if theme != "dual":
        parts.append(theme)
    if animated:
        parts.append("animated")
    return "-".join(parts) + ".svg"


# --- v3 raster fallback ------------------------------------------------------


def fill_convex(mask: bytearray, width: int, height: int, polygon: list[Point]) -> None:
    """Fill a convex polygon into a binary mask (sample at pixel centres)."""

    ys = [point[1] for point in polygon]
    top = max(0, math.floor(min(ys)))
    bottom = min(height - 1, math.ceil(max(ys)))
    edges = list(zip(polygon, polygon[1:] + polygon[:1]))
    for y in range(top, bottom + 1):
        sample_y = y + 0.5
        crossings = []
        for (x1, y1), (x2, y2) in edges:
            if (y1 <= sample_y < y2) or (y2 <= sample_y < y1):
                crossings.append(x1 + (sample_y - y1) * (x2 - x1) / (y2 - y1))
        if len(crossings) < 2:
            continue
        left = max(0, math.ceil(min(crossings) - 0.5))
        right = min(width - 1, math.floor(max(crossings) - 0.5))
        if right >= left:
            row = y * width
            mask[row + left : row + right + 1] = b"\xff" * (right - left + 1)


class HiMask:
    """A supersampled binary coverage mask that downsamples to alpha."""

    def __init__(self, width: int, height: int, supersample: int = 4) -> None:
        self.width, self.height, self.ss = width, height, supersample
        self.hw, self.hh = width * supersample, height * supersample
        self.data = bytearray(self.hw * self.hh)

    def polygon(self, points: list[Point]) -> None:
        fill_convex(self.data, self.hw, self.hh, [(x * self.ss, y * self.ss) for x, y in points])

    def polyline(self, points: list[Point], stroke_width: float) -> None:
        radius = stroke_width * self.ss / 2
        spacing = max(1.0, radius * 0.3)
        scaled = [(x * self.ss, y * self.ss) for x, y in points]
        if len(scaled) == 1:
            scaled = scaled * 2
        for start, end in zip(scaled, scaled[1:]):
            steps = max(1, math.ceil(math.dist(start, end) / spacing))
            for step in range(steps + 1):
                point = lerp(start, end, step / steps)
                draw_disc(self.data, self.hw, self.hh, point[0], point[1], radius)

    def alpha(self) -> bytearray:
        out = bytearray(self.width * self.height)
        ss, hw = self.ss, self.hw
        area = ss * ss
        for y in range(self.height):
            base = y * ss * hw
            rows = [self.data[base + r * hw : base + (r + 1) * hw] for r in range(ss)]
            if not any(any(row) for row in rows):
                continue
            for x in range(self.width):
                start = x * ss
                total = sum(sum(row[start : start + ss]) for row in rows)
                if total:
                    out[y * self.width + x] = round(total / area)
        return out


def v3_ink_colour(stops: tuple[tuple[float, str], ...], x_ratio: float) -> tuple[int, int, int]:
    def rgb(colour: str) -> tuple[int, int, int]:
        value = colour.lstrip("#")
        return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))

    for (o1, c1), (o2, c2) in zip(stops, stops[1:]):
        if x_ratio <= o2 or (o2 == stops[-1][0]):
            local = max(0.0, min(1.0, (x_ratio - o1) / (o2 - o1)))
            return tuple(round(a + (b - a) * local) for a, b in zip(rgb(c1), rgb(c2)))  # type: ignore[return-value]
    raise ValueError("unreachable")


def v3_composite(
    pixels: bytearray,
    width: int,
    alpha: bytearray,
    colour: list[tuple[int, int, int]] | tuple[int, int, int],
    opacity: float = 1.0,
) -> None:
    per_column = isinstance(colour, list)
    for index, coverage in enumerate(alpha):
        if coverage:
            paint = colour[index % width] if per_column else colour
            composite_pixel(pixels, index * 4, paint, round(coverage * opacity))


def v3_centre_points(design: Design, stroke: Stroke) -> list[Point]:
    cubics = skewed_cubics(stroke, design.slant)
    if design.faceted:
        return facet_points(cubics)
    points = [cubics[0][0]]
    for cubic in cubics:
        points.extend(bezier(cubic, step / 24) for step in range(1, 25))
    return points


def render_v3_png(design: Design, theme: str = "dual") -> bytes:
    """Rasterize the static dual-theme v3 signature with the SVG's layer order."""

    width, height = 720, 260
    pixels = bytearray(width * height * 4)
    letters = V3_LETTERS if not design.faceted else V3_LETTERS[:-1]
    ink = HiMask(width, height)
    highlight = HiMask(width, height)
    for stroke, scale in [(s, 1.0) for s in letters] + [(s, design.join_scale) for s in V3_JOINS]:
        points = v3_centre_points(design, stroke)
        nib = nib_vector(design, scale)
        count = len(points) - 1
        for index, (a, b) in enumerate(zip(points, points[1:])):
            fa = taper(index / count) if not design.faceted else 1.0
            fb = taper((index + 1) / count) if not design.faceted else 1.0
            ink.polygon(
                [
                    (a[0] + nib[0] * fa, a[1] + nib[1] * fa),
                    (b[0] + nib[0] * fb, b[1] + nib[1] * fb),
                    (b[0] - nib[0] * fb, b[1] - nib[1] * fb),
                    (a[0] - nib[0] * fa, a[1] - nib[1] * fa),
                ]
            )
            if design.faceted:
                highlight.polygon([(a[0] + nib[0], a[1] + nib[1]), (b[0] + nib[0], b[1] + nib[1]), b, a])
        ink.polyline(points, 2.0)
        if not design.faceted and scale == 1.0:
            highlight.polyline([(x + nib[0] * 0.5, y + nib[1] * 0.5) for x, y in points], 1.8)
    stops = V3_INKS[theme]
    colours = [v3_ink_colour(stops, x / (width - 1)) for x in range(width)]
    ink_alpha = ink.alpha()
    v3_composite(pixels, width, ink_alpha, colours)
    high_alpha = highlight.alpha()
    if design.faceted:
        colour, opacity = V3_BEVEL[theme]
        v3_composite(pixels, width, high_alpha, v3_ink_colour(((0, colour), (1, colour)), 0), opacity)
    else:
        clipped = bytearray(min(a, b) for a, b in zip(high_alpha, ink_alpha))
        v3_composite(pixels, width, clipped, (234, 252, 255), 0.45)

    trace_colour = v3_ink_colour(((0, V3_TRACE[theme]), (1, V3_TRACE[theme])), 0)
    trace = HiMask(width, height)
    trace.polyline(polyline_from_trace(design.trace), 4.0)
    for branch in design.branches:
        trace.polyline(polyline_from_trace(branch.path), branch.width)
    for pad in design.pads:
        ring = [
            (pad.x + pad.radius * math.cos(step * math.pi / 18), pad.y + pad.radius * math.sin(step * math.pi / 18))
            for step in range(37)
        ]
        trace.polyline(ring, 2.6 if pad.radius >= 4 else 1.8)
    for pad in design.smd_pads:
        trace.polygon(
            [
                (pad.x - pad.radius, pad.y - pad.radius * 1.5),
                (pad.x + pad.radius, pad.y - pad.radius * 1.5),
                (pad.x + pad.radius, pad.y + pad.radius * 1.5),
                (pad.x - pad.radius, pad.y + pad.radius * 1.5),
            ]
        )
    die = HiMask(width, height)
    if design.chip is not None:
        chip = design.chip
        half, reach = chip.size / 2, chip.size / 2 + 7
        cx, cy = chip.x, chip.y
        body = [(cx - half, cy - half), (cx + half, cy - half), (cx + half, cy + half), (cx - half, cy + half)]
        trace.polyline(body + body[:1], 2.4)
        for offset in (-7, 0, 7):
            trace.polyline([(cx - reach, cy + offset), (cx - half, cy + offset)], 2.0)
            trace.polyline([(cx + half, cy + offset), (cx + reach, cy + offset)], 2.0)
            trace.polyline([(cx + offset, cy + half), (cx + offset, cy + reach)], 2.0)
        trace.polyline([(cx, cy - half), (cx, cy - reach)], 2.0)
        die.polygon([(cx - 6, cy - 6), (cx + 6, cy - 6), (cx + 6, cy + 6), (cx - 6, cy + 6)])
    v3_composite(pixels, width, die.alpha(), trace_colour, 0.45)
    v3_composite(pixels, width, trace.alpha(), trace_colour)
    core = HiMask(width, height)
    for pad in design.pads:
        core.polyline([(pad.x, pad.y)], pad.radius * 0.9)
    if design.chip is not None:
        core.polyline([(design.chip.x - design.chip.size / 2 + 5, design.chip.y - design.chip.size / 2 + 5)], 3.6)
    v3_composite(pixels, width, core.alpha(), (56, 226, 255))
    paint_star(pixels, width, height, design.star)

    raw = bytearray()
    row_width = width * 4
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * row_width : (y + 1) * row_width])
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", header)
        + png_chunk(b"IDAT", zlib.compress(bytes(raw), level=9))
        + png_chunk(b"IEND", b"")
    )


def polyline_from_trace(path: str) -> list[Point]:
    """Parse the M/H/V/L trace paths used by the v3 designs."""

    tokens = re.findall(r"[MHVL]|-?\d+(?:\.\d+)?", path)
    points: list[Point] = []
    index = 0
    while index < len(tokens):
        command = tokens[index]
        if command in {"M", "L"}:
            points.append((float(tokens[index + 1]), float(tokens[index + 2])))
            index += 3
        elif command == "H":
            points.append((float(tokens[index + 1]), points[-1][1]))
            index += 2
        elif command == "V":
            points.append((points[-1][0], float(tokens[index + 1])))
            index += 2
        else:
            raise ValueError(f"Unsupported trace token {command!r} in {path}")
    return points


# --- v3 mark inside the profile banners ---------------------------------------

BANNER_SIGNATURE_RE = re.compile(
    r"<!-- KC_LT_SIGNATURE_START -->.*?<!-- KC_LT_SIGNATURE_END -->", re.DOTALL
)
# Placement of the v3b mark (x 44-714, y 33-256 in its own 720 x 260 space)
# under each banner portrait: centred on the portrait, clear of the text column.
BANNER_SIGNATURE_TRANSFORMS = {
    False: "translate(22 211) scale(.36)",
    True: "translate(238.7 215.4) scale(.32)",
}
# Banner timeline: letters write in pen order (0-2.2 s), the star lands in the
# pen lift (1.14 s), the PCB draws and its parts pop until 3.62 s.  It plays
# once; reduced motion shows the finished mark (the banner's global
# "animation:none" rule would otherwise leave hidden parts hidden).
BANNER_SIGNATURE_CSS = """
      .kcs-l{opacity:0;animation:kcsWrite var(--sd) ease-out var(--sl) both}
      .signature-star{opacity:0;animation:signatureStarReveal .32s ease-out 1.14s both}
      .trace-line{stroke-dasharray:1 1.1;stroke-dashoffset:1.02;animation:signatureDraw var(--td) linear var(--tb) both}
      .pad-node{opacity:0;animation:padPop .42s cubic-bezier(.2,.8,.25,1.3) var(--d) both}
      @keyframes kcsWrite{to{opacity:1}}
      @keyframes signatureDraw{to{stroke-dashoffset:0}}
      @keyframes signatureStarReveal{from{opacity:0}to{opacity:1}}
      @keyframes padPop{0%{opacity:0;transform:scale(.2)}100%{opacity:1;transform:scale(1)}}
      @media(prefers-reduced-motion:reduce){.kcs-l,.signature-star,.pad-node{animation:none!important;opacity:1!important;transform:none!important}.trace-line{animation:none!important;stroke-dashoffset:0!important}}
""".strip("\n")


def banner_signature_defs(design: Design = V3_DEFAULT, theme: str = "on-dark") -> str:
    """Ink gradient, pad glow and star glow for the embedded v3 mark."""

    stops = "".join(
        f'<stop{f" offset=\"{offset:g}\"" if offset else ""} stop-color="{colour}"/>'
        for offset, colour in V3_INKS[theme]
    )
    return (
        '<linearGradient id="signatureInk" x1="60" y1="230" x2="690" y2="50" '
        f'gradientUnits="userSpaceOnUse">{stops}</linearGradient>'
        "\n    <!-- KC_LT_STAR_FILTER_START -->"
        + star_filter_markup("signatureStarGlow", design.star.blur)
        + V3_FILTERS.replace('id="padGlow"', 'id="signaturePadGlow"')
        + "<!-- KC_LT_STAR_FILTER_END -->"
    )


def banner_signature(
    transform: str, *, animated: bool, design: Design = V3_DEFAULT, theme: str = "on-dark"
) -> str:
    """The default KC star LT mark (v3b, engraved) as one positioned banner group.

    Letters are written in pen order by fading each stroke in; the circuit uses
    the same trace and pad classes as the stand-alone signature.  No SMIL, no
    ids that could collide with the host document.
    """

    geometry = v3_geometry(design)
    strokes = [stroke for stroke, _ in geometry.centre_paths]

    def motion(stroke: Stroke) -> str:
        return (
            f' class="kcs-l" style="--sd:{stroke.duration};--sl:{stroke.delay}"' if animated else ""
        )

    ink = "".join(
        f'<path{motion(stroke)} d="{path}"/>' for stroke, path in zip(strokes, geometry.ink_paths)
    )
    colour, opacity = V3_BEVEL[theme]
    bevel = "".join(
        f'<path{motion(stroke)} d="{path}"/>' for stroke, path in zip(strokes, geometry.bevel_paths)
    )
    circuit = v3_circuit(design, theme, animated, ids=False).replace(
        "url(#padGlow)", "url(#signaturePadGlow)"
    )
    return (
        "<!-- KC_LT_SIGNATURE_START -->"
        f'<g transform="{transform}" aria-hidden="true">'
        f'<g class="signature-ink" fill="url(#signatureInk)" stroke="url(#signatureInk)" '
        f'stroke-width="2" stroke-linejoin="miter">{ink}</g>'
        f'<g class="signature-bevel" fill="{colour}" fill-opacity="{opacity:g}">{bevel}</g>'
        f"{circuit}"
        f'{star_markup(design.star, filter_id="signatureStarGlow")}'
        "</g><!-- KC_LT_SIGNATURE_END -->"
    )


def update_banner_source(path: Path, source: str) -> str:
    """Insert the default v3b mark into a banner skeleton or a previous banner."""

    mobile = "mobile" in path.name
    animated = "animated" in path.name
    source = STAR_EMBED_RE.sub("", source)
    source = STAR_FILTER_EMBED_RE.sub("", source)
    gradient = banner_signature_defs()
    source, gradient_count = SIGNATURE_GRADIENT_RE.subn(lambda _: gradient, source, count=1)
    if gradient_count != 1:
        raise ValueError(f"Could not find one signature gradient in {path.name}")
    replacement = banner_signature(BANNER_SIGNATURE_TRANSFORMS[mobile], animated=animated)
    source, group_count = BANNER_SIGNATURE_RE.subn(lambda _: replacement, source, count=1)
    if group_count == 0:
        source, group_count = SIGNATURE_GROUP_RE.subn(lambda _: replacement, source, count=1)
    if group_count != 1:
        raise ValueError(f"Could not find one signature group in {path.name}")

    source = SIGNATURE_CSS_RE.sub("", source)
    if animated:
        block = (
            "\n      /* KC_LT_SIGNATURE_ANIMATION_START */\n"
            f"{BANNER_SIGNATURE_CSS}\n"
            "      /* KC_LT_SIGNATURE_ANIMATION_END */\n"
        )
        source, style_count = re.subn(
            r"[ \t]*</style>", lambda _: f"{block}    </style>", source, count=1
        )
        if style_count != 1:
            raise ValueError(f"Could not find the banner style block in {path.name}")
    return source


def v3_outputs() -> dict[Path, bytes]:
    outputs: dict[Path, bytes] = {}
    for design in V3_DESIGNS:
        for theme in V3_THEMES:
            for animated in (False, True):
                name = v3_file_name(design, theme, animated)
                outputs[BRAND_DIR / name] = v3_document(design, theme, animated).encode()
        outputs[BRAND_DIR / f"kc-lt-signature-{design.key}.png"] = render_v3_png(design)
    return outputs


def expected_outputs() -> dict[Path, bytes]:
    outputs: dict[Path, bytes] = {
        BRAND_DIR / "kc-lt-signature.svg": svg_document("master").encode(),
        BRAND_DIR / "kc-lt-signature-animated.svg": svg_document("animated").encode(),
        BRAND_DIR / "kc-lt-signature-compact.svg": svg_document("compact").encode(),
        BRAND_DIR / "kc-lt-signature-light.svg": svg_document("light").encode(),
        BRAND_DIR / "kc-lt-signature-monochrome.svg": svg_document("monochrome").encode(),
        BRAND_DIR / "kc-lt-signature.png": render_png(
            720, 260, PRIMARY_STROKES, 14, FULL_STAR
        ),
        BRAND_DIR / "kc-lt-signature-compact.png": render_png(
            360, 200, COMPACT_STROKES, 10.5, COMPACT_STAR
        ),
    }
    outputs.update(v3_outputs())
    for path in BANNER_FILES:
        source = path.read_text(encoding="utf-8-sig")
        outputs[path] = update_banner_source(path, source).encode()
    for path in SOCIAL_FILES:
        source = path.read_text(encoding="utf-8-sig")
        outputs[path] = update_social_source(path, source).encode()
    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify that every generated signature asset is current without writing.",
    )
    args = parser.parse_args()

    outputs = expected_outputs()
    stale: list[Path] = []
    for path, content in outputs.items():
        if not path.exists() or path.read_bytes() != content:
            stale.append(path)
            if not args.check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)

    if args.check and stale:
        for path in stale:
            print(f"STALE {path.relative_to(ROOT)}")
        return 1
    action = "Verified" if args.check else "Generated"
    print(f"{action} {len(outputs)} KC star LT signature assets and embeddings.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
