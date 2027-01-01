"""
Module: GitHub profile validator
Purpose: Catch broken local assets, duplicates, placeholders, and excessive README growth.
Author: Kevin "Lirioth" Cusnir
Date: 2026-07-15 | TZ: Asia/Jerusalem
Notes: Minimal deps; comments in ENGLISH; emojis sparingly.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_README = ROOT / "README.md"
# Two separate budgets, because they measure different things. Words are the
# recruiter's attention limit. Lines are only a structural ceiling: a
# <picture> costs four lines and zero seconds of reading, so measuring reading
# in lines penalized exactly the images, which are what helps most.
READING_WORD_BUDGET = 1900
STRUCTURAL_LINE_CEILING = 360
DEFAULT_PROFILE_DATA = ROOT / "profile.json"
DEFAULT_LOCALIZED_PROFILES = {
    "es": ROOT / "PROFILE_ES.md",
    "he": ROOT / "PROFILE_HE.md",
}
LOCAL_LINK = re.compile(r"(?:src=|\]\()\"?(\./[^\"\) >]+)")
HTTP_URL = re.compile(r"https?://[^\s<>\"')\]]+")


def build_parser() -> argparse.ArgumentParser:
    """Create the profile-validation CLI parser.

    Returns:
        Configured parser.

    Raises:
        None.

    Example:
        >>> build_parser().prog
        'validate_profile'
    """
    parser = argparse.ArgumentParser(
        prog="validate_profile",
        description="Validate recruiter-facing GitHub profile structure.",
    )
    parser.add_argument("--readme", type=Path, default=DEFAULT_README)
    parser.add_argument(
        "--max-lines",
        type=int,
        default=STRUCTURAL_LINE_CEILING,
        help="Structural ceiling on physical lines, markup and blank lines included.",
    )
    parser.add_argument(
        "--max-words",
        type=int,
        default=READING_WORD_BUDGET,
        help="Reading budget in prose words, excluding markup and link targets.",
    )
    parser.add_argument(
        "--mode",
        choices=("compact", "expanded"),
        default="compact",
        help="Apply the structure contract for the selected generated profile mode.",
    )
    parser.add_argument(
        "--check-localized",
        action="store_true",
        help="Also verify that Spanish and Hebrew profiles retain canonical links and identity.",
    )
    parser.add_argument(
        "--profile-data",
        type=Path,
        default=DEFAULT_PROFILE_DATA,
        help="Canonical JSON used by the optional localized-profile check.",
    )
    return parser


_HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
_HTML_TAG = re.compile(r"<[^>]+>")
_LINK_TARGET = re.compile(r"\]\([^)]*\)")
_MARKDOWN_SYMBOLS = re.compile(r"[*_`#>|]+")


def reading_words(content: str) -> int:
    """Count the words a reader actually reads, ignoring markup and link targets.

    Line count is a poor proxy for reading effort: a ``<picture>`` block costs
    four lines and no attention, while one dense evidence sentence costs a single
    line and half a minute. This counts prose only. HTML comments, tags, link
    URLs and Markdown punctuation are dropped; the visible text of a link stays.

    Args:
        content: Markdown or HTML-bearing profile text.

    Returns:
        Number of whitespace-separated words left after markup is removed.

    Raises:
        None.

    Example:
        >>> reading_words('<picture>\\n  <img src="a.png" alt="x" />\\n</picture>')
        0
        >>> reading_words("**Status:** [Open the demo](https://example.com) now")
        5
        >>> reading_words("<!-- profile-version: 9.9.9 -->\\nHello world")
        2
    """
    text = _HTML_COMMENT.sub(" ", content)
    text = _HTML_TAG.sub(" ", text)
    text = _LINK_TARGET.sub("]", text)
    text = text.replace("[", " ").replace("]", " ")
    text = _MARKDOWN_SYMBOLS.sub(" ", text)
    return sum(1 for token in text.split() if any(ch.isalnum() for ch in token))


def validate_profile(
    readme: Path,
    max_lines: int = STRUCTURAL_LINE_CEILING,
    mode: str = "compact",
    max_words: int | None = None,
) -> list[str]:
    """Return all profile-quality problems instead of failing at the first one.

    Args:
        readme: Markdown profile file.
        max_lines: Structural ceiling on physical lines, markup included.
        mode: Generated profile structure to enforce.
        max_words: Reading budget in prose words; ``None`` disables the check.

    Returns:
        List of actionable validation messages.

    Raises:
        FileNotFoundError: If the README does not exist.

    Example:
        >>> validate_profile(DEFAULT_README, 400, "compact")
        []
    """
    if not readme.exists():
        raise FileNotFoundError(f"README not found: {readme}")
    if mode not in {"compact", "expanded"}:
        raise ValueError("Mode must be compact or expanded.")
    content = readme.read_text(encoding="utf-8")
    lines = content.splitlines()
    problems: list[str] = []

    if len(lines) > max_lines:
        problems.append(f"README has {len(lines)} lines; target is at most {max_lines}.")
    if max_words is not None:
        words = reading_words(content)
        if words > max_words:
            problems.append(
                f"README has {words} reading words; the recruiter budget is at most {max_words}."
            )
    if content.count("# Kevin Cusnir") != 1:
        problems.append("README must contain exactly one main Kevin Cusnir heading.")
    if ".example" in content:
        problems.append("Placeholder .example domain detected.")
    if "TODO" in content or "TBD" in content:
        problems.append("Unresolved TODO/TBD marker detected.")
    if content.count("## 🤝 Contact") != 1:
        problems.append("README must contain exactly one Contact section.")
    compact_summary = "Engineering approach and transferable strengths"
    expanded_headings = (
        "## 🧠 Engineering approach and strengths",
        "## 🎓 Education and structured learning",
        "## 🧙‍♂️ Kevin and Lirioth",
    )
    if mode == "compact":
        if compact_summary not in content:
            problems.append("Compact profile must keep secondary sections collapsible.")
        for heading in expanded_headings:
            # Education carries the course capture, so both modes keep it in view.
            if heading in content and "🎓" not in heading:
                problems.append(
                    f"Compact profile unexpectedly contains expanded heading: {heading}"
                )
    else:
        if compact_summary in content:
            problems.append("Expanded profile must not use the compact secondary-section summary.")
        for heading in expanded_headings:
            if heading not in content:
                problems.append(f"Expanded profile is missing heading: {heading}")

    for match in LOCAL_LINK.finditer(content):
        relative = match.group(1).split("#", 1)[0]
        path = (readme.parent / relative).resolve()
        if not path.exists():
            problems.append(f"Missing local asset or document: {relative}")

    required_assets = (
        "assets/profile-banner-animated.svg",
        "assets/profile-banner-static.svg",
        "assets/world-globe-animated.svg",
        "assets/world-globe-mobile.svg",
        "assets/world-globe-mobile-static.svg",
        "assets/world-globe-static.svg",
    )
    for relative in required_assets:
        if not (readme.parent / relative).exists():
            problems.append(f"Required asset missing: {relative}")

    return problems


def validate_localized_profiles(
    profile_data: Path = DEFAULT_PROFILE_DATA,
    localized_profiles: Mapping[str, Path] = DEFAULT_LOCALIZED_PROFILES,
) -> list[str]:
    """Check identity, links and machine-readable project fact parity.

    Translated prose remains human-owned. The hidden fact marker and visible
    section tokens make version, test, deployment and boundary drift detectable
    without pretending that this validator can translate Spanish or Hebrew.
    """
    if not profile_data.exists():
        raise FileNotFoundError(f"Profile data not found: {profile_data}")
    data: Any = json.loads(profile_data.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Profile JSON root must be an object.")

    identity = _mapping(data.get("identity"), "profile.identity")
    links = _mapping(data.get("links"), "profile.links")
    projects = data.get("projects")
    if not isinstance(projects, list) or not projects:
        raise ValueError("profile.projects must be a non-empty array.")

    ivrit_matches = [
        _mapping(project, "profile.projects[Ivrit Sheli]")
        for project in projects
        if isinstance(project, Mapping) and project.get("name") == "Ivrit Sheli"
    ]
    novafit_matches = [
        _mapping(project, "profile.projects[NovaFit]")
        for project in projects
        if isinstance(project, Mapping) and project.get("name") == "NovaFit"
    ]
    nova_matches = [
        _mapping(project, "profile.projects[Nova Music Lab]")
        for project in projects
        if isinstance(project, Mapping) and project.get("name") == "Nova Music Lab"
    ]
    if (
        len(nova_matches) != 1
        or len(ivrit_matches) != 1
        or len(novafit_matches) != 1
    ):
        raise ValueError(
            "Localized parity requires one Nova Music Lab, one Ivrit Sheli and one "
            "NovaFit project."
        )
    nova = nova_matches[0]
    nova_sync = _mapping(
        nova.get("portfolio_sync"),
        "profile.projects[Nova Music Lab].portfolio_sync",
    )
    ivrit = ivrit_matches[0]
    ivrit_evidence = _mapping(
        ivrit.get("release_evidence"), "profile.projects[Ivrit Sheli].release_evidence"
    )
    ivrit_sync = _mapping(
        ivrit.get("portfolio_sync"), "profile.projects[Ivrit Sheli].portfolio_sync"
    )
    ivrit_media = _mapping(ivrit.get("media"), "profile.projects[Ivrit Sheli].media")
    novafit_sync = _mapping(
        novafit_matches[0].get("portfolio_sync"),
        "profile.projects[NovaFit].portfolio_sync",
    )
    fact_marker = localized_project_facts_marker(data)
    visible_ivrit_tokens = (
        _text(ivrit_sync.get("source_version"), "ivrit.source_version"),
        _text(ivrit_media.get("version"), "ivrit.media.version"),
        _text(
            ivrit_media.get("captured_runtime_commit"),
            "ivrit.media.captured_runtime_commit",
        )[:12],
        str(ivrit_evidence.get("backend_tests")),
        str(ivrit_evidence.get("frontend_tests")),
        str(ivrit_evidence.get("total_tests")),
        _text(ivrit_sync.get("demo_provider"), "ivrit.demo_provider"),
        "PostgreSQL",
        "OAuth",
        "E2E",
    )
    visible_nova_tokens = (
        _text(nova_sync.get("version"), "nova.version"),
        _text(nova_sync.get("deployed_on"), "nova.deployed_on"),
    )

    stable_urls = {
        *(_text(links.get(key), f"profile.links.{key}")
          for key in ("course_python", "course_sql", "course_react", "linktree")),
        _text(links.get("github"), "profile.links.github"),
        _text(links.get("linkedin"), "profile.links.linkedin"),
        _text(links.get("email"), "profile.links.email"),
    }
    for index, raw_project in enumerate(projects):
        project = _mapping(raw_project, f"profile.projects[{index}]")
        stable_urls.add(_text(project.get("source"), f"profile.projects[{index}].source"))
        demo = project.get("demo")
        if demo is not None:
            stable_urls.add(_text(demo, f"profile.projects[{index}].demo"))

    locale_cv_fields = {"es": "cv_es", "he": "cv_he"}
    problems: list[str] = []
    for locale, path in localized_profiles.items():
        if not path.exists():
            problems.append(f"Missing localized profile: {path.name}")
            continue
        content = path.read_text(encoding="utf-8")
        heading = (
            f"# {_text(identity.get('name'), 'profile.identity.name')} · "
            f"{_text(identity.get('alias'), 'profile.identity.alias')}"
        )
        if content.count(heading) != 1:
            problems.append(f"{path.name} must contain exactly one canonical identity heading.")
        if content.count(fact_marker) != 1:
            problems.append(
                f"{path.name} must contain exactly one current canonical project-facts marker."
            )

        nova_start = content.find("### 🎧 Nova Music Lab")
        nova_end = content.find("### א Ivrit Sheli", nova_start + 1)
        if nova_start < 0 or nova_end < 0:
            problems.append(
                f"{path.name} is missing the bounded Nova Music Lab project section."
            )
        else:
            nova_section = content[nova_start:nova_end]
            for token in visible_nova_tokens:
                if token not in nova_section:
                    problems.append(
                        f"{path.name} Nova Music Lab section is missing canonical fact "
                        f"token: {token}"
                    )

        ivrit_start = content.find("### א Ivrit Sheli")
        ivrit_end = content.find("### 💙 NovaFit", ivrit_start + 1)
        if ivrit_start < 0 or ivrit_end < 0:
            problems.append(f"{path.name} is missing the bounded Ivrit Sheli project section.")
        else:
            ivrit_section = content[ivrit_start:ivrit_end]
            for token in visible_ivrit_tokens:
                if token not in ivrit_section:
                    problems.append(
                        f"{path.name} Ivrit Sheli section is missing canonical fact token: {token}"
                    )
            if "Ivrit Sheli 2.1.0" in ivrit_section:
                problems.append(f"{path.name} still presents Ivrit Sheli 2.1.0 as current.")

        present_urls = set(HTTP_URL.findall(content))
        mailto = _text(links.get("email"), "profile.links.email")
        if mailto in content:
            present_urls.add(mailto)
        # The root opens in English. Each localized profile needs an explicit route.
        # Check exact Markdown destinations, including the first portfolio link.
        portfolio_key = f"portfolio_{locale}"
        portfolio = _text(links.get(portfolio_key), f"profile.links.{portfolio_key}")
        portfolio_root = _text(links.get("portfolio"), "profile.links.portfolio")
        portfolio_links = {url for url in present_urls if url.startswith(portfolio_root)}
        directory = _text(links.get(f"directory_{locale}"), f"profile.links.directory_{locale}")
        # Exact allowlist. The personal domain also serves the gallery links.
        # A wrong language, misspelled project or extra host path is a failure.
        project_paths = {
            "novamusiclab", "jetstream89", "novadaw", "casabatyam3d",
            "fullstack2026", "novafit",
            f"ivritsheli/{locale}", "leonida/es" if locale == "es" else "leonida",
        }
        expected_projects = {portfolio_root + path for path in project_paths}
        if portfolio_links != {portfolio, directory, *expected_projects}:
            problems.append(
                f"{path.name} must use its localized portfolio URL and directory: {portfolio} and {directory}"
            )
        for missing_url in sorted(stable_urls - present_urls):
            problems.append(f"{path.name} is missing canonical URL: {missing_url}")

        cv_field = locale_cv_fields.get(locale)
        if cv_field:
            cv_url = _text(links.get(cv_field), f"profile.links.{cv_field}")
            if cv_url not in present_urls:
                problems.append(f"{path.name} is missing its localized CV URL: {cv_url}")

        for navigation_target in ("./README.md", "./PROFILE_ES.md", "./PROFILE_HE.md"):
            if navigation_target == f"./{path.name}":
                continue
            if navigation_target not in content:
                problems.append(f"{path.name} is missing language navigation: {navigation_target}")

    return problems


def localized_project_facts_marker(data: Mapping[str, Any]) -> str:
    """Render the exact cross-language project facts that must not drift."""
    projects = data.get("projects")
    if not isinstance(projects, list):
        raise ValueError("profile.projects must be an array.")
    ivrit = next(
        (
            _mapping(project, "profile.projects[Ivrit Sheli]")
            for project in projects
            if isinstance(project, Mapping) and project.get("name") == "Ivrit Sheli"
        ),
        None,
    )
    novafit = next(
        (
            _mapping(project, "profile.projects[NovaFit]")
            for project in projects
            if isinstance(project, Mapping) and project.get("name") == "NovaFit"
        ),
        None,
    )
    nova = next(
        (
            _mapping(project, "profile.projects[Nova Music Lab]")
            for project in projects
            if isinstance(project, Mapping) and project.get("name") == "Nova Music Lab"
        ),
        None,
    )
    if nova is None or ivrit is None or novafit is None:
        raise ValueError(
            "Canonical localized facts require Nova Music Lab, Ivrit Sheli and NovaFit."
        )
    nova_sync = _mapping(nova.get("portfolio_sync"), "nova.portfolio_sync")
    evidence = _mapping(ivrit.get("release_evidence"), "ivrit.release_evidence")
    sync = _mapping(ivrit.get("portfolio_sync"), "ivrit.portfolio_sync")
    media = _mapping(ivrit.get("media"), "ivrit.media")
    novafit_sync = _mapping(novafit.get("portfolio_sync"), "novafit.portfolio_sync")
    facts = (
        f"profile={_text(data.get('profile_version'), 'profile.profile_version')}",
        f"nova={_text(nova_sync.get('version'), 'nova.version')}",
        f"nova_status={_text(nova_sync.get('status'), 'nova.status')}",
        f"nova_deployed={_text(nova_sync.get('deployed_on'), 'nova.deployed_on')}",
        f"nova_commit={_text(nova_sync.get('commit'), 'nova.commit')}",
        f"ivrit_source={_text(sync.get('source_version'), 'ivrit.source_version')}",
        f"ivrit_status={_text(sync.get('source_status'), 'ivrit.source_status')}",
        (
            "ivrit_published="
            f"{_text(sync.get('latest_published_release'), 'ivrit.latest_published_release')}"
        ),
        f"ivrit_backend={evidence.get('backend_tests')}",
        f"ivrit_frontend={evidence.get('frontend_tests')}",
        f"ivrit_total={evidence.get('total_tests')}",
        f"ivrit_demo={_text(sync.get('demo_status'), 'ivrit.demo_status')}",
        (
            "ivrit_google_signin="
            f"{str(sync.get('google_sign_in_verified_at_release')).lower()}"
        ),
        (
            "ivrit_github_session="
            f"{str(sync.get('github_successful_session_verified_at_release')).lower()}"
        ),
        f"ivrit_media={_text(media.get('version'), 'ivrit.media.version')}",
        (
            "ivrit_media_current="
            f"{str(media.get('current_release_visual_proof')).lower()}"
        ),
        (
            "ivrit_capture_commit="
            f"{_text(media.get('captured_runtime_commit'), 'ivrit.media.captured_runtime_commit')}"
        ),
        f"novafit={_text(novafit_sync.get('version'), 'novafit.version')}",
    )
    return f"<!-- canonical-project-facts: {'; '.join(facts)} -->"


def _mapping(value: Any, path: str) -> Mapping[str, Any]:
    """Return a JSON object for localized-profile consistency checks."""
    if not isinstance(value, Mapping):
        raise ValueError(f"{path} must be an object.")
    return value


def _text(value: Any, path: str) -> str:
    """Return required canonical text for localized-profile checks."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path} must be a non-empty string.")
    return value


def main() -> int:
    """Validate the generated profile and print a concise result.

    Returns:
        ``0`` when valid, otherwise ``1``.

    Raises:
        FileNotFoundError: If the selected README is absent.

    Example:
        >>> main()  # doctest: +SKIP
        0
    """
    args = build_parser().parse_args()
    problems = validate_profile(args.readme, args.max_lines, args.mode, args.max_words)
    if args.check_localized:
        problems.extend(validate_localized_profiles(args.profile_data))
    if problems:
        print("Profile validation failed:")
        for problem in problems:
            print(f"- {problem}")
        return 1
    content = args.readme.read_text(encoding="utf-8")
    line_count = len(content.splitlines())
    _print_success(
        f"Profile validation passed: {line_count} lines, {reading_words(content)} reading words"
    )
    return 0


def _print_success(message: str) -> None:
    """Print a Unicode success marker with an encoding-safe fallback."""
    decorated = f"{message} ✅"
    fallback = f"{message} [OK]"
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        decorated.encode(encoding)
    except (LookupError, UnicodeEncodeError):
        decorated = fallback.encode(encoding, errors="backslashreplace").decode(encoding)
    print(decorated)


if __name__ == "__main__":
    raise SystemExit(main())
