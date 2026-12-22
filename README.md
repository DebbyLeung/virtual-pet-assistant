# Virtual Pet Assistant

A Japanese-style virtual pet rabbit assistant: she lives in a cozy room
scene, speaks Japanese (kanji where possible), reminds you about your
calendar events and your own reminders, and has a wardrobe （衣櫃） of
detachable accessories. Home-screen widget included.

Tabs: 家 (home room + speech bubble + weather/traffic/lunch shortcuts +
token-usage panel) · 暦 (calendar, next 7 days) · pet tab （撫でる，
affection/level, rename, chat) · お知らせ (user reminders) · 衣櫃
(wardrobe).

## What this export is

Sanitized public source export: client + server source, database schema
migrations, config, and all rabbit/accessory/occlusion/room artwork.
**No user data ships with it** — no calendar events, reminders, chat,
pet name/state, affection, sync state, or token-usage figures. A fresh
install starts with the sample pet "Mochi", 0 affection, and empty
calendar/reminders/chat/usage.

Personal defaults from the original install were replaced with clearly
marked `SAMPLE` placeholders (see Configuration).

## Runtime / setup

This is a Muse TypeScript Space: a React
client (`client/`), typed server actions (`server/src/actions.ts`),
Drizzle/SQLite schema (`server/src/schema.ts`, `drizzle/*.sql`), and a
widget target (`client/src/Widget.tsx`). It depends on the Muse
Space SDK (`@hatch/space-sdk`, referenced in `package.json` as
`file:./vendor/space-sdk.tgz` — that tarball is **not** included; you
need a Muse host/SDK to build and run it as-is).

With the SDK in place:

```sh
bun install
bun run typecheck
bun run build        # server actions + client bundle
```

`space.json` describes the Space (name, entry, targets). Migrations in
`drizzle/` create the schema and seed only the sample pet row.

## Configuration (placeholders to replace)

Search the code for `SAMPLE` / `YOUR_`:

- **Traffic** (`server/src/actions.ts`, `trafficShortcut`/`kmbLine`):
  sample MTR line/station codes (`XXX`/`YYY`), sample KMB stop id
  (`YOUR_KMB_STOP_ID`) and routes (`00`/`01`), and a small sample
  station-name map. Put in your own stations/stop. Data sources are
  public: MTR schedule API (`rt.data.gov.hk`) and KMB ETA API
  (`data.etabus.gov.hk`).
- **Lunch** (local-only configuration — nothing about a real canteen
  is committed): copy `lunch.local.example.json` to
  `lunch.local.json` (gitignored; never commit your real values) and
  load its keys as environment variables on your host, or set the
  environment variables directly:
  - `LUNCH_MENU_URL` — JSON endpoint returning today's menu in this
    shape: `{ "items": [{ "name": "...", "price": "...",
    "dishes": ["...", ...] }], "soldOut": ["...", ...] }`
    (`price`/`dishes`/`soldOut` optional). Point it at your own
    canteen/menu service or a small adapter you run locally.
  - `LUNCH_ORDER_URL` — order page the 昼食 panel links out to
    (the link is hidden until this is set).
  - `LUNCH_CANTEEN_NAME` — display name in the rabbit's lines.
  Unconfigured, the 昼食 pill honestly says lunch is not set up yet.
  View-only menu reading; the app never orders or pays.
- **Weather**: Hong Kong Observatory open data
  (`data.weather.gov.hk`, `rhrread` + `warnsum`) — no key needed;
  change the station/area in `weatherShortcut` if you are elsewhere.
- **Calendar**: `refreshCalendar` asks the user's Muse agent to read
  Google Calendar (next 7 days, `Asia/Hong_Kong`) and save a snapshot
  via `saveEvents`. Requires a connected Google Calendar on the host;
  adjust the timezone in the task text and formatters if needed.
- **Token usage panel**: `refreshUsage` asks the agent to check
  subscription usage and save it via `saveUsage`. Ships empty (`—`)
  until the first refresh.
- **Pet**: default name "Mochi" and default outfit （聖誕帽 + 頸巾） are
  sample defaults in the schema/migrations; rename in the pet tab.

## Layer system (artwork)

The rabbit is **transparent alpha-WebP layers** (512x768 canvas, quality 90 / alpha_quality 100), never per-combination
generation, so the face never drifts. Two angles share a 512×768
canvas: Angle A (front; home/wardrobe/widget) and Angle B
(three-quarter; pet/reminder poses). Stack, bottom → top:

1. Room background (`client/src/assets/room-bg.webp`, opaque)
2. Base rabbit (`layers/base-a.webp` / `base-b.webp`)
3. Body accessory (scarf / carrot bag)
4. Head accessory (Santa hat / lace hair band)
5. Occlusion layer (`layers/occl-a.webp` / `occl-b.webp`): ear tips +
   front paw tips cut from the base rabbit's own pixels, repainted
   over accessories so ears/paws overlap a hat/scarf/strap naturally
6. Pose props (petting hand, calendar, paw layers)

Every head/body accessory is registered once in `client/src/layers.ts`
with a required occlusion tag:

- `under-occlusion` — ears/paws paint over it (Santa hat, carrot-bag
  strap: 袋唔遮手， the bag never covers the paws)
- `over-occlusion` — it paints over ears/paws (lace hair band; future
  glasses/earrings)

Stacking order, the wardrobe listing, and preloading all derive from
the registry: a new accessory needs its layer WebPs (both angles), one
tagged registry entry, and a server enum value — no stack surgery.
Art rules: make the **complete perfect item first** (full Santa hat,
no ear-shaped cutout), then let the occlusion layer overlap it; the
back of the hat is dropped since the head hides it. Checkerboard is a
preview background only — shipped layers are real transparent alpha
WebP (background alpha = 0). Wardrobe thumbnails are ~200px-wide
transparent WebP; the room background is 780px-wide WebP. Full manifest + new-accessory checklist:
`assets-src/LAYERS.md`. Regeneration scripts and source sheets live
in `assets-src/` (Python + Pillow).

Wardrobe rules: one item per part (head: 聖誕帽/レースリボン/なし；
body: 頸巾/人参バッグ/なし）, tap selected item again to detach,
persisted server-side and synced across home, wardrobe preview,
poses, and widget. The pet name is one stored variable synced to
every surface.

## Data & privacy notes

- Stored tables: pet state, calendar snapshot (rolling 7 days), sync
  state, user reminders, chat messages, usage snapshot. All start
  empty/sample in this export.
- Live reads are public APIs only (weather/traffic/lunch above);
  calendar and usage go through the user's own agent on demand
  (button press), never silently.
- `.gitignore` excludes env files, databases, build output, and local
  data — keep it that way if you fork this.

See `EFFICIENCY.md` for the measured performance audit and the
2026-12-22 efficiency refactor (before/after sizes).

## Contributing

**Create a new branch before editing — no direct edits on `main`.**

1. Create a feature branch first (e.g. `feat/<short-name>` or
   `fix/<short-name>`).
2. Make and commit your edits on that branch.
3. Open a pull request into `main` for review; merge only after the
   PR is reviewed.

This applies to the initial import too: the sanitized export is pushed
to a branch first and reviewed via pull request before it lands on
`main`. Never commit personal data (calendar events, reminders, chat,
pet state, usage figures, addresses, tokens) on any branch — see
`.gitignore` and the Configuration placeholders above.
