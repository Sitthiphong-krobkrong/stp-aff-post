# STP Picks — AI Video Product Selection

- Version: 1.0
- Updated: 2026-12-06
- Status: Proposed Selection Framework
- Related Prompt: UNIVERSAL_VIDEO_PROMPT.md

## 1. Objective

คัดเลือกสินค้า Affiliate ที่เหมาะกับการสร้าง Cinematic Product Video จากภาพอ้างอิง 4 ภาพ

ลดความเสี่ยงที่สินค้าเพี้ยน ลดการ Generate ซ้ำ และเพิ่มประสิทธิภาพการใช้ Google Flow Credits

## 2. Selection Principles

Prioritize products that:

- Can be promoted through visual appearance.
- Have clearly identifiable product details.
- Have suitable reference images.
- Fit a natural lifestyle environment.
- Do not require functional demonstrations.
- Have low product distortion risk.
- Are suitable for the universal video prompt.

## 3. Product Suitability Tiers

### Tier S — Highly Suitable

| Category | Examples | Estimated Score |
|---|---|---:|
| Everyday Carry | Flashlights, wallets, keychains | 98 |
| Gadget & Desk Setup | Mouse, keyboard, cable, phone stand | 96 |
| Home Decor | Lamps, clocks, trays, organizers | 95 |
| Everyday Essentials | Bottles, tumblers, storage boxes | 94 |
| Hand Tools | Screwdrivers, wrenches, pliers | 92 |

Recommended as primary product categories.

### Tier A — Suitable with Additional Validation

| Category | Estimated Score | Risk |
|---|---:|---|
| Camping & Travel | 87 | Unverified functionality |
| Cosmetics & Perfume | 85 | Label distortion |
| Fashion | 82 | Shape and pattern distortion |
| Watches & Jewelry | 80 | Small detail distortion |

### Tier B — Limited Suitability

| Category | Limitation |
|---|---|
| Vacuum Cleaners | Requires performance demonstration |
| Blenders | Requires functional demonstration |
| Cleaning Products | Requires verified results |
| Adhesives | Requires strength testing |
| Exercise Equipment | Movement and mechanism risks |
| Weight-loss Products | Risk of misleading outcome claims |

Estimated baseline score for demonstration-dependent products: 45/100.

Use verified footage or specialized production methods when necessary.

All category scores are initial heuristic estimates, not measured production results or predicted sales performance.

## 4. Recommended Product Mix

| Category | Allocation |
|---|---:|
| Gadget & Desk Setup | 30% |
| Everyday Essentials | 25% |
| EDC & Hand Tools | 20% |
| Home Decor | 15% |
| Experimental Categories | 10% |

This allocation is an initial strategy and must be adjusted using actual performance data.

## 5. Video Suitability Score (VSS)

Score each product using five criteria.

| Criteria | Weight |
|---|---:|
| Visual Selling Potential | 25% |
| Reference Image Availability | 25% |
| Product Consistency Potential | 20% |
| Lifestyle Compatibility | 15% |
| Functional Demonstration Independence | 15% |
| Total | 100% |

Each criterion is scored from 0 to 100.

### Formula

VSS = (Visual × 0.25)
    + (Reference × 0.25)
    + (Consistency × 0.20)
    + (Lifestyle × 0.15)
    + (Independence × 0.15)

### Score Interpretation

| Score | Tier | Decision |
|---|---|---|
| 90–100 | S | Priority Candidate |
| 80–89 | A | Suitable with Validation |
| 60–79 | B | Manual Review |
| 0–59 | C | Skip Standard Video Workflow |

The thresholds and weights are proposed defaults pending real production validation.

## 6. Hard Rejection Criteria

Reject or hold a product regardless of score when:

- Product identity cannot be verified.
- Reference images are inconsistent.
- Commercial media usage rights cannot be verified.
- Product claims require unsupported evidence.
- AI-generated footage would misrepresent functionality.
- Affiliate eligibility cannot be verified.
- The product violates applicable platform policies.

## 7. Product Scout Requirements

The Product Scout Bot should:

1. Discover candidate products.
2. Verify product information.
3. Verify Affiliate eligibility.
4. Evaluate available reference images.
5. Calculate Video Suitability Score.
6. Identify product-specific risks.
7. Assign suitability tier.
8. Recommend content format.
9. Submit candidates for human approval.

Do not select products based on Video Suitability Score alone.

Commercial potential and video production suitability must be evaluated separately.

## 8. Product Evaluation Output

Recommended structured fields:

- product_id
- product_name
- product_category
- source_url
- affiliate_url
- affiliate_eligible
- commission_rate
- reference_image_count
- media_rights_status
- visual_selling_score
- reference_image_score
- product_consistency_score
- lifestyle_score
- demonstration_independence_score
- video_suitability_score
- suitability_tier
- risk_flags
- evidence
- recommended_content_format
- selection_status
- human_approval_status

Unknown information must remain null or unverified.

Do not fabricate sales, commission rates, specifications, or reviews.

## 9. Recommended Content Formats

| Condition | Format |
|---|---|
| High suitability | Photo Post + AI Cinematic Video |
| Medium suitability | Photo Post + Human-reviewed AI Video |
| Low suitability | Photo Post or verified product footage |
| Unverified product | Hold or reject |

## 10. Credit Optimization

- Prioritize high-suitability products.
- Validate reference images before video generation.
- Generate one output initially.
- Avoid unnecessary regeneration.
- Record actual credits consumed.
- Record successful and failed generations.

## 11. Performance Tracking

Track the following metrics:

### Production Metrics

- Total generations
- Approved videos
- Rejected videos
- Regeneration count
- Credits consumed
- First-pass approval rate
- Average credits per approved video

### Publishing Metrics

- Reach
- Video views
- Engagement
- Affiliate link clicks
- Orders
- Actual commission

### Evaluation Rules

Use production data to improve the suitability scoring framework.

Use publishing and affiliate data to improve commercial product selection.

Do not assume that visually suitable products will automatically generate higher sales.

## 12. Agent Rules

- Preserve existing product discovery logic.
- Add suitability scoring as a separate module.
- Do not invent missing evidence.
- Do not automatically publish content.
- Do not modify the universal prompt without approval.
- Do not bypass hard rejection criteria.
- Require human approval before publishing.

## 13. Validation Plan

- Test multiple product categories.
- Record generation costs.
- Record product consistency failures.
- Compare suitability scores against first-pass approval rates.
- Review category allocations using actual performance.
- Revise scoring weights only when sufficient evidence exists.

## 14. Changelog

### v1.0 — 2026-12-06

- Initial product suitability tiers.
- Initial category scores.
- Recommended product mix.
- Video Suitability Score framework.
- Product Scout integration requirements.
- Credit optimization policy.
