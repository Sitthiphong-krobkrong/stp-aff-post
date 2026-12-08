# STP Picks Image Generation Skill v0.1.0

Use `stp-image-gen` to make a reference-grounded four-frame image plan and prompt drafts before calling `image_gen`. The skill prepares decisions; the repository's scripts still own files, schema, overlays, QA and publishing workflow. Read `SKILL.md` first; use references as needed.

## Offline examples
- `cases/case-001-xtep.md`: footwear, limited top-view source and image QA lessons.
- `cases/case-002-coffee-table.md`: furniture, two-tier construction and room continuity.

These cases contain proposed prompts, not generated outputs. Production mode remains listing-only for all four calls. Hero as a second scene reference is an untested A/B proposal and conflicts with current AGENTS/CLAUDE rules.

## Scope
Four separate square files with canonical names, no generated text, same package schema and QA/human approval gates. Do not use listing images as publishable assets. Do not edit or regenerate existing production assets through this skill without separate task authorization.

## Known repository conflicts (audit 2026-12-08)
- `scripts/image.py` says “No ... logos” although listing-visible genuine product logos must be preserved. Proposed future integration: distinguish real product marks from artificial branding.
- `AGENTS.md` and `CLAUDE.md` require “natural handheld shake” and “worn, cluttered” in every prompt; this skill's quality direction avoids deliberately adding shake, dirt and distracting clutter. Current production rule needs reconciliation before adopting the new wording.
- `templates/image_generation.md` says candidate date can be research start and its provenance example mentions two review previews; current AGENTS/README require target post date and only plain `combined-preview.png`. Treat current package rules as authoritative.
- `scripts/image.py` and `scripts/gen_images.py` produce generic prompts from name/category only; they do not read verified visual details, scene plan or safe zones. `image.py` also saves generic `gen-N` names and uses scraped date if used directly. Proposed future integration is opt-in plan input while preserving current resume and canonical outputs.
- Repo `MEMORY.md` says callouts are text-only while AGENTS/CLAUDE and `overlay.py` specify a white pill. This skill reserves space without deciding overlay style; align shared instructions separately.

No production file was modified to resolve these conflicts.
