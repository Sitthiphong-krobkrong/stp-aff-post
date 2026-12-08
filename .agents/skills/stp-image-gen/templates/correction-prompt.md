# Targeted correction prompt

Use only after inspecting the image and its source reference. Preserve successful product details and scene anchors. Correct only the failed generation aspect; an overlay-only problem belongs to `overlay.py`/composition review.

```text
Revise [filename] only. Confirmed issue: [direct visual observation, location, QA rule and confidence]. Preserve [verified product invariants], [successful camera/light/scene anchors], and [other successful details]. Change [one concrete geometry/scale/prop/camera/scene behavior] so [observable acceptance condition]. Keep plausible support, perspective, natural smartphone sharpness and the planned text-safe region. The exact-item listing reference remains the product source of truth. Do not add unseen features, invented markings, new props or promotional text.
```

If the defect is only a text callout hiding a feature, write: “No image regeneration; move/reduce the overlay and recheck the annotated asset.” If source evidence is insufficient, request the missing view instead of asking the model to guess.
