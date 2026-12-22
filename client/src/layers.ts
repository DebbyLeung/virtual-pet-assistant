/**
 * Tagged rabbit layer system — the single registry for every layer.
 *
 * Every head/body accessory layer carries an explicit occlusion tag, so a
 * new accessory never needs its stacking re-identified by hand: declare
 * the tag once in HEAD_ACCESSORIES / BODY_ACCESSORIES below and
 * `rabbitLayerStack` derives the z-order from it. TypeScript requires
 * the tag, so a new entry cannot compile without one.
 *
 * Occlusion tags (relative to the angle's occlusion layer — the real
 * ears/arms layer, `occl-a.webp` / `occl-b.webp`: FULL regions cut
 * from the base rabbit's own pixels and repainted over accessories at
 * z 40 — both ears whole base-to-tip and full front paws/arms only,
 * NO chin region (user 2026-12-22: "no need 下巴" — a scarf sits over
 * the chin naturally; expanded same day from ear-tip/paw-tip-only
 * coverage, which let hat brim, lace ends and strap paint over ear
 * bases/arm edges; regenerate with `assets-src/process-occl-full.py`):
 *   "under-occlusion"  ears/paws paint OVER the accessory.
 *                      Hats (santa), bag straps (carrot).
 *                      Art rule: paint the accessory complete, including
 *                      the parts that pass behind ears/paws — the
 *                      occlusion layer covers them, so no gap can open.
 *   "over-occlusion"   the accessory paints OVER ears/paws.
 *                      The lace hair band (on top of the ears), the
 *                      scarf (over the front paws/arms, both angles —
 *                      user 2026-12-22; scarf art never reaches the
 *                      ears), glasses,
 *                      earrings, a pendant resting on the paws,
 *                      anything worn in front of the fur.
 *                      Art rule: paint the accessory complete and final;
 *                      nothing will cover it.
 *
 * Adding a new accessory (no stack/RabbitArt edits needed):
 *   1. Export one transparent layer per angle on the shared 512x768
 *      canvas: `assets/layers/head-a-<id>.webp` + `head-b-<id>.webp`
 *      (or `body-a-<id>.webp` + `body-b-<id>.webp`), plus a closet
 *      thumbnail `assets/acc-<id>.webp` (~200px wide). Shipped layers
 *      are alpha WebP (quality 90, alpha_quality 100; converted from
 *      transparent PNG in the 2026-12-22 efficiency refactor — alpha
 *      channel and stacking verified unchanged). Checkerboard is
 *      preview-only; background alpha must be 0.
 *   2. Add `<id>` to HeadItem / BodyItem and one registry entry below
 *      with its occlusion tag, name and thumbnail. The closet list and
 *      the render stack pick it up from the registry automatically.
 *   3. Persisting it also needs the id added to the server enums
 *      (`server/src/schema.ts` + `setAccessory` in `server/src/actions.ts`)
 *      and a migration if the DB enum is extended.
 *
 * Z bands (derived, never hand-assigned per accessory):
 *   base 0 · pose-under 10 · body-under 20 · head-under 30 ·
 *   occlusion 40 · body-over 50 · head-over 60 · pose-over 70 · prop 80
 * Within a band body stays below head, matching the original stack:
 * base -> pose-under -> body -> head -> occlusion -> pose-over -> prop.
 * Full manifest + art rules: `assets-src/LAYERS.md`.
 */
import baseA from "./assets/layers/base-a.webp";
import baseB from "./assets/layers/base-b.webp";
import headALace from "./assets/layers/head-a-lace.webp";
import headASanta from "./assets/layers/head-a-santa.webp";
import headBLace from "./assets/layers/head-b-lace.webp";
import headBSanta from "./assets/layers/head-b-santa.webp";
import bodyAScarf from "./assets/layers/body-a-scarf.webp";
import bodyACarrot from "./assets/layers/body-a-carrot.webp";
import bodyBScarf from "./assets/layers/body-b-scarf.webp";
import bodyBCarrot from "./assets/layers/body-b-carrot.webp";
import occlA from "./assets/layers/occl-a.webp";
import occlB from "./assets/layers/occl-b.webp";
import propHandB from "./assets/layers/prop-hand-b.webp";
import propPawsB from "./assets/layers/prop-paws-b.webp";
import propPawtipsB from "./assets/layers/prop-pawtips-b.webp";
import propCalendar from "./assets/layers/prop-calendar.webp";
import accSanta from "./assets/acc-santa.webp";
import accLace from "./assets/acc-lace.webp";
import accScarf from "./assets/acc-scarf.webp";
import accCarrot from "./assets/acc-carrot.webp";

export type RabbitMood = "main" | "pet" | "reminder";
export type RabbitAngle = "a" | "b";
export type HeadItem = "santa" | "lace";
export type BodyItem = "scarf" | "carrot";
export interface Equipped { head: HeadItem | null; body: BodyItem | null }
export const DEFAULT_EQUIPPED: Equipped = { head: "santa", body: "scarf" };

/** How an accessory layer sits against the occlusion layer. Required. */
export type OcclusionTag = "under-occlusion" | "over-occlusion";
export type LayerSlot =
  | "base" | "head" | "body" | "occlusion" | "pose-under" | "pose-over" | "prop";

export interface TaggedLayer {
  /** Stable layer id, e.g. "head-a-santa" (matches the layer file name). */
  id: string;
  slot: LayerSlot;
  /** Accessory layers carry their tag; the occlusion layer itself is
   *  "occlusion"; base/pose/prop layers are fixed bands ("none"). */
  occlusion: OcclusionTag | "occlusion" | "none";
  src: string;
  z: number;
}

const Z = {
  base: 0,
  poseUnder: 10,
  bodyUnder: 20,
  headUnder: 30,
  occlusion: 40,
  bodyOver: 50,
  headOver: 60,
  poseOver: 70,
  prop: 80,
} as const;

/** Z is derived from slot + occlusion tag only — never set per accessory. */
function layerZ(slot: LayerSlot, occlusion: TaggedLayer["occlusion"]): number {
  switch (slot) {
    case "base": return Z.base;
    case "pose-under": return Z.poseUnder;
    case "body": return occlusion === "over-occlusion" ? Z.bodyOver : Z.bodyUnder;
    case "head": return occlusion === "over-occlusion" ? Z.headOver : Z.headUnder;
    case "occlusion": return Z.occlusion;
    case "pose-over": return Z.poseOver;
    case "prop": return Z.prop;
  }
}

function tagged(
  id: string,
  slot: LayerSlot,
  occlusion: TaggedLayer["occlusion"],
  src: string,
): TaggedLayer {
  return { id, slot, occlusion, src, z: layerZ(slot, occlusion) };
}

export interface AccessoryDef<Id extends string> {
  id: Id;
  slot: "head" | "body";
  /** Over/under the occlusion layer — the one decision a new accessory
   *  must make; everything else (z-order, closet listing) is derived. */
  occlusion: OcclusionTag;
  /** Why this tag, in terms of what covers what. */
  occlusionNote: string;
  name: string;
  sub: string;
  /** Closet thumbnail (transparent WebP, ~200px). */
  thumb: string;
  /** One layer per angle, shared 512x768 canvas. */
  art: Record<RabbitAngle, string>;
}

export const HEAD_ACCESSORIES: Record<HeadItem, AccessoryDef<HeadItem>> = {
  santa: {
    id: "santa", slot: "head", occlusion: "under-occlusion",
    occlusionNote: "perfect hat, no ear cutout, back/inner rim dropped; full ears overlap the cone/brim",
    name: "聖誕帽", sub: "サンタ帽", thumb: accSanta,
    art: { a: headASanta, b: headBSanta },
  },
  lace: {
    id: "lace", slot: "head", occlusion: "over-occlusion",
    occlusionNote: "complete lace band + bow, no ear cutout (2026-12-22 sheet, process-lace-new.py); band/bow paint ON TOP of the ears (user 2026-12-22: hair band should be on top of ear) — ears under the band; Angle A confirmed correct, scaled 0.8× centred (process-lace-a-scale.py); Angle B refit to the three-quarter skull then scaled 0.8× about the crown (250,135) + 8px left (process-lace-b-refit.py, user-approved 2026-12-22 review fix): bow matches A's 0.8× size, left end tucked into the head edge (no floating over the cheek), band over both ear bases, bow turned at near-ear base, tail on cheek; head slot exclusive — santa XOR lace, never both",
    name: "レースリボン", sub: "ヘッドドレス", thumb: accLace,
    art: { a: headALace, b: headBLace },
  },
};

export const BODY_ACCESSORIES: Record<BodyItem, AccessoryDef<BodyItem>> = {
  scarf: {
    id: "scarf", slot: "body", occlusion: "over-occlusion",
    occlusionNote: "scarf sits over the chin (no chin occlusion) and paints OVER the front paws/arms both angles (user 2026-12-22: scarf over paws); carrot strap stays under-occlusion (paws over strap)",
    name: "頸巾", sub: "マフラー", thumb: accScarf,
    art: { a: bodyAScarf, b: bodyBScarf },
  },
  carrot: {
    id: "carrot", slot: "body", occlusion: "under-occlusion",
    occlusionNote: "bag+strap pixels from confirmed 2026-12-22 sheet, warped per angle (process-carrot-angle.py): A flat bag beside left hip; B bag perspective-narrowed/rotated at side hip; strap one clean straight diagonal shoulder-to-hip, constant width, both angles (user 2026-12-22: straighter stripe — no belly curve/taper); full front arms/paws paint over the strap (袋唔遮手)",
    name: "人参バッグ", sub: "にんじんバッグ", thumb: accCarrot,
    art: { a: bodyACarrot, b: bodyBCarrot },
  },
};

/** Closet sections derive from the registry — a new accessory listed
 *  above appears in the 衣櫃 automatically, in registry order. */
export const ACCESSORY_CATALOG: {
  head: AccessoryDef<HeadItem>[];
  body: AccessoryDef<BodyItem>[];
} = {
  head: Object.values(HEAD_ACCESSORIES),
  body: Object.values(BODY_ACCESSORIES),
};

/** Locked base rabbit + occlusion layer per angle. Face never drifts:
 *  only accessory/prop layers swap. Angle A front (main), Angle B true
 *  three-quarter (pet/reminder). All layers are real transparent alpha WebP
 *  (alpha background = 0) on a shared 512x768 canvas. */
export const ANGLE_BASE: Record<RabbitAngle, string> = { a: baseA, b: baseB };
export const ANGLE_OCCLUSION: Record<RabbitAngle, string> = { a: occlA, b: occlB };

export const MOOD_ANGLE: Record<RabbitMood, RabbitAngle> = {
  main: "a", pet: "b", reminder: "b",
};

/** Pose layers, also tagged: belly/paws under body accessories (pet),
 *  paw tips over them (pet), then the pose prop on top of everything. */
const MOOD_LAYERS: Record<RabbitMood, TaggedLayer[]> = {
  main: [],
  pet: [
    tagged("prop-paws-b", "pose-under", "none", propPawsB),
    tagged("prop-pawtips-b", "pose-over", "none", propPawtipsB),
    tagged("prop-hand-b", "prop", "none", propHandB),
  ],
  reminder: [
    tagged("prop-calendar", "prop", "none", propCalendar),
  ],
};

/**
 * The full render stack for a mood + outfit, bottom -> top, sorted by
 * the z derived from each layer's slot + occlusion tag. This is the
 * only place stacking is decided; callers just render the list.
 */
export function rabbitLayerStack(mood: RabbitMood, equipped: Equipped): TaggedLayer[] {
  const angle = MOOD_ANGLE[mood];
  const layers: TaggedLayer[] = [
    tagged(`base-${angle}`, "base", "none", ANGLE_BASE[angle]),
    ...MOOD_LAYERS[mood],
    tagged(`occl-${angle}`, "occlusion", "occlusion", ANGLE_OCCLUSION[angle]),
  ];
  if (equipped.body) {
    const def = BODY_ACCESSORIES[equipped.body];
    layers.push(tagged(`body-${angle}-${def.id}`, "body", def.occlusion, def.art[angle]));
  }
  if (equipped.head) {
    const def = HEAD_ACCESSORIES[equipped.head];
    layers.push(tagged(`head-${angle}-${def.id}`, "head", def.occlusion, def.art[angle]));
  }
  return layers.sort((x, y) => x.z - y.z);
}

/** Every layer src for an angle (closet preload): base, occlusion, and
 *  each registered accessory's art for that angle. */
export function angleLayerSrcs(angle: RabbitAngle): string[] {
  return [
    ANGLE_BASE[angle],
    ANGLE_OCCLUSION[angle],
    ...ACCESSORY_CATALOG.head.map((d) => d.art[angle]),
    ...ACCESSORY_CATALOG.body.map((d) => d.art[angle]),
  ];
}
