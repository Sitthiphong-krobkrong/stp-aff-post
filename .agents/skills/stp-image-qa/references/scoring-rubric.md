# Scoring rubric v0.1.1

| Category | Weight | Level |
|---|---:|---|
| Physical Plausibility (PHY) | 30 | each image |
| Product Fidelity (PRD) | 25 | each image |
| Photographic Authenticity (VIS) | 15 | each image |
| Commercial Quality (COM) | 15 | each image, using final asset when available |
| Cross-image Consistency (SET) | 10 | set only |
| Video Readiness (VID) | 5 | set only, if video intended |

For every category, list checked criteria, visible evidence and a 0–100 score. Use **UNVERIFIED** if necessary evidence is missing and **N/A** only if truly irrelevant. Describe visible partial evidence without assigning an unsupported complete category score. Never score missing evidence as 100 or zero by default. Keep weights fixed; do not transfer missing weight to another category.

**Individual image:** applicable categories are PHY, PRD, VIS, COM (normally 85 total weight). **Weighted score** = `sum(weight × score) / sum(evaluated weights)`. **Coverage** = `sum(evaluated applicable weights) / sum(all applicable weights) × 100%`. N/A leaves both sums; UNVERIFIED stays in the coverage denominator but leaves the score numerator and denominator. Show both sums, then round the result to one decimal using decimal half-up rounding. If nothing is evaluated, give no score.

**Set:** use the arithmetic mean of evaluated image scores in each image category, recording the evaluated count. Add SET and applicable VID scores. Set weighted score uses the same weighted formula. Set coverage numerator is `sum[category weight × (evaluated image count / intended image count)] + evaluated SET/VID weights`; denominator is all applicable weights. This prevents a partially verified category from appearing fully covered. Show set arithmetic and counts. Never use the set mean to hide an individual blocker.

Score bands describe evaluated quality, not certainty: 90–100 strong, 75–89 usable with revision, 60–74 significant issues, 0–59 poor. Scores are subjective estimates, not calibrated measurements. Record overall HIGH/MEDIUM/LOW confidence for the material verdict and per-finding confidence. Low coverage cannot imply verification merely because the evaluated score is high.

## Verdict precedence
1. **REJECT** for confirmed CRITICAL defects regardless of score, or evaluated score below 75 with adequate coverage and specific observed reasons. Do not reject because one foreground object looks large or because coverage is low.
2. **NEED_REVISION** for a material correctable visual defect, unresolved HIGH issue, or score from 75 to below 90 with evidenced reasons. State whether correction belongs in generation or composition.
3. **NEED_REFERENCE** when no visual revision is established but product evidence required for the intended claim/view is missing.
4. **PASS** only at score at least 90, no unresolved HIGH/CRITICAL or material MEDIUM issue, and sufficient evidence for the assessed visual criteria.
5. **INSUFFICIENT_EVIDENCE** if visual evidence is too limited for a verdict and no observed defect justifies NEED_REVISION/REJECT.

A set cannot PASS unless every intended image passes and SET passes. Product Verification remains a separate VERIFIED/PARTIAL/UNVERIFIED/MISMATCH status. Structural QA is separately PASS/FAIL/BLOCKED/NOT_EXECUTED. `PROTECTED_SOURCE` means BLOCKED/NOT_EXECUTED, never PASS or visual failure. Publishing Readiness is BLOCKED until Visual QA, Product Verification, Structural QA, applicable commercial checks/rights and human approval are satisfied.
