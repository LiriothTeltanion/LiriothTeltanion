"""Contract tests for the v3 KC star LT signature in assets/brand/."""

from __future__ import annotations

import re
import struct
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.profile import generate_signature_assets as signature  # noqa: E402


BRAND = ROOT / "assets" / "brand"
NS = "{http://www.w3.org/2000/svg}"
SVG_FILES = (
    "kc-lt-signature.svg",
    "kc-lt-signature-animated.svg",
    "kc-lt-signature-animated-light.svg",
    "kc-lt-signature-light.svg",
    "kc-lt-signature-monochrome.svg",
    "kc-lt-signature-compact.svg",
)
ANIMATED_FILES = ("kc-lt-signature-animated.svg", "kc-lt-signature-animated-light.svg")
GITHUB_DARK = "#0d1117"
GITHUB_LIGHT = "#ffffff"
NIGHT = "#071024"


def relative_luminance(colour: str) -> float:
    channels = []
    for value in signature.hex_rgb(colour):
        channel = value / 255
        channels.append(
            channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        )
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: str, second: str) -> float:
    high, low = sorted((relative_luminance(first), relative_luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def seconds(value: str) -> float:
    return float(value.removesuffix("s"))


class SignatureV3AssetTests(unittest.TestCase):
    def test_brand_svgs_are_small_self_contained_and_font_free(self) -> None:
        for name in SVG_FILES:
            path = BRAND / name
            source = path.read_text(encoding="utf-8")
            self.assertLess(path.stat().st_size, 12 * 1024, name)
            ET.fromstring(source)
            for forbidden in ("<text", "<script", "<image", "font-family", "@import", "http://", "https://"):
                if forbidden.startswith("http"):
                    # The SVG namespace declaration is the only permitted URL.
                    stripped = source.replace('xmlns="http://www.w3.org/2000/svg"', "")
                    self.assertNotIn(forbidden, stripped, name)
                else:
                    self.assertNotIn(forbidden, source, name)

    def test_every_variant_keeps_title_description_and_one_star(self) -> None:
        for name in SVG_FILES:
            root = ET.parse(BRAND / name).getroot()
            self.assertEqual(root.get("role"), "img", name)
            self.assertIn("KC ✦ LT", root.find(f"{NS}title").text or "", name)
            self.assertIn("KC star LT", root.find(f"{NS}desc").text or "", name)
            self.assertEqual(
                len(root.findall(f'.//{NS}g[@class="signature-star"]')), 1, name
            )

    def test_crystal_lily_sits_in_the_free_corner_of_full_size_variants(self) -> None:
        for name in SVG_FILES:
            root = ET.parse(BRAND / name).getroot()
            lilies = root.findall(f'.//{NS}g[@class="signature-lily"]')
            expected = 0 if name == "kc-lt-signature-compact.svg" else 1
            self.assertEqual(len(lilies), expected, name)
            if lilies:
                self.assertEqual(lilies[0].get("aria-hidden"), "true", name)

        points = [
            point
            for petal in signature.FULL_LILY.petals
            for point in signature.petal_points(signature.FULL_LILY.base, petal)
        ]
        t_bar_end_x = 649
        for x, y in points:
            self.assertGreater(x, t_bar_end_x + 10)
            self.assertLess(x, 720 - signature.LILY_OUTLINE_WIDTH)
            self.assertGreater(y, 70)
            self.assertLess(y, 260)

    def test_ink_contrast_reads_on_both_github_themes(self) -> None:
        for _, colour in signature.INK_STOPS:
            self.assertGreaterEqual(contrast(colour, GITHUB_DARK), 3.0, colour)
            self.assertGreaterEqual(contrast(colour, GITHUB_LIGHT), 3.0, colour)
        for _, colour in signature.LIGHT_INK_STOPS:
            self.assertGreaterEqual(contrast(colour, GITHUB_DARK), 3.0, colour)
            self.assertGreaterEqual(contrast(colour, NIGHT), 3.0, colour)
        self.assertGreaterEqual(contrast(signature.MONO_INK, GITHUB_LIGHT), 4.5)

    def test_sheen_opacity_matches_between_static_and_motion_states(self) -> None:
        master = ET.parse(BRAND / "kc-lt-signature.svg").getroot()
        sheen = master.find(f'.//{NS}g[@class="signature-sheen"]')
        self.assertIsNotNone(sheen)
        self.assertEqual(float(sheen.get("opacity")), signature.SHEEN_OPACITY)
        animated = (BRAND / "kc-lt-signature-animated.svg").read_text(encoding="utf-8")
        opacity = f"{signature.SHEEN_OPACITY:g}".lstrip("0")
        self.assertIn(f"@keyframes signatureSheen{{to{{opacity:{opacity}}}}}", animated)
        self.assertIn(f".signature-sheen{{animation:none!important;opacity:{opacity}!important}}", animated)


class SignatureV3MotionTests(unittest.TestCase):
    def test_motion_plays_once_and_rests_before_five_seconds(self) -> None:
        for name in ANIMATED_FILES:
            source = (BRAND / name).read_text(encoding="utf-8")
            self.assertNotIn("infinite", source, name)
            self.assertNotIn('repeatCount="indefinite"', source, name)
            css = re.search(r"<style>(.*?)</style>", source, re.DOTALL)
            self.assertIsNotNone(css, name)
            timed = re.findall(
                r"animation:[a-zA-Z]+ (\.?\d*\.?\d+s) [^;}]*? (\.?\d*\.?\d+s) both", css.group(1)
            )
            self.assertGreaterEqual(len(timed), 5, name)
            for duration, delay in timed:
                self.assertLessEqual(seconds(duration) + seconds(delay), signature.MOTION_END_SECONDS, name)
            smil = re.findall(r'begin="([\d.]+s)" dur="([\d.]+s)"', source)
            self.assertEqual(len(smil), 16, name)
            for begin, duration in smil:
                self.assertLessEqual(seconds(begin) + seconds(duration), signature.MOTION_END_SECONDS, name)
            lily_draw = re.search(r"\.lily-line\{[^}]*animation:signatureDraw ([\d.]+s) ", source)
            self.assertIsNotNone(lily_draw, name)
            for delay in re.findall(r"--d:([\d.]+s)", source):
                self.assertLessEqual(
                    seconds(delay) + seconds(lily_draw.group(1)), signature.MOTION_END_SECONDS, name
                )
            for stroke in signature.PRIMARY_STROKES:
                self.assertLessEqual(
                    seconds(stroke.delay) + seconds(stroke.duration), signature.MOTION_END_SECONDS
                )
        self.assertLess(signature.MOTION_END_SECONDS, 5.0)

    def test_reduced_motion_shows_the_finished_signature(self) -> None:
        for name in ANIMATED_FILES:
            source = (BRAND / name).read_text(encoding="utf-8")
            reduced = re.search(r"@media\(prefers-reduced-motion:reduce\)\{(.*)\}\s*</style>", source, re.DOTALL)
            self.assertIsNotNone(reduced, name)
            block = reduced.group(1)
            for rule in (
                ".signature-stroke,.lily-line{animation:none!important;stroke-dashoffset:0!important}",
                ".signature-star{animation:none!important;opacity:1!important}",
                ".lily-fill{animation:none!important;opacity:1!important}",
                ".signature-glint,.lily-glint,.signature-nibs{display:none!important}",
            ):
                self.assertIn(rule, block, name)
            # Every animated class in the stylesheet is settled by the media query.
            animated_classes = set(re.findall(r"\.([a-z-]+)\{[^}]*animation:", source))
            for class_name in animated_classes:
                self.assertIn(f".{class_name}", block, f"{name}: {class_name}")

    def test_hidden_strokes_leave_no_round_cap_dots(self) -> None:
        source = (BRAND / "kc-lt-signature-animated.svg").read_text(encoding="utf-8")
        for selector in ("signature-stroke", "lily-line"):
            rule = re.search(rf"\.{selector}\{{stroke-dasharray:1 ([\d.]+);stroke-dashoffset:([\d.]+);", source)
            self.assertIsNotNone(rule, selector)
            gap, offset = float(rule.group(1)), float(rule.group(2))
            self.assertGreater(gap, 1.0, selector)
            self.assertGreater(offset, 1.0, selector)
            self.assertLessEqual(offset, gap, selector)

    def test_pen_nibs_follow_the_eight_canonical_strokes(self) -> None:
        for name in ANIMATED_FILES:
            root = ET.parse(BRAND / name).getroot()
            ink = root.find(f'.//{NS}g[@class="signature-ink"]')
            ids = [path.get("id") for path in ink.findall(f"./{NS}path")]
            self.assertEqual(ids, [f"s{index}" for index in range(1, 9)], name)
            nibs = root.find(f'.//{NS}g[@class="signature-nibs"]')
            self.assertIsNotNone(nibs, name)
            self.assertEqual(nibs.get("aria-hidden"), "true", name)
            targets = [mpath.get("href") for mpath in nibs.iter(f"{NS}mpath")]
            self.assertEqual(targets, [f"#{identifier}" for identifier in ids], name)
            for element in nibs.iter():
                for attribute in ("begin", "dur"):
                    value = element.get(attribute)
                    if value is not None:
                        self.assertRegex(value, r"^\d", f"{name}: SMIL clock {value}")


class SignatureV3FallbackTests(unittest.TestCase):
    def test_png_fallbacks_have_the_expected_size(self) -> None:
        expected = {
            "kc-lt-signature.png": (720, 260),
            "kc-lt-signature-light.png": (720, 260),
            "kc-lt-signature-compact.png": (360, 200),
        }
        for name, size in expected.items():
            data = (BRAND / name).read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n", name)
            self.assertEqual(struct.unpack(">II", data[16:24]), size, name)

    def test_v3_layers_stay_out_of_banner_and_social_embeddings(self) -> None:
        for path in (*signature.BANNER_FILES, *signature.SOCIAL_FILES):
            source = path.read_text(encoding="utf-8")
            for marker in ("signature-sheen", "signature-lily", "signature-nibs"):
                self.assertNotIn(marker, source, path.name)


if __name__ == "__main__":
    unittest.main()
