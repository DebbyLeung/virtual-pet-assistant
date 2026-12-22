import { defineAction, z, type ActionsModule, type Ctx } from "@hatch/space-sdk";
import { asc, desc, eq } from "drizzle-orm";
import * as schema from "./schema";

const petSchema = z.object({
  name: z.string(),
  affection: z.number(),
  pats: z.number(),
  level: z.number(),
  head: z.enum(["santa", "lace"]).nullable(),
  body: z.enum(["scarf", "carrot"]).nullable(),
});
const eventSchema = z.object({
  id: z.number(),
  title: z.string(),
  startIso: z.string(),
  endIso: z.string(),
  allDay: z.boolean(),
  location: z.string(),
  calendarName: z.string(),
});
const messageSchema = z.object({
  id: z.number(),
  role: z.enum(["user", "rabbit"]),
  text: z.string(),
  createdAt: z.number(),
});
const reminderSchema = z.object({
  id: z.number(),
  text: z.string(),
  remindAt: z.number(),
  done: z.boolean(),
  createdAt: z.number(),
});
const usageSchema = z.object({
  weeklyPct: z.number().nullable(),
  extraPct: z.number().nullable(),
  extraRemaining: z.string(),
  resetAt: z.number().nullable(),
  checkedAt: z.number().nullable(),
});
const shortcutSchema = z.object({
  ok: z.boolean(),
  reply: z.string(),
  lines: z.array(z.string()),
  // Lunch only: order-page URL from the install's local config (never
  // committed); empty/absent hides the order link in the client.
  orderUrl: z.string().optional(),
});

type PetRow = typeof schema.petState.$inferSelect;
function petOut(p: PetRow) {
  return {
    name: p.name,
    affection: p.affection,
    pats: p.pats,
    level: Math.floor(p.affection / 20) + 1,
    head: p.headItem ?? null,
    body: p.bodyItem ?? null,
  };
}

async function getPet(ctx: Ctx): Promise<PetRow> {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.petState).where(eq(schema.petState.id, 1));
  const row = rows[0];
  if (row) return row;
  const [inserted] = await db
    .insert(schema.petState)
    .values({ id: 1, name: "Mochi", affection: 0, pats: 0, carrots: 0, plays: 0, headItem: "santa", bodyItem: "scarf", updatedAt: Date.now() })
    .returning();
  if (!inserted) throw new Error("Could not wake the rabbit.");
  return inserted;
}

/** SAMPLE / empty until the first refresh saves a real snapshot.
 *  No usage figures ship with the code. */
const USAGE_FALLBACK = {
  weeklyPct: null,
  extraPct: null,
  extraRemaining: "",
  resetAt: null,
  checkedAt: null,
};

async function loadUsage(ctx: Ctx) {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.usageState).where(eq(schema.usageState.id, 1));
  const row = rows[0];
  if (!row || row.checkedAt === null) return { ...USAGE_FALLBACK };
  return {
    weeklyPct: row.weeklyPct,
    extraPct: row.extraPct,
    extraRemaining: row.extraRemaining,
    resetAt: row.resetAt,
    checkedAt: row.checkedAt,
  };
}

async function loadEvents(ctx: Ctx) {
  const db = ctx.db<typeof schema>();
  const rows = await db.select().from(schema.calendarEvents).orderBy(asc(schema.calendarEvents.sortMs));
  return rows.map((r) => ({
    id: r.id,
    title: r.title,
    startIso: r.startIso,
    endIso: r.endIso,
    allDay: r.allDay === 1,
    location: r.location,
    calendarName: r.calendarName,
  }));
}

/** Japanese date/time for the rabbit's speech; event names/locations stay verbatim. */
function fmtHkt(iso: string, allDay: boolean): string {
  if (allDay) {
    const d = new Date(`${iso.slice(0, 10)}T00:00:00+08:00`);
    return d.toLocaleDateString("ja-JP", { month: "long", day: "numeric", weekday: "short", timeZone: "Asia/Hong_Kong" });
  }
  const d = new Date(iso);
  return d.toLocaleString("ja-JP", {
    month: "long", day: "numeric", weekday: "short", hour: "numeric", minute: "2-digit", hour12: true,
    timeZone: "Asia/Hong_Kong",
  });
}

function fallbackReply(message: string, events: Awaited<ReturnType<typeof loadEvents>>, name: string): string {
  const now = Date.now();
  const upcoming = events.filter((e) => {
    const end = e.allDay ? new Date(`${e.endIso.slice(0, 10)}T00:00:00+08:00`).getTime() : new Date(e.endIso).getTime();
    return end > now;
  });
  const timed = upcoming.filter((e) => !e.allDay);
  const lower = message.toLowerCase();
  const line = (e: (typeof upcoming)[number]) =>
    e.allDay ? `「${e.title}」（終日）` : `「${e.title}」${fmtHkt(e.startIso, false)}`;
  if (/(hi|hello|hey|你好|早晨|こんにちは|こんばんは|おはよう|やっほー)/.test(lower)) {
    const next = timed[0];
    return next
      ? `ぴょん！やっほー、私は${name}だよ 🐰 次は${line(next)}だよ。忘れないように見てるね！`
      : `ぴょん！やっほー、私は${name}だよ 🐰 今週は予定がないよ。撫でてくれる？💗`;
  }
  const dayKeyOf = (e: (typeof upcoming)[number]) =>
    e.allDay ? e.startIso.slice(0, 10)
      : new Date(e.startIso).toLocaleDateString("en-CA", { timeZone: "Asia/Hong_Kong" });
  if (/(today|今日|今天|きょう)/.test(lower)) {
    const todayKey = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Hong_Kong" });
    const todays = upcoming.filter((e) => dayKeyOf(e) === todayKey);
    if (!todays.length) return "今日は予定がないよ、ぴょん〜 ゆっくりしよう。撫でてね💗";
    return `今日はね、${todays.map(line).join("、")}だよ。頑張ってね！🌸`;
  }
  if (/(tomorrow|聽日|明天|あした)/.test(lower)) {
    const tmr = new Date(now + 86400000).toLocaleDateString("en-CA", { timeZone: "Asia/Hong_Kong" });
    const list = upcoming.filter((e) => dayKeyOf(e) === tmr);
    if (!list.length) return "明日は予定がないよ、ぴょん〜 ちょっと寝坊できるね 💤";
    return `明日はね、${list.map(line).join("、")}だよ。お知らせするね！🐰`;
  }
  const next = timed[0] ?? upcoming[0];
  if (!next) return "これから7日間、予定はないよ、ぴょん〜 人参とお昼寝の時間だね 🥕💤";
  const where = next.location ? `。場所は ${next.location} だよ` : "";
  const rest = upcoming.slice(1, 4).map(line).join("、");
  return `ぴょん！次の予定は${line(next)}だよ${where}。🌸${rest ? `その後は、${rest}だよ。` : ""}`;
}

const PET_LINES: string[] = [
  "えへへ、くすぐったいよ〜 ぴょんぴょん！💗",
  "うーん、頭なでなで大好き… 🌸",
  "耳がぴーん！私も大好きだよ〜 🐰💕",
  "ごろごろ… あ、うさぎはごろごろしないね。ぴょん！💗",
];

/* ---------- shortcut data sources (all public, read-only) ---------- */

async function fetchJson(url: string, init?: RequestInit): Promise<unknown> {
  const res = await fetch(url, { ...init, signal: AbortSignal.timeout(15000) });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json() as Promise<unknown>;
}
function asRecord(v: unknown): Record<string, unknown> {
  return v && typeof v === "object" ? (v as Record<string, unknown>) : {};
}
function asArray(v: unknown): unknown[] {
  return Array.isArray(v) ? v : [];
}
function asNum(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}
function asStr(v: unknown): string {
  return typeof v === "string" ? v : "";
}

const HKO_ICON_JA: Record<number, string> = {
  50: "晴れ", 51: "晴れ時々曇り", 52: "晴れ時々曇り", 53: "晴れ時々雨", 54: "雨",
  60: "曇り", 61: "曇り", 62: "小雨", 63: "雨", 64: "大雨", 65: "雷雨",
  70: "晴れ", 71: "晴れ", 72: "晴れ", 73: "晴れ", 74: "晴れ時々雨", 75: "晴れ時々雨",
  76: "曇り", 77: "曇り", 80: "風が強い", 81: "風が強い", 82: "風が強い",
  83: "霧", 84: "霧", 85: "霧", 90: "暑い", 91: "暖かい", 92: "涼しい", 93: "寒い",
};

async function weatherShortcut(): Promise<z.infer<typeof shortcutSchema> & { condition: string; tempC: number | null }> {
  const base = "https://data.weather.gov.hk/weatherAPI/opendata/weather.php";
  const [rhr, warn] = await Promise.all([
    fetchJson(`${base}?dataType=rhrread&lang=en`),
    fetchJson(`${base}?dataType=warnsum&lang=en`).catch(() => ({})),
  ]);
  const r = asRecord(rhr);
  const temps = asArray(asRecord(r.temperature).data).map(asRecord);
  const hko = temps.find((t) => asStr(t.place) === "Hong Kong Observatory") ?? temps[0];
  const tempC = hko ? asNum(hko.value) : null;
  const hum = asArray(asRecord(r.humidity).data).map(asRecord)[0];
  const humidity = hum ? asNum(hum.value) : null;
  const icon = asArray(r.icon)[0];
  const condition = (typeof icon === "number" ? HKO_ICON_JA[icon] : undefined) ?? "曇り";
  const rainMax = Math.max(0, ...asArray(asRecord(r.rainfall).data).map((d) => asNum(asRecord(d).max) ?? 0));
  const warnings = Object.values(asRecord(warn)).map((w) => asStr(asRecord(w).name)).filter(Boolean);
  const lines = [
    `🌡 気温 ${tempC ?? "—"}°C（香港天文台）`,
    ...(humidity !== null ? [`💧 湿度 ${humidity}%`] : []),
    rainMax > 0 ? `🌧 過去1時間の雨量 最大 ${rainMax}mm` : "🌂 過去1時間、雨は降ってないよ",
    ...warnings.map((w) => `⚠️ ${w}`),
    "出典：香港天文台（Hong Kong Observatory）",
  ];
  const reply =
    `ぴょん！香港の天気だよ〜 🌦 今は${condition}、気温${tempC ?? "—"}度` +
    `${humidity !== null ? `、湿度${humidity}%` : ""}だよ。` +
    (warnings.length ? `⚠️ ${warnings.join("、")}が出てるよ、気をつけてね！` :
      rainMax > 0 ? "雨が降ってるよ、傘を忘れないでね ☂️" : "傘はいらないよ〜 🌸");
  return { ok: true, reply, lines, condition, tempC };
}

// SAMPLE destination-name map (public station names) — extend with the
// stations on your own routes; unknown codes display as-is.
const MTR_STATION_JA: Record<string, string> = {
  NOP: "北角", WHA: "黃埔",
};

async function mtrLine(line: string, sta: string, label: string): Promise<string[]> {
  const data = asRecord(await fetchJson(
    `https://rt.data.gov.hk/v1/transport/mtr/getSchedule.php?line=${line}&sta=${sta}`,
  ));
  const station = asRecord(asRecord(data.data)[`${line}-${sta}`]);
  const out: string[] = [];
  for (const dir of ["UP", "DOWN"]) {
    const trains = asArray(station[dir]).map(asRecord).filter((t) => asStr(t.valid) !== "N");
    const first = trains[0];
    if (!first) continue;
    const dest = MTR_STATION_JA[asStr(first.dest)] ?? asStr(first.dest);
    const mins = trains.slice(0, 3).map((t) => {
      const m = Number(asStr(t.ttnt));
      return Number.isFinite(m) ? (m <= 0 ? "まもなく" : `あと${m}分`) : "";
    }).filter(Boolean);
    if (mins.length) out.push(`🚇 ${label} → ${dest}：${mins.join("、")}`);
  }
  return out;
}

async function kmbLine(): Promise<string[]> {
  // SAMPLE: replace with your own KMB stop id (data.etabus.gov.hk) and routes.
  const data = asRecord(await fetchJson(
    "https://data.etabus.gov.hk/v1/transport/kmb/stop-eta/YOUR_KMB_STOP_ID",
  ));
  const now = Date.now();
  const byRoute = new Map<string, { dest: string; mins: number[] }>();
  for (const row of asArray(data.data).map(asRecord)) {
    const route = asStr(row.route);
    if (!["00", "01"].includes(route)) continue; // SAMPLE routes — set your own
    const eta = Date.parse(asStr(row.eta));
    if (!Number.isFinite(eta)) continue;
    const entry = byRoute.get(route) ?? { dest: asStr(row.dest_tc), mins: [] };
    entry.mins.push(Math.max(0, Math.round((eta - now) / 60000)));
    byRoute.set(route, entry);
  }
  return [...byRoute.entries()].map(([route, e]) =>
    `🚌 KMB ${route}（サンプル停留所 → ${e.dest}）：${e.mins.slice(0, 3).map((m) => (m <= 0 ? "まもなく" : `あと${m}分`)).join("、")}`,
  );
}

async function trafficShortcut(): Promise<z.infer<typeof shortcutSchema>> {
  const results = await Promise.allSettled([
    mtrLine("TKL", "XXX", "サンプル駅1"), // SAMPLE: your line/station codes
    mtrLine("KTL", "YYY", "サンプル駅2"),
    kmbLine(),
  ]);
  const lines = results.flatMap((r) => (r.status === "fulfilled" ? r.value : []));
  if (!lines.length) {
    return { ok: false, reply: "ぴょん… 交通情報が取れなかったよ。少し待って、もう一回押してね 🚌", lines: [] };
  }
  return {
    ok: true,
    reply: `ぴょん！交通のお知らせだよ〜 🚇 ${lines[0] ?? ""}。気をつけて行ってらっしゃい！🌸`,
    lines: [...lines, "出典：MTR・KMB 公開データ（リアルタイム）"],
  };
}

/**
 * Lunch is a LOCAL-ONLY configuration: nothing about a real canteen,
 * menu endpoint or order page is committed to this repo. Each install
 * sets these environment variables on its host (see
 * lunch.local.example.json — copy it to the gitignored
 * lunch.local.json and load its keys, or set the env vars directly):
 *   LUNCH_MENU_URL     JSON endpoint for today's menu (see README)
 *   LUNCH_ORDER_URL    order page the 昼食 panel links out to
 *   LUNCH_CANTEEN_NAME display name used in the rabbit's lines
 * View-only: the app reads the menu and links out; it never orders.
 */
function lunchConfig() {
  return {
    menuUrl: process.env.LUNCH_MENU_URL ?? "",
    orderUrl: process.env.LUNCH_ORDER_URL ?? "",
    canteenName: process.env.LUNCH_CANTEEN_NAME || "サンプル食堂",
  };
}

async function lunchShortcut(): Promise<z.infer<typeof shortcutSchema>> {
  const cfg = lunchConfig();
  const nowHkt = new Date(new Date().toLocaleString("en-US", { timeZone: "Asia/Hong_Kong" }));
  const dow = nowHkt.getDay();
  if (dow === 0 || dow === 6) {
    return { ok: true, reply: "ぴょん！週末は食堂お休みだよ〜 美味しいもの食べに行こう 🍚🌸", lines: [`${cfg.canteenName}：土日は昼食メニューなし`], orderUrl: cfg.orderUrl };
  }
  if (!cfg.menuUrl) {
    return {
      ok: true,
      reply: "ぴょん… 昼食メニューはまだ設定されてないよ。READMEのローカル設定を見てね 🍚",
      lines: ["昼食はローカル設定（LUNCH_MENU_URL / LUNCH_ORDER_URL / LUNCH_CANTEEN_NAME）で自分の食堂につないでね"],
      orderUrl: cfg.orderUrl,
    };
  }
  // Expected JSON shape (documented in README):
  // { "items": [{ "name": "...", "price": "...", "dishes": ["...", ...] }],
  //   "soldOut": ["...", ...] }
  const data = asRecord(await fetchJson(cfg.menuUrl));
  const tag = `${nowHkt.getDate()}/${nowHkt.getMonth() + 1}`;
  const lines: string[] = [];
  for (const item of asArray(data.items).map(asRecord)) {
    const name = asStr(item.name).trim();
    if (!name) continue;
    const price = asStr(item.price).trim();
    lines.push(`🍚 ${name}${price ? ` — ${price}` : ""}`);
    for (const dish of asArray(item.dishes)) {
      const dn = asStr(dish).trim();
      if (dn) lines.push(`　・${dn}`);
    }
  }
  const soldOut = asArray(data.soldOut ?? data.sold_out).map(asStr).filter(Boolean);
  if (!lines.length) {
    return {
      ok: true,
      reply: "ぴょん… 今日の昼食メニューがまだ出てないよ。後でもう一回見てね 🍚",
      lines: soldOut.length ? [`売り切れ：${soldOut.join("、")}`] : [],
      orderUrl: cfg.orderUrl,
    };
  }
  return {
    ok: true,
    reply: `ぴょん！今日（${tag}）の昼食だよ〜 🍚 ${lines[0]?.replace(/^🍚 /, "") ?? ""}。美味しそう！🥕`,
    lines: [...lines, ...(soldOut.length ? [`売り切れ：${soldOut.join("、")}`] : []), `出典：${cfg.canteenName}・見るだけ、注文はしないよ`],
    orderUrl: cfg.orderUrl,
  };
}

export const Actions = {
  getState: defineAction({
    description: "Returns the rabbit's state, upcoming calendar events, last sync time, and recent chat.",
    request: z.object({}),
    response: z.object({
      pet: petSchema,
      events: z.array(eventSchema),
      reminders: z.array(reminderSchema),
      lastSyncAt: z.number().nullable(),
      usage: usageSchema,
      messages: z.array(messageSchema),
    }),
    async handler(ctx) {
      const db = ctx.db<typeof schema>();
      const pet = await getPet(ctx);
      const syncRows = await db.select().from(schema.syncState).where(eq(schema.syncState.id, 1));
      const msgs = await db.select().from(schema.chatMessages).orderBy(desc(schema.chatMessages.id)).limit(30);
      const rems = await db.select().from(schema.userReminders).orderBy(asc(schema.userReminders.remindAt));
      return {
        pet: petOut(pet),
        events: await loadEvents(ctx),
        reminders: rems.map((r) => ({ id: r.id, text: r.text, remindAt: r.remindAt, done: r.done === 1, createdAt: r.createdAt })),
        lastSyncAt: syncRows[0]?.lastSyncAt ?? null,
        usage: await loadUsage(ctx),
        messages: msgs.reverse().map((m) => ({ id: m.id, role: m.role, text: m.text, createdAt: m.createdAt })),
      };
    },
  }),

  getWidgetState: defineAction({
    description: "Slim widget payload: pet name/outfit, next 4 upcoming events, and last calendar sync time.",
    request: z.object({}),
    response: z.object({
      pet: z.object({
        name: z.string(),
        head: z.enum(["santa", "lace"]).nullable(),
        body: z.enum(["scarf", "carrot"]).nullable(),
      }),
      events: z.array(z.object({
        id: z.number(),
        title: z.string(),
        startIso: z.string(),
        endIso: z.string(),
        allDay: z.boolean(),
      })),
      lastSyncAt: z.number().nullable(),
    }),
    async handler(ctx) {
      const db = ctx.db<typeof schema>();
      const [pet, events, syncRows] = await Promise.all([
        getPet(ctx),
        loadEvents(ctx),
        db.select().from(schema.syncState).where(eq(schema.syncState.id, 1)),
      ]);
      const now = Date.now();
      const allUpcoming = events.filter((e) => {
        const end = e.allDay
          ? new Date(`${e.endIso.slice(0, 10)}T00:00:00+08:00`).getTime()
          : new Date(e.endIso).getTime();
        return end > now;
      });
      const upcoming = allUpcoming.slice(0, 4);
      // The widget headlines the next timed event; if all-day events fill
      // the first 4, append it so the headline never changes vs getState.
      const nextTimed = allUpcoming.find((e) => !e.allDay);
      if (nextTimed && !upcoming.some((e) => e.id === nextTimed.id)) upcoming.push(nextTimed);
      return {
        pet: { name: pet.name, head: pet.headItem ?? null, body: pet.bodyItem ?? null },
        events: upcoming.map((e) => ({
          id: e.id, title: e.title, startIso: e.startIso, endIso: e.endIso, allDay: e.allDay,
        })),
        lastSyncAt: syncRows[0]?.lastSyncAt ?? null,
      };
    },
  }),

  refreshCalendar: defineAction({
    description: "Asks the user's agent to re-read Google Calendar (next 7 days) and save the events for the rabbit's reminders.",
    request: z.object({}),
    response: z.object({ started: z.boolean(), note: z.string() }),
    async handler(ctx) {
      const result = await ctx.agent.spawnTask(
        [
          "Read the user's Google Calendar for the next 7 days and save the events into the virtual-pet-assistant space by calling its saveEvents action.",
          "Use the Google Calendar connector: run `hatch_gws_cli calendar +agenda --days 7 --timezone Asia/Hong_Kong --format json` (path depends on your Muse host) exactly once.",
          "Then call the saveEvents action of space slug `virtual-pet-assistant` with { events: [...] } where each event is:",
          "{ title: summary, startIso: start, endIso: end (or end_exclusive for all-day), allDay: all_day === true, location: location or '', calendarName: calendar or '' }.",
          "Copy titles, times and locations exactly as returned; do not invent or drop events. For timed events start/end are RFC3339 with offset; for all-day events they are YYYY-MM-DD dates.",
          "If the calendar read fails, call saveEvents with { events: [], error: '<short reason>' } instead so the space can show it.",
        ].join("\n"),
        { expectsAction: "saveEvents", dedupeKey: "virtual-pet-calendar-refresh" },
      );
      if (!result.ok) return { started: false, note: "Couldn't start the calendar check just now — try again in a moment." };
      const pet = await getPet(ctx);
      return { started: true, note: `${pet.name}が暦を見に行ってるよ…` };
    },
  }),

  saveEvents: defineAction({
    description: "Saves a fresh snapshot of upcoming calendar events (called by the refresh agent task).",
    request: z.object({
      events: z.array(z.object({
        title: z.string().min(1).max(300),
        startIso: z.string().min(1).max(60),
        endIso: z.string().min(1).max(60),
        allDay: z.boolean(),
        location: z.string().max(500).default(""),
        calendarName: z.string().max(200).default(""),
      })).max(100),
      error: z.string().max(500).optional(),
    }),
    response: z.object({ saved: z.number() }),
    async handler(ctx, args) {
      const db = ctx.db<typeof schema>();
      if (args.error && args.events.length === 0) {
        await db.insert(schema.syncState).values({ id: 1, lastSyncAt: null, lastError: args.error })
          .onConflictDoUpdate({ target: schema.syncState.id, set: { lastError: args.error } });
        ctx.invalidateQueries();
        return { saved: 0 };
      }
      const rows = args.events.map((e) => ({
        title: e.title,
        startIso: e.startIso,
        endIso: e.endIso,
        allDay: e.allDay ? 1 : 0,
        location: e.location,
        calendarName: e.calendarName,
        sortMs: e.allDay
          ? new Date(`${e.startIso.slice(0, 10)}T00:00:00+08:00`).getTime()
          : new Date(e.startIso).getTime(),
      })).filter((r) => Number.isFinite(r.sortMs));
      rows.sort((a, b) => a.sortMs - b.sortMs);
      const now = Date.now();
      if (rows.length) {
        await db.batch([
          db.delete(schema.calendarEvents),
          db.insert(schema.calendarEvents).values(rows),
          db.insert(schema.syncState).values({ id: 1, lastSyncAt: now, lastError: null })
            .onConflictDoUpdate({ target: schema.syncState.id, set: { lastSyncAt: now, lastError: null } }),
        ]);
      } else {
        await db.batch([
          db.delete(schema.calendarEvents),
          db.insert(schema.syncState).values({ id: 1, lastSyncAt: now, lastError: null })
            .onConflictDoUpdate({ target: schema.syncState.id, set: { lastSyncAt: now, lastError: null } }),
        ]);
      }
      ctx.invalidateQueries();
      return { saved: rows.length };
    },
  }),

  refreshUsage: defineAction({
    description: "Asks the user's agent to re-check Muse subscription token usage and save it for the 使用量 panel.",
    request: z.object({}),
    response: z.object({ started: z.boolean(), note: z.string() }),
    async handler(ctx) {
      const result = await ctx.agent.spawnTask(
        [
          "Check the user's current Muse subscription token usage and save it into the virtual-pet-assistant space by calling its saveUsage action.",
          "Run `subscription-status status` exactly once and read its factual brief.",
          "Then call the saveUsage action of space slug `virtual-pet-assistant` with:",
          "{ weeklyPct: <weekly limit percent used, number 0-100, or null if not stated>,",
          "  extraPct: <extra/additional tokens percent used, number 0-100, or null if not stated>,",
          "  extraRemaining: <extra tokens remaining as a short label exactly as reported, e.g. '2B', or '' if not stated>,",
          "  resetAt: <weekly limit reset time as epoch milliseconds, or null if not stated> }.",
          "Copy numbers and times exactly as reported; never invent or estimate a value the brief does not state — use null / '' instead.",
          "If the check fails, call saveUsage with { weeklyPct: null, extraPct: null, extraRemaining: '', resetAt: null, error: '<short reason>' } instead so the space keeps its last values.",
        ].join("\n"),
        { expectsAction: "saveUsage", dedupeKey: "virtual-pet-usage-refresh" },
      );
      if (!result.ok) return { started: false, note: "ぴょん… 今は使用量を確認できなかったよ。少し待って、もう一回押してね 🐰" };
      const pet = await getPet(ctx);
      return { started: true, note: `${pet.name}が使用量を見に行ってるよ…` };
    },
  }),

  saveUsage: defineAction({
    description: "Saves a fresh token-usage snapshot for the 使用量 panel (called by the refresh agent task).",
    request: z.object({
      weeklyPct: z.number().min(0).max(100).nullable(),
      extraPct: z.number().min(0).max(100).nullable(),
      extraRemaining: z.string().max(40).default(""),
      resetAt: z.number().int().positive().nullable(),
      error: z.string().max(500).optional(),
    }),
    response: z.object({ saved: z.boolean() }),
    async handler(ctx, args) {
      const db = ctx.db<typeof schema>();
      const hasData = args.weeklyPct !== null || args.extraPct !== null || args.extraRemaining !== "" || args.resetAt !== null;
      if (args.error && !hasData) {
        await db.insert(schema.usageState).values({ id: 1, lastError: args.error })
          .onConflictDoUpdate({ target: schema.usageState.id, set: { lastError: args.error } });
        ctx.invalidateQueries();
        return { saved: false };
      }
      const prev = await loadUsage(ctx);
      const row = {
        id: 1,
        weeklyPct: args.weeklyPct ?? prev.weeklyPct,
        extraPct: args.extraPct ?? prev.extraPct,
        extraRemaining: args.extraRemaining || prev.extraRemaining,
        resetAt: args.resetAt ?? prev.resetAt,
        checkedAt: Date.now(),
        lastError: null,
      };
      await db.insert(schema.usageState).values(row)
        .onConflictDoUpdate({ target: schema.usageState.id, set: row });
      ctx.invalidateQueries();
      return { saved: true };
    },
  }),

  interact: defineAction({
    description: "Pets the rabbit (the only pet interaction); raises affection by 1 and returns her reply.",
    request: z.object({ kind: z.literal("pet") }),
    response: z.object({ pet: petSchema, reply: z.string() }),
    async handler(ctx) {
      const db = ctx.db<typeof schema>();
      const pet = await getPet(ctx);
      const next: PetRow = {
        ...pet,
        affection: pet.affection + 1,
        pats: pet.pats + 1,
        updatedAt: Date.now(),
      };
      await db.update(schema.petState).set(next).where(eq(schema.petState.id, 1));
      const reply = PET_LINES[next.pats % PET_LINES.length] ?? "ぴょん！💗";
      // No invalidateQueries: the response carries the pet, and the client
      // updates affection optimistically — a tap must not refetch full state.
      return { pet: petOut(next), reply };
    },
  }),

  renamePet: defineAction({
    description: "Renames the rabbit.",
    request: z.object({ name: z.string().trim().min(1).max(24) }),
    response: z.object({ pet: petSchema }),
    async handler(ctx, args) {
      const db = ctx.db<typeof schema>();
      await getPet(ctx);
      await db.update(schema.petState).set({ name: args.name, updatedAt: Date.now() }).where(eq(schema.petState.id, 1));
      ctx.invalidateQueries();
      return { pet: petOut(await getPet(ctx)) };
    },
  }),

  setAccessory: defineAction({
    description: "Equips or removes a closet accessory; one item per part (head: santa/lace, body: scarf/carrot), null removes it.",
    request: z.object({
      part: z.enum(["head", "body"]),
      item: z.enum(["santa", "lace", "scarf", "carrot"]).nullable(),
    }),
    response: z.object({ pet: petSchema, reply: z.string() }),
    async handler(ctx, args) {
      const valid = args.part === "head"
        ? args.item === null || args.item === "santa" || args.item === "lace"
        : args.item === null || args.item === "scarf" || args.item === "carrot";
      if (!valid) throw new Error("そのアイテムはここにはつけられないよ 🐰");
      const db = ctx.db<typeof schema>();
      await getPet(ctx);
      const patch = args.part === "head"
        ? { headItem: args.item as "santa" | "lace" | null, updatedAt: Date.now() }
        : { bodyItem: args.item as "scarf" | "carrot" | null, updatedAt: Date.now() };
      await db.update(schema.petState).set(patch).where(eq(schema.petState.id, 1));
      const names: Record<string, string> = {
        santa: "聖誕帽", lace: "レースリボン", scarf: "頸巾", carrot: "人参バッグ",
      };
      const reply = args.item
        ? `ぴょん！${names[args.item]}をつけたよ〜 似合う？💗`
        : "ぴょん！はずしたよ〜 すっきり！🌸";
      ctx.invalidateQueries();
      return { pet: petOut(await getPet(ctx)), reply };
    },
  }),

  getWeather: defineAction({
    description: "Hong Kong Observatory current weather (rhrread + warnsum); rabbit replies in Japanese.",
    request: z.object({}),
    response: shortcutSchema.extend({ condition: z.string(), tempC: z.number().nullable() }),
    async handler() {
      try {
        return await weatherShortcut();
      } catch {
        return { ok: false, reply: "ぴょん… 天気が取れなかったよ。少し待って、もう一回押してね 🌦", lines: [], condition: "", tempC: null };
      }
    },
  }),

  getTraffic: defineAction({
    description: "Live MTR next trains and KMB ETAs for the configured sample stations/stop; rabbit replies in Japanese.",
    request: z.object({}),
    response: shortcutSchema,
    async handler() {
      try {
        return await trafficShortcut();
      } catch {
        return { ok: false, reply: "ぴょん… 交通情報が取れなかったよ。少し待って、もう一回押してね 🚌", lines: [] };
      }
    },
  }),

  getLunch: defineAction({
    description: "Today's lunch list from the locally configured menu endpoint (view only, never orders); rabbit replies in Japanese.",
    request: z.object({}),
    response: shortcutSchema,
    async handler() {
      try {
        return await lunchShortcut();
      } catch {
        return { ok: false, reply: "ぴょん… 昼食メニューが取れなかったよ。少し待って、もう一回押してね 🍚", lines: [] };
      }
    },
  }),

  addReminder: defineAction({
    description: "Adds a user-input reminder (text + date/time) tracked in the お知らせ tab; the rabbit surfaces the nearest one.",
    request: z.object({
      text: z.string().trim().min(1).max(200),
      remindAt: z.number().int().positive(),
    }),
    response: z.object({ reminder: reminderSchema }),
    async handler(ctx, args) {
      const db = ctx.db<typeof schema>();
      const [row] = await db.insert(schema.userReminders)
        .values({ text: args.text, remindAt: args.remindAt, done: 0, createdAt: Date.now() })
        .returning();
      if (!row) throw new Error("お知らせを保存できなかったよ。もう一回試してね 🐰");
      ctx.invalidateQueries();
      return { reminder: { id: row.id, text: row.text, remindAt: row.remindAt, done: row.done === 1, createdAt: row.createdAt } };
    },
  }),

  setReminderDone: defineAction({
    description: "Marks a user reminder done or not done.",
    request: z.object({ id: z.number().int().positive(), done: z.boolean() }),
    response: z.object({ ok: z.boolean() }),
    async handler(ctx, args) {
      const db = ctx.db<typeof schema>();
      await db.update(schema.userReminders).set({ done: args.done ? 1 : 0 }).where(eq(schema.userReminders.id, args.id));
      ctx.invalidateQueries();
      return { ok: true };
    },
  }),

  deleteReminder: defineAction({
    description: "Deletes a user reminder.",
    request: z.object({ id: z.number().int().positive() }),
    response: z.object({ ok: z.boolean() }),
    async handler(ctx, args) {
      const db = ctx.db<typeof schema>();
      await db.delete(schema.userReminders).where(eq(schema.userReminders.id, args.id));
      ctx.invalidateQueries();
      return { ok: true };
    },
  }),

  askRabbit: defineAction({
    description: "Sends a message to the rabbit; she replies with calendar reminders grounded in the saved events.",
    request: z.object({ message: z.string().trim().min(1).max(500) }),
    response: z.object({ reply: z.string(), messages: z.array(messageSchema) }),
    async handler(ctx, args) {
      const db = ctx.db<typeof schema>();
      const pet = await getPet(ctx);
      const events = await loadEvents(ctx);
      const now = Date.now();
      await db.insert(schema.chatMessages).values({ role: "user", text: args.message, createdAt: now });

      let reply = fallbackReply(args.message, events, pet.name);
      try {
        const eventLines = events.length
          ? events.map((e) => `- ${e.title} | ${fmtHkt(e.startIso, e.allDay)}${e.allDay ? "（終日）" : ""}${e.location ? ` | 場所: ${e.location}` : ""}`).join("\n")
          : "（これから7日間、予定はない）";
        const today = new Date().toLocaleString("ja-JP", { month: "long", day: "numeric", weekday: "long", hour: "numeric", minute: "2-digit", hour12: true, timeZone: "Asia/Hong_Kong" });
        const out = await ctx.inference.complete(
          [
            `You are ${pet.name}, a cute Japanese virtual pet rabbit assistant. You are a Japanese rabbit and you ALWAYS speak Japanese — never English, never Chinese — even if the user writes in English or Cantonese.`,
            `Reply in cute, simple Japanese, short (1-3 sentences), with 1-2 emoji. Use kanji where possible for common words (予定・今日・明日・お知らせ・場所・終日・天気・交通・昼食), mixed with hiragana for cuteness (ぴょん！, だよ, ね, 〜).`,
            `Keep every event title and location EXACTLY as written below — do not translate or change proper nouns. Write dates and times clearly in Japanese format (for example 12月26日（土）午前11:30), copying the day and time exactly from the list.`,
            `Now in Hong Kong: ${today}.`,
            `The user's calendar events for the next 7 days (the ONLY events you may mention; never invent events, times or places):`,
            eventLines,
            `User says: "${args.message}"`,
            `Reply helpfully in Japanese, reminding them about relevant events with the exact day/time. If they ask about something not in the list, say in Japanese that you don't see it on the calendar.`,
          ].join("\n"),
          { schema: z.object({ reply: z.string().min(1).max(600) }), timeout_secs: 25 },
        );
        if (out.reply.trim()) reply = out.reply.trim();
      } catch {
        // Grounded template reply above stands.
      }

      await db.insert(schema.chatMessages).values({ role: "rabbit", text: reply, createdAt: Date.now() });
      const msgs = await db.select().from(schema.chatMessages).orderBy(desc(schema.chatMessages.id)).limit(30);
      ctx.invalidateQueries();
      return {
        reply,
        messages: msgs.reverse().map((m) => ({ id: m.id, role: m.role, text: m.text, createdAt: m.createdAt })),
      };
    },
  }),
} satisfies ActionsModule;
