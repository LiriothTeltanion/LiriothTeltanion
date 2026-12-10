"""Contract tests for the v3a and v3b KC star LT signature candidates."""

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
CANVASES = {
    "dual": ("#0d1117", "#ffffff"),
    "on-dark": ("#0d1117", "#071024"),
    "on-light": ("#ffffff",),
}


def candidate_files(*, animated: bool | None = None) -> list[tuple[str, str, str]]:
    """Return (file name, design key, theme) for every generated candidate SVG."""

    files = []
    for design in signature.V3_DESIGNS:
        for theme in signature.V3_THEMES:
            for moving in (False, True):
                if animated is None or animated == moving:
                    files.append((signature.v3_file_name(design, theme, moving), design.key, theme))
    return files


def relative_luminance(colour: str) -> float:
    value = colour.lstrip("#")
    channels = []
    for index in (0, 2, 4):
        channel = int(value[index : index + 2], 16) / 255
        channels.append(
            channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        )
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: str, second: str) -> float:
    high, low = sorted((relative_luminance(first), relative_luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class SignatureCandidateTests(unittest.TestCase):
    def test_two_designs_in_three_inks_static_and_animated(self) -> None:
        self.assertEqual([design.key for design in signature.V3_DESIGNS], ["v3a", "v3b"])
        names = [name for name, _, _ in candidate_files()]
        self.assertEqual(len(names), 12)
        self.assertEqual(len(set(names)), 12)
        for name in names:
            self.assertTrue((BRAND / name).is_file(), name)

    def test_candidates_are_small_self_contained_and_font_free(self) -> None:
        for name, _, _ in candidate_files():
            path = BRAND / name
            source = path.read_text(encoding="utf-8")
            # v3b carries a whole circuit board (traces, vias, SMD pads, a chip):
            # 14 KiB still keeps every README signature request trivially small.
            self.assertLess(path.stat().st_size, 14 * 1024, name)
            body = source.replace('xmlns="http://www.w3.org/2000/svg"', "")
            for forbidden in ("<text", "<script", "<image", "font-family", "http:", "https:", "@import"):
                self.assertNotIn(forbidden, body, name)
            root = ET.parse(path).getroot()
            self.assertEqual(root.get("role"), "img", name)
            self.assertEqual(root.get("aria-labelledby"), "title desc", name)
            self.assertIn("KC", root.find(f"{NS}title").text or "", name)
            self.assertIn("KC star LT", root.find(f"{NS}desc").text or "", name)
            self.assertEqual(len(root.findall(f'.//{NS}g[@class="signature-star"]')), 1, name)
            self.assertEqual(len(root.findall(f'.//{NS}g[@class="signature-ink"]')), 1, name)

    def test_designs_keep_the_signature_shape_and_circuit_ending(self) -> None:
        for name, key, _ in candidate_files():
            source = (BRAND / name).read_text(encoding="utf-8")
            root = ET.parse(BRAND / name).getroot()
            ink = root.find(f'.//{NS}g[@class="signature-ink"]')
            # v3a: eight letter strokes plus the K-C join; v3b draws the underline as a
            # trace.  There is no L-T join: it turned the T into a J ("KCLJT").
            self.assertEqual(len(ink.findall(f".//{NS}path")), 9 if key == "v3a" else 8, name)
            pads = root.findall(f'.//{NS}g[@class="pad-node"]')
            # v3b: 9 vias and pads, 3 SMD pads and the chip.
            self.assertEqual(len(pads), 1 if key == "v3a" else 13, name)
            traces = root.findall(f'.//{NS}g[@class="signature-trace"]/{NS}g/{NS}path')
            self.assertEqual(len(traces), 1 if key == "v3a" else 7, name)
            for trace in traces:
                self.assertRegex(trace.get("d"), r"^M[\d. ]+(?:[HVL][\d. ]+)+$", name)
            self.assertNotIn("lily", source, name)
            highlight = "signature-sheen" if key == "v3a" else "signature-bevel"
            self.assertIn(f'class="{highlight}"', source, name)

    def test_inks_keep_graphic_contrast_on_their_canvases(self) -> None:
        for theme, canvases in CANVASES.items():
            colours = [colour for _, colour in signature.V3_INKS[theme]]
            colours.append(signature.V3_TRACE[theme])
            for colour in colours:
                for canvas in canvases:
                    self.assertGreaterEqual(
                        contrast(colour, canvas), 3.0, f"{theme} {colour} on {canvas}"
                    )

    def test_animation_plays_once_and_ends_under_five_seconds(self) -> None:
        self.assertLess(signature.V3_MOTION_END_SECONDS, 5.0)
        for name, _, _ in candidate_files(animated=True):
            source = (BRAND / name).read_text(encoding="utf-8")
            self.assertNotIn("infinite", source, name)
            self.assertNotIn("repeatCount", source, name)
            ends = [
                float(duration) + float(delay)
                for duration, delay in re.findall(r"animation:\w+ ([\d.]+)s [^;}]*? ([\d.]+)s both", source)
            ]
            self.assertEqual(len(ends), 3, name)  # star reveal, sheen fade, star glint
            ends += [
                float(duration) + float(delay)
                for duration, delay in re.findall(r"--sd:([\d.]+)s;\s*--sl:([\d.]+)s", source)
            ]
            ends += [
                float(begin) + float(duration)
                for begin, duration in re.findall(r"--tb:([\d.]+)s;--td:([\d.]+)s", source)
            ]
            ends += [float(delay) + 0.42 for delay in re.findall(r"--d:([\d.]+)s", source)]
            smil = re.findall(r'begin="([\d.]+)s" dur="([\d.]+)s"', source)
            self.assertGreaterEqual(len(smil), 18, name)
            ends += [float(begin) + float(duration) for begin, duration in smil]
            self.assertGreaterEqual(len(ends), 30, name)
            self.assertLessEqual(max(ends), signature.V3_MOTION_END_SECONDS + 1e-9, name)

    def test_reduced_motion_settles_every_animated_class(self) -> None:
        for name, _, _ in candidate_files(animated=True):
            source = (BRAND / name).read_text(encoding="utf-8")
            media = re.search(r"@media\(prefers-reduced-motion:reduce\)\{(.*)\}\s*</style>", source, re.S)
            self.assertIsNotNone(media, name)
            rules = media.group(1)
            animated_classes = re.findall(r"\.([a-z-]+)\{(?:opacity:0;)?(?:stroke-dasharray[^}]*)?animation", source)
            self.assertGreaterEqual(len(animated_classes), 6, name)
            for selector in animated_classes:
                self.assertIn(f".{selector}", rules, f"{name} {selector}")
            self.assertIn(".signature-glint,.signature-nibs{display:none!important}", rules, name)
            self.assertIn("animation:none!important", rules, name)

    def test_reveal_dash_hides_round_caps_and_nibs_follow_their_paths(self) -> None:
        for name, _, _ in candidate_files(animated=True):
            source = (BRAND / name).read_text(encoding="utf-8")
            for selector in ("signature-stroke", "trace-line"):
                rule = re.search(
                    rf"\.{selector}\{{stroke-dasharray:1 ([\d.]+);stroke-dashoffset:([\d.]+)", source
                )
                self.assertIsNotNone(rule, f"{name} {selector}")
                self.assertGreater(float(rule.group(1)), 1, name)
                self.assertGreater(float(rule.group(2)), 1, name)
            root = ET.parse(BRAND / name).getroot()
            ids = {element.get("id") for element in root.iter() if element.get("id")}
            targets = re.findall(r'<mpath href="#([^"]+)"/>', source)
            self.assertGreaterEqual(len(targets), 9, name)
            for target in targets:
                self.assertIn(target, ids, f"{name} #{target}")
            for clock in re.findall(r'(?:begin|dur)="([^"]+)"', source):
                self.assertRegex(clock, r"^\d", name)

    def test_static_files_are_the_final_frame_without_motion(self) -> None:
        for name, _, _ in candidate_files(animated=False):
            source = (BRAND / name).read_text(encoding="utf-8")
            for marker in ("@keyframes", "<animate", "<style", "mask="):
                self.assertNotIn(marker, source, name)

    def test_png_fallbacks_have_expected_sizes(self) -> None:
        for design in signature.V3_DESIGNS:
            png = (BRAND / f"kc-lt-signature-{design.key}.png").read_bytes()
            self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n", design.key)
            self.assertEqual(struct.unpack(">II", png[16:24]), (720, 260), design.key)

    def test_l_and_t_stay_separate_letters(self) -> None:
        joins = [stroke.name for stroke in signature.V3_JOINS]
        self.assertEqual(joins, ["K-C join"])
        self.assertIs(signature.V3_DEFAULT, signature.V3B)

    def test_readme_and_banners_use_v3b_and_social_cards_stay_v2(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for name in (
            "kc-lt-signature-v3b.svg",
            "kc-lt-signature-v3b-animated.svg",
            "kc-lt-signature-v3b-on-dark.svg",
            "kc-lt-signature-v3b-on-dark-animated.svg",
            "kc-lt-signature-v3b-on-light.svg",
            "kc-lt-signature-v3b-on-light-animated.svg",
        ):
            self.assertIn(f"./assets/brand/{name}", readme, name)
        self.assertIn('media="(prefers-reduced-motion: reduce)"', readme)
        for path in signature.BANNER_FILES:
            source = path.read_text(encoding="utf-8")
            self.assertEqual(source.count("<!-- KC_LT_SIGNATURE_START -->"), 1, path.name)
            for marker in ("signature-trace", "pad-node", "signature-bevel"):
                self.assertIn(marker, source, path.name)
            self.assertNotIn("<animate", source, path.name)
            self.assertEqual(
                signature.update_banner_source(path, source), source, f"{path.name} is idempotent"
            )
        for path in signature.SOCIAL_FILES:
            source = path.read_text(encoding="utf-8")
            for marker in ("signature-trace", "pad-node", "signature-bevel", "revealU"):
                self.assertNotIn(marker, source, path.name)


if __name__ == "__main__":
    unittest.main()
