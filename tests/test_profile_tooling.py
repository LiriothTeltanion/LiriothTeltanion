"""Focused regression tests for the profile builder and validator CLIs."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import math
import re
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable
from unittest.mock import patch

from scripts import build_profile, check_external_links, validate_profile
from tools.profile import generate_signature_assets, generate_world_globe


ROOT = Path(__file__).resolve().parent.parent


def point_to_segment_distance(
    point: tuple[float, float],
    start: tuple[float, float],
    end: tuple[float, float],
) -> float:
    """Return the shortest Euclidean distance from a point to a segment."""

    point_x, point_y = point
    start_x, start_y = start
    delta_x = end[0] - start_x
    delta_y = end[1] - start_y
    length_squared = delta_x**2 + delta_y**2
    if length_squared == 0:
        return math.hypot(point_x - start_x, point_y - start_y)
    projection = (
        (point_x - start_x) * delta_x + (point_y - start_y) * delta_y
    ) / length_squared
    projection = max(0.0, min(1.0, projection))
    closest_x = start_x + projection * delta_x
    closest_y = start_y + projection * delta_y
    return math.hypot(point_x - closest_x, point_y - closest_y)


class ProfileDataValidationTests(unittest.TestCase):
    """Exercise malformed profile data before it reaches the renderer."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.valid_data = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))

    def load(self, data: dict[str, Any]) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "profile.json"
            source.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            return build_profile.load_profile(source)

    def test_missing_required_top_level_section_is_actionable(self) -> None:
        data = copy.deepcopy(self.valid_data)
        del data["growth"]

        with self.assertRaisesRegex(ValueError, r"Missing profile sections: growth"):
            self.load(data)

    def test_missing_nested_field_is_actionable(self) -> None:
        data = copy.deepcopy(self.valid_data)
        del data["identity"]["alias"]

        with self.assertRaisesRegex(ValueError, r"profile\.identity: alias"):
            self.load(data)

    def test_missing_birthplace_is_actionable(self) -> None:
        data = copy.deepcopy(self.valid_data)
        del data["identity"]["birthplace"]

        with self.assertRaisesRegex(ValueError, r"profile\.identity: birthplace"):
            self.load(data)

    def test_empty_projects_fail_before_rendering(self) -> None:
        data = copy.deepcopy(self.valid_data)
        data["projects"] = []

        with self.assertRaisesRegex(ValueError, r"profile\.projects must contain at least one item"):
            self.load(data)

    def test_flagship_project_must_be_first(self) -> None:
        data = copy.deepcopy(self.valid_data)
        data["projects"][0], data["projects"][1] = data["projects"][1], data["projects"][0]

        with self.assertRaisesRegex(ValueError, r"Nova Music Lab.*first"):
            self.load(data)

    def test_nova_music_release_and_media_contract_is_strict(self) -> None:
        data = copy.deepcopy(self.valid_data)
        nova = data["projects"][0]
        nova["portfolio_sync"]["status"] = "private-candidate"
        with self.assertRaisesRegex(ValueError, r"status must be deployed"):
            self.load(data)

        data = copy.deepcopy(self.valid_data)
        nova = data["projects"][0]
        nova["portfolio_sync"]["source"] = (
            "https://raw.githubusercontent.com/LiriothTeltanion/NovaMusicLab/"
            "main/public/release-profile-manifest.json"
        )
        with self.assertRaisesRegex(ValueError, r"canonical live deployment manifest"):
            self.load(data)

        data = copy.deepcopy(self.valid_data)
        nova = data["projects"][0]
        nova["portfolio_sync"]["commit"] = "abc123"
        with self.assertRaisesRegex(ValueError, r"full lowercase SHA-1"):
            self.load(data)

        data = copy.deepcopy(self.valid_data)
        nova = data["projects"][0]
        nova["portfolio_sync"]["media"]["profile-tour"] = (
            "assets/nova-music-product-tour.png"
        )
        with self.assertRaisesRegex(ValueError, r"profile-tour must be a GIF"):
            self.load(data)

        data = copy.deepcopy(self.valid_data)
        nova = data["projects"][0]
        nova["portfolio_sync"]["unreviewed_claim"] = True
        with self.assertRaisesRegex(ValueError, r"Unexpected fields.*unreviewed_claim"):
            self.load(data)

    def test_nova_music_media_roles_must_be_distinct_local_assets(self) -> None:
        data = copy.deepcopy(self.valid_data)
        media = data["projects"][0]["portfolio_sync"]["media"]
        media["profile-hero-mobile"] = media["profile-hero-desktop"]
        with self.assertRaisesRegex(ValueError, r"distinct assets"):
            self.load(data)

        data = copy.deepcopy(self.valid_data)
        media = data["projects"][0]["portfolio_sync"]["media"]
        media["profile-hero-desktop"] = "https://example.com/hero.png"
        with self.assertRaisesRegex(ValueError, r"repository-relative"):
            self.load(data)

    def test_public_links_must_use_https(self) -> None:
        data = copy.deepcopy(self.valid_data)
        data["links"]["github"] = "http://github.com/LiriothTeltanion"

        with self.assertRaisesRegex(ValueError, r"profile\.links\.github.*HTTPS"):
            self.load(data)

    def test_contact_email_must_be_a_simple_mailto_url(self) -> None:
        data = copy.deepcopy(self.valid_data)
        data["links"]["email"] = "mailto:kevincusnir@gmail.com?subject=Hello"

        with self.assertRaisesRegex(ValueError, r"profile\.links\.email.*simple mailto"):
            self.load(data)

    def test_duplicate_projects_are_rejected_case_insensitively(self) -> None:
        data = copy.deepcopy(self.valid_data)
        data["projects"][1]["name"] = "nova music lab"

        with self.assertRaisesRegex(ValueError, r"profile\.projects names.*duplicate"):
            self.load(data)

    def test_duplicate_skills_across_categories_are_rejected(self) -> None:
        data = copy.deepcopy(self.valid_data)
        data["skills"]["quality"].append(data["skills"]["languages"][0].lower())

        with self.assertRaisesRegex(ValueError, r"profile\.skills across categories.*duplicate"):
            self.load(data)

    def test_evidence_counts_require_non_negative_integers(self) -> None:
        data = copy.deepcopy(self.valid_data)
        data["evidence_counts"][0]["value"] = True

        with self.assertRaisesRegex(ValueError, r"non-negative integer"):
            self.load(data)

    def test_profile_version_requires_strict_semver(self) -> None:
        data = copy.deepcopy(self.valid_data)
        data["profile_version"] = "2.0"

        with self.assertRaisesRegex(ValueError, r"profile_version.*Semantic Versioning"):
            self.load(data)

    def test_release_tag_must_agree_with_profile_version(self) -> None:
        data = copy.deepcopy(self.valid_data)
        data["release"]["tag"] = "v2.0.0"

        expected_version = re.escape(self.valid_data["profile_version"])
        with self.assertRaisesRegex(ValueError, rf"release\.tag.*v{expected_version}"):
            self.load(data)

    def test_release_prepared_date_must_be_iso_calendar_date(self) -> None:
        data = copy.deepcopy(self.valid_data)
        data["release"]["prepared_on"] = "2026-02-31"

        with self.assertRaisesRegex(ValueError, r"prepared_on.*YYYY-MM-DD"):
            self.load(data)

        data["release"]["prepared_on"] = "20260716"
        with self.assertRaisesRegex(ValueError, r"prepared_on.*YYYY-MM-DD"):
            self.load(data)

    def test_novafit_status_must_agree_with_manifest_version(self) -> None:
        data = copy.deepcopy(self.valid_data)
        novafit = next(project for project in data["projects"] if project["name"] == "NovaFit")
        novafit["status"] = "Active v4.1.0 local-first desktop product"

        with self.assertRaisesRegex(ValueError, r"NovaFit.*status.*portfolio_sync"):
            self.load(data)

    def test_novafit_tour_requires_one_canonical_static_fallback(self) -> None:
        data = copy.deepcopy(self.valid_data)
        novafit = next(project for project in data["projects"] if project["name"] == "NovaFit")
        novafit["media"]["mobile_static"] = "assets/novafit-product-tour-mobile.png"

        with self.assertRaisesRegex(ValueError, r"mobile_static.*canonical static"):
            self.load(data)

    def test_novafit_tour_rejects_remote_or_ambiguous_asset_paths(self) -> None:
        data = copy.deepcopy(self.valid_data)
        novafit = next(project for project in data["projects"] if project["name"] == "NovaFit")
        novafit["media"]["animation"] = "assets/novafit-product-tour.gif?raw=1"

        with self.assertRaisesRegex(ValueError, r"animation.*repository-relative"):
            self.load(data)

    def test_ivrit_must_be_second_and_test_totals_must_reconcile(self) -> None:
        data = copy.deepcopy(self.valid_data)
        data["projects"][1], data["projects"][2] = (
            data["projects"][2],
            data["projects"][1],
        )
        with self.assertRaisesRegex(ValueError, r"Ivrit Sheli.*second"):
            self.load(data)

        data = copy.deepcopy(self.valid_data)
        ivrit = next(project for project in data["projects"] if project["name"] == "Ivrit Sheli")
        ivrit["release_evidence"]["total_tests"] = 126
        with self.assertRaisesRegex(ValueError, r"total_tests.*backend_tests.*frontend_tests"):
            self.load(data)

    def test_ivrit_live_status_and_media_are_strict(self) -> None:
        data = copy.deepcopy(self.valid_data)
        ivrit = next(project for project in data["projects"] if project["name"] == "Ivrit Sheli")
        ivrit["status"] = "Live v9.9.9 dual-mode full-stack product"
        with self.assertRaisesRegex(
            ValueError, r"Ivrit Sheli.*status must be the sentence built"
        ):
            self.load(data)

        data = copy.deepcopy(self.valid_data)
        ivrit = next(project for project in data["projects"] if project["name"] == "Ivrit Sheli")
        ivrit["media"]["rtl_static"] = ivrit["media"]["static"]
        with self.assertRaisesRegex(ValueError, r"distinct animation, desktop, mobile and RTL"):
            self.load(data)

        data = copy.deepcopy(self.valid_data)
        ivrit = next(project for project in data["projects"] if project["name"] == "Ivrit Sheli")
        ivrit["portfolio_sync"]["source_version"] = "2.2.1"
        with self.assertRaisesRegex(
            ValueError, r"source_version must match release_evidence"
        ):
            self.load(data)

        data = copy.deepcopy(self.valid_data)
        ivrit = next(project for project in data["projects"] if project["name"] == "Ivrit Sheli")
        ivrit["portfolio_sync"]["github_successful_session_verified_at_release"] = True
        with self.assertRaisesRegex(ValueError, r"GitHub live session.*must remain"):
            self.load(data)


class Cp1252OutputTests(unittest.TestCase):
    """Keep both Windows CLI success paths safe outside UTF-8 terminals."""

    def capture_cp1252(self, callback: Callable[[], int]) -> tuple[int, str]:
        buffer = io.BytesIO()
        stream = io.TextIOWrapper(buffer, encoding="cp1252")
        try:
            with patch.object(sys, "stdout", stream):
                result = callback()
                stream.flush()
            output = buffer.getvalue().decode("cp1252")
            return result, output
        finally:
            stream.detach()

    def test_builder_success_output_falls_back_to_ascii(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "README.md"
            arguments = [
                "build_profile",
                "--data",
                str(ROOT / "profile.json"),
                "--output",
                str(output),
            ]
            with patch.object(sys, "argv", arguments):
                result, console = self.capture_cp1252(build_profile.main)

        self.assertEqual(result, 0)
        self.assertIn("[OK]", console)

    def test_validator_success_output_falls_back_to_ascii(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            assets = root / "assets"
            assets.mkdir()
            for name in (
                "profile-banner-animated.svg",
                "profile-banner-static.svg",
                "world-globe-animated.svg",
                "world-globe-mobile.svg",
                "world-globe-mobile-static.svg",
                "world-globe-static.svg",
            ):
                (assets / name).write_text("<svg></svg>", encoding="utf-8")
            readme = root / "README.md"
            readme.write_text(
                "# Kevin Cusnir\n\n<details>\n"
                "<summary>Engineering approach and transferable strengths</summary>\n"
                "</details>\n\n## 🤝 Contact\n",
                encoding="utf-8",
            )
            arguments = ["validate_profile", "--readme", str(readme)]
            with patch.object(sys, "argv", arguments):
                result, console = self.capture_cp1252(validate_profile.main)

        self.assertEqual(result, 0)
        self.assertIn("[OK]", console)


class GeneratedProfileContractTests(unittest.TestCase):
    """Protect the responsive visual contract and generated-file synchronization."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.data = build_profile.load_profile(ROOT / "profile.json")

    def test_flagship_evidence_is_visible_without_opening_a_toggle(self) -> None:
        """GitHub renders <details> collapsed, so evidence inside one is invisible.

        Still frames and recordings belong in the reading flow in both modes.
        The still is chosen automatically when someone has asked their device
        for less motion.
        """
        for mode, name in (
            (mode, name)
            for mode in ("compact", "expanded")
            for name in ("Nova Music Lab", "Ivrit Sheli", "NovaFit")
        ):
            content = build_profile.render_profile(self.data, mode)
            project = [p for p in self.data["projects"] if p["name"] == name][0]
            if name == "Nova Music Lab":
                still = project["portfolio_sync"]["media"]["profile-tour-static"]
                tour = project["portfolio_sync"]["media"]["profile-tour"]
            else:
                still = project["media"]["static"]
                tour = project["media"]["animation"]
            outside = re.sub(r"(?is)<details\b.*?</details>", "", content)
            with self.subTest(mode=mode, project=name):
                self.assertIn(still, outside, f"{still} must render without a click")
                pictures = re.findall(r"(?is)<picture>(.*?)</picture>", outside)
                clips = [picture for picture in pictures if tour in picture]
                self.assertEqual(1, len(clips))
                self.assertIn('media="(prefers-reduced-motion: reduce)"', clips[0])
                self.assertIn(f'srcset="./{still}"', clips[0])

    def test_no_language_hides_an_image_or_drops_a_gallery_capture(self) -> None:
        """Collapsed sections may hold notes, never images.

        The same captures and tours must stay in view in every language.
        """
        pages = {
            mode: build_profile.render_profile(self.data, mode) for mode in ("compact", "expanded")
        }
        for name in ("PROFILE_ES.md", "PROFILE_HE.md"):
            pages[name] = (ROOT / name).read_text(encoding="utf-8")
        for page, content in pages.items():
            with self.subTest(page=page):
                for block in re.findall(r"(?is)<details\b.*?</details>", content):
                    self.assertNotIn("<img", block)
                for asset in (
                    "gallery/2027-01-01/ivritsheli.jpg",
                    "gallery/2027-01-01/novafit.jpg",
                    "gallery/2027-01-01/fullstack2026.jpg",
                    "nova-music-product-tour.gif",
                    "ivrit-sheli-2140-tour.gif",
                    "novafit-product-tour.gif",
                    "gallery/2026-12-18/3d-worlds-showcase.gif",
                    "gallery/2026-12-18/casa-bat-yam-3d-tour.gif",
                ):
                    self.assertEqual(1, content.count(f'src="./assets/{asset}"'), asset)
                # The course is the last project on the page.
                course = content.index("### 📚 Fullstack2026")
                self.assertLess(content.rindex("\n### ", 0, course), course)
                self.assertNotIn("\n### ", content[course + 1 :])

    def test_every_language_ends_with_the_same_signature(self) -> None:
        """Kevin signs each page, with a still version for reduced motion."""
        pages = {
            mode: build_profile.render_profile(self.data, mode) for mode in ("compact", "expanded")
        }
        for name in ("PROFILE_ES.md", "PROFILE_HE.md"):
            pages[name] = (ROOT / name).read_text(encoding="utf-8")
        sources = set()
        for page, content in pages.items():
            with self.subTest(page=page):
                last = re.findall(r"(?is)<picture>.*?</picture>", content)[-1]
                self.assertIn('src="./assets/brand/kc-lt-signature-v3b-animated.svg"', last)
                self.assertEqual(3, last.count("(prefers-reduced-motion: reduce)"))
                self.assertEqual(1, content.count('src="./assets/brand/kc-lt-signature-v3b-animated.svg"'))
                closing = content[content.rindex('<div align="center">') :]
                self.assertIn(last, closing)
                self.assertTrue(content.rstrip().endswith("</div>"))
                self.assertNotIn("\n## ", closing)
                sources.add(tuple(re.findall(r'(?:src|srcset)="([^"]+)"', last)))
        self.assertEqual(1, len(sources))

    def test_phone_captures_match_the_language_of_the_page(self) -> None:
        english = build_profile.render_profile(self.data, "compact")
        spanish = (ROOT / "PROFILE_ES.md").read_text(encoding="utf-8")
        self.assertNotIn("nova-music-live-preview-mobile.jpg", english)
        self.assertIn("nova-music-live-preview-mobile.jpg", spanish)
        self.assertNotIn("nova-music-live-preview-mobile-en.webp", spanish)

    def test_markdown_links_never_sit_inside_an_html_block(self) -> None:
        """GitHub prints Markdown as plain text until a blank line ends the HTML."""
        pages = {
            mode: build_profile.render_profile(self.data, mode) for mode in ("compact", "expanded")
        }
        for name in ("PROFILE_ES.md", "PROFILE_HE.md"):
            pages[name] = (ROOT / name).read_text(encoding="utf-8")
        for page, content in pages.items():
            lines = content.splitlines()
            for previous, line in zip(lines, lines[1:]):
                if previous.endswith("</p>"):
                    with self.subTest(page=page, line=line[:60]):
                        self.assertNotRegex(line, r"^\**\[[^\]]+\]\(")

    def test_every_picture_source_can_actually_win(self) -> None:
        """A <source> whose file a broader earlier query already claims is dead.

        Two sources naming the same srcset mean the narrower one can never be
        chosen: the browser takes the first match. Those lines cost budget in a
        line-budgeted README and imply a responsive variant that does not exist.
        """
        for mode in ("compact", "expanded"):
            content = build_profile.render_profile(self.data, mode)
            for picture in re.findall(r"(?is)<picture>(.*?)</picture>", content):
                files = re.findall(r'<source[^>]*srcset="([^"]+)"', picture)
                with self.subTest(mode=mode, picture=files):
                    self.assertEqual(
                        len(files), len(set(files)), "a source repeats an earlier srcset"
                    )

    def test_product_first_screen_and_runnable_education_examples(self) -> None:
        links = self.data["links"]
        for mode in ("compact", "expanded"):
            profile = build_profile.render_profile(self.data, mode)
            header, education = profile.split("🎓 Education and structured learning", 1)
            above_fold = profile.split("## ⚡", 1)[0]
            with self.subTest(mode=mode):
                self.assertIn(f"]({links['portfolio_en']})", above_fold)
                self.assertNotIn("Fullstack2026", header)
                for key in ("course_python", "course_sql", "course_react"):
                    self.assertIn(f"]({links[key]})", education)
                    self.assertNotIn(links[key], header)
                cards = header.split("<table><tr>", 1)[1].split("</table>", 1)[0]
                for slug in ("novadaw", "novamusiclab", "ivritsheli", "novafit"):
                    self.assertIn(f'href="https://kevincusnir.com/{slug}"', cards)
                self.assertEqual(4, cards.count("assets/service-marks/"))
                self.assertIn("NovaDAW-Studio#instrument-gallery", profile)
                for asset in ("ivrit-sheli-2140-today-desktop.webp", "ivrit-sheli-2140-tour.gif",
                              "gallery/studio-219/words-en-1360.webp", "gallery/studio-219/today-en-940.webp"):
                    before_view = profile.split(f'src="./assets/{asset}"', 1)
                    self.assertEqual(len(before_view), 2)
                    self.assertEqual(before_view[0].count("<details>"), before_view[0].count("</details>"))
        for name in ("PROFILE_ES.md", "PROFILE_HE.md"):
            text = (Path(__file__).resolve().parents[1] / name).read_text(encoding="utf-8")
            introduction, course = text.split("### 📚 Fullstack2026", 1)
            for key in ("course_python", "course_sql", "course_react"):
                self.assertIn(links[key], course)
                self.assertNotIn(links[key], introduction)

    def test_course_entry_points_use_current_hosts(self) -> None:
        """Keep the public course catalogue and examples on the current deployment."""
        catalogue = "https://kevincusnir.com/fullstack2026"
        course = next(project for project in self.data["projects"] if project["name"] == "Fullstack2026")
        self.assertEqual(course["demo"], catalogue)
        for key in ("course_python", "course_sql", "course_react"):
            self.assertTrue(self.data["links"][key].startswith("https://kevin-fullstack2026.vercel.app/"))
        for profile in (
            build_profile.render_profile(self.data, "compact"),
            build_profile.render_profile(self.data, "expanded"),
            (ROOT / "PROFILE_ES.md").read_text(encoding="utf-8"),
            (ROOT / "PROFILE_HE.md").read_text(encoding="utf-8"),
        ):
            self.assertGreaterEqual(profile.count(f"]({catalogue})"), 2)
            self.assertNotIn(catalogue + "/code.html", profile)
            self.assertNotIn("https://kevincusnir.netlify.app", profile)

    def test_directory_and_linktree_are_unique_on_each_first_screen(self) -> None:
        links = self.data["links"]
        routes = {"en": "links/", "es": "es/links/", "he": "he/links/"}
        for locale, route in routes.items():
            directory = links[f"directory_{locale}"]
            self.assertEqual(directory, links["portfolio"] + route)
            if locale == "en":
                profiles = [build_profile.render_profile(self.data, mode) for mode in ("compact", "expanded")]
            else:
                profiles = [(ROOT / f"PROFILE_{locale.upper()}.md").read_text(encoding="utf-8")]
            for profile in profiles:
                with self.subTest(locale=locale):
                    header = profile.split("\n## ", 1)[0]
                    for url in (directory, "https://linktr.ee/kevincusnir"):
                        self.assertEqual(profile.count(f"]({url})"), 1)
                        self.assertIn(f"]({url})", header)

    def test_first_screen_connects_the_lesson_to_its_code_and_test(self) -> None:
        ivrit = next(p for p in self.data["projects"] if p["name"] == "Ivrit Sheli")
        for mode in ("compact", "expanded"):
            with self.subTest(mode=mode):
                intro = build_profile.render_profile(self.data, mode).split("## 🌐 Live websites", 1)[0]
                for language in ("en", "he"):
                    self.assertIn(f"{ivrit['demo']}/?collection=illustrated&volume=3&lang={language}", intro)
                for key in ("portfolio", "email", "cv_en", "linkedin"):
                    self.assertIn(self.data["links"][key], intro)
                self.assertIn("SemanticWordIllustration.tsx#L93-L128", intro)
                self.assertIn("illustrated-collection.spec.ts#L85-L105", intro)
                self.assertIn("ivrit-lesson-mobile.jpg", intro)
                self.assertIn("ivrit-lesson.jpg", intro)
        offline = {**ivrit, "portfolio_sync": {**ivrit["portfolio_sync"], "demo_status": "unavailable"}}
        self.assertEqual(build_profile._render_public_lesson(offline), [])

    def test_localized_novafit_evidence_matches_public_snapshot(self) -> None:
        snapshot = ROOT / "data" / "project-snapshots" / "novafit.json"
        manifest = json.loads(snapshot.read_text(encoding="utf-8"))
        count = manifest["quality"]["automated_tests_discovered"]
        for filename, label in (
            ("PROFILE_ES.md", "pruebas automatizadas"),
            ("PROFILE_HE.md", "בדיקות אוטומטיות"),
        ):
            with self.subTest(filename=filename):
                lines = (ROOT / filename).read_text(encoding="utf-8").splitlines()
                evidence = [line for line in lines if "NovaFit" in line and label in line]
                self.assertEqual(len(evidence), 1)
                self.assertRegex(evidence[0], rf"(?<!\d){count} {label}")

    def test_compact_profile_keeps_responsive_and_privacy_contracts(self) -> None:
        content = build_profile.render_profile(self.data, "compact")
        nova_sync = self.data["projects"][0]["portfolio_sync"]

        manifest_path = ROOT / "data" / "project-snapshots" / "novafit.json"
        fit = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertLessEqual(
            len(content.splitlines()), validate_profile.STRUCTURAL_LINE_CEILING
        )
        self.assertLessEqual(
            validate_profile.reading_words(content), validate_profile.READING_WORD_BUDGET
        )
        # The version is read from the profile itself: pinning it here would force an
        # edit to this file on every release and proves nothing about the header.
        for expected in (
            f"profile-version: {self.data['profile_version']}",
            "profile-banner-mobile-static.svg",
            "nova-music-live-preview-mobile-en.webp",
            "nova-music-product-tour.gif",
            "nova-music-product-tour-static.jpg",
            "ivrit-sheli-2140-tour.gif",
            "ivrit-sheli-2140-today-phone.webp",
            "ivrit-sheli-2140-today-hebrew-rtl.webp",
            "novafit-product-tour.gif",
            "novafit-product-tour-static.png",
            "novafit-trust-system-mobile.svg",
            "engineering-orbit-mobile-static.svg",
            "engineering-orbit-mobile.svg",
            "world-globe-mobile.svg",
            "world-globe-mobile-static.svg",
            "learning-roadmap-mobile.svg",
            "kc-lt-signature-v3b.svg",
            "kc-lt-signature-v3b-animated.svg",
            "kc-lt-signature-v3b-on-dark-animated.svg",
            "kc-lt-signature-v3b-on-light-animated.svg",
            "seeded demonstration records",
            "clearly labeled seeded demo profiles",
            "deterministic synthetic records",
            "3d-worlds-showcase-poster.jpg",
            "casa-bat-yam-3d-tour-poster.jpg",
            "gallery/studio-219/fit-week.png",
            "gallery/studio-219/theme-spectrum-wide.webp",
            "gallery/studio-219/training-atlas-1440.webp",
            "gallery/2027-01-01/leonida.jpg",
            "gallery/studio-219/neon-960.webp",
            "gallery/studio-219/today-en-940.webp",
            "[Desktop & mobile gallery](./docs/PROJECTS.md)",
            "Source manifest v4.4.0",
            f"{fit['quality']['automated_tests_discovered']} discovered automated tests",
            f"{fit['assets']['count']} public visual assets",
            "Latest Windows release](https://github.com/LiriothTeltanion/NovaFit/releases/latest)",
            "Nova Music Lab source",
            "536 backend + 1348 frontend = 1884 tests",
            "The retired Railway 2.4.0 deployment is offline",
            "PostgreSQL 17",
            "2.14.0 evidence",
            "Current Ivrit Sheli 2.14.0 interface",
            "the reviewed captures the project publishes for its 2.14.0 source",
            "a live GitHub session",
            "the source, Git tag and GitHub Release agree on v2.14.0",
            "https://ivrit-sheli.onrender.com",
            "[א Ivrit Sheli live](https://ivrit-sheli.onrender.com)",
            "Open Ivrit Sheli live demo",
            "Open the staging deployment",
            f"deployed {nova_sync['deployed_on']}",
            f"captured {nova_sync['captured_on']} and included in deployed commit `{nova_sync['commit'][:12]}`",
            "final private candidate before publication",
            "static frame above replaces animation",
        ):
            self.assertIn(expected, content)
        for forbidden in (
            "novafit-ultimate-tour.gif",
            "novafit-analytics-tour.gif",
            "novafit-ultimate-gui.png",
            "motivation-center-ultimate.png",
            "multi-profile-language-center.png",
            "sport-data-coach-real.png",
            "img.shields.io",
            "The next portfolio milestone is a deployed full-stack product",
            "Live deployment pending",
            "nova-music-journey-",
        ):
            self.assertNotIn(forbidden, content)
        self.assertIn("San Cristóbal, Venezuela", content)
        self.assertIn("Beersheba, Israel", content)
        self.assertIn("represent 195 sovereign states", content)

    def test_source_version_does_not_invent_a_novafit_release(self) -> None:
        for mode in ("compact", "expanded"):
            with self.subTest(mode=mode):
                page = build_profile.render_profile(self.data, mode)
                base = "https://github.com/LiriothTeltanion/NovaFit/releases/"
                self.assertIn(f"]({base}latest)", page)
                self.assertNotIn(f"{base}tag/v4.3.0", page)
                self.assertNotIn(f"{base}tag/v4.4.0", page)

    def test_release_metadata_and_generated_modes_agree(self) -> None:
        version = self.data["profile_version"]
        release = self.data["release"]
        expected_marker = (
            f"<!-- profile-version: {version}; release-tag: {release['tag']}; "
            f"release-title: {release['title']} -->"
        )

        self.assertEqual(release["tag"], f"v{version}")
        self.assertIn(release["status"], {"release-candidate", "released"})
        for mode in ("compact", "expanded"):
            self.assertTrue(
                build_profile.render_profile(self.data, mode).startswith(expected_marker)
            )

        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"## [{version}]", changelog)
        self.assertIn("Pre-versioned Ultimate profile baseline", changelog)

    def test_nova_music_lab_remains_the_strongest_first_flagship(self) -> None:
        content = build_profile.render_profile(self.data, "compact")

        self.assertEqual(self.data["projects"][0]["name"], "Nova Music Lab")
        self.assertLess(
            content.index("### 🎧 Nova Music Lab"), content.index("### &lrm;א Ivrit Sheli")
        )
        self.assertLess(
            content.index("### &lrm;א Ivrit Sheli"), content.index("### 💙 NovaFit")
        )
        self.assertLess(
            content.index("nova-music-live-preview.jpg"),
            content.index("ivrit-sheli-2140-tour.gif"),
        )
        self.assertLess(
            content.index("ivrit-sheli-2140-tour.gif"),
            content.index("novafit-product-tour.gif"),
        )

    def test_nova_music_render_uses_profile_configured_release_media(self) -> None:
        data = copy.deepcopy(self.data)
        # Without its own phone capture, the page falls back to the synced one.
        data["projects"][0].pop("readme_mobile_hero")
        media = data["projects"][0]["portfolio_sync"]["media"]
        media.update(
            {
                "profile-hero-desktop": "assets/custom-nova-desktop.png",
                "profile-hero-mobile": "assets/custom-nova-mobile.png",
                "profile-tour": "assets/custom-nova-tour.gif",
                "profile-tour-static": "assets/custom-nova-tour-static.png",
                "social-preview": "assets/social/custom-nova-preview.png",
            }
        )

        content = build_profile.render_profile(data, "compact")

        for media_id in (
            "profile-hero-desktop",
            "profile-hero-mobile",
            "profile-tour",
            "profile-tour-static",
        ):
            self.assertIn(f'./{media[media_id]}', content)
        self.assertNotIn("nova-music-live-preview.jpg", content)
        self.assertNotIn("nova-music-journey-", content)

    def test_project_demo_urls_stay_with_the_correct_project(self) -> None:
        projects = {project["name"]: project for project in self.data["projects"]}

        self.assertEqual(
            projects["Ivrit Sheli"]["demo"],
            "https://ivrit-sheli.onrender.com",
        )
        self.assertEqual(
            projects["Ivrit Sheli"]["status"],
            "2.14.0 published source release · staging demo on render-free",
        )
        self.assertEqual(projects["Ivrit Sheli"]["release_evidence"]["version"], "2.14.0")
        self.assertEqual(projects["Ivrit Sheli"]["release_evidence"]["total_tests"], 1884)
        self.assertEqual(projects["Ivrit Sheli"]["portfolio_sync"]["backend_tests"], 536)
        self.assertFalse(
            projects["Ivrit Sheli"]["portfolio_sync"][
                "github_successful_session_verified_at_release"
            ]
        )
        self.assertEqual(
            projects["Ivrit Sheli"]["source"],
            "https://github.com/LiriothTeltanion/IvritSheli",
        )

        self.assertEqual(
            projects["NovaFit"]["demo"],
            "https://liriothteltanion.github.io/NovaFit/",
        )
        self.assertEqual(
            projects["Christopher Rodríguez Portfolio"]["demo"],
            "https://liriothteltanion.github.io/ChristopherRodriguezCVOnline/",
        )

    def test_globe_assets_represent_exact_sovereign_contract_and_route(self) -> None:
        filenames = (
            "world-globe-animated.svg",
            "world-globe-static.svg",
            "world-globe-mobile.svg",
            "world-globe-mobile-static.svg",
        )
        sovereign_codes = generate_world_globe.SOVEREIGN_ISO_A3
        expected_supplemental = set(
            generate_world_globe.SUPPLEMENTAL_SOVEREIGN_CENTROIDS
        )
        self.assertEqual(len(sovereign_codes), 195)
        self.assertEqual(len(expected_supplemental), 13)

        for filename in filenames:
            content = (ROOT / "assets" / filename).read_text(encoding="utf-8")
            for expected in (
                "San Cristóbal",
                "Venezuela",
                "Beersheba",
                "Israel",
                "Natural Earth",
                'data-iso="VEN"',
                'data-iso="ISR"',
                "195 SOVEREIGN STATES REPRESENTED / TINY STATES MARKED",
                "13 supplemental sovereign-centroid markers",
                "195 sovereign states represented (182 from pinned sources)",
            ):
                self.assertIn(expected, content, filename)

            country_codes = set(
                re.findall(r'data-layer="country"[^>]+data-iso="([^"]+)"', content)
            )
            tiny_codes = set(
                re.findall(
                    r'data-layer="tiny-country"[^>]+data-iso="([^"]+)"', content
                )
            )
            supplemental_codes = set(
                re.findall(
                    r'data-layer="supplemental-sovereign"[^>]+'
                    r'data-iso="([^"]+)"',
                    content,
                )
            )
            source_codes = country_codes | tiny_codes
            represented_sovereigns = (
                source_codes | supplemental_codes
            ) & sovereign_codes

            self.assertEqual(represented_sovereigns, sovereign_codes, filename)
            self.assertEqual(
                sovereign_codes - source_codes, expected_supplemental, filename
            )
            self.assertEqual(supplemental_codes, expected_supplemental, filename)
            self.assertTrue(source_codes.isdisjoint(supplemental_codes), filename)
            self.assertEqual(len(source_codes & sovereign_codes), 182, filename)
            self.assertEqual(content.count('data-layer="tiny-country"'), 37, filename)
            self.assertEqual(
                content.count('data-layer="supplemental-sovereign"'), 13, filename
            )
            self.assertEqual(
                content.count('data-source="deterministic-centroid"'), 13, filename
            )
            offset_codes = set(generate_world_globe.SUPPLEMENTAL_MARKER_OFFSETS)
            self.assertEqual(
                content.count('data-layer="supplemental-leader"'),
                len(offset_codes),
                filename,
            )
            for iso in offset_codes:
                self.assertIn(
                    f'data-layer="supplemental-leader" data-iso="{iso}"',
                    content,
                    filename,
                )

            positions = {
                iso: (float(x), float(y))
                for iso, x, y in re.findall(
                    r'<circle data-layer="supplemental-sovereign"[^>]+'
                    r'data-iso="([A-Z]{3})"[^>]+cx="([0-9.-]+)" '
                    r'cy="([0-9.-]+)"',
                    content,
                )
            }
            for left_index, left_iso in enumerate(sorted(offset_codes)):
                for right_iso in sorted(offset_codes)[left_index + 1 :]:
                    left_x, left_y = positions[left_iso]
                    right_x, right_y = positions[right_iso]
                    distance_squared = (left_x - right_x) ** 2 + (
                        left_y - right_y
                    ) ** 2
                    self.assertGreater(distance_squared, 36.0, filename)

            leader_segments = {
                iso: tuple(float(value) for value in coordinates)
                for iso, *coordinates in re.findall(
                    r'<path data-layer="supplemental-leader" '
                    r'data-iso="([A-Z]{3})"[^>]+d="M([0-9.-]+) ([0-9.-]+)'
                    r'L([0-9.-]+) ([0-9.-]+)"',
                    content,
                )
            }
            visible_markers = [
                (layer, iso, float(x), float(y), float(radius))
                for layer, iso, x, y, radius in re.findall(
                    r'<circle data-layer="(tiny-country|supplemental-sovereign)"'
                    r'[^>]+data-iso="([A-Z]{3})"[^>]+ cx="([0-9.-]+)" '
                    r'cy="([0-9.-]+)" r="([0-9.-]+)"',
                    content,
                )
            ]
            leader_half_width = 0.75 / 2
            for leader_iso, (start_x, start_y, end_x, end_y) in (
                leader_segments.items()
            ):
                for layer, marker_iso, x, y, radius in visible_markers:
                    if layer == "supplemental-sovereign" and marker_iso == leader_iso:
                        continue
                    clearance = point_to_segment_distance(
                        (x, y), (start_x, start_y), (end_x, end_y)
                    ) - radius - leader_half_width
                    self.assertGreater(
                        clearance,
                        0.0,
                        f"{filename}: {leader_iso} leader crosses {marker_iso}",
                    )
            self.assertIn("PSE", source_codes, filename)
            self.assertNotIn("PSX", source_codes, filename)

    def test_generated_readmes_match_the_builder(self) -> None:
        compact = (ROOT / "README.md").read_text(encoding="utf-8")
        expanded = (ROOT / "README_EXPANDED.md").read_text(encoding="utf-8")

        self.assertEqual(compact, build_profile.render_profile(self.data, "compact"))
        self.assertEqual(expanded, build_profile.render_profile(self.data, "expanded"))
        self.assertNotIn(b"\r\n", (ROOT / "README.md").read_bytes())
        self.assertNotIn(b"\r\n", (ROOT / "README_EXPANDED.md").read_bytes())

    def test_both_generated_modes_pass_the_light_validator(self) -> None:
        self.assertEqual(
            validate_profile.validate_profile(
                ROOT / "README.md",
                validate_profile.STRUCTURAL_LINE_CEILING,
                "compact",
                validate_profile.READING_WORD_BUDGET,
            ),
            [],
        )
        self.assertEqual(
            validate_profile.validate_profile(
                ROOT / "README_EXPANDED.md",
                validate_profile.STRUCTURAL_LINE_CEILING,
                "expanded",
                validate_profile.READING_WORD_BUDGET,
            ),
            [],
        )

    def test_localized_profiles_keep_canonical_identity_and_links(self) -> None:
        self.assertEqual(validate_profile.validate_localized_profiles(), [])

    def test_gallery_has_one_desktop_and_one_phone_capture_per_project(self) -> None:
        gallery = (ROOT / "docs/PROJECTS.md").read_text(encoding="utf-8")
        for slug in (
            "ivritsheli", "leonida", "novamusiclab", "fullstack2026", "novafit",
            "passkey/demo", "casabatyam3d", "novadaw", "jetstream89",
            "christopher", "bitpip", "portfolio",
        ):
            self.assertIn(f"](https://kevincusnir.com/{slug})", gallery)
            for suffix in ("", "-mobile"):
                file = f"assets/gallery/2027-01-01/{slug.replace('/', '-')}{suffix}.jpg"
                self.assertEqual(gallery.count(f'src="../{file}"'), 1)
                self.assertTrue((ROOT / file).read_bytes().startswith(b"\xff\xd8\xff"))

    def test_herolo_is_course_only_and_stories_stays_visible(self) -> None:
        gallery = (ROOT / "docs/PROJECTS.md").read_text(encoding="utf-8")
        self.assertNotIn("herolo", gallery.lower())
        for page in ("README.md", "README_EXPANDED.md", "PROFILE_ES.md", "PROFILE_HE.md"):
            markup = (ROOT / page).read_text(encoding="utf-8")
            self.assertNotIn("herolo", markup.lower())
            self.assertIn('src="./assets/gallery/2027-01-01/storytelling.jpg"', markup)
            self.assertIn('href="./docs/PROJECTS.md#collaborative-stories"', markup)
        for day in ("2026-12-17", "2026-12-21", "2027-01-01"):
            for suffix in (("", "-mobile") if day.startswith("2027") else ("",)):
                path = f"assets/gallery/{day}/storytelling{suffix}.jpg"
                self.assertEqual(gallery.count(f'src="../{path}"'), 1)
                self.assertTrue((ROOT / path).is_file())
                archived = "herolo" if day.startswith("2027") else "herolo-weather"
                self.assertTrue((ROOT / f"assets/gallery/{day}/{archived}{suffix}.jpg").is_file())

    def test_public_gallery_matches_the_approved_collection(self) -> None:
        gallery = (ROOT / "docs/PROJECTS.md").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"^## \[", gallery, re.MULTILINE)), 13)
        directory = ROOT / "assets/gallery/2027-01-01"
        for recording in ("ivrit-lesson", "nova-daw-drums", "nova-daw-filter", "casa-bat-yam", "vocal-tuning", "nova-sintes"):
            picture = next(tag for tag in re.findall(r"<picture>.*?</picture>", gallery) if recording + ".gif" in tag)
            self.assertIn("prefers-reduced-motion: reduce", picture)
            self.assertIn(recording + ".jpg", picture)
            self.assertTrue((directory / (recording + ".jpg")).read_bytes().startswith(b"\xff\xd8\xff"))
            self.assertTrue((directory / (recording + ".gif")).read_bytes().startswith(b"GIF8"))
            self.assertLess((directory / (recording + ".gif")).stat().st_size, 4_000_000)

    def test_spanish_gallery_rejects_an_english_guide_link(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "PROFILE_ES.md"
            original = (ROOT / path.name).read_text(encoding="utf-8")
            path.write_text(original.replace("/leonida/es", "/leonida"), encoding="utf-8")
            problems = validate_profile.validate_localized_profiles(localized_profiles={"es": path})
            self.assertTrue(any("localized portfolio URL" in problem for problem in problems))

    def test_spanish_profile_rejects_a_single_root_portfolio_link(self) -> None:
        links = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))["links"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "PROFILE_ES.md"
            original = (ROOT / path.name).read_text(encoding="utf-8")
            path.write_text(original.replace(links["portfolio_es"], links["portfolio"], 1),
                            encoding="utf-8")
            problems = validate_profile.validate_localized_profiles(localized_profiles={"es": path})
            self.assertTrue(any("localized portfolio URL" in problem for problem in problems))

    def test_hebrew_profile_rejects_a_single_spanish_portfolio_link(self) -> None:
        links = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))["links"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "PROFILE_HE.md"
            original = (ROOT / path.name).read_text(encoding="utf-8")
            path.write_text(original.replace(links["portfolio_he"], links["portfolio_es"], 1),
                            encoding="utf-8")
            problems = validate_profile.validate_localized_profiles(localized_profiles={"he": path})
            self.assertTrue(any("localized portfolio URL" in problem for problem in problems))

    def test_localized_profiles_reject_stale_fact_markers_and_visible_counts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spanish = root / "PROFILE_ES.md"
            hebrew = root / "PROFILE_HE.md"
            spanish.write_text(
                (ROOT / "PROFILE_ES.md")
                .read_text(encoding="utf-8")
                .replace("ivrit_total=1884", "ivrit_total=127", 1),
                encoding="utf-8",
            )
            hebrew.write_text(
                (ROOT / "PROFILE_HE.md")
                .read_text(encoding="utf-8")
                .replace("1884 בדיקות אוטומטיות", "127 בדיקות אוטומטיות", 1),
                encoding="utf-8",
            )
            problems = validate_profile.validate_localized_profiles(
                localized_profiles={"es": spanish, "he": hebrew}
            )

        self.assertTrue(
            any("canonical project-facts marker" in problem for problem in problems)
        )
        self.assertTrue(
            any("missing canonical fact token: 1884" in problem for problem in problems)
        )

    def test_builder_check_mode_detects_drift_without_overwriting(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "README.md"
            output.write_text("stale\n", encoding="utf-8")
            arguments = [
                "build_profile",
                "--data",
                str(ROOT / "profile.json"),
                "--output",
                str(output),
                "--mode",
                "compact",
                "--check",
            ]
            with patch.object(sys, "argv", arguments), patch.object(sys, "stderr", io.StringIO()):
                result = build_profile.main()

            self.assertEqual(result, 1)
            self.assertEqual(output.read_text(encoding="utf-8"), "stale\n")


class SignatureAssetTests(unittest.TestCase):
    """Protect the eight-stroke KC star LT geometry and restrained motion."""

    namespace = "{http://www.w3.org/2000/svg}"

    def assert_signature_contract(
        self, path: Path, expected_star_transform: str
    ) -> None:
        root = ET.parse(path).getroot()
        ink_groups = root.findall(
            f'.//{self.namespace}g[@class="signature-ink"]'
        )
        stars = root.findall(f'.//{self.namespace}g[@class="signature-star"]')
        placements = root.findall(
            f'.//{self.namespace}g[@class="signature-star-placement"]'
        )
        self.assertEqual(len(ink_groups), 1, path.name)
        self.assertEqual(
            len(ink_groups[0].findall(f"./{self.namespace}path")), 8, path.name
        )
        self.assertEqual(len(stars), 1, path.name)
        self.assertEqual(len(placements), 1, path.name)
        self.assertEqual(
            placements[0].get("transform"), expected_star_transform, path.name
        )
        self.assertIsNone(stars[0].get("transform"), path.name)
        self.assertEqual(stars[0].get("aria-hidden"), "true", path.name)

    def test_brand_variants_keep_eight_pen_strokes_and_one_star(self) -> None:
        variants = {
            "kc-lt-signature.svg": "translate(348 148)",
            "kc-lt-signature-animated.svg": "translate(348 148)",
            "kc-lt-signature-light.svg": "translate(348 148)",
            "kc-lt-signature-monochrome.svg": "translate(348 148)",
            "kc-lt-signature-compact.svg": "translate(180 120)",
        }
        for filename, transform in variants.items():
            self.assert_signature_contract(
                ROOT / "assets" / "brand" / filename, transform
            )

        monochrome = ET.parse(
            ROOT / "assets" / "brand" / "kc-lt-signature-monochrome.svg"
        ).getroot()
        star = monochrome.find(
            f'.//{self.namespace}g[@class="signature-star"]'
        )
        self.assertIsNotNone(star)
        self.assertIsNone(star.get("filter"))

    def test_star_palette_glow_and_one_time_reveal_are_exact(self) -> None:
        self.assertEqual(
            generate_signature_assets.FULL_STAR,
            generate_signature_assets.StarSpec(348, 148, 24, 28, 4.0),
        )
        self.assertEqual(
            generate_signature_assets.COMPACT_STAR,
            generate_signature_assets.StarSpec(180, 120, 16, 20, 2.6),
        )
        master = ET.parse(
            ROOT / "assets" / "brand" / "kc-lt-signature.svg"
        ).getroot()
        star = master.find(f'.//{self.namespace}g[@class="signature-star"]')
        self.assertIsNotNone(star)
        self.assertEqual(star.get("filter"), "url(#starGlow)")
        fills = {
            shape.get("fill") for shape in star.findall(f"./{self.namespace}path")
        }
        self.assertEqual(
            fills,
            {
                generate_signature_assets.STAR_CORE,
                generate_signature_assets.STAR_MID,
                generate_signature_assets.STAR_OUTER,
            },
        )
        glow = master.find(f'.//{self.namespace}filter[@id="starGlow"]')
        self.assertIsNotNone(glow)
        blur = glow.find(f"{self.namespace}feGaussianBlur")
        flood = glow.find(f"{self.namespace}feFlood")
        self.assertIsNotNone(blur)
        self.assertIsNotNone(flood)
        self.assertEqual(blur.get("stdDeviation"), "4")
        self.assertEqual(flood.get("flood-color"), "#3b82f6")
        self.assertEqual(flood.get("flood-opacity"), "0.38")

        animated = (
            ROOT / "assets" / "brand" / "kc-lt-signature-animated.svg"
        ).read_text(encoding="utf-8")
        self.assertIn(
            ".signature-star{opacity:0;animation:signatureStarReveal .32s ease-out 1.14s both}",
            animated,
        )
        self.assertIn(
            ".signature-star{animation:none!important;opacity:1!important}",
            animated,
        )
        star_rule = re.search(
            r"\.signature-star\{opacity:0;animation:([^}]+)\}", animated
        )
        self.assertIsNotNone(star_rule)
        self.assertNotIn("infinite", star_rule.group(1))
        pen_end = max(
            float(stroke.delay.removesuffix("s"))
            + float(stroke.duration.removesuffix("s"))
            for stroke in generate_signature_assets.PRIMARY_STROKES
        )
        self.assertAlmostEqual(pen_end, 2.6)
        self.assertLessEqual(1.14 + 0.32, pen_end)

    def test_banner_embeddings_keep_one_v3b_star_and_accessible_description(self) -> None:
        # Since 2.13.0 the banners embed the default engraved v3b mark: seven letter
        # strokes plus the K-C join, and its star sits in the v3b pen lift.
        for path in generate_signature_assets.BANNER_FILES:
            root = ET.parse(path).getroot()
            ink_groups = root.findall(
                f'.//{self.namespace}g[@class="signature-ink"]'
            )
            stars = root.findall(
                f'.//{self.namespace}g[@class="signature-star"]'
            )
            placements = root.findall(
                f'.//{self.namespace}g[@class="signature-star-placement"]'
            )
            self.assertEqual(len(ink_groups), 1, path.name)
            self.assertEqual(
                len(ink_groups[0].findall(f"./{self.namespace}path")), 8, path.name
            )
            self.assertEqual(len(stars), 1, path.name)
            self.assertEqual(len(placements), 1, path.name)
            star = generate_signature_assets.V3_DEFAULT.star
            self.assertEqual(
                placements[0].get("transform"),
                f"translate({star.center_x:g} {star.center_y:g})",
                path.name,
            )
            self.assertIsNone(stars[0].get("transform"), path.name)
            self.assertEqual(stars[0].get("aria-hidden"), "true", path.name)
            description = root.find(f"{self.namespace}desc")
            self.assertIsNotNone(description, path.name)
            self.assertIn("KC star LT", description.text or "", path.name)


class SocialPreviewAssetTests(unittest.TestCase):
    """Keep all GitHub social-preview pairs upload-ready."""

    def test_social_previews_are_exactly_1280_by_640(self) -> None:
        basenames = (
            "profile-social-preview",
            "novamusiclab-social-preview",
            "novafit-social-preview",
            "ivrit-sheli-social-preview",
            "christopherrodriguezcvonline-social-preview",
            "fullstack2026-social-preview",
        )
        for basename in basenames:
            png_path = ROOT / "assets" / "social" / f"{basename}.png"
            png = png_path.read_bytes()
            self.assertGreaterEqual(len(png), 33, png_path.name)
            self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n", png_path.name)
            self.assertEqual(png[12:16], b"IHDR", png_path.name)
            self.assertEqual(struct.unpack(">II", png[16:24]), (1280, 640), png_path.name)

            svg_path = ROOT / "assets" / "social" / f"{basename}.svg"
            root = ET.parse(svg_path).getroot()
            self.assertEqual(root.tag.rsplit("}", 1)[-1], "svg", svg_path.name)
            self.assertEqual(root.get("width"), "1280", svg_path.name)
            self.assertEqual(root.get("height"), "640", svg_path.name)
            self.assertEqual(root.get("viewBox"), "0 0 1280 640", svg_path.name)
            if basename == "christopherrodriguezcvonline-social-preview":
                title = root.find("{http://www.w3.org/2000/svg}title")
                self.assertIsNotNone(title, svg_path.name)
                self.assertIn("Rodríguez", title.text or "", svg_path.name)

    def test_social_previews_reuse_the_canonical_compact_signature(self) -> None:
        """Prevent share-card copies of KC star LT from drifting from the master."""

        signature = ET.parse(
            ROOT / "assets" / "brand" / "kc-lt-signature-compact.svg"
        ).getroot()
        namespace = "{http://www.w3.org/2000/svg}"
        ink = signature.find(f'.//{namespace}g[@class="signature-ink"]')
        self.assertIsNotNone(ink)
        canonical_paths = [
            path.get("d") for path in ink.findall(f"./{namespace}path")
        ]
        self.assertEqual(len(canonical_paths), 8)
        self.assertNotIn(None, canonical_paths)

        for svg_path in sorted((ROOT / "assets" / "social").glob("*.svg")):
            source = svg_path.read_text(encoding="utf-8")
            for path_data in canonical_paths:
                self.assertIn(f'd="{path_data}"', source, svg_path.name)
            root = ET.parse(svg_path).getroot()
            stars = root.findall(f'.//{namespace}g[@class="signature-star"]')
            placements = root.findall(
                f'.//{namespace}g[@class="signature-star-placement"]'
            )
            self.assertEqual(len(stars), 1, svg_path.name)
            self.assertEqual(len(placements), 1, svg_path.name)
            self.assertEqual(
                placements[0].get("transform"), "translate(180 120)", svg_path.name
            )
            self.assertIsNone(stars[0].get("transform"), svg_path.name)
            self.assertEqual(stars[0].get("aria-hidden"), "true", svg_path.name)
            self.assertEqual(stars[0].get("filter"), "url(#signatureStarGlow)")
            description = root.find(f"{namespace}desc")
            self.assertIsNotNone(description, svg_path.name)
            self.assertIn("KC star LT", description.text or "", svg_path.name)

    def test_novafit_secondary_art_uses_verified_4_2_facts(self) -> None:
        """Keep retained cards consistent with the canonical public manifest."""

        targets = (
            ROOT / "assets" / "social" / "novafit-social-preview.svg",
            ROOT / "assets" / "projects" / "novafit.svg",
            ROOT / "assets" / "portfolio-command-center-animated.svg",
            ROOT / "assets" / "portfolio-command-center-static.svg",
            ROOT / "assets" / "portfolio-command-center-mobile.svg",
            ROOT / "assets" / "portfolio-command-center-mobile-static.svg",
            ROOT / "assets" / "self-healing-verification-animated.svg",
        )
        for path in targets:
            source = path.read_text(encoding="utf-8")
            self.assertNotIn("74 tests", source, path.name)
            self.assertNotIn("74 TESTS", source, path.name)
            self.assertNotIn("Ultimate 4.0", source, path.name)

        social = targets[0].read_text(encoding="utf-8")
        self.assertIn("124 tests", social)
        self.assertIn("12 themes", social)
        self.assertIn("v4.2", social)


class ExternalLinkAuditTests(unittest.TestCase):
    """Keep the scheduled link audit deterministic and conservative."""

    def test_extract_urls_deduplicates_public_links(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "PROFILE.md"
            source.write_text(
                "[one](https://example.com/path)\n"
                '"https://example.com/path"\n'
                "`https://example.net/profile/`\n"
                "[two](https://example.org/demo/).\n",
                encoding="utf-8",
            )

            self.assertEqual(
                check_external_links.extract_urls([source]),
                [
                    "https://example.com/path",
                    "https://example.net/profile/",
                    "https://example.org/demo/",
                ],
            )

    def test_status_classification_fails_only_convincing_client_errors(self) -> None:
        self.assertEqual(
            check_external_links.classify_status("https://example.com", 200), "ok"
        )
        self.assertEqual(
            check_external_links.classify_status("https://example.com/missing", 404),
            "failure",
        )
        self.assertEqual(
            check_external_links.classify_status("https://example.com/gone", 410),
            "failure",
        )
        self.assertEqual(
            check_external_links.classify_status("https://example.com/range", 416),
            "warning",
        )
        self.assertEqual(
            check_external_links.classify_status("https://example.com/restricted", 451),
            "warning",
        )
        self.assertEqual(
            check_external_links.classify_status("https://example.com", 429),
            "warning",
        )
        self.assertEqual(
            check_external_links.classify_status("https://www.linkedin.com/in/example", 999),
            "warning",
        )

    def test_get_fallback_can_recover_from_a_rejected_head_request(self) -> None:
        statuses = iter((405, 200))

        class Response:
            def __init__(self, status: int) -> None:
                self.status = status

            def __enter__(self) -> "Response":
                return self

            def __exit__(self, *args: object) -> None:
                return None

            def getcode(self) -> int:
                return self.status

        def opener(*args: object, **kwargs: object) -> Response:
            return Response(next(statuses))

        result = check_external_links.check_url(
            "https://example.com/profile", timeout=1, opener=opener
        )

        self.assertEqual(result.state, "ok")
        self.assertEqual(result.status, 200)
        self.assertIn("HEAD HTTP 405; GET HTTP 200", result.detail)


class GlobeSourceProvenanceTests(unittest.TestCase):
    """Protect checksum verification and offline cache behavior."""

    def test_supplementals_are_only_the_source_missing_sovereigns(self) -> None:
        supplemental = set(generate_world_globe.SUPPLEMENTAL_SOVEREIGN_CENTROIDS)
        source_codes = generate_world_globe.SOVEREIGN_ISO_A3 - supplemental

        source_sovereigns, validated_supplemental = (
            generate_world_globe._validate_sovereign_contract(set(source_codes))
        )

        self.assertEqual(len(source_sovereigns), 182)
        self.assertEqual(validated_supplemental, supplemental)
        with self.assertRaisesRegex(ValueError, r"source-present definitions=\['AND'\]"):
            generate_world_globe._validate_sovereign_contract(
                set(source_codes) | {"AND"}
            )

    def test_feature_codes_prefer_valid_iso_a3_before_adm0_a3(self) -> None:
        self.assertEqual(
            generate_world_globe._feature_iso({"ISO_A3": "PSE", "ADM0_A3": "PSX"}),
            "PSE",
        )
        self.assertEqual(
            generate_world_globe._feature_iso({"ISO_A3": "-99", "ADM0_A3": "FRA"}),
            "FRA",
        )

    def test_verified_cache_supports_offline_generation(self) -> None:
        payload = b'{"type":"FeatureCollection","features":[{"type":"Feature"}]}'
        source = generate_world_globe.SourceSpec(
            filename="countries.geojson",
            url="https://example.com/countries.geojson",
            sha256=hashlib.sha256(payload).hexdigest(),
        )
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / source.filename).write_bytes(payload)

            data = generate_world_globe.fetch_geojson(source, cache, offline=True)

        self.assertEqual(data["type"], "FeatureCollection")
        self.assertEqual(len(data["features"]), 1)

    def test_corrupt_offline_cache_is_rejected(self) -> None:
        source = generate_world_globe.SourceSpec(
            filename="countries.geojson",
            url="https://example.com/countries.geojson",
            sha256="0" * 64,
        )
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / source.filename).write_text("{}", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, r"Checksum mismatch"):
                generate_world_globe.fetch_geojson(source, cache, offline=True)


if __name__ == "__main__":
    unittest.main()
