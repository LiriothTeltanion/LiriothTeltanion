# Illustration system — "Circuit"

The profile's section art shares one visual language, **Circuit**: a night-cobalt
printed circuit board with cyan signal, sharp engineered geometry and a waveform
for the musician behind the code. Tokens and motifs live in
`tools/profile/visual_system.py`; the art is composed by
`tools/profile/generate_section_art.py`. Never hand-edit a generated SVG.

## Direction

| Use | Avoid |
| --- | --- |
| PCB traces routed at 0, 45 and 90 degrees only, mitred corners | Freehand curves, bezier "neural" swooshes |
| Solder pads at the ends of a trace, vias where a trace changes layer | Floating dots with no connection |
| Chamfered panels (two 45-degree corners), radii of 4–6 px | Pill-shaped cards, large soft radii |
| Strokes of 2–2.5 px for structure, 1.25–1.6 px for background copper | Hairline-only drawings that vanish at mobile width |
| Cyan for live signal, cobalt for structure, one rare warm `dawn` destination | Rainbow gradients, pastel washes, purple-dominant panels |
| Waveform as a divider or inside a core component | Decorative equalisers with fake values |
| Constellation lines as a quiet secondary accent (3–4 stars) | Star fields competing with the content |
| The crystal lily as one tiny creative mark (the banner only) | Lilies as icons, bullets or status markers |
| Glow only on the signature, which the signature generator owns | Blur glows and halos around cards and portraits |

Evidence language, used by the roadmap and kept for future pieces: a **filled
solder pad** and a solid panel edge mean verified evidence; a **hollow pad** and a
dashed panel edge mean a planned goal. Never present a planned goal with a filled pad.

## Tokens

### Palette

Text roles are checked against every surface (`--contrast` prints the full table).
The lowest text pairing is `mist-400` on `night-800` at 5.85:1, above WCAG AA (4.5:1).

| Token | Hex | Role | vs GitHub dark `#0d1117` | vs GitHub light `#ffffff` |
| --- | --- | --- | --- | --- |
| night-950 | `#071024` | canvas base | 1.00:1 | 18.94:1 |
| night-900 | `#0a1734` | canvas gradient | 1.07:1 | 17.72:1 |
| night-850 | `#0d1c40` | panel surface | 1.13:1 | 16.70:1 |
| night-800 | `#13264f` | raised chip, tag | 1.28:1 | 14.81:1 |
| cobalt-600 | `#2a4fd6` | deep structure | 2.87:1 | 6.59:1 |
| cobalt-400 | `#5b7cff` | traces, canvas frame | 5.20:1 | 3.64:1 |
| cobalt-200 | `#b3c3ff` | cobalt text tint | 10.96:1 | 1.73:1 |
| cyan-400 | `#38e2ff` | primary signal | 12.16:1 | 1.56:1 |
| cyan-200 | `#a8f2ff` | cyan text tint | 15.15:1 | 1.25:1 |
| violet-500 | `#7a62f0` | subtle accent only | 4.36:1 | 4.35:1 |
| violet-300 | `#c3b3ff` | subtle accent only | 10.10:1 | 1.87:1 |
| dawn-300 | `#ffb4cb` | destination of a flow | 11.39:1 | 1.66:1 |
| lily-50 | `#f2f7ff` | primary text | 17.59:1 | 1.08:1 |
| mist-300 | `#b8c5e0` | secondary text | 10.91:1 | 1.74:1 |
| mist-400 | `#93a3c6` | captions | 7.48:1 | 2.53:1 |

Contrast notes:

- Every canvas is a dark card, so text is always measured against the night surfaces,
  never against GitHub's page.
- On GitHub dark the night base is almost the same luminance as the page (1.00:1). Each
  canvas therefore carries a 2 px `cobalt-400` frame (5.20:1 against `#0d1117`) so its edge
  stays visible. On GitHub light the dark card itself is the edge (18.94:1).

### Type

System fonts only, so nothing is fetched:
`'Segoe UI', 'Helvetica Neue', Arial, 'Noto Sans', 'Noto Sans Hebrew', sans-serif`
and `'Cascadia Code', Consolas, 'SFMono-Regular', Menlo, monospace`.
Mobile canvases are 720 px wide and display at about half size, so their scale is larger.

| Role | Desktop size / weight / tracking | Mobile |
| --- | --- | --- |
| display | 54 / 800 | 58 / 800 |
| title | 29 / 800 | 35 / 800 |
| lead | 22 / 700 | 32 / 700 |
| eyebrow | 13 / 800 / 3 px | 18 / 800 / 3 px |
| heading | 15 / 800 / 0.6 px | 25 / 800 / 1 px |
| body | 16 / 500 | 23 / 500 |
| small | 14 / 500 | 21 / 500 |
| caption | 12 / 800 / 1.6 px | 17 / 800 / 1.5 px |
| mono | 15 / 500 | 22 / 500 |

### Grid, radii, strokes

- Grid unit 8 px, outer margin 48 px, gutter 24 px; trace angles 0, 45 and 90 degrees.
- Radii: canvas 16 (mobile 20), card 6, chip 4; panel chamfer 12 (mobile 18).
- Strokes: background copper 1.25–1.6, trace 2, emphasis and frame 2–2.5, signature ink 4.

### Motion

Calm and meaningful: a signal travels along a trace, a waveform breathes, a few stars
twinkle. Only `opacity` and `stroke-dashoffset` animate; no element with an animated class
carries a placement `transform`.

| Token | Value |
| --- | --- |
| ease | `cubic-bezier(.45,0,.55,1)` |
| twinkle | 6 s |
| breathe | 8 s |
| flow | 16 s |
| orbit (signal pulse) | 24 s |
| shimmer | 10 s |
| maximum motion families per piece | 4 |

Every animated SVG ends its style block with
`@media (prefers-reduced-motion: reduce){*{animation:none !important}}`, and each frame
at rest is a complete composition. SMIL (`<animate>`, `<animateTransform>`, `<set>`) is not
allowed in generated art, because the reduced-motion media query cannot stop it.

## Motif library

| Motif | Function | Notes |
| --- | --- | --- |
| `route()` / `trace()` | PCB trace between two points | One 45-degree diagonal absorbs the short axis; `pulse=True` adds a travelling signal |
| `pad()` / `via()` | Solder pad, via | Filled pad = verified, hollow pad = planned |
| `panel()` | Chamfered card | `planned=True` gives a dashed edge |
| `ic_chip()` | IC package with pins and a pin-one mark | Used for "core" ideas (product engineering, the banner bus) |
| `horizon_grid()` | Scanline perspective horizon | Kept low and clipped to the canvas |
| `waveform()` | Deterministic bar waveform in one path | Divider or inside a core component |
| `constellation()` | Stars joined by thin lines | Secondary accent only |
| `crystal_lily()` | Faceted side-view lily | One tiny instance in the desktop banner |

## SVG rules (GitHub renders these through `<img>`)

- No `<script>`, `<foreignObject>`, event handlers, `@import` or external URLs. Raster art is
  embedded as a `data:` URI.
- `role="img"`, `aria-labelledby`, `<title>` and `<desc>` on every generated file. The visible
  copy and the README alt text must describe the same picture.
- Hebrew-only text needs `direction="rtl"`; mixed text keeps its natural direction.
- Byte budgets: 64 KiB for generated art, 96 KiB with an embedded portrait, 128 KiB for the
  retained library in `assets/visuals/`.

## Signature room

The KC star LT mark is owned by `tools/profile/generate_signature_assets.py` and
`assets/brand/`. The banners keep a placeholder that the signature generator fills under the
portrait (desktop `translate(94 196)`, mobile `translate(260 195)`). The footer keeps an empty
slot at x 1030, y 352, 300 × 100 for the same mark. Do not route traces through these areas.

Since 2.13.0 the banners carry the engraved v3b mark with its circuit-board underline
(`banner_signature` in the signature generator: desktop `translate(22 211) scale(.36)`, mobile
`translate(238.7 215.4) scale(.32)`), and the footer shows the same mark, static, in its slot.
The placements above are the v2 history.

## Regenerating and checking

```bash
python tools/profile/generate_section_art.py          # rewrite the generated SVGs
python tools/profile/generate_section_art.py --check  # fail if any output is stale
python tools/profile/generate_signature_assets.py --check
python tools/profile/visual_system.py --audit         # safety, motion and weight audit
python tools/profile/visual_system.py --contrast      # contrast table
python -m unittest tests.test_visual_system -v
```

The audit reports `FAIL` for generated art and `PENDING` for known debt in the retained
library (SMIL animation that still has to be converted). Only `FAIL` blocks.

Re-encoding an embedded raster without visible loss (used for `assets/visuals/about-me.svg`;
displayed at 274 px, so 360 px keeps it sharp on high-density screens):

```bash
ffmpeg -i portrait.png -vf "scale=360:360:flags=lanczos" -q:v 3 -pix_fmt yuvj420p portrait.jpg
```

## Status

- IMPLEMENTED (wave 1): banner ×4, engineering orbit ×3, learning roadmap ×2, NovaFit trust
  system ×2 and the contact footer are generated in the Circuit direction; `about-me.svg`
  shrank from 429,470 to 31,492 bytes and lost its SMIL.
- PENDING: the remaining `assets/visuals/` library (current focus, project ecosystem, tech
  stack, typing and others) still uses its older palette and SMIL animation; the world globe
  is produced by `generate_world_globe.py` and keeps its own style; the raster slots in
  `assets/illustrations/` are empty until reviewed art exists.
