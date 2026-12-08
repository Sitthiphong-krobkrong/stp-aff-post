# Visual QA rules v0.1.1

Use a rule only when supported by visible evidence. Record the exact region, direct observation, plausible alternative, severity and confidence. For suspected physical anomalies, seek two independent cues or a clearly impossible relationship. Subjective preference alone is not a defect.

## Physical integrity (PHY)
- PHY-001 Relative scale: compare familiar objects at comparable depths and check floor/contact cues. Pixel size alone cannot establish real dimensions; a nearby foreground object can naturally appear large.
- PHY-002 Product proportions: check silhouette, ratios and structural geometry across angles while accounting for foreshortening and flexible materials.
- PHY-003 Perspective: check vanishing directions, lens distortion, foreshortening and camera distance; test a plausible camera position before attributing a shape difference to generation.
- PHY-004 Spatial coherence: verify plausible placement, depth and relationships between objects; assess a scene's physical layout independently of photorealistic texture.
- PHY-005 Gravity/support: inspect floating objects, balance, contact surfaces and load paths; require visible corroboration.
- PHY-006 Interaction: check grasp, fit, contact, functional relationships and plausible use; an AI scene is not evidence of actual testing.
- PHY-007 Anatomy: inspect visible limbs, joints, fingers, gait and natural posture; account for crop and pose.
- PHY-008 Occlusion: check overlap order, intersections and impossible boundaries; ordinary partial hiding is not a defect.

## Product fidelity (PRD)
- PRD-001 Identity: model and variant match the provided reference.
- PRD-002 Shape and construction: no invented or missing structural elements.
- PRD-003 Colors and materials: account for lighting, compare actual details.
- PRD-004 Logos and typography: inspect lettering, placement and distortion.
- PRD-005 Functional components: ports, buttons, closures and included parts must match evidence.
- PRD-006 Reference scope: list which views/details are verified and which are UNVERIFIED. A top-only view cannot verify the side, rear or sole; cross-frame consistency cannot replace source evidence.

## Visual authenticity (VIS)
- VIS-001 Lighting consistency; VIS-002 shadow integrity; VIS-003 reflection integrity.
- VIS-004 Texture authenticity; VIS-005 edge integrity; VIS-006 AI artifacts.

## Commercial quality (COM)
- COM-001 Product visual dominance relative to shot role: hero must be recognizable at a glance; wide/context images may include more environment but product must remain identifiable.
- COM-002 Composition: framing and crop must serve the intended detail; distinguish a usability problem from taste.
- COM-003 Background relevance: flag a prop only when it materially distracts, confuses the product/offer or hides useful detail. Lived-in context is allowed.
- COM-004 Appropriate cleanliness: judge against product category and intended context; ordinary wear is not automatically a defect.
- COM-005 Useful usage context: plausible setting and interaction without invented performance evidence.
- COM-006 Mobile readability and final composition: inspect small-size product recognition, text size/contrast, safe placement and whether an overlay covers the named feature. Compare raw with final and assign correction to the overlay stage where appropriate.
- COM-007 Misleading representation: distinguish possible implication from proven false claim. Flag unverified performance text or accessories suggesting a bundle for source review; do not infer a bundled offer from a prop alone.
- A single shoe can be an intentional detail shot; require a pair only when the shot purpose calls for it.

## Image-set consistency (SET)
- SET-001 Identity; SET-002 geometry; SET-003 scene anchors and camera continuity; SET-004 supporting objects; SET-005 human appearance and clothing.
- Compare stable landmarks and whether camera movement connects views before declaring a scene break. Scene variation is permitted for independent shots. If continuity intent is unknown, state the assumption and keep the finding conditional.

## Video readiness (VID)
- VID-001 Geometry stability; VID-002 motion plausibility; VID-003 object separation; VID-004 transition compatibility.
- Evaluate connected frames more strictly than independent clips. Distinguish predicted risks from confirmed defects.

## Severity
CRITICAL: confirmed wrong identity, material misrepresentation or clearly impossible geometry (reject). HIGH: significant evidenced accuracy/usability problem (revise). MEDIUM: visible correctable issue relevant to shot role. LOW: optional improvement; cannot alone block PASS. Confidence HIGH means direct evidence with alternatives excluded, MEDIUM allows plausible alternatives, LOW means insufficient evidence. A LOW-confidence suspicion is a verification request, not a confirmed defect.
