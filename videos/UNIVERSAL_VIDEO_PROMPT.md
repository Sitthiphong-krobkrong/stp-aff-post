# STP Picks — Universal Video Prompt

- Version: 1.0
- Updated: 2026-12-06
- Status: Production Baseline / Pending Multi-category Validation
- Engine: Google Flow
- Input: 4 Reference Images
- Output: Cinematic Vertical Product Video

## 1. Purpose

ใช้ Master Prompt เดียวกันสำหรับสร้างวิดีโอสินค้า Affiliate หลากหลายประเภท โดยเปลี่ยนเพียงภาพอ้างอิง

## 2. Reference Image Order

1. Hero
2. Detail
3. Lifestyle
4. Context

## 3. Universal Master Prompt

Create a photorealistic cinematic product commercial using the four uploaded reference images as a sequential four-shot storyboard.

The final video must look like professionally filmed live-action product footage, not a slideshow of animated photographs.

Analyze the product, composition, environment, lighting, and context of each reference image. Automatically adapt the camera movement and cinematography to suit the product category.

SHOT 1 — HERO:
A smooth cinematic camera push-in or diagonal dolly movement that introduces the product and immediately captures attention.

SHOT 2 — DETAIL:
A controlled cinematic close-up tracking shot that highlights the product's distinctive design, materials, textures, and visible details.

SHOT 3 — LIFESTYLE:
A gentle cinematic pull-back or lateral camera movement that reveals the product within its original lifestyle environment.

SHOT 4 — CONTEXT:
A natural cinematic product presentation that emphasizes scale, appearance, and real-world context. If a hand or person is already present, allow subtle and realistic natural movement while preserving the original product appearance.

Use clean cinematic hard cuts between shots. Maintain continuous natural camera motion within each shot.

Create realistic optical depth of field, subtle natural parallax, authentic material reflections, natural shadows, and consistent lighting.

Automatically preserve the original visual atmosphere of the reference images.

Maintain strict product consistency across all shots. Preserve the exact product identity, geometry, proportions, colors, materials, textures, logos, labels, buttons, and visible details.

Preserve the original environment and surrounding objects.

Do not demonstrate product functionality unless it is explicitly visible in the reference images.

No slideshow.
No Ken Burns effect.
No crossfade transitions.
No image morphing.
No split screen or collage.
No product distortion.
No invented product features.
No unrelated objects or scenes.
No unnatural human movement.
No additional text.
No watermarks.
No dialogue or music.

Premium lifestyle product commercial.
Photorealistic live-action cinematography.
Natural and realistic camera motion.
Vertical 9:16.

video 10s - 15s only 

## 4. Generation Settings

| Parameter | Recommended Value |
|---|---|
| Reference Images | 4 |
| Prompt | Universal Master Prompt |
| Generation | Single Request |
| Aspect Ratio | 9:16 |
| Output Count | 1 |
| Style | Photorealistic Cinematic |
| Camera Motion | Natural |
| Transition | Hard Cut |
| Dialogue | None requested |
| Music | None requested |

Model, resolution, and duration depend on available Google Flow settings.

## 5. Prompt Design Principles

- Product Agnostic
- Environment Adaptive
- Dynamic Cinematography
- Strict Product Consistency
- Zero Product-specific Prompt Editing
- Platform Independent

## 6. Usage Instructions

1. Prepare four consistent product reference images.
2. Upload all four images in the original order.
3. Copy only the Universal Master Prompt section.
4. Configure supported generation settings.
5. Generate one video.
6. Validate the result before publishing.

## 7. Agent Instructions

- Do not hardcode product names.
- Do not change the master prompt for individual products by default.
- Do not invent product specifications.
- Do not insert unverified functional demonstrations.
- Do not bypass human quality approval.
- Do not automatically modify this baseline prompt.
- Experimental prompts must be versioned separately.

## 8. Validation Status

- NICRON B22 product-specific POC: Positive user feedback.
- Universal prompt across multiple categories: Pending validation.
- Exact product preservation: Not guaranteed.

## 9. Changelog

### v1.0 — 2026-12-06

- Initial universal prompt.
- Four-shot storyboard.
- Adaptive camera movements.
- Strict product consistency.
- Single-generation workflow.
