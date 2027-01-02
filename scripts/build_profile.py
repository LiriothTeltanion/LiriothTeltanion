"""
Module: GitHub profile builder
Purpose: Generate a recruiter-first compact or expanded README from one JSON source.
Author: Kevin "Lirioth" Cusnir
Date: 2026-07-15 | TZ: Asia/Jerusalem
Notes: Minimal deps; comments in ENGLISH; emojis sparingly.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, Mapping, Sequence
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA = ROOT / "profile.json"
DEFAULT_OUTPUT = ROOT / "README.md"

REQUIRED_PROFILE_SECTIONS = {
    "education",
    "evidence_counts",
    "growth",
    "identity",
    "languages",
    "links",
    "profile_version",
    "projects",
    "release",
    "review_path",
    "skills",
    "strengths",
}
IDENTITY_FIELDS = (
    "alias",
    "availability",
    "birthplace",
    "headline",
    "location",
    "name",
    "positioning",
)
LINK_FIELDS = (
    "cv_en", "cv_es", "cv_he", "email", "github", "linkedin",
    "portfolio", "portfolio_en", "portfolio_es", "portfolio_he", "youtube",
    "course_python", "course_sql", "course_react",
    "directory_en", "directory_es", "directory_he", "linktree",
)
PROJECT_FIELDS = (
    "demo",
    "evidence",
    "icon",
    "name",
    "problem",
    "solution",
    "source",
    "stack",
    "status",
)
SKILL_FIELDS = ("backend_data", "frontend", "languages", "quality", "workflow")
LANGUAGE_FIELDS = ("level", "name", "product_value")
EVIDENCE_FIELDS = ("label", "value")
EDUCATION_FIELDS = ("coverage", "current", "period", "program")
REVIEW_PATH_FIELDS = ("action", "evidence", "time")
RELEASE_FIELDS = (
    "baseline",
    "focus",
    "prepared_on",
    "public_data_boundary",
    "status",
    "summary",
    "tag",
    "title",
)
NOVAFIT_SYNC_FIELDS = (
    "asset_count",
    "automated_tests_discovered",
    "live_demo",
    "release_audit",
    "schema",
    "source",
    "theme_count",
    "verification_command",
    "version",
)
NOVAFIT_MEDIA_FIELDS = (
    "alt",
    "animation",
    "caption",
    "description",
    "mobile_static",
    "public_data_boundary",
    "reduced_motion_static",
    "static",
    "static_alt",
)
NOVA_MUSIC_SYNC_FIELDS = (
    "captured_on",
    "commit",
    "deployed_on",
    "media",
    "schema",
    "source",
    "status",
    "version",
)
NOVA_MUSIC_MEDIA_FIELDS = (
    "profile-hero-desktop",
    "profile-hero-mobile",
    "profile-tour",
    "profile-tour-static",
    "social-preview",
)
NOVA_MUSIC_MANIFEST_URL = (
    "https://liriothteltanion.github.io/NovaMusicLab/"
    "release-profile-manifest.json"
)
IVRIT_RELEASE_EVIDENCE_FIELDS = (
    "backend_tests",
    "frontend_tests",
    "test_report",
    "total_tests",
    "version",
)
IVRIT_SYNC_FIELDS = (
    "authenticated_session_refresh_verified_at_release",
    "backend_tests",
    "demo_boundary",
    "demo_currently_available",
    "demo_last_checked_on",
    "demo_provider",
    "demo_status",
    "demo_url",
    "frontend_tests",
    "github_successful_session_verified_at_release",
    "google_sign_in_verified_at_release",
    "historical_former_demo_url",
    "historical_provider",
    "historical_status",
    "historical_verified_on",
    "historical_version",
    "interactive_browser_qa",
    "latest_git_tag",
    "latest_github_release",
    "latest_published_release",
    "logout_verified_at_release",
    "oauth_boundary",
    "oauth_historical_release_version",
    "oauth_providers",
    "onboarding_persistence_across_reload_verified_at_release",
    "readme_screenshot_source_version",
    "readme_screenshot_status",
    "release_implementation_commit",
    "release_state",
    "relogin_after_logout_verified_at_release",
    "schema",
    "self_service_deletion_in_source",
    "self_service_export_in_source",
    "signed_out_reload_verified_at_release",
    "social_preview_version",
    "source",
    "source_contract_tested",
    "source_status",
    "source_version",
    "source_version_github_release_published",
    "source_version_tagged",
    "test_report",
    "test_scope",
    "total_tests",
    "visual_proof_state",
)
IVRIT_MEDIA_FIELDS = (
    "alt",
    "animation",
    "captured_on",
    "captured_release_commit",
    "captured_runtime_commit",
    "caption",
    "current_release_visual_proof",
    "description",
    "mobile_alt",
    "mobile_static",
    "public_data_boundary",
    "rtl_alt",
    "rtl_static",
    "static",
    "static_alt",
    "version",
)
SEMVER_PATTERN = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)


def build_parser() -> argparse.ArgumentParser:
    """Create the profile-builder command-line parser.

    Returns:
        Configured argument parser.

    Raises:
        None.

    Example:
        >>> build_parser().prog
        'build_profile'
    """
    parser = argparse.ArgumentParser(
        prog="build_profile",
        description="Generate an ordered, collapsible GitHub profile README.",
    )
    parser.add_argument(
        "--data", type=Path, default=DEFAULT_DATA, help="Profile JSON source."
    )
    parser.add_argument(
        "--output", type=Path, default=DEFAULT_OUTPUT, help="README destination."
    )
    parser.add_argument(
        "--mode",
        choices=["compact", "expanded"],
        default="compact",
        help="Compact keeps secondary notes inside details blocks; images always stay visible.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify that the output already matches the generated profile without writing it.",
    )
    return parser


def load_profile(path: Path) -> dict[str, Any]:
    """Load and validate profile JSON before rendering.

    Args:
        path: JSON source path.

    Returns:
        Parsed profile mapping.

    Raises:
        FileNotFoundError: If the source does not exist.
        json.JSONDecodeError: If the source is not valid JSON.
        ValueError: If required profile data is absent or malformed.

    Example:
        >>> 'identity' in load_profile(DEFAULT_DATA)
        True
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Profile JSON root must be an object.")
    missing = sorted(REQUIRED_PROFILE_SECTIONS - data.keys())
    if missing:
        raise ValueError(f"Missing profile sections: {', '.join(missing)}")
    _validate_profile_data(data)
    return data


def _validate_profile_data(data: Mapping[str, Any]) -> None:
    """Validate every required field consumed by the renderer."""
    profile_version = _require_semver(data["profile_version"], "profile.profile_version")
    release = _require_mapping(data["release"], "profile.release", RELEASE_FIELDS)
    for field in (
        "baseline",
        "public_data_boundary",
        "status",
        "summary",
        "title",
    ):
        _require_text(release[field], f"profile.release.{field}")
    if release["status"] not in {"release-candidate", "released"}:
        raise ValueError(
            "profile.release.status must be 'release-candidate' or 'released'."
        )
    expected_tag = f"v{profile_version}"
    if release["tag"] != expected_tag:
        raise ValueError(
            f"profile.release.tag must match profile.profile_version as {expected_tag!r}."
        )
    _require_iso_date(release["prepared_on"], "profile.release.prepared_on")
    release_focus = _require_text_list(release["focus"], "profile.release.focus")
    _require_unique(release_focus, "profile.release.focus")

    identity = _require_mapping(data["identity"], "profile.identity", IDENTITY_FIELDS)
    for field in IDENTITY_FIELDS:
        _require_text(identity[field], f"profile.identity.{field}")

    links = _require_mapping(data["links"], "profile.links", LINK_FIELDS)
    for field in LINK_FIELDS:
        path = f"profile.links.{field}"
        if field == "email":
            _require_mailto_url(links[field], path)
        else:
            _require_https_url(links[field], path)

    projects = _require_list(data["projects"], "profile.projects")
    project_names: list[str] = []
    project_urls: list[str] = []
    for index, raw_project in enumerate(projects):
        path = f"profile.projects[{index}]"
        project = _require_mapping(raw_project, path, PROJECT_FIELDS)
        for field in PROJECT_FIELDS:
            if field == "demo" and project[field] is None:
                continue
            field_path = f"{path}.{field}"
            if field in {"source", "demo"}:
                _require_https_url(project[field], field_path)
                project_urls.append(project[field])
            else:
                _require_text(project[field], field_path)
        project_names.append(project["name"])
        if "role_signal" in project:
            _require_text(project["role_signal"], f"{path}.role_signal")
        if "highlights" in project:
            highlights = _require_text_list(
                project["highlights"], f"{path}.highlights", allow_empty=True
            )
            _require_unique(highlights, f"{path}.highlights")

    _require_unique(project_names, "profile.projects names")
    _require_unique(
        project_urls, "profile.projects source/demo URLs", normalize_url=True
    )

    flagship = projects[0]
    if flagship["name"] != "Nova Music Lab":
        raise ValueError(
            "profile.projects must list 'Nova Music Lab' first because the header Live badge "
            "uses the first project's demo URL."
        )
    _require_text(flagship["demo"], "profile.projects[0].demo")
    if flagship["source"] != "https://github.com/LiriothTeltanion/NovaMusicLab":
        raise ValueError(
            "profile.projects[Nova Music Lab].source must use the canonical repository URL."
        )
    if flagship["demo"] != "https://liriothteltanion.github.io/NovaMusicLab/":
        raise ValueError(
            "profile.projects[Nova Music Lab].demo must use the canonical Pages URL."
        )
    nova_sync_path = "profile.projects[Nova Music Lab].portfolio_sync"
    nova_sync = _require_mapping(
        flagship.get("portfolio_sync"),
        nova_sync_path,
        NOVA_MUSIC_SYNC_FIELDS,
    )
    unexpected_sync_fields = sorted(set(nova_sync) - set(NOVA_MUSIC_SYNC_FIELDS))
    if unexpected_sync_fields:
        raise ValueError(
            f"Unexpected fields in {nova_sync_path}: "
            f"{', '.join(unexpected_sync_fields)}"
        )
    if nova_sync["schema"] != "nova-music-profile-release-v1":
        raise ValueError(
            f"{nova_sync_path}.schema must use the canonical Nova Music Lab contract."
        )
    if nova_sync["source"] != NOVA_MUSIC_MANIFEST_URL:
        raise ValueError(
            f"{nova_sync_path}.source must use the canonical live deployment manifest."
        )
    nova_version = _require_semver(
        nova_sync["version"], f"{nova_sync_path}.version"
    )
    if nova_sync["status"] != "deployed":
        raise ValueError(
            f"{nova_sync_path}.status must be deployed before profile publication."
        )
    if f"v{nova_version}" not in flagship["status"]:
        raise ValueError(
            "profile.projects[Nova Music Lab].status must include the deployed "
            "portfolio_sync version."
        )
    commit = _require_text(nova_sync["commit"], f"{nova_sync_path}.commit")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError(f"{nova_sync_path}.commit must be a full lowercase SHA-1.")
    captured_on = _require_iso_date(
        nova_sync["captured_on"], f"{nova_sync_path}.captured_on"
    )
    deployed_on = _require_iso_date(
        nova_sync["deployed_on"], f"{nova_sync_path}.deployed_on"
    )
    if captured_on > deployed_on:
        raise ValueError(
            f"{nova_sync_path}.captured_on cannot be later than deployed_on."
        )
    nova_media_path = f"{nova_sync_path}.media"
    nova_media = _require_mapping(
        nova_sync["media"], nova_media_path, NOVA_MUSIC_MEDIA_FIELDS
    )
    unexpected_media_fields = sorted(set(nova_media) - set(NOVA_MUSIC_MEDIA_FIELDS))
    if unexpected_media_fields:
        raise ValueError(
            f"Unexpected fields in {nova_media_path}: "
            f"{', '.join(unexpected_media_fields)}"
        )
    for field in NOVA_MUSIC_MEDIA_FIELDS:
        _require_asset_path(nova_media[field], f"{nova_media_path}.{field}")
    if len(set(nova_media.values())) != len(NOVA_MUSIC_MEDIA_FIELDS):
        raise ValueError(
            f"{nova_media_path} must use distinct assets for every media role."
        )
    if not nova_media["profile-tour"].casefold().endswith(".gif"):
        raise ValueError(f"{nova_media_path}.profile-tour must be a GIF.")
    for field in (
        "profile-hero-desktop",
        "profile-hero-mobile",
        "profile-tour-static",
    ):
        if not nova_media[field].casefold().endswith((".jpg", ".jpeg", ".png")):
            raise ValueError(f"{nova_media_path}.{field} must be a static raster image.")
    if not nova_media["social-preview"].casefold().endswith(".png"):
        raise ValueError(f"{nova_media_path}.social-preview must be a PNG.")

    ivrit_projects = [project for project in projects if project["name"] == "Ivrit Sheli"]
    if len(ivrit_projects) != 1:
        raise ValueError("profile.projects must contain exactly one Ivrit Sheli project.")
    if len(projects) < 2 or projects[1]["name"] != "Ivrit Sheli":
        raise ValueError(
            "profile.projects must list 'Ivrit Sheli' second, directly after Nova Music Lab."
        )
    ivrit = ivrit_projects[0]
    release_evidence = _require_mapping(
        ivrit.get("release_evidence"),
        "profile.projects[Ivrit Sheli].release_evidence",
        IVRIT_RELEASE_EVIDENCE_FIELDS,
    )
    ivrit_version = _require_semver(
        release_evidence["version"],
        "profile.projects[Ivrit Sheli].release_evidence.version",
    )
    for field in ("backend_tests", "frontend_tests", "total_tests"):
        _require_positive_integer(
            release_evidence[field],
            f"profile.projects[Ivrit Sheli].release_evidence.{field}",
        )
    if (
        release_evidence["backend_tests"] + release_evidence["frontend_tests"]
        != release_evidence["total_tests"]
    ):
        raise ValueError(
            "profile.projects[Ivrit Sheli].release_evidence.total_tests must equal "
            "backend_tests + frontend_tests."
        )
    _require_https_url(
        release_evidence["test_report"],
        "profile.projects[Ivrit Sheli].release_evidence.test_report",
    )
    ivrit_sync = _require_mapping(
        ivrit.get("portfolio_sync"),
        "profile.projects[Ivrit Sheli].portfolio_sync",
        IVRIT_SYNC_FIELDS,
    )
    sync_path = "profile.projects[Ivrit Sheli].portfolio_sync"
    if ivrit_sync["schema"] != "ivrit-sheli-portfolio-project-v3":
        raise ValueError(f"{sync_path}.schema must use the canonical Ivrit contract.")
    if ivrit_sync["source"] != (
        "https://raw.githubusercontent.com/"
        "LiriothTeltanion/IvritSheli/main/portfolio/project.json"
    ):
        raise ValueError(f"{sync_path}.source must use the allow-listed raw manifest URL.")
    sync_source_version = _require_semver(
        ivrit_sync["source_version"], f"{sync_path}.source_version"
    )
    if sync_source_version != ivrit_version:
        raise ValueError(
            f"{sync_path}.source_version must match release_evidence.version."
        )
    _require_release_tag(
        ivrit_sync["latest_published_release"], f"{sync_path}.latest_published_release"
    )
    for field in ("backend_tests", "frontend_tests", "total_tests"):
        _require_positive_integer(ivrit_sync[field], f"{sync_path}.{field}")
    if (
        ivrit_sync["backend_tests"] != release_evidence["backend_tests"]
        or ivrit_sync["frontend_tests"] != release_evidence["frontend_tests"]
        or ivrit_sync["total_tests"] != release_evidence["total_tests"]
        or ivrit_sync["test_report"] != release_evidence["test_report"]
    ):
        raise ValueError(f"{sync_path} test evidence must match release_evidence.")
    for field in ("demo_url", "source", "test_report"):
        _require_https_url(ivrit_sync[field], f"{sync_path}.{field}")
    if ivrit_sync["demo_url"] != ivrit["demo"]:
        raise ValueError(f"{sync_path}.demo_url must match the verified project demo URL.")
    if ivrit_sync["test_report"] != (
        "https://github.com/LiriothTeltanion/IvritSheli/blob/main/TEST_REPORT.md"
    ):
        raise ValueError(f"{sync_path}.test_report must use the canonical evidence URL.")
    for field in (
        "demo_boundary",
        "demo_provider",
        "demo_status",
        "historical_provider",
        "historical_status",
        "interactive_browser_qa",
        "latest_git_tag",
        "latest_github_release",
        "oauth_boundary",
        "readme_screenshot_status",
        "release_implementation_commit",
        "release_state",
        "schema",
        "social_preview_version",
        "test_scope",
        "visual_proof_state",
    ):
        _require_text(ivrit_sync[field], f"{sync_path}.{field}")
    _require_iso_date(
        ivrit_sync["demo_last_checked_on"], f"{sync_path}.demo_last_checked_on"
    )
    _require_iso_date(
        ivrit_sync["historical_verified_on"], f"{sync_path}.historical_verified_on"
    )
    if not re.fullmatch(
        r"[0-9a-f]{40}", ivrit_sync["release_implementation_commit"]
    ):
        raise ValueError(
            f"{sync_path}.release_implementation_commit must be a full lowercase SHA-1."
        )
    if ivrit["status"] != ivrit_status_line(
        ivrit_sync["source_version"],
        ivrit_sync["source_status"],
        ivrit_sync["demo_status"],
        ivrit_sync["demo_provider"],
    ):
        raise ValueError(
            "profile.projects[Ivrit Sheli].status must be the sentence built from the "
            "synchronized source version, source status and demo state."
        )
    if ivrit_sync["demo_status"] not in {"verified-live", "staging-verified", "unavailable"}:
        raise ValueError(f"{sync_path}.demo_status is not a state this profile can label.")
    if ivrit_sync["demo_url"] == ivrit_sync["historical_former_demo_url"]:
        raise ValueError(
            f"{sync_path}.demo_url must not be the retired deployment address."
        )
    if ivrit_sync["demo_status"] != "unavailable" and not ivrit_sync[
        "demo_currently_available"
    ]:
        raise ValueError(
            f"{sync_path} publishes a reachable demo that is marked unavailable."
        )
    _require_boolean(
        ivrit_sync["demo_currently_available"], f"{sync_path}.demo_currently_available"
    )
    for field in (
        "source_version_tagged",
        "source_version_github_release_published",
        "source_contract_tested",
        "google_sign_in_verified_at_release",
        "github_successful_session_verified_at_release",
        "authenticated_session_refresh_verified_at_release",
        "onboarding_persistence_across_reload_verified_at_release",
        "logout_verified_at_release",
        "signed_out_reload_verified_at_release",
        "relogin_after_logout_verified_at_release",
        "self_service_export_in_source",
        "self_service_deletion_in_source",
    ):
        _require_boolean(ivrit_sync[field], f"{sync_path}.{field}")
    providers = _require_text_list(ivrit_sync["oauth_providers"], f"{sync_path}.oauth_providers")
    if set(providers) != {"Google", "GitHub"}:
        raise ValueError(f"{sync_path}.oauth_providers must be Google and GitHub.")
    for field in ("latest_git_tag", "latest_github_release"):
        tag = ivrit_sync[field]
        if not tag.startswith("v"):
            raise ValueError(f"{sync_path}.{field} must be a v-prefixed semantic version.")
        _require_semver(tag[1:], f"{sync_path}.{field}")
    published_tag = ivrit_sync["latest_published_release"]
    if (
        ivrit_sync["latest_git_tag"] != published_tag
        or ivrit_sync["latest_github_release"] != published_tag
    ):
        raise ValueError(
            f"{sync_path} tag and release must agree with latest_published_release."
        )
    claims_published = (
        ivrit_sync["source_version_tagged"]
        or ivrit_sync["source_version_github_release_published"]
    )
    if claims_published and (
        not ivrit_sync["source_version_tagged"]
        or not ivrit_sync["source_version_github_release_published"]
        or published_tag != f"v{ivrit_version}"
    ):
        raise ValueError(
            f"{sync_path} a source version claimed as published must be tagged, released "
            "and carry that tag."
        )
    if not claims_published and published_tag == f"v{ivrit_version}":
        raise ValueError(
            f"{sync_path} an unpublished source version must not claim the published tag."
        )
    if ivrit_sync["release_state"].split("-", 1)[0] != ivrit_version:
        raise ValueError(f"{sync_path}.release_state must open with the source version.")
    _require_semver(
        ivrit_sync["social_preview_version"], f"{sync_path}.social_preview_version"
    )
    _require_semver(
        ivrit_sync["readme_screenshot_source_version"],
        f"{sync_path}.readme_screenshot_source_version",
    )
    if ivrit_sync["readme_screenshot_status"] == "verified-current" and (
        ivrit_sync["readme_screenshot_source_version"] != ivrit_sync["source_version"]
    ):
        raise ValueError(
            f"{sync_path} screenshots called current must match the source version."
        )
    for field in (
        "source_contract_tested",
        "google_sign_in_verified_at_release",
        "authenticated_session_refresh_verified_at_release",
        "onboarding_persistence_across_reload_verified_at_release",
        "logout_verified_at_release",
        "signed_out_reload_verified_at_release",
        "self_service_export_in_source",
        "self_service_deletion_in_source",
    ):
        if ivrit_sync[field] is not True:
            raise ValueError(f"{sync_path}.{field} must be verified true.")
    if (
        ivrit_sync["github_successful_session_verified_at_release"] is not False
        or ivrit_sync["relogin_after_logout_verified_at_release"] is not False
    ):
        raise ValueError(
            f"{sync_path} GitHub live session and re-login after logout must remain "
            "unverified until explicitly reviewed."
        )
    ivrit_media = _require_mapping(
        ivrit.get("media"),
        "profile.projects[Ivrit Sheli].media",
        IVRIT_MEDIA_FIELDS,
    )
    for field in (
        "alt",
        "caption",
        "captured_release_commit",
        "captured_runtime_commit",
        "description",
        "mobile_alt",
        "public_data_boundary",
        "rtl_alt",
        "static_alt",
        "version",
    ):
        _require_text(ivrit_media[field], f"profile.projects[Ivrit Sheli].media.{field}")
    _require_iso_date(
        ivrit_media["captured_on"],
        "profile.projects[Ivrit Sheli].media.captured_on",
    )
    for field in ("captured_release_commit", "captured_runtime_commit"):
        if not re.fullmatch(r"[0-9a-f]{40}", ivrit_media[field]):
            raise ValueError(
                f"profile.projects[Ivrit Sheli].media.{field} must be a full "
                "lowercase SHA-1."
            )
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.(?:[0-9]+|x)", ivrit_media["version"]):
        raise ValueError(
            "profile.projects[Ivrit Sheli].media.version must be a semantic version "
            "or x patch series."
        )
    _require_boolean(
        ivrit_media["current_release_visual_proof"],
        "profile.projects[Ivrit Sheli].media.current_release_visual_proof",
    )
    if ivrit_media["current_release_visual_proof"]:
        if ivrit_media["version"] != ivrit_sync["source_version"]:
            raise ValueError(
                "Current profile-owned Ivrit media must match the synchronized source "
                "version."
            )
    for field in ("animation", "mobile_static", "rtl_static", "static"):
        _require_asset_path(
            ivrit_media[field], f"profile.projects[Ivrit Sheli].media.{field}"
        )
    if len(
        {
            ivrit_media["animation"],
            ivrit_media["mobile_static"],
            ivrit_media["rtl_static"],
            ivrit_media["static"],
        }
    ) != 4:
        raise ValueError(
            "profile.projects[Ivrit Sheli].media must use distinct animation, desktop, "
            "mobile and RTL assets."
        )

    novafit_projects = [project for project in projects if project["name"] == "NovaFit"]
    if len(novafit_projects) != 1:
        raise ValueError("profile.projects must contain exactly one NovaFit project.")
    novafit = novafit_projects[0]
    sync = _require_mapping(
        novafit.get("portfolio_sync"),
        "profile.projects[NovaFit].portfolio_sync",
        NOVAFIT_SYNC_FIELDS,
    )
    novafit_version = _require_semver(
        sync["version"], "profile.projects[NovaFit].portfolio_sync.version"
    )
    for field in ("asset_count", "automated_tests_discovered", "theme_count"):
        _require_positive_integer(
            sync[field], f"profile.projects[NovaFit].portfolio_sync.{field}"
        )
    for field in ("release_audit", "schema", "verification_command"):
        _require_text(sync[field], f"profile.projects[NovaFit].portfolio_sync.{field}")
    for field in ("live_demo", "source"):
        _require_https_url(sync[field], f"profile.projects[NovaFit].portfolio_sync.{field}")
    if sync["live_demo"] != novafit["demo"]:
        raise ValueError(
            "profile.projects[NovaFit].portfolio_sync.live_demo must match the NovaFit demo URL."
        )
    expected_status = f"Active v{novafit_version} local-first desktop product"
    if novafit["status"] != expected_status:
        raise ValueError(
            "profile.projects[NovaFit].status must agree with portfolio_sync.version."
        )

    media = _require_mapping(
        novafit.get("media"),
        "profile.projects[NovaFit].media",
        NOVAFIT_MEDIA_FIELDS,
    )
    for field in ("alt", "caption", "description", "public_data_boundary", "static_alt"):
        _require_text(media[field], f"profile.projects[NovaFit].media.{field}")
    for field in ("animation", "mobile_static", "reduced_motion_static", "static"):
        _require_asset_path(media[field], f"profile.projects[NovaFit].media.{field}")
    if media["mobile_static"] != media["static"]:
        raise ValueError(
            "profile.projects[NovaFit].media.mobile_static must use the canonical static fallback."
        )
    if media["reduced_motion_static"] != media["static"]:
        raise ValueError(
            "profile.projects[NovaFit].media.reduced_motion_static must use the canonical static fallback."
        )

    skills = _require_mapping(data["skills"], "profile.skills", SKILL_FIELDS)
    all_skills: list[str] = []
    for field in SKILL_FIELDS:
        items = _require_text_list(skills[field], f"profile.skills.{field}")
        _require_unique(items, f"profile.skills.{field}")
        all_skills.extend(items)
    _require_unique(all_skills, "profile.skills across categories")

    languages = _require_list(data["languages"], "profile.languages")
    language_names: list[str] = []
    for index, raw_language in enumerate(languages):
        path = f"profile.languages[{index}]"
        language = _require_mapping(raw_language, path, LANGUAGE_FIELDS)
        for field in LANGUAGE_FIELDS:
            _require_text(language[field], f"{path}.{field}")
        language_names.append(language["name"])
    _require_unique(language_names, "profile.languages names")

    evidence_counts = _require_list(data["evidence_counts"], "profile.evidence_counts")
    evidence_labels: list[str] = []
    for index, raw_item in enumerate(evidence_counts):
        path = f"profile.evidence_counts[{index}]"
        item = _require_mapping(raw_item, path, EVIDENCE_FIELDS)
        _require_text(item["label"], f"{path}.label")
        if (
            not isinstance(item["value"], int)
            or isinstance(item["value"], bool)
            or item["value"] < 0
        ):
            raise ValueError(f"{path}.value must be a non-negative integer.")
        evidence_labels.append(item["label"])
    _require_unique(evidence_labels, "profile.evidence_counts labels")

    strengths = _require_text_list(data["strengths"], "profile.strengths")
    growth = _require_text_list(data["growth"], "profile.growth")
    _require_unique(strengths, "profile.strengths")
    _require_unique(growth, "profile.growth")

    education = _require_mapping(
        data["education"], "profile.education", EDUCATION_FIELDS
    )
    for field in EDUCATION_FIELDS:
        _require_text(education[field], f"profile.education.{field}")

    review_path = _require_list(data["review_path"], "profile.review_path")
    review_times: list[str] = []
    for index, raw_item in enumerate(review_path):
        path = f"profile.review_path[{index}]"
        item = _require_mapping(raw_item, path, REVIEW_PATH_FIELDS)
        for field in REVIEW_PATH_FIELDS:
            _require_text(item[field], f"{path}.{field}")
        review_times.append(item["time"])
    _require_unique(review_times, "profile.review_path times")


def _require_mapping(
    value: Any,
    path: str,
    required_fields: Sequence[str],
) -> Mapping[str, Any]:
    """Return an object after checking its type and required keys."""
    if not isinstance(value, Mapping):
        raise ValueError(f"{path} must be an object.")
    missing = sorted(field for field in required_fields if field not in value)
    if missing:
        raise ValueError(f"Missing required fields in {path}: {', '.join(missing)}")
    return value


def _require_list(value: Any, path: str, *, allow_empty: bool = False) -> list[Any]:
    """Return a JSON array after checking its type and minimum size."""
    if not isinstance(value, list):
        raise ValueError(f"{path} must be an array.")
    if not value and not allow_empty:
        raise ValueError(f"{path} must contain at least one item.")
    return value


def _require_text(value: Any, path: str) -> str:
    """Return non-empty text or raise an actionable validation error."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path} must be a non-empty string.")
    return value


DEMO_STATUS_LABELS = {
    "verified-live": "live",
    "staging-verified": "staging",
    "unavailable": "unavailable",
}


def ivrit_status_line(
    source_version: str, source_status: str, demo_status: str, demo_provider: str
) -> str:
    """Build the one public status sentence for Ivrit Sheli.

    Both the synchronizer and the profile validator call this, so the published
    sentence and the sentence the validator demands cannot drift apart.

    Example:
        >>> ivrit_status_line("2.12.3", "private-candidate", "staging-verified", "render-free")
        '2.12.3 private candidate · staging demo on render-free'
    """
    label = DEMO_STATUS_LABELS.get(demo_status)
    if label is None:
        raise ValueError(f"Unknown demo status {demo_status!r}.")
    readable = source_status.replace("-", " ")
    if label == "unavailable":
        return f"{source_version} {readable} · no durable hosted demo"
    return f"{source_version} {readable} · {label} demo on {demo_provider}"


def _require_release_tag(value: Any, path: str) -> str:
    """Return a ``vMAJOR.MINOR.PATCH`` release tag."""
    text = _require_text(value, path)
    if not text.startswith("v"):
        raise ValueError(f"{path} must be a release tag beginning with v.")
    _require_semver(text[1:], path)
    return text


def _require_semver(value: Any, path: str) -> str:
    """Return a strict Semantic Versioning 2.0 value."""
    version = _require_text(value, path)
    if not SEMVER_PATTERN.fullmatch(version):
        raise ValueError(f"{path} must be a Semantic Versioning value such as 2.0.0.")
    return version


def _require_iso_date(value: Any, path: str) -> str:
    """Return an ISO 8601 calendar date after strict parsing."""
    raw = _require_text(value, path)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        raise ValueError(f"{path} must be an ISO date in YYYY-MM-DD format.")
    try:
        date.fromisoformat(raw)
    except ValueError as error:
        raise ValueError(f"{path} must be an ISO date in YYYY-MM-DD format.") from error
    return raw


def _require_positive_integer(value: Any, path: str) -> int:
    """Return a positive integer while rejecting booleans."""
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"{path} must be a positive integer.")
    return value


def _require_boolean(value: Any, path: str) -> bool:
    """Return a JSON boolean while rejecting truthy strings and integers."""
    if not isinstance(value, bool):
        raise ValueError(f"{path} must be boolean.")
    return value


def _require_asset_path(value: Any, path: str) -> str:
    """Validate a repository-relative public asset path."""
    asset = _require_text(value, path)
    parts = asset.split("/")
    parsed = urlsplit(asset)
    if (
        not asset.startswith("assets/")
        or "\\" in asset
        or any(part in {"", ".", ".."} for part in parts)
        or parsed.scheme
        or parsed.netloc
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(f"{path} must be a clean repository-relative assets/ path.")
    return asset


def _require_text_list(
    value: Any, path: str, *, allow_empty: bool = False
) -> list[Any]:
    """Validate an array containing only non-empty strings."""
    items = _require_list(value, path, allow_empty=allow_empty)
    for index, item in enumerate(items):
        _require_text(item, f"{path}[{index}]")
    return items


def _require_https_url(value: Any, path: str) -> str:
    """Validate a public HTTPS URL without embedded credentials."""
    url = _require_text(value, path)
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.netloc
        or parsed.username is not None
        or parsed.password is not None
        or any(character.isspace() for character in url)
    ):
        raise ValueError(f"{path} must be an absolute HTTPS URL without credentials.")
    return url


def _require_mailto_url(value: Any, path: str) -> str:
    """Validate the public contact email as a simple mailto URL."""
    url = _require_text(value, path)
    parsed = urlsplit(url)
    address = parsed.path
    if (
        parsed.scheme != "mailto"
        or parsed.netloc
        or parsed.query
        or parsed.fragment
        or address.count("@") != 1
        or address.startswith("@")
        or address.endswith("@")
        or any(character.isspace() for character in address)
    ):
        raise ValueError(f"{path} must be a simple mailto URL.")
    return url


def _require_unique(
    values: Sequence[str],
    path: str,
    *,
    normalize_url: bool = False,
) -> None:
    """Reject case-insensitive duplicate labels or equivalent URLs."""
    seen: dict[str, str] = {}
    for value in values:
        if normalize_url:
            parsed = urlsplit(value)
            key = parsed._replace(
                scheme=parsed.scheme.lower(),
                netloc=parsed.netloc.lower(),
                path=parsed.path.rstrip("/"),
            ).geturl()
        else:
            key = value.strip().casefold()
        if key in seen:
            raise ValueError(
                f"{path} contains duplicate values: {seen[key]!r} and {value!r}."
            )
        seen[key] = value


def _render_public_lesson(ivrit: Mapping[str, Any]) -> list[str]:
    """Keep the lesson separate from the versioned release gallery.

    The recording shows the public lesson. Its implementation links stay pinned. The demo URL
    follows hosting changes and disappears when the manifest marks it offline.
    """
    if not ivrit.get("demo") or ivrit["portfolio_sync"]["demo_status"] == "unavailable":
        return []
    lesson = ivrit["demo"].rstrip("/") + "/?collection=illustrated&volume=3&lang="
    revision = "2235c0c8fcde63a99c592745d6eba2f8b4c1fad6"
    source = f"{ivrit['source']}/blob/{revision}/frontend"
    gallery = "./assets/gallery/2027-01-01/ivrit-lesson"
    return [
        f"**[Try Ivrit Sheli in English]({lesson}en)** · 12 Hebrew words · No sign-in · **[לשיעור בעברית]({lesson}he)**",
        "",
        "I built this app with React, FastAPI and PostgreSQL. Select **Example** under **חלון** (window) to read a sentence.",
        "",
        f'<p align="center"><a href="{lesson.replace("&", "&amp;")}en"><picture>',
        f'  <source media="(max-width: 640px)" srcset="{gallery}-mobile.jpg" />',
        f'  <source media="(prefers-reduced-motion: reduce)" srcset="{gallery}.jpg" /><img src="{gallery}-inline.gif" width="100%" alt="Open examples for two Hebrew words, including חלון (window), with the interface set to English." />',
        "</picture></a></p>",
        "",
        f"I [load this artwork on demand]({source}/src/components/SemanticWordIllustration.tsx#L93-L128) so lesson one skips the download. [Playwright test]({source}/e2e/illustrated-collection.spec.ts#L85-L105) · First load may take a minute.",
        "",
    ]


def _render_project_cards(projects: Sequence[Mapping[str, Any]]) -> list[str]:
    """Render four linked project cards for the one-minute recruiter scan.

    Counts come from the synchronized manifests, so a card cannot keep an old
    test total after the matching project section changes.
    """
    by_name = {project["name"]: project for project in projects}
    ivrit_tests = by_name["Ivrit Sheli"]["release_evidence"]["total_tests"]
    novafit_tests = by_name["NovaFit"]["portfolio_sync"]["automated_tests_discovered"]
    # Source routes and screenshots move independently. A filename such as
    # "today-en" is a view of the app, never its canonical landing page.
    studio = "https://github.com/LiriothTeltanion/NovaDAW-Studio"
    cards = (
        (
            "Nova Music Lab", "novamusiclab", "music",
            "gallery/2027-01-01/novamusiclab.jpg",
            "Music museum entrance and collection controls",
            "Turn a listening history into a private museum.",
            "React · TypeScript · IndexedDB · Playwright",
        ),
        (
            "Ivrit Sheli", "ivritsheli", "ivrit",
            "gallery/studio-219/today-en-940.webp",
            "The first Hebrew lesson with the park scene and listening controls",
            "Hear a Hebrew word and use it in a sentence.",
            f"React · FastAPI · PostgreSQL · {ivrit_tests} tests",
        ),
        (
            "Nova DAW Studio", "novadaw", "synth",
            "gallery/studio-219/neon-960.webp",
            "Neon keyboard and chord pads with English preview labels",
            "Shape a synth sound and export MIDI tracks.",
            "JavaScript · Web Audio · MIDI",
        ),
        (
            "NovaFit", "novafit", "fit",
            "gallery/studio-219/fit-week.png",
            "Desktop step chart with synthetic records and the weekly average",
            "Compare a week of activity in a local journal.",
            f"Python · Tkinter · SQLite · {novafit_tests} tests",
        ),
    )
    lines = []
    for index, (name, slug, mark, image, alt, purpose, proof) in enumerate(cards):
        source = studio if slug == "novadaw" else by_name[name]["source"]
        target = f"https://kevincusnir.com/{slug}"
        if index % 2 == 0:
            lines.append("</tr><tr>" if index else "<table><tr>")
        code = f'<a href="{source}">Code</a>'
        action = "Browser sample" if slug == "novafit" else "Open"
        links = f'<a href="{target}">{action}</a> · {code}'
        # One line per cell: GitHub renders it the same and the README keeps
        # its structural line budget for content.
        lines.append(
            f'<td width="50%" valign="top"><a href="{target}">'
            f'<img src="./assets/{image}" width="100%" alt="{alt}" /></a><br>'
            f'<img src="./assets/service-marks/{mark}.svg" width="21" height="21" alt="" aria-hidden="true" /> '
            f"<strong>{name}</strong><br>{purpose}<br><sub>{proof}</sub><br>{links}</td>"
        )
    lines.extend(
        [
            "</tr></table>",
            "",
        ]
    )
    return lines


def render_profile(data: Mapping[str, Any], mode: str = "compact") -> str:
    """Render the complete recruiter-facing Markdown profile.

    Args:
        data: Validated profile data.
        mode: ``compact`` or ``expanded``.

    Returns:
        UTF-8 Markdown text ending in one newline.

    Raises:
        ValueError: If the mode is unsupported.

    Example:
        >>> '# Kevin Cusnir' in render_profile(load_profile(DEFAULT_DATA))
        True
    """
    if mode not in {"compact", "expanded"}:
        raise ValueError("Mode must be compact or expanded.")

    identity = data["identity"]
    links = data["links"]
    profile_version = data["profile_version"]
    projects = data["projects"]
    release = data["release"]
    skills = data["skills"]
    novafit = next(project for project in projects if project["name"] == "NovaFit")
    ivrit = next(project for project in projects if project["name"] == "Ivrit Sheli")
    ivrit_header_url = ivrit.get("demo") or ivrit["source"]
    ivrit_header_label = "א Ivrit Sheli live" if ivrit.get("demo") else "א Ivrit Sheli"
    novafit_sync = novafit["portfolio_sync"]
    novafit_version = novafit_sync["version"]
    lines: list[str] = [
        (
            f"<!-- profile-version: {profile_version}; release-tag: {release['tag']}; "
            f"release-title: {release['title']} -->"
        ),
        "",
        '<a id="top"></a><div align="center">',
        "",
        f"# {identity['name']} · Junior Full-Stack Developer",
        "",
        f"**{identity['location']}** · <img src=\"./assets/service-marks/site.svg\" width=\"18\" height=\"18\" alt=\"\" aria-hidden=\"true\" /> [Portfolio]({links['portfolio_en']}) · <img src=\"./assets/service-marks/resume.svg\" width=\"18\" height=\"18\" alt=\"\" aria-hidden=\"true\" /> [English CV]({links['cv_en']}) · <img src=\"./assets/service-marks/connect.svg\" width=\"18\" height=\"18\" alt=\"\" aria-hidden=\"true\" /> [LinkedIn]({links['linkedin']}) · <img src=\"./assets/service-marks/mail.svg\" width=\"18\" height=\"18\" alt=\"\" aria-hidden=\"true\" /> [Email Kevin]({links['email']}) · [Español](./PROFILE_ES.md) · [עברית](./PROFILE_HE.md)<br>",
        f"**[All projects]({links['directory_en']})** · <img src=\"./assets/service-marks/gallery.svg\" width=\"18\" height=\"18\" alt=\"\" aria-hidden=\"true\" /> [Desktop & mobile gallery](./docs/PROJECTS.md) · [Linktree]({links['linktree']})",
        "",
        '<picture><source media="(max-width: 640px) and (prefers-reduced-motion: reduce)" srcset="./assets/profile-banner-mobile-static.svg" /><source media="(max-width: 640px)" srcset="./assets/profile-banner-mobile-animated.svg" /><source media="(prefers-reduced-motion: reduce)" srcset="./assets/profile-banner-static.svg" /><img src="./assets/profile-banner-animated.svg" width="100%" alt="Portrait of Kevin Cusnir with the Lirioth Teltanion creative identity, KC star LT signature and frontend, full-stack and creative engineering focus" /></picture>',
        "",
        "**[Play a synth](https://kevincusnir.com/novadaw) · [Take a Hebrew lesson](https://kevincusnir.com/ivritsheli) · [Browse the desktop apps](./docs/PROJECTS.md#desktop-workspaces)**",
        "",
        "[Snapshot](#-recruiter-snapshot) · [Projects](#-featured-projects) · [Evidence](#-engineering-evidence) · [Websites](#-live-websites) · [Global](#-global-communication) · [Contact](#-contact)",
        "",
        "</div>",
        "",
        "---",
        "",
        "## ⚡ Recruiter snapshot",
        "",
        identity["positioning"],
        "",
        f"> **{identity['availability']}.** I value mentorship, code review and direct feedback from users.",
        "",
        *_render_project_cards(projects),
        "### Inside the projects",
        "",
        "**[Tune a kick drum](https://kevincusnir.com/novadaw) · [Explore a 3D house](https://kevincusnir.com/casabatyam3d) · [Learn words for home and work](https://kevincusnir.com/ivritsheli) · [Check a sample week](https://kevincusnir.com/novafit) · [Pitch editor and VST3](./docs/PROJECTS.md#in-motion)**",
        '<p align="center"><a href="https://kevincusnir.com/novadaw"><picture><source media="(prefers-reduced-motion: reduce)" srcset="./assets/gallery/2027-01-01/nova-daw-drums.jpg" /><img src="./assets/gallery/2027-01-01/nova-daw-drums-inline.gif" width="49%" alt="English preview of the drum editor showing pitch and kit changes" /></picture></a> <a href="https://kevincusnir.com/casabatyam3d"><picture><source media="(prefers-reduced-motion: reduce)" srcset="./assets/gallery/2027-01-01/casa-bat-yam.jpg" /><img src="./assets/gallery/2027-01-01/casa-bat-yam-inline.gif" width="49%" alt="Rotate the house and visit the living room, terrace at sunset and pool at night" /></picture></a></p>',
        '<p align="center"><a href="https://kevincusnir.com/ivritsheli"><img src="./assets/gallery/2027-01-01/ivritsheli.jpg" width="49%" alt="Ivrit Sheli lesson called At home and at work, with illustrated Hebrew words" /></a> <a href="https://kevincusnir.com/novafit"><img src="./assets/gallery/2027-01-01/novafit.jpg" width="49%" alt="NovaFit web demo with a sample week of steps" /></a></p>',
        "",
        "- **Frontend** · React and TypeScript in Nova Music Lab, Ivrit Sheli and Christopher Rodríguez Portfolio.",
        f"- **Data** · Ivrit Sheli v{ivrit['release_evidence']['version']} uses FastAPI and PostgreSQL. NovaFit v{novafit_version} stores data locally with Python and SQLite.",
        "- **Accessibility** · English, Spanish and Hebrew, right-to-left layouts, keyboard navigation and reduced motion.",
        f"- **Delivery** · {ivrit['release_evidence']['total_tests']} Ivrit Sheli tests, Docker, CI, deployment and bundle checks.",
        "",
        "### Try one lesson",
        "",
        *_render_public_lesson(ivrit),
        "Built with AI-assisted tooling; I reviewed, tested and can explain every change.",
        "",
        "---",
        "",
        "## 🚀 Featured projects",
        "",
        '<picture><source media="(prefers-reduced-motion: reduce)" srcset="./assets/readme/sections/project-path-still.svg" /><img src="./assets/readme/sections/project-path.svg" width="100%" alt="Three conceptual product stages: writing code, exploring an interface and checking its behavior." /></picture>',
        "",
    ]

    for project in projects:
        if project["name"] == "Fullstack2026":
            continue  # The exercise links and the full source live in Education.
        lines.extend(_render_project(project))
        if project["name"] == "Nova Music Lab":
            lines.extend(_render_nova_music_spotlight(project))
        elif project["name"] == "Ivrit Sheli":
            lines.extend(_render_ivrit_spotlight(project))
            lines.extend([
                "### 🎹 Nova DAW Studio",
                "",
                "Drag an operator ring to shape an electric piano, or switch the string section from bowed notes to pizzicato. These English previews show the controls in version 0.9.2. The studio opens in Spanish.",
                '<p><a href="./assets/gallery/studio-219/operator.jpg"><img src="./assets/gallery/studio-219/operator-960.webp" width="49%" alt="Six FM operators, their routing and an envelope" /></a> <a href="./assets/gallery/studio-219/violins.jpg"><img src="./assets/gallery/studio-219/violins-960.webp" width="49%" alt="String section with articulation and bow controls" /></a></p>',
                "",
                "[Open the studio](https://kevincusnir.com/novadaw) · [Inspect all five instruments and the source](https://github.com/LiriothTeltanion/NovaDAW-Studio#instrument-gallery)",
                "",
            ])
        elif project["name"] == "NovaFit":
            lines.extend(_render_novafit_spotlights(project))

    lines.extend(
        [
            "---",
            "",
            "## 🧪 Engineering evidence",
            "",
            "<picture>",
            '  <source media="(max-width: 640px) and (prefers-reduced-motion: reduce)" srcset="./assets/engineering-orbit-mobile-static.svg" />',
            '  <source media="(max-width: 640px)" srcset="./assets/engineering-orbit-mobile.svg" />',
            '  <img src="./assets/engineering-orbit-animated.svg" width="100%" alt="Product engineering connects frontend, Python, data, accessibility, privacy, testing and delivery" />',
            "</picture>",
            "",
        ]
    )

    lines.extend(
        [
            "### Core stack",
            "",
            f"**Languages:** {_join(skills['languages'])}<br>",
            f"**Frontend:** {_join(skills['frontend'])}<br>",
            f"**Backend & data:** {_join(skills['backend_data'])}<br>",
            f"**Testing & quality:** {_join(skills['quality'])}<br>",
            f"**Workflow:** {_join(skills['workflow'])}",
            "",
            "---",
            "",
            "## 🌐 Live websites",
            "",
            f'<a href="{links['portfolio_en']}">',
            "  <picture>",
            '    <source media="(prefers-reduced-motion: reduce)" srcset="./assets/live-websites/portfolio-banner-static.svg" />',
            '    <img src="./assets/live-websites/portfolio-banner-animated.svg" width="100%" alt="Open my online portfolio: applications, a 27-second reel and CVs in Spanish, English and Hebrew, built with OpenAI Codex" />',
            "  </picture>",
            "</a>",
            "",
            f"- **[My online portfolio]({links['portfolio_en']})** — my apps, reel and CVs in ES/EN/HE. I wrote the concept and content; built with OpenAI Codex.",
            "- **[Christopher Rodríguez](https://liriothteltanion.github.io/ChristopherRodriguezCVOnline/)** — a bilingual site for an English teacher, in React, TypeScript and Tailwind.",
            f"- **[Nova Music Lab]({projects[0]['demo']})** — a listening-history museum in React.",
            "- **[Jetstream89](https://liriothteltanion.github.io/Jetstream89/)** — a bilingual rock radio site in HTML, CSS and JavaScript.",
            '- **[Casa Bat Yam 3D](https://liriothteltanion.github.io/CasaBatYam3D/)** — a seaside house you can walk through. Three.js and plain ES modules. [Source](https://github.com/LiriothTeltanion/CasaBatYam3D)',
            '- <img src="./assets/service-marks/passkey.svg" width="20" height="20" alt="" aria-hidden="true" /> **[PassKey](https://github.com/LiriothTeltanion/PassKey-Desktop)** · An offline password manager built with Python, Tkinter and SQLite, with 90 automated tests. The source preview uses fictional entries.',
            '- **[Nova DAW](https://liriothteltanion.github.io/NovaDAW-Studio/)** — a browser music studio with drums, mixer and WAV export. Built with JavaScript and Web Audio. [Source](https://github.com/LiriothTeltanion/NovaDAW-Studio)',
            '- **[Nova TV case study](./docs/case-studies/nova-tv.md)** — a look inside a private project.',
            "",
            f'<p align="center"><a href="{links['portfolio_en']}"><img src="./assets/gallery/2027-01-01/portfolio.jpg" width="49%" alt="English portfolio with six interactive previews, a 3D view and an illustrated Hebrew lesson" /></a>',
            '  <a href="https://liriothteltanion.github.io/ChristopherRodriguezCVOnline/"><img src="./assets/gallery/2027-01-01/christopher.jpg" width="49%" alt="Christopher Rodríguez portfolio in English: Helping learners communicate with confidence, a Find your program button and his current teaching card" /></a> <a href="https://kevincusnir.com/casabatyam3d"><img src="./assets/gallery/2027-01-01/casabatyam3d.jpg" width="49%" alt="Three-dimensional coastal house viewed from the street" /></a> <a href="https://github.com/LiriothTeltanion/PassKey-Desktop"><picture><source media="(prefers-reduced-motion: reduce)" srcset="./assets/gallery/2026-12-27/passkey-demo-poster.jpg" /><img src="./assets/gallery/2026-12-27/passkey-demo.gif" width="49%" alt="PassKey unlocking a vault, finding an entry and copying its password with a countdown" /></picture></a> <a href="https://kevincusnir.com/novadaw"><picture><source media="(prefers-reduced-motion: reduce)" srcset="./assets/gallery/2027-01-01/nova-daw-filter.jpg" /><img src="./assets/gallery/2027-01-01/nova-daw-filter-inline.gif" width="49%" alt="English preview of bass synth cutoff and resonance" /></picture></a>',
            "</p>",
            "",
            '**3D portfolio** · scenes and the first version of the house',
            '<p align="center">  <a href="./assets/gallery/2026-12-18/3d-worlds-showcase.gif"><picture><source media="(prefers-reduced-motion: reduce)" srcset="./assets/gallery/2026-12-18/3d-worlds-showcase-poster.jpg" /><img src="./assets/gallery/2026-12-18/3d-worlds-showcase.gif" width="49%" alt="Four WebGL scenes from the 3D portfolio" /></picture></a> <a href="./assets/gallery/2026-12-18/casa-bat-yam-3d-tour.gif"><picture><source media="(prefers-reduced-motion: reduce)" srcset="./assets/gallery/2026-12-18/casa-bat-yam-3d-tour-poster.jpg" /><img src="./assets/gallery/2026-12-18/casa-bat-yam-3d-tour.gif" width="49%" alt="Five views of the Bat Yam concept home" /></picture></a></p>',
            '',
            "### 🖼️ Gallery",
            "[Leonida Guide](https://kevincusnir.com/leonida) · [PassKey Desktop](https://github.com/LiriothTeltanion/PassKey-Desktop) · [Christopher Rodríguez](https://kevincusnir.com/christopher) · [All 14 projects](./docs/PROJECTS.md)",
            '<p align="center">',
            '  <a href="https://kevincusnir.com/leonida"><img src="./assets/gallery/2027-01-01/leonida.jpg" width="49%" alt="Bilingual mission journal at the prologue" /></a>',
            '  <a href="https://github.com/LiriothTeltanion/PassKey-Desktop"><img src="./assets/gallery/studio-219/passkey.png" width="49%" alt="Offline desktop vault with ten fictional entries" /></a>',
            '  <a href="https://kevincusnir.com/christopher"><img src="./assets/gallery/2027-01-01/christopher.jpg" width="49%" alt="English teacher portfolio and course selection" /></a>',
            '  <a href="https://kevincusnir.com/jetstream89"><img src="./assets/gallery/2027-01-01/jetstream89.jpg" width="49%" alt="Rock radio site with a studio microphone" /></a>',
            "</p>",
            '<p align="center">',
            f'  <a href="{links['portfolio_en']}"><img src="./assets/gallery/2026-12-17/crystal-signal.jpg" width="49%" alt="Crystal Signal, a 3D digital sculpture by Lirioth Teltanion inside my online portfolio: a glass lily over a night sea, captured 2026-12-17" /></a>',
            '  <img src="./assets/gallery/2026-12-17/estudio-nova.jpg" width="49%" alt="Estudio Nova, the 3D virtual office for my AI agents that runs locally on my PC, shown in visit mode with desks, plants and a balcony, captured 2026-12-15" />',
            "</p>",
            '<p align="center"><strong>Interface archive · December 2026 to January 2027</strong><br />',
            '  <img src="./assets/gallery/2026-12-21/ivrit-v3-he.jpg" width="39%" alt="Hebrew lesson three, desktop view from December 21" />',
            '  <img src="./assets/gallery/2026-12-21/ivrit-v3-he-narrow.jpg" width="17%" alt="The same Hebrew lesson on a narrow screen" />',
            '  <img src="./assets/gallery/2027-01-01/novadaw.jpg" width="39%" alt="January 1 view of the Nova DAW sequencer and arrangement" /></p>',
            "",
            f"[🎧 Nova Music Lab live]({projects[0]['demo']}) · [{ivrit_header_label}]({ivrit_header_url})",
            "",
            "---",
            "",
            "## 🌍 Global communication",
            "",
            f"**Life route:** {identity['birthplace']} → {identity['location']}",
            "",
            "Country boundaries and deterministic tiny-state markers represent 195 sovereign states while framing a personal journey from Venezuelan roots to an Israeli home, supported by Spanish, English and Hebrew communication.",
            "",
            "<picture>",
            '  <source media="(max-width: 640px) and (prefers-reduced-motion: reduce)" srcset="./assets/world-globe-mobile-static.svg" />',
            '  <source media="(max-width: 640px)" srcset="./assets/world-globe-mobile.svg" />',
            '  <source media="(prefers-reduced-motion: reduce)" srcset="./assets/world-globe-static.svg" />',
            '  <img src="./assets/world-globe-animated.svg" width="100%" alt="World map with country boundaries marking Kevin Cusnir’s birthplace in San Cristóbal, Venezuela and current base in Beersheba, Israel" />',
            "</picture>",
            "",
            "| Language | Level | Product value |",
            "|---|---|---|",
        ]
    )
    for language in data["languages"]:
        lines.append(
            f"| **{language['name']}** | {language['level']} | {language['product_value']} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 🌱 Current growth focus",
            "",
            "<picture>",
            '  <source media="(max-width: 640px)" srcset="./assets/learning-roadmap-mobile.svg" />',
            '  <img src="./assets/learning-roadmap-animated.svg" width="100%" alt="Roadmap from proven frontend work through data and application trust to production full-stack delivery" />',
            "</picture>",
            "",
        ]
    )
    lines.append(f"**Next depth:** {_join(data['growth'])}")

    lines.extend(
        [
            "",
            "---",
            "",
        ]
    )

    secondary = _render_secondary(data)
    if mode == "compact":
        lines.extend(
            [
                "<details>",
                "<summary><strong>🧠 Engineering approach and transferable strengths</strong></summary>",
                "",
                *secondary["approach"],
                "",
                "</details>",
                "",
                "<details>",
                "<summary><strong>🧙‍♂️ Kevin and Lirioth — professional structure and creative signature</strong></summary>",
                "",
                *secondary["identity"],
                "",
                "</details>",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "## 🧠 Engineering approach and strengths",
                "",
                *secondary["approach"],
                "",
                "## 🧙‍♂️ Kevin and Lirioth",
                "",
                *secondary["identity"],
                "",
            ]
        )

    # The course stays in view in both modes, after the projects and the notes.
    lines.extend(
        [
            "## 🎓 Education and structured learning",
            "",
            '<picture><source media="(prefers-reduced-motion: reduce)" srcset="./assets/readme/sections/study-path-still.svg" /><img src="./assets/readme/sections/study-path.svg" width="100%" alt="An open notebook, code bracket and linked steps lead to an interactive demo; educational projects stay in their course section." /></picture>',
            "",
            *secondary["education"],
            "",
            "---",
            "",
            "## 🤝 Contact",
            "",
            f"- 🌐 [Portfolio — {identity['name']}]({links['portfolio_en']})",
            f"- 💼 [LinkedIn — {identity['name']}]({links['linkedin']})",
            f"- 📄 [English CV]({links['cv_en']}) · [Currículum en español]({links['cv_es']}) · [קורות חיים בעברית]({links['cv_he']})",
            f"- 🐙 [GitHub — {identity['alias']}]({links['github']})",
            f"- ✉️ [Email Kevin]({links['email']})",
            f"- ▶️ [YouTube channel]({links['youtube']})",
            "",
            '<p align="right"><a href="#top">⬆️ Back to top</a></p>',
            "",
            '<div align="center">',
            "",
            "<picture>",
            '  <source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="./assets/brand/kc-lt-signature-v3b-on-dark.svg" />',
            '  <source media="(prefers-color-scheme: dark)" srcset="./assets/brand/kc-lt-signature-v3b-on-dark-animated.svg" />',
            '  <source media="(prefers-color-scheme: light) and (prefers-reduced-motion: reduce)" srcset="./assets/brand/kc-lt-signature-v3b-on-light.svg" />',
            '  <source media="(prefers-color-scheme: light)" srcset="./assets/brand/kc-lt-signature-v3b-on-light-animated.svg" />',
            '  <source media="(prefers-reduced-motion: reduce)" srcset="./assets/brand/kc-lt-signature-v3b.svg" />',
            '  <img src="./assets/brand/kc-lt-signature-v3b-animated.svg" width="360" alt="KC star LT engraved blue signature on a circuit-board underline, the personal mark of Kevin Cusnir and Lirioth Teltanion" />',
            "</picture>",
            "",
            "**Code with purpose. Design with personality. Data with honesty.** 💙",
            "",
            "</div>",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def write_profile(data_path: Path, output_path: Path, mode: str) -> Path:
    """Generate and atomically write a profile README.

    Args:
        data_path: JSON source.
        output_path: Markdown destination.
        mode: Compact or expanded rendering mode.

    Returns:
        Written output path.

    Raises:
        OSError: If the output cannot be written.
        ValueError: If source data is incomplete.

    Example:
        >>> write_profile(DEFAULT_DATA, ROOT / 'README.preview.md', 'compact').suffix  # doctest: +SKIP
        '.md'
    """
    content = render_profile(load_profile(data_path), mode)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_suffix(output_path.suffix + ".tmp")
    # Markdown is committed with LF via .gitattributes. Force the same output on
    # Windows so generated-file checks do not report CRLF-only drift.
    temporary.write_text(content, encoding="utf-8", newline="\n")
    temporary.replace(output_path)
    return output_path


def _render_project(project: Mapping[str, Any]) -> list[str]:
    project_name = project["name"]
    links = [f"[{project_name} source]({project['source']})"]
    if project.get("demo"):
        links.insert(0, f"[Open {project_name} live demo]({project['demo']})")
    # GitHub picks a heading's direction from its first strong letter. The mark
    # keeps an English heading with a Hebrew icon aligned to the left.
    icon = project["icon"]
    if "\u0590" <= icon[0] <= "\u05ff":
        icon = f"&lrm;{icon}"
    return [
        f"### {icon} {project['name']}",
        "",
        f"**Status:** {project['status']} · **Stack:** {project['stack']}<br>",
        f"**Problem → solution:** {project['problem']} {project['solution']}<br>",
        f"**Evidence:** {project['evidence']} · **Role signal:** {project.get('role_signal', 'Product engineering')}<br>",
        " · ".join(links),
        "",
    ]


def _render_nova_music_spotlight(project: Mapping[str, Any]) -> list[str]:
    """Render the manifest-backed flagship preview and release tour."""
    sync = project["portfolio_sync"]
    media = sync["media"]
    version = sync["version"]
    # The synced phone capture is in Spanish, so this English page brings its own.
    mobile_hero = project.get("readme_mobile_hero", media["profile-hero-mobile"])
    return [
        f'<a href="{project["demo"]}">',
        "<picture>",
        f'  <source media="(max-width: 640px)" srcset="./{mobile_hero}" />',
        f'  <img src="./{media["profile-hero-desktop"]}" width="100%" alt="Nova Music Lab {version} final release-candidate capture showing the bundled demonstration museum, navigation and product calls to action" />',
        "</picture>",
        "</a>",
        "",
        (
            f"**Released product — v{version}, deployed {sync['deployed_on']}:** "
            "the desktop preview was captured from the final private candidate before publication and the phone preview from the live site; "
            "the live manifest, exact commit and CI verify the working deployment."
        ),
        "",
        # The recording is 560 pixels wide; a larger frame would only blur it.
        '<p align="center"><picture>',
        f'  <source media="(prefers-reduced-motion: reduce)" srcset="./{media["profile-tour-static"]}" />',
        f'  <img src="./{media["profile-tour"]}" width="560" alt="Nova Music Lab {version} product tour moving from the home museum to the Living Artist Atlas and genre discovery" />',
        "</picture></p>",
        "",
        (
            f"**Release evidence:** candidate media captured {sync['captured_on']} and "
            f"included in deployed commit `{sync['commit'][:12]}`; the static frame above replaces animation "
            "when reduced motion is preferred."
        ),
        "",
        "Five import families become one deduplicated, source-aware listening history. Missing fields remain visible as gaps, and raw exports stay in the browser.",
        "",
        f"[Explore the live music museum]({project['demo']}) · [Inspect the Nova Music Lab source]({project['source']})",
        "",
    ]


def _render_ivrit_spotlight(project: Mapping[str, Any]) -> list[str]:
    """Render current engineering proof beside honestly versioned visual media."""

    media = project["media"]
    evidence = project["release_evidence"]
    sync = project["portfolio_sync"]
    demo_label = DEMO_STATUS_LABELS.get(sync["demo_status"], sync["demo_status"])
    live_link = (
        f' · <a href="{project["demo"]}">Open the {demo_label} deployment</a>'
        if project.get("demo") and sync["demo_status"] != "unavailable"
        else " · <strong>No durable hosted demo:</strong> source and local/Docker paths are public now."
    )
    publication_text = (
        f"the source, Git tag and GitHub Release agree on "
        f"{sync['latest_published_release']}."
        if sync["source_version_tagged"]
        else (
            f"the {sync['source_version']} source is a "
            f"{sync['source_status'].replace('-', ' ')}; the latest Git tag and GitHub "
            f"release remain {sync['latest_published_release']}."
        )
    )
    if media["current_release_visual_proof"]:
        summary = (
            f"א Ivrit Sheli {media['version']} capture dates and "
            f"verified full-stack proof"
        )
        visual_boundary = (
            f"These are the reviewed captures the project publishes for its "
            f"{sync['source_version']} source, taken on {media['captured_on']} at commit "
            f"{media['captured_runtime_commit'][:12]}. The full browser matrix, provider "
            "verification and deployment remain separate gates upstream."
        )
        rtl_label = "Open the current Hebrew RTL frame"
    else:
        summary = (
            f"א Open the archived Ivrit Sheli {media['version']} product tour and "
            f"verified {evidence['version']} full-stack proof"
        )
        visual_boundary = (
            f"These {media['version']} screens are interaction history, not visual proof "
            f"of the {sync['source_version']} interface."
        )
        rtl_label = "Open the archived Hebrew RTL frame"
    # Only technical notes are collapsed. The tour has its own reduced-motion fallback.
    return [
        '<a href="https://github.com/LiriothTeltanion/IvritSheli#picture-dictionary"><img src="./assets/gallery/studio-219/words-en-1360.webp" width="100%" alt="Hebrew picture dictionary showing twelve illustrated grocery words with English translations" /></a>',
        f"<p><strong>{media['caption']}</strong> Hear a Hebrew word in the market. The previous Today view and the recorded lesson follow below.</p>",
        "",
        "<picture>",
        f'  <source media="(max-width: 640px)" srcset="./{media["mobile_static"]}" />',
        f'  <img src="./{media["static"]}" width="100%" alt="{media["static_alt"]}" />',
        "</picture>",
        "<picture>",
        f'  <source media="(max-width: 640px) and (prefers-reduced-motion: reduce)" srcset="./{media["mobile_static"]}" />',
        f'  <source media="(prefers-reduced-motion: reduce)" srcset="./{media["static"]}" />',
        f'  <img src="./{media["animation"]}" width="100%" alt="{media["alt"]}" />',
        "</picture>",
        "<details>",
        f"<summary><strong>{summary}</strong></summary>",
        f"<p><strong>Recorded walkthrough.</strong> {visual_boundary}</p>",
        f"<p><strong>Public-data boundary:</strong> {media['public_data_boundary']}</p>",
        (
            f"<p><strong>{evidence['version']} evidence:</strong> {evidence['backend_tests']} backend + "
            f"{evidence['frontend_tests']} frontend = {evidence['total_tests']} tests · "
            f"{demo_label} demo on {sync['demo_provider']}, checked "
            f"{sync['demo_last_checked_on']} · tenant RLS · Alembic · non-root Docker · "
            "redacted structured JSON logs. The retired "
            f"{sync['historical_provider']} {sync['historical_version']} deployment is "
            "offline; its release implementation commit was "
            f"<code>{sync['release_implementation_commit'][:12]}</code>.</p>"
        ),
        (
            f"<p><strong>Publication boundary:</strong> {publication_text}</p>"
        ),
        f'<p><a href="{project["source"]}">Inspect the Ivrit Sheli source</a> · <a href="{evidence["test_report"]}">Review the test contract</a> · <a href="./data/project-snapshots/ivrit-sheli.json">Inspect the reviewed upstream project snapshot</a> · <a href="./{media["rtl_static"]}">{rtl_label}</a>{live_link}</p>',
        "</details>",
        "",
    ]


def _render_novafit_spotlights(project: Mapping[str, Any]) -> list[str]:
    """Render two focused NovaFit tours while keeping the main project list scannable."""
    sync = project["portfolio_sync"]
    media = project["media"]
    version = sync["version"]
    # The default branch can be ahead of the latest downloadable Windows build.
    source_tag = f"v{version}"
    release_url = f"{project['source']}/releases/latest"
    test_count = sync["automated_tests_discovered"]
    theme_count = sync["theme_count"]
    asset_count = sync["asset_count"]
    verification = sync["verification_command"]
    release_audit = sync["release_audit"]
    manifest_source = sync["source"]
    live_demo = project["demo"]
    # GitHub renders <details> closed, so every image stays outside and only
    # the technical notes are collapsed, as in Ivrit Sheli.
    return [
        "<picture>",
        f'  <source media="(prefers-reduced-motion: reduce)" srcset="./{media["reduced_motion_static"]}" />',
        f'  <img src="./{media["animation"]}" width="100%" alt="{media["alt"]}" />',
        "</picture>",
        "",
        f"**{media['caption']}** {media['description']}",
        "",
        (
            f'<p align="center"><a href="./{media["static"]}"><img src="./{media["static"]}" width="49%" alt="{media["static_alt"]}" /></a> '
            '<a href="./assets/gallery/studio-219/training-atlas-1440.webp"><img src="./assets/gallery/studio-219/training-atlas-1440.webp" width="49%" alt="NovaFit Training Atlas workspace showing seeded analytical charts" /></a></p>'
        ),
        '<p align="center"><a href="./assets/gallery/studio-219/theme-spectrum-1040.webp"><img src="./assets/gallery/studio-219/theme-spectrum-wide.webp" width="100%" alt="The same NovaFit dashboard in twelve named color themes, from Midnight Neon to Sunset Arcade" /></a></p>',
        "<picture>",
        '  <source media="(max-width: 640px)" srcset="./assets/novafit-trust-system-mobile.svg" />',
        '  <img src="./assets/novafit-trust-system-animated.svg" width="100%" alt="NovaFit protects profile boundaries, checks data quality, explains conservative suggestions, verifies the workspace and stages clean releases" />',
        "</picture>",
        "",
        "Training Atlas is profile-independent. The theme sheet uses unnamed, seeded demonstration records.",
        "",
        "<details>",
        f"<summary><strong>💙 NovaFit v{version} source details</strong></summary>",
        "",
        f"> **Public-data boundary:** {media['public_data_boundary']}",
        "",
        f"**Manifest-backed product summary:** {project['solution']}",
        "",
        (
            f"**Source manifest {source_tag}:** {test_count} discovered automated "
            f"tests · {theme_count} themes · {asset_count} public visual assets · "
            "EN/ES/HE with Hebrew RTL · complete verified backups · installable "
            "static showcase. Windows builds may lag behind."
        ),
        "",
        f"**{theme_count} curated themes:** Midnight Neon · Aurora Borealis · Negev Sunrise · Ocean Depth · Forest Focus · Rose Quartz · Cloud Day · Solar Paper · High Contrast · Royal Sapphire · Cyber Lime · Sunset Arcade.",
        "",
        (
            f"[Open the NovaFit live showcase]({live_demo}) · "
            f"[Latest Windows release]({release_url}) · "
            f"[Inspect the NovaFit source]({project['source']}) · "
            f"[Verified project manifest]({manifest_source})"
        ),
        "",
        "</details>",
        "",
        "<details>",
        "<summary><strong>🌍 NovaFit profiles, EN/ES/HE, coach and safe delivery</strong></summary>",
        "",
        "> **Public-data boundary:** the system map contains no profile names, dates or wellness metrics.",
        "",
        "Each profile owns isolated records, goals, language, theme and activity preferences. English and Spanish use LTR; Hebrew moves the shell to RTL. Suggestions expose data confidence and reasons while avoiding medical claims.",
        "",
        f"The checker repairs a local `.venv`, validates Matplotlib and `Asia/Jerusalem`, runs {test_count} discovered automated tests, preserves an existing user database in workspace mode, and uses `{verification}` plus `{release_audit}` for reproducible verification and clean downloadable releases.",
        "",
        "</details>",
        "",
    ]


def _render_secondary(data: Mapping[str, Any]) -> dict[str, list[str]]:
    education = data["education"]
    links = data["links"]
    course = next(project for project in data["projects"] if project["name"] == "Fullstack2026")
    approach = [
        "### What I bring to a team",
        "",
        *[f"- {item}" for item in data["strengths"]],
        "",
        "### Working principles",
        "",
        "- Make the user-facing claim proportional to the evidence.",
        "- Keep inputs validated and failure states actionable.",
        "- Treat accessibility, privacy and documentation as implementation work.",
        "- Prefer small reversible changes, focused commits and reproducible checks.",
        "- Use AI to accelerate review and exploration without outsourcing understanding.",
    ]
    education_lines = [
        f"**{education['program']}**  ",
        f"{education['period']}  ",
        f"**Coverage:** {education['coverage']}  ",
        f"**[Coursework](https://github.com/LiriothTeltanion/Fullstack2026)** · {education['current']}",
        "",
        "### 📚 Fullstack2026",
        "",
        '<a href="https://kevincusnir.com/fullstack2026"><img src="./assets/gallery/2027-01-01/fullstack2026.jpg" width="49%" alt="Course exercises with a week selector and live demos" /></a>',
        "",
        f"{course['evidence']}. Each exercise folder has a browser demo and a source viewer.  ",
        f"[Open Fullstack2026 live demo]({course['demo']}) · [Fullstack2026 source]({course['source']}) · [Developers Institute exercises]({course['demo']})  ",
        f"[Python Fibonacci]({links['course_python']}) · [SQL orders]({links['course_sql']}) · [React calculator]({links['course_react']})",
    ]
    identity_lines = [
        f"I’m **Kevin Cusnir**, from **{data['identity']['birthplace']}**. I write, debug, test and document my software.",
        "",
        "I sign my music tools, visual experiments and generative art as **Lirioth Teltanion**.",
    ]
    return {
        "approach": approach,
        "education": education_lines,
        "identity": identity_lines,
    }


def _join(values: Sequence[str]) -> str:
    return " · ".join(values)


def main() -> int:
    """Generate the selected profile mode.

    Returns:
        ``0`` after writing the README.

    Raises:
        Exception: Source or file errors remain visible to the developer.

    Example:
        >>> main()  # doctest: +SKIP
        0
    """
    args = build_parser().parse_args()
    if args.check:
        expected = render_profile(load_profile(args.data), args.mode)
        if not args.output.exists():
            print(
                f"Generated profile check failed: missing {args.output}",
                file=sys.stderr,
            )
            return 1
        actual = args.output.read_text(encoding="utf-8")
        if actual != expected:
            print(
                f"Generated profile check failed: {args.output} is not synchronized with "
                f"{args.data} in {args.mode} mode.",
                file=sys.stderr,
            )
            return 1
        _print_success(f"Generated profile is current: {args.output}")
        return 0
    output = write_profile(args.data, args.output, args.mode)
    line_count = len(output.read_text(encoding="utf-8").splitlines())
    _print_success(f"Generated {output} with {line_count} lines")
    return 0


def _print_success(message: str) -> None:
    """Print a Unicode success marker with an encoding-safe fallback."""
    decorated = f"{message} ✅"
    fallback = f"{message} [OK]"
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        decorated.encode(encoding)
    except (LookupError, UnicodeEncodeError):
        decorated = fallback.encode(encoding, errors="backslashreplace").decode(
            encoding
        )
    print(decorated)


if __name__ == "__main__":
    raise SystemExit(main())
