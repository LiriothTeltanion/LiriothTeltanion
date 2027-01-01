# Public asset manifest

This manifest records which visual files are part of the public profile, which
files are retained as review or provenance material, and which legacy captures
were intentionally removed. It is a maintenance policy, not a license to prune
files that are not currently linked.

## Public README assets

The following families are referenced by both `README.md` and
`README_EXPANDED.md`. Their relative filenames and letter case are public API.

| Profile surface | Public files |
| --- | --- |
| Identity banner | `profile-banner-animated.svg`, `profile-banner-static.svg`, `profile-banner-mobile-animated.svg`, `profile-banner-mobile-static.svg` |
| Personal signature (default since 2.13.0) | `brand/kc-lt-signature-v3b-animated.svg`, `brand/kc-lt-signature-v3b.svg`, `-on-dark` and `-on-light` variants |
| Personal signature (v2 handwritten, kept) | `brand/kc-lt-signature-animated.svg`, `brand/kc-lt-signature.svg` |
| Live websites screenshots (since 2.14.0) | `live-websites/2026-12-16/portfolio-en-light.jpg` and `christopher-en-light.jpg` in both README modes; `portfolio-es-dark.jpg` and `christopher-es-dark.jpg` in `PROFILE_ES.md`; `portfolio-he-light.jpg` and `christopher-en-light.jpg` in `PROFILE_HE.md` |
| Online portfolio banner (since 2.14.0) | `live-websites/portfolio-banner-animated.svg` with `live-websites/portfolio-banner-static.svg` as the reduced-motion fallback; links to the online portfolio in all four profiles |
| Work gallery (since 2.14.0) | `gallery/2026-12-17/`: four live-site captures from 2026-12-15 (`nova-music-lab`, `ivrit-sheli`, `novafit`, `jetstream89`, 720 px wide), the Crystal Signal 3D sculpture from the online portfolio on 2026-12-17 and Estudio Nova in visit mode from 2026-12-15 (960 px wide); used in all four profiles |
| Nova Music Lab live preview | `nova-music-live-preview.jpg`; on phones `nova-music-live-preview-mobile-en.webp` (live site, 2027-01-01, since 2.19.2) in the English and Hebrew profiles and `nova-music-live-preview-mobile.jpg` in `PROFILE_ES.md` |
| Nova Music Lab 1.6.0 release tour | `nova-music-product-tour.gif`, `nova-music-product-tour-static.jpg` |
| Ivrit Sheli archived 2.2.0 interface history | `ivrit-sheli-product-tour.gif`, `ivrit-sheli-2-dashboard.png`, `ivrit-sheli-2-mobile.png`, `ivrit-sheli-2-hebrew-rtl.png` |
| NovaFit evidence | `novafit-product-tour.gif`, `novafit-product-tour-static.png`, `analytics-training-atlas.png`, `theme-spectrum.png`, `novafit-trust-system-animated.svg`, `novafit-trust-system-mobile.svg` |
| Engineering and growth | `engineering-orbit-animated.svg`, `engineering-orbit-mobile.svg`, `engineering-orbit-mobile-static.svg`, `learning-roadmap-animated.svg`, `learning-roadmap-mobile.svg` |
| Global journey atlas | `world-globe-animated.svg`, `world-globe-static.svg`, `world-globe-mobile.svg`, `world-globe-mobile-static.svg` |

Before changing this table, regenerate the READMEs when appropriate and verify
the real references in both variants. The repository validator remains the
authoritative check for missing local assets.

## Generated and provenance assets

- `tools/profile/generate_world_globe.py` is the reproducible source for the
  four global journey atlas SVGs. It uses pinned Natural Earth public-domain
  data and writes both animated and reduced-motion variants. Its explicit
  coverage contract represents all 195 baseline sovereign states: 182 through
  the pinned Natural Earth polygon/tiny layers and 13 omitted microstate/island
  states through deterministic labeled centroid markers. Six clustered eastern-
  Caribbean markers use small callout offsets and leader lines so each remains
  individually visible while its true geographic anchor is preserved.
- `assets/projects/` retains project-card source and raster variants, including
  `ivrit-sheli-logo.svg`. They are useful provenance for future profile layouts
  even when the current README presents the projects directly.
- The four `portfolio-command-center-*.svg` files are retained layout
  provenance. They were removed from the recruiter-first README to bring the
  flagship project above the fold, not because the artwork became disposable.
- The four `nova-music-journey-*.svg` files are retained Profile 2.4 layout
  provenance. Profile 2.5 replaces their README slot with exact Nova Music Lab
  1.5.0 release media; the older diagrams are preserved rather than deleted.
- `assets/brand/` contains the master, animated, compact, light, monochrome and
  transparent PNG versions of the KC ✦ LT signature plus the optimized avatar
  cameo embedded by the four responsive banner variants. The same eight blue
  pen strokes remain canonical; one separate, larger four-point star sits lower
  in the gap between KC and LT with a brighter blue glow, giving the mark a
  handwritten `KC·LT` rhythm. The reveal runs once, reduced
  motion is static and the monochrome variant has no blur. The mark does not
  replace Kevin Cusnir or Lirioth Teltanion with an unreadable symbol.
- `assets/novafit-product-tour.gif` is the Profile 2.0 desktop motion proof for
  NovaFit 4.2.0. Since Profile 2.19.1 it also plays on phones, and
  `assets/novafit-product-tour-static.png` is the canonical reduced-motion
  fallback. Both must tell the same recruiter-facing story,
  use clearly labeled seeded demo profiles and deterministic synthetic records,
  and exclude real wellness history, runtime databases, secrets and private
  exports. Profile 2.4 reduces the GIF to five deliberate scenes over the same
  nine-second, 960 x 595 tour: 548,594 bytes instead of 3,914,571 bytes.
- `assets/ivrit-sheli-product-tour.gif` was introduced as the concise Profile
  2.1 motion proof and is rebuilt in Profile 2.4 from fresh live 2.2.0 desktop,
  390-pixel mobile and Hebrew RTL captures. The three matching PNGs provide
  inspectable static and reduced-motion fallbacks. The sanitized captures use
  Kevin's isolated account and show only his already-public name/avatar plus
  default recommendations; they exclude private learning history, provider tokens, runtime
  database records, secrets and personal exports. Keep the GIF aggressively
  optimized so the combined README visual payload remains below the verifier's
  8 MiB ceiling.
- `assets/motivation-center-animated.svg` and
  `assets/motivation-center-mobile.svg` remain reusable NovaFit visual-system
  provenance. Profile 2.0 replaces their README slot with the more complete
  product tour; they are preserved rather than deleted.
- `assets/visuals/` and the remaining unlinked root-level SVG/PNG files retain
  prior section artwork and source evidence. Unlinked does not mean obsolete.
  Audit references, provenance and visual value before proposing removal.

Generated output must remain deterministic, accessible and free of real private
records. Any personal-looking demonstration field must be visibly identified as
seeded public demo data. When a generator exists, update the generator before
mechanically rebuilding its output.

## Social preview sources and readiness

`assets/social/` contains editable 1280 × 640 SVG sources and matching PNGs for
the profile, Nova Music Lab, Ivrit Sheli, NovaFit, Christopher Rodríguez
Portfolio and Fullstack2026. They are tracked preparation assets; GitHub does
not use them until a matching, current PNG is uploaded manually in the target
repository settings.

The Ivrit SVG must reference `../projects/ivrit-sheli-logo.svg` and inline the
same canonical eight-stroke, luminous one-star compact KC ✦ LT signature used
by every other social card. A linked or independently redrawn signature is not
an acceptable substitute because it would bypass deterministic drift checks.

The exact repository-to-file mapping and publication order live in
`PUBLIC_METADATA.md`. Keep the SVG and PNG pairs together, preserve the verified
claims in their text and confirm dimensions before any upload.

The local Nova Music Lab social preview is pinned to the checksum-verified 1.6.0
release package captured and deployed on 2026-08-09.
The Ivrit pair remains 2.2/187-test historical art and must not be uploaded as a
current 2.4/213-test card until its editable source and raster are refreshed and
reviewed together.

## Retained preview archive

Every file under `preview/` is a tracked rendering proof or historical visual
snapshot. The archive is deliberately retained even when a file is not linked
from the current README.

- Never delete, rename, recompress or overwrite a preview during unrelated
  cleanup.
- `.nova-pack-backup/` is not part of this archive. It is an ignored local
  package-snapshot path and must not be committed.
- A future preview reduction requires an explicit task, a reference and
  historical-value audit, and Kevin's approval.

## Removed privacy-risk legacy captures

The following unreferenced NovaFit captures were removed from the tracked tree
because they displayed Kevin/Lirioth alongside wellness-style metrics and were
not required by the public profile:

- `assets/novafit-ultimate-gui.png`
- `assets/novafit-analytics-tour.gif`
- `assets/novafit-command-center.png`
- `assets/novafit-gui-definitive.png`
- `assets/motivation-center-ultimate.png`
- `assets/multi-profile-language-center.png`
- `assets/sport-data-coach-real.png`

Their filenames may remain in negative regression assertions that prevent them
from being reintroduced into generated profile content. Do not restore these
captures without a fresh privacy review and explicit approval.

Kevin confirmed on 2026-07-15 that the historical values in those captures were
synthetic demonstration data, not private wellness records. The files remain
removed from the current profile because they are obsolete and unreferenced,
but their presence in earlier Git history does not require a destructive
history rewrite.

## No-delete-without-audit policy

Before deleting any asset:

1. Search the full tracked tree, README generator, documentation, CSS/SVG
   references and tests for the exact filename and stem.
2. Distinguish public runtime use, generated output, provenance material and
   retained preview history.
3. Inspect the visual for identity, privacy and evidence value.
4. Record the intended removal in this manifest when it affects a public or
   deliberately retained asset family.
5. Run the profile validator, tests and `git diff --check`, then review every
   deletion in `git status --short`.

When evidence is ambiguous, preserve the file and request direction.
