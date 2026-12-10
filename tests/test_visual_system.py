"""Tests for the Circuit illustration system and the generated section art."""

from __future__ import annotations

import json
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from tools.profile import generate_section_art, visual_system as vs


ROOT = Path(__file__).resolve().parent.parent
SVG = "{http://www.w3.org/2000/svg}"


class TokenTests(unittest.TestCase):
    def test_text_roles_meet_wcag_aa_on_every_surface(self) -> None:
        for text_name, surface, ratio in vs.contrast_table():
            with self.subTest(text=text_name, surface=surface):
                self.assertGreaterEqual(ratio, 4.5)

    def test_canvas_frame_stays_visible_on_github_dark(self) -> None:
        self.assertGreaterEqual(vs.contrast_ratio(vs.color("cobalt-400"), vs.GITHUB_DARK), 3.0)

    def test_route_uses_only_straight_and_45_degree_segments(self) -> None:
        for start, end in (((0, 0), (100, 20)), ((461, 214), (348, 160)), ((10, 10), (30, 200))):
            points = vs.route(*start, *end)
            for (x1, y1), (x2, y2) in zip(points, points[1:]):
                dx, dy = abs(x2 - x1), abs(y2 - y1)
                with self.subTest(segment=((x1, y1), (x2, y2))):
                    self.assertTrue(dx == 0 or dy == 0 or abs(dx - dy) < 1e-9)


class GeneratedArtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.outputs = generate_section_art.expected_outputs()

    def test_generated_files_are_current(self) -> None:
        for path, expected in self.outputs.items():
            with self.subTest(path=path.name):
                self.assertEqual(path.read_text(encoding="utf-8"), expected)

    def test_generated_files_pass_the_strict_audit(self) -> None:
        findings = vs.audit(self.outputs.keys())
        self.assertEqual([f"{f.path}: {f.message}" for f in findings], [])

    def test_animated_files_honour_reduced_motion(self) -> None:
        for path, source in self.outputs.items():
            if "@keyframes" in source:
                with self.subTest(path=path.name):
                    self.assertRegex(source, vs.REDUCED)

    def test_banner_keeps_both_names_and_the_signature(self) -> None:
        for name in ("profile-banner-animated.svg", "profile-banner-static.svg",
                     "profile-banner-mobile-animated.svg", "profile-banner-mobile-static.svg"):
            source = self.outputs[ROOT / "assets" / name]
            with self.subTest(name=name):
                self.assertIn("Kevin Cusnir", source)
                self.assertIn("Lirioth Teltanion", source)
                self.assertIn('stroke="url(#signatureInk)"', source)

    def test_crystal_lily_is_a_rare_accent(self) -> None:
        lilies = sum(source.count("M0 18V44") for source in self.outputs.values())
        self.assertLessEqual(lilies, 2)

    def test_roadmap_marks_only_stage_one_as_proven(self) -> None:
        source = self.outputs[ROOT / "assets" / "learning-roadmap-mobile.svg"]
        root = ET.fromstring(source)
        dashed_panels = [
            node for node in root.iter(f"{SVG}path")
            if node.get("class") == "card" and node.get("stroke-dasharray")
        ]
        self.assertEqual(len(dashed_panels), 3)

    def test_footer_keeps_the_signature_slot_clear(self) -> None:
        source = self.outputs[ROOT / "assets" / "visuals" / "footer.svg"]
        x, y, w, h = generate_section_art.FOOTER_SIGNATURE_SLOT
        root = ET.fromstring(source)
        for node in root.iter(f"{SVG}text"):
            tx, ty = float(node.get("x", 0)), float(node.get("y", 0))
            anchor = node.get("text-anchor", "start")
            with self.subTest(text="".join(node.itertext())):
                inside = x <= tx <= x + w and y <= ty <= y + h
                self.assertFalse(inside and anchor == "start")


class LibraryTests(unittest.TestCase):
    def test_about_me_fits_the_library_budget(self) -> None:
        path = ROOT / "assets" / "visuals" / "about-me.svg"
        self.assertLessEqual(path.stat().st_size, vs.BUDGET_LIBRARY)
        self.assertNotRegex(path.read_text(encoding="utf-8"), vs.SMIL)

    def test_full_audit_has_no_failures(self) -> None:
        failures = [f for f in vs.audit() if f.level == "fail"]
        self.assertEqual([f"{f.path}: {f.message}" for f in failures], [])


class IllustrationSlotTests(unittest.TestCase):
    def test_manifest_slots_are_empty_until_reviewed(self) -> None:
        manifest = json.loads((ROOT / "assets" / "illustrations" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["direction"], "Circuit")
        ids = [slot["id"] for slot in manifest["slots"]]
        self.assertEqual(len(ids), len(set(ids)))
        for slot in manifest["slots"]:
            with self.subTest(slot=slot["id"]):
                self.assertIn(slot["status"], {"empty", "review", "approved"})
                self.assertTrue(re.fullmatch(r"[a-z0-9-]+", slot["id"]))
                if slot["status"] == "empty":
                    self.assertIsNone(slot["file"])
                    self.assertFalse(slot["review"]["approved_by_kevin"])
                else:
                    self.assertTrue((ROOT / "assets" / "illustrations" / slot["file"]).is_file())


if __name__ == "__main__":
    unittest.main()
