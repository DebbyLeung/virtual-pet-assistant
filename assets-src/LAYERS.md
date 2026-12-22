# Rabbit layer manifest — over/under occlusion tags

Source of truth in code: `client/src/layers.ts` (registry + stack builder).
This file is the human/agent-readable mirror for making new accessory art.
If they ever disagree, `layers.ts` wins — update this file in the same edit.

## The one rule

Every head/body accessory layer is tagged **once**, in the registry:

- `under-occlusion` — the occlusion layer (full ears + front arms/paws only, no chin) paints
  **over** the accessory. Hats (santa), bag straps (carrot).
  Art: paint the accessory complete, including parts passing behind
  ears/paws; occlusion covers them, so no gap can open. Parts the head
  itself hides (e.g. the back/inner rim of a hat) need not be kept.
- `over-occlusion` — the accessory paints **over** ears/paws.
  The lace hair band (on top of the ears), the scarf (over the front paws/arms, both
  angles, user 2026-12-22 — scarf art never reaches the ears), glasses, earrings, a pendant resting on the paws, anything worn in
  front of the fur. Art: paint it complete and final; nothing covers it.

Z-order is derived from slot + tag, never hand-assigned:

```
base 0 · pose-under 10 · body-under 20 · head-under 30 · occlusion 40
       · body-over 50 · head-over 60 · pose-over 70 · prop 80
```

So a new accessory needs no stacking identification: pick the tag,
register it, and render order + closet listing follow automatically.
TypeScript requires the tag — an untagged accessory does not compile.

## Current layers (all transparent alpha WebP, 512x768, background alpha = 0; quality 90 / alpha_quality 100, converted from transparent PNG 2026-12-22 efficiency refactor — alpha/stacking verified unchanged, checkerboard preview-only)

| File | Slot | Occlusion tag | What covers what |
|---|---|---|---|
| `layers/base-a.webp` | base (Angle A front, main) | — | locked face/body |
| `layers/base-b.webp` | base (Angle B three-quarter, pet/reminder) | — | locked face/body |
| `layers/head-a-santa.webp` / `head-b-santa.webp` | head 聖誕帽 | under-occlusion | perfect hat (full cone/front brim band/pompom, no ear cutout, back/inner rim dropped — `process-santa-complete.py`), scaled 0.8x 2026-12-22 (widths A 340->272, B 330->264, re-anchored at the brim seat so the brim stays on the forehead; bbox A 283x146, B 273x143); full ears overlap the cone/brim. Real composite: `exports/santa-hat-x08-ab.png` |
| `layers/head-a-lace.webp` / `head-b-lace.webp` | head レースリボン | over-occlusion | complete pink/white lace band + bow, no ear cutout (2026-12-22 sheet `lace-sheet-2026-12-22.webp`, A top / B bottom; regenerate `process-lace-new.py`, also rewrites the `acc-lace.webp` thumb (200px)); band/bow paint ON TOP of the ears (user 2026-12-22: hair band should be on top of ear), ears under the band. Angle A confirmed correct 2026-12-22 then scaled to 0.8× about its centre (`process-lace-a-scale.py`, centred on head, still over ears; closet thumb scaled too); Angle B refit same day (`process-lace-b-refit.py`, TPS warp of the same lace pixels), then user-approved review fix: scaled 0.8× about the crown point (250,135) — same 0.8× as A, so the bow matches A's size and the left band thins — and shifted 8px left so the far (left) end tucks into the head edge (lace left edge within ~4px of the base silhouette at y150–180, no floating over the cheek): band arc follows the three-quarter crown over both ear bases, bow turned at the near-ear base (right loop raised toward the flopped ear), tail drapes the right cheek instead of floating. B bbox 226×130 (was 283×163); A bbox 240×126. Real composite: `exports/lace-real-layer-ab.png` Head slot is exclusive: santa XOR lace — santa stays under-occlusion (ears over hat) |
| `layers/body-a-scarf.webp` / `body-b-scarf.webp` | body 頸巾 | over-occlusion | scarf sits over the chin (no chin occlusion) and paints OVER the front paws/arms both angles (user 2026-12-22 "scarf over paws"); carrot strap stays under-occlusion |
| `layers/body-a-carrot.webp` / `body-b-carrot.webp` | body 人参バッグ | under-occlusion | bag+strap pixels from the confirmed 2026-12-22 sheet (`<source-image>`), warped per angle 2026-12-22 after "not in correct angle" (whole-item placement showed a floating strap loop on A and a flat frontal bag on B): A = bag flat/frontal beside the left hip; B = bag turned with the three-quarter body at the near side hip (perspective-narrowed ×0.74, top edge foreshortened, rotated −10° to the hip curve); strap both angles = one clean STRAIGHT diagonal shoulder→hip, constant 16px width (user 2026-12-22 "bag need straighter stripe": belly curve/horizontal run and B taper removed), clipped at the shoulder silhouette. Regenerate: `process-carrot-angle.py` (reuses `process-carrot-sheet.py` extraction; no regeneration). Full front arms/paws over bag strap （袋唔遮手）; real composite test: `exports/carrot-lace-real-layer-test.png` (base + carrot + occl + lace-over-ears, A/B) |
| `layers/occl-a.webp` / `occl-b.webp` | occlusion | occlusion | **the real ears/arms layer**: FULL regions cut from the base rabbit's own pixels, repainted over accessories (z 40) — both ears whole base-to-tip, full front paws/arms over the carrot strap (scarf is over-occlusion, paints over paws), and NO chin region (user 2026-12-22 "no need 下巴": scarf sits over chin naturally). Expanded 2026-12-22 from ear-tip/paw-tip-only, which left ear bases and arm edges uncovered. Regenerate: `assets-src/process-occl-full.py --write` (also exports checkerboard preview to `exports/occl-ears-paws-checkerboard-preview.png`) |
| `layers/prop-paws-b.webp` | pose-under (pet) | — | belly/paws under body accessories |
| `layers/prop-pawtips-b.webp` | pose-over (pet) | — | paw tips over body accessories |
| `layers/prop-hand-b.webp` | prop (pet) | — | petting hand, top |
| `layers/prop-calendar.webp` | prop (reminder) | — | calendar + holding paws, top |
| `acc-santa.webp` / `acc-lace.webp` / `acc-scarf.webp` / `acc-carrot.webp` | closet thumbnail | same as item | preview only, not in stack |

Rendered layers also carry `data-layer-id`, `data-layer-slot` and
`data-occlusion` attributes in the DOM, so the live stack can be
inspected without reading code.

## Adding a new accessory

1. Art: one transparent layer per angle on the shared 512x768 canvas,
   named `head-a-<id>.webp` + `head-b-<id>.webp` (or `body-…`), plus a
   closet thumbnail `acc-<id>.webp` (~200px wide). Ship alpha WebP
   (quality 90, alpha_quality 100). Checkerboard is a preview
   background only — never bake it in; background alpha must be 0.
   Follow the art rule for its tag above; bake contact shadow into the
   accessory layer, clipped to the base silhouette. Do not draw ears
   or paws into an under-occlusion accessory — occlusion supplies them.
2. Code: add `<id>` to `HeadItem`/`BodyItem` in `client/src/layers.ts`
   and one entry in `HEAD_ACCESSORIES`/`BODY_ACCESSORIES` with its
   `occlusion` tag, `occlusionNote`, name, thumbnail and per-angle art.
   Stack, closet list and preload update automatically; do not edit
   `RabbitArt` or any ordering code.
3. Persistence: add `<id>` to the enums in `server/src/schema.ts` and
   `setAccessory` in `server/src/actions.ts` (+ migration if the DB
   enum is extended), and to the reply-name map there.
4. Verify: composite the new item on both angles (with/without the
   other slot filled) over room + dark + light backgrounds; check the
   tag reads correctly at every ear/paw crossing, face unchanged.
