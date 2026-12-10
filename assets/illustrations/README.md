# Illustration slots

This folder reserves room for raster art (hero art and per-project covers) that will
be produced in a later, reviewed pass. Every slot in `manifest.json` is **empty** on
purpose: no image is referenced until real, approved art exists.

- Art direction and tokens: `docs/profile-maintenance/ILLUSTRATION_SYSTEM.md` ("Circuit").
- Each slot lists its purpose, size, format limit and a short brief.
- Filling a slot: add the file here, set `status` to `review`, record `source` (tool,
  prompt, date) and real `alt_text`, then set `status` to `approved` only after review.
- Images of Kevin may only be derived from the approved portrait in `assets/brand/`.
- Keep each file under 300 KiB; the profile verifier caps the total visual weight.

`tests/test_visual_system.py` checks that the manifest is valid and that an empty slot
never points at a file.
