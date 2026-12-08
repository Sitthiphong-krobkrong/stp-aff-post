# Per-frame generation prompt

Attach the verified listing reference for the exact item. Fill only details supported by the source. Repeat the same scene facts in all four calls; vary camera and shot intent. No generated callout text.

```text
Create one square 1:1 Authentic Commercial UGC smartphone photo for [canonical filename], role [shot intent].
Product truth: use the attached exact-item listing reference. Preserve [verified shape, construction, colors, materials, genuine visible logos/markings]. [List critical visible details and variant.] Do not invent or change unseen features; [state unsupported views/components to avoid]. Ignore the listing's background, marketing graphics, camera angle and layout.
Shared new scene: [same room landmarks, floor, wall, light direction, palette, recurring props]. Clean, believable, lived-in home with only relevant props.
This frame: [product position and orientation], camera at [height, side, approximate distance], [verified detail to show]. Keep product or intended detail immediately recognizable, with plausible scale, contact, perspective and shadows. [If human: natural, plausible interaction.]
Composition: natural, competent smartphone framing and sharp useful detail. Reserve [specific quiet region] for a later text overlay without hiding the product; do not render text there.
Avoid studio/ad staging, irrelevant props, artificial clutter, dirt, deliberate blur or shake, impossible geometry, extra components, fake branding, watermarks and promotional text. Preserve genuine product marks visible in the reference.
```

If current repository mandatory wording conflicts with the user's requested quality direction, document the conflict and obtain a rule change before production generation; a prompt draft must not silently claim to supersede higher-priority instructions.
