# Efficiency audit + refactor (2026-12-22)

Measured on the built Space. No personal data in this file.

## Refactor applied (quick wins 1-6, no behavior/layout/look change)

| Area | Before | After |
|---|---|---|
| Built assets total | 3.21 MB | 0.89 MB (-72%) |
| First-open images (3 mood stacks, santa+scarf, + room) | 1.79 MB | 0.42 MB (-77%) |
| Layer artwork (16 shipped) | 1.32 MB transparent PNG | 0.29 MB alpha WebP q90 (same 512x768, alpha identical, corner alpha 0, composite diff mean ~0.5/255) |
| Wardrobe thumbnails (4) | 870 KB, ~500-570px | 45 KB, 200px alpha WebP |
| Room background | 653 KB, 1024x1536 | 182 KB, 780x1170 WebP q82 |
| JS bundle | 301 KB (93 KB gzip) | 301 KB (93 KB gzip) |
| CSS | 67 KB | 67 KB |
| Dead files | mochi-calendar.png + prop-hand.png (150 KB repo) | deleted |
| Dependencies | recharts declared, zero imports | dropped |
| Widget payload | full getState (~2 KB, 6 queries, chat/reminders/usage included) | getWidgetState: pet name/outfit + next 4 upcoming (+ next timed) + lastSync, ~0.5 KB, 3 queries |
| Pet tap | mutation + full getState refetch (client + server invalidate) | optimistic affection/pats/level, server pet from response, no refetch |
| Fonts | Google Fonts CSS, 2 families / 8 weights render-path | 2 families / 6 weights (Baloo 2 700/800, M PLUS Rounded 1c 400/500/700/800) |

Skipped on purpose (riskier items 7-9 below): lazy mood stacks and
App.tsx split — pose swaps stay instant, layout untouched.
Stacking/occlusion tags, complete-item art rule, Japanese UI, pet-name
variable, outfit sync, usage refresh button and Santa hat x0.8 are
unchanged. Checkerboard remains preview-only; shipped layers are real
transparent alpha WebP.

## Original audit (before the refactor)

## Sizes

| Area | Size |
|---|---|
| Built assets total | 3.18 MB |
| — images (89%) | 2.82 MB |
| — JS bundle | 301 KB (93 KB gzip) |
| — CSS | 67 KB |
| Client source | 37 files, 3.1 MB (assets 2.9 MB of it) |
| Layer PNGs | 17 files, 1.4 MB, all 512×768 |
| Wardrobe thumbnails | 4 files, 870 KB (345/258/158/87 KB) |
| Room background | 637 KB, 1024×1536 WebP |
| Server source | 2 files, 40 KB (`actions.ts` 713 lines) |
| `App.tsx` | ~1,030 lines, single component tree |
| Widget kit source | 6 files, 96 KB (only `Glance`/`WidgetFrame` used) |
| `assets-src/` (repo only, not shipped) | 97 files, 11 MB |

Largest shipped assets: room-bg 637 KB, acc-scarf thumb 345 KB,
acc-santa thumb 258 KB, base-a 250 KB, base-b 169 KB, acc-carrot
thumb 158 KB.

## Image dimensions vs display size

- Layers are 512×768 but display ~148 CSS px wide on home, ~90 px in
  the pet tab, up to ~300 px in the wardrobe preview. ~1.7–3.5×
  oversampled: right for retina wardrobe, heavy for home.
- Wardrobe thumbnails are ~500–570 px wide, display ~70–90 px: ~6×
  oversampled.
- Room background 1024×1536 displays ~390×560 CSS px: ~2.6×.

## Preload / first-open cost

- `RabbitArt` renders **all 3 mood stacks** (main/pet/reminder,
  opacity-toggled), so first open downloads every equipped layer for
  both angles: ~1.05 MB unique layer PNGs + 637 KB room ≈ **1.7 MB
  of images before any interaction**, though only Angle A main is
  visible. Benefit: pose swaps are instant, no flicker.
- Wardrobe thumbnails (870 KB) load only when the closet tab renders.
  The closet preload effect re-requests Angle A layers (already
  cached from home) — near-zero cost, near-zero benefit.
- Weather query fires on mount (home pill) with 10-min `staleTime`;
  traffic/lunch/calendar/usage are button-only.
- Google Fonts CSS `@import` (2 families, 9 weights) is render-path
  external CSS on every cold load.

## Timers, polling, network

- One 30 s interval (`now` tick) re-renders the whole `App` — cheap
  DOM, but it also re-renders all 3 mood stacks (~15 `<img>` nodes)
  and recomputes countdowns/groups each tick. No other polling.
- Refresh buttons schedule 2–3 delayed `getState` refetches
  (calendar 15/35 s; usage 10/25/45 s) while the agent task runs.
- Live payloads measured: weather `rhrread` 2.9 KB + `warnsum` ~0 KB
  per check; one MTR station schedule 0.6 KB (traffic = 2 stations +
  1 KMB stop, parallel); lunch downloads the canteen's full menu JSON
  server-side (largest of the shortcuts) and returns a few lines.
  All shortcut responses to the client are <2 KB of text lines.
- Calendar/usage refresh = one agent task each (token cost, not
  bandwidth) — button-only, deduped by key. Chat (`askRabbit`) = one
  inference call per message with a grounded fallback.
- `getState` response ≈ 2 KB with a typical week of events + 30 chat
  messages.

## Server / DB

- `getState`: 6 sequential SELECTs (pet, sync, chat≤30, reminders,
  events, usage) — no N+1, no unbounded table except reminders/events
  (events are a rolling 7-day snapshot; reminders user-sized; chat
  capped at 30). Sequential awaits could be `Promise.all`, but SQLite
  local reads are sub-ms; impact negligible.
- Mutations: 2–4 queries each; rename/accessory do a redundant
  get-after-update (1 extra SELECT). `interact` writes on every tap.
- Every mutation invalidates `["state"]`, refetching the full
  `getState` (~2 KB, 6 queries) even for a 1-field change.

## Dead / duplicate

- `mochi-calendar.png` (100 KB) and `layers/prop-hand.png` (46 KB)
  are unreferenced — repo weight only, not in the bundle.
- 食事/遊ぶ trim left dormant `carrots`/`plays` DB columns + seed
  values; no client/server logic remains. No duplicate image hashes.
- `recharts` is a declared dependency with zero imports (install
  weight, tree-shaken out of the bundle).
- Widget kit ships 7 layouts + primitives; the widget uses 1 layout.
  Bundler likely tree-shakes most; source/audit weight remains.
- Widget cost: one full `getState` per render/refresh (same 6
  queries, ~2 KB) to show name/outfit/next event — a slim
  `getWidgetState` would cut ~80% of that payload.

## Ranked findings (user impact)

Quick wins:
1. **Convert layer PNGs to WebP** (alpha kept): 1.4 MB → est.
   0.4–0.55 MB. Saves ~0.9 MB first-open data; biggest single win.
   Risk: low (verify alpha edges on checkerboard per layer rules).
2. **Resize wardrobe thumbnails to ~200 px**: 870 KB → ~120 KB.
   Saves ~750 KB closet-tab load. Risk: none visible.
3. **Room background to ~780 px wide / lower quality**: 637 KB →
   est. 250–350 KB. Risk: low (soft watercolour).
4. **Delete unreferenced PNGs + drop `recharts` dep**: −146 KB repo,
   faster installs. Risk: none.
5. **Slim widget query + skip full-state refetch on pet taps**
   (optimistic local affection): fewer DB reads/agent-free but
   snappier taps. Risk: low.
6. **Self-host/subset fonts or fewer weights**: removes external
   render-path CSS. Risk: low.

Riskier / design-touching:
7. **Lazy-mount mood stacks** (render pet/reminder layers on first
   use): saves ~0.55 MB first-open, but first pose swap may flicker
   — the current design chose instant swaps deliberately.
8. **Split `App.tsx` / memoize sections** so the 30 s tick only
   re-renders countdown text: CPU/battery saving is small (DOM is
   tiny); refactor risk to a tuned one-screen layout is real.
9. **Parallelize `getState` queries**: measurable only in
   microseconds locally; skip unless the DB moves remote.

Bottom line: the app is image-bound, not code-bound. JS/CSS/DB/network
are all small; ~90% of load cost is PNG artwork at 2–6× display size.
Items 1–3 together would cut first-open image data from ~1.7 MB to
roughly 0.6–0.8 MB with no behavior change.
