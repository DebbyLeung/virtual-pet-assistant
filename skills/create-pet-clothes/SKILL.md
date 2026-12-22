# Create Pet Clothes

## Design first

- Confirm the pet base first. Clothes fit Angle A front standing and Angle B three-quarter standing only.
- Show a storyboard of the item on the pet and get the user to confirm before changing any Space.
- Name the part before drawing. Head items and body items are separate wardrobe slots, one item per part.
- Keep the pet face, fur colour and proportions locked. Clothes never redraw the pet.

## Make the complete item

- Make the complete perfect item first, for example a full Santa hat, a full scarf, a complete lace ribbon or a whole bag with strap.
- Never cut ear-shaped or paw-shaped notches out of an item. The occlusion layer overlaps it naturally.
- Drop a hidden part only when the user says so, for example no back of hat. Keep the visible front complete, including brim and pompom.
- Draw the item in the pet style, such as Japanese 2.5D watercolour with soft edges and gentle shading.
- Make one layer per angle on the shared pet canvas, 512 by 768 unless the Space already uses another size.
- Angle B items follow the three-quarter body. Narrow a bag or strap in perspective at the side hip. Keep a strap one clean straight diagonal of constant width.

## Split to layer

- Ship each item as a transparent alpha WebP layer. Checkerboard is a preview background only and is never baked in.
- Verify corner alpha is 0 and check alpha edges on a black and white checkerboard preview before applying.
- Cut no pet pixels into a clothes layer. Ears and paws come from the occlusion layer cut from the base pet own pixels.
- Resize the wardrobe thumbnail to about 200 px wide. The thumbnail shows the complete item as a product preview.
- Show real layer files when the user asks to check. Never show a generated lookalike as the real asset.

## Occlusion and fit

- Tag every item once in the accessory registry with a required occlusion tag.
- Tag `under-occlusion` when ears or paws paint over the item, such as a Santa hat, a scarf over the paws when the user asks for it, or a bag strap. The bag must never cover the paws.
- Tag `over-occlusion` when the item paints over ears or paws, such as a lace hair band, glasses or earrings.
- Derive stacking order, wardrobe listing and preload from the tag. A new item needs its two angle layers, one tagged registry entry and one server enum value.
- Tune size by percent and position by px or degrees. Keep the anchor seated on the head, neck or hip with no float or sink.
- Scale both angles together when the user gives a size, for example hat x0.8, and re-anchor at the seat line after scaling.
- Check both angles composited on the real base. Ears overlap under-occlusion head items, the band sits on top of ears for over-occlusion items, and paws overlap straps.

## Wardrobe behaviour

- Allow one item per part. Picking a new item auto-removes the old item in that part. Tapping the selected item again or choosing none removes it.
- Sync the outfit across home, wardrobe preview, poses and widget from one stored state.
- Keep the wardrobe layout even, head on one side and body on the other, with no floating emoji over the pet.
- Measure asset size after adding clothes. Report the new layer and thumbnail bytes and keep first-open image weight down.

## Repo workflow

- Create a new branch before editing code in a repo. Never edit main directly. Open a pull request for review.
- Keep personal data out of a public repo. Clothes layers, registry code and thumbnails ship, pet state and user data do not.
- Scan the export for personal strings and secret patterns before uploading, and verify branch listings after upload.
