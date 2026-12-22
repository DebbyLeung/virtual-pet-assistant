# Create Own Pet

## Storyboard first

- Ask for or use the reference photo, species, name and style before generating anything.
- Generate one storyboard sheet first and get the user to confirm it before building or changing any Space.
- Keep the character to 2 angles only. Angle A is front-facing standing with paws on the belly. Angle B is three-quarter standing looking back at the viewer.
- Give each angle a fixed face when the user asks, for example Angle A normal and Angle B happy, and lock it after confirmation.
- Match the reference colours and markings exactly, such as fur colour, eye colour, nose, inner ears, belly and paw pads.
- Show the storyboard image itself and ask what to change. Do not claim a generated sheet is the real Space asset.

## Split into layers

- Never generate each accessory combination. The face drifts between generated variants.
- Lock one base image per angle on a shared canvas, 512 by 768 unless the Space already uses another size.
- Split every angle into transparent layers with a real alpha channel. Checkerboard is a preview background only and is never baked into a layer.
- Use this stack from bottom to top. Room background, base pet, body accessory, head accessory, occlusion layer, pose props.
- Cut the occlusion layer from the base pet own pixels. It repaints full ears and full fore arms or paws over accessories. Leave the chin out unless the user asks for it.
- Make each accessory as a complete perfect item first, for example a full Santa hat with no ear-shaped cutout. Let the occlusion layer overlap it naturally.
- Drop hidden parts only when the user says so, for example no back of hat. Keep the visible front complete.
- Export shipped layers as alpha WebP and verify corner alpha is 0 and alpha edges match the source on a checkerboard preview.
- Resize wardrobe thumbnails to about 200 px wide. Keep the room background near 780 px wide.
- Show real layer files when the user asks to check layers. Never show a generated lookalike as the real asset.

## Accessory registry

- Register each head and body accessory once with a required occlusion tag.
- Tag `under-occlusion` when ears or paws paint over the item, such as a Santa hat or a bag strap. The bag must never cover the paws.
- Tag `over-occlusion` when the item paints over ears or paws, such as a lace hair band, glasses or earrings.
- Derive stacking order, wardrobe listing and preload from the tag. A new accessory needs its two angle layers, one tagged registry entry and one server enum value.
- Allow one item per part. Picking a new item removes the old item in that part. Tapping the selected item again or choosing none removes it.
- Tune an accessory by item plus percent, px or degrees, and keep its anchor seated with no float or sink.
- Keep the pet name as one stored variable synced to title, nav, home, speech, chat, wardrobe and widget. Hardcode no name except as a default fallback.

## Build the pet Space

- Build or edit the Space only after the storyboard is confirmed.
- Keep the shell locked to one mobile screen on every tab. Only inner containers scroll.
- Sync outfit and name across home, wardrobe preview, poses and widget.
- Keep the pet language as the user set it. A Japanese pet speaks Japanese with kanji where possible, while event names, places and times stay exactly as the calendar gives them.
- State plainly what access the pet has. Own database, public weather or traffic APIs, and agent tasks on a button press are separate grants.
- Keep personal defaults out of a public version. Use sample placeholders for stations, stops and canteens, or a generic public feature such as a food input that opens a Google Maps search.
- Measure efficiency after building. Report built asset size, first-open image bytes and the largest assets. Images usually dominate, so fix image size before splitting code.

## Public export and branches

- Create a new branch before editing code in a repo. Never edit main directly. Open a pull request into main for review.
- Export a sanitized copy for a public repo. Include client and server source, migrations, config, layer assets and a README with setup and the layer system.
- Exclude databases, calendar events, reminders, chat, pet state, affection, sync state and usage figures.
- Scrub names, emails, phones, addresses, coordinates, account ids, secrets and absolute local paths. Replace personal defaults with marked sample placeholders.
- Scan the full export tree for personal strings and secret patterns and report file count, total size and scan result before uploading.
- Upload text through the GitHub connector and binary assets through the browser upload when the connector cannot carry binary files. Verify branch listings after each upload.
- Launch a public branch as a second test Space with sample data when the user wants to try it. Copy no personal data into the test Space.
