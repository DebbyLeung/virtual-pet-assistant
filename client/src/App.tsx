import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { SafeAreaTopScrim } from "@hatch/space-sdk/client";
import { actionFields } from "@hatch/space-sdk/fields" with { type: "macro" };
import type { Actions } from "../../server/src/actions";
import { api, type ApiResponse } from "./api";
import {
  ACCESSORY_CATALOG,
  DEFAULT_EQUIPPED,
  MOOD_ANGLE,
  angleLayerSrcs,
  rabbitLayerStack,
  type BodyItem,
  type Equipped,
  type HeadItem,
  type RabbitMood,
} from "./layers";
import roomBg from "./assets/room-bg.webp";

// Layer types/registry live in ./layers: every head/body accessory is
// tagged over/under the occlusion layer there, and stacking + the
// closet list are derived from those tags. Re-exported for Widget.
export {
  DEFAULT_EQUIPPED,
  type BodyItem,
  type Equipped,
  type HeadItem,
  type OcclusionTag,
  type RabbitMood,
} from "./layers";
/** Single fallback only: every surface reads the stored pet name
 *  (petName in App, name in Widget) so renaming syncs everywhere. */
export const DEFAULT_PET_NAME = "Mochi";
const FIELDS = actionFields<typeof Actions>();
type State = ApiResponse<typeof api, "getState">;
type CalEvent = State["events"][number];
type Reminder = State["reminders"][number];
type Tab = "home" | "calendar" | "mochi" | "notice" | "closet";

const TZ = "Asia/Hong_Kong";
function hktDayKey(d: Date): string {
  return d.toLocaleDateString("en-CA", { timeZone: TZ });
}
function eventDayKey(e: CalEvent): string {
  return e.allDay ? e.startIso.slice(0, 10) : hktDayKey(new Date(e.startIso));
}
function eventEndMs(e: CalEvent): number {
  return e.allDay ? new Date(`${e.endIso.slice(0, 10)}T00:00:00+08:00`).getTime() : new Date(e.endIso).getTime();
}
function fmtTimeJa(iso: string): string {
  return new Date(iso).toLocaleTimeString("ja-JP", { hour: "numeric", minute: "2-digit", hour12: true, timeZone: TZ });
}
function fmtDayJa(key: string): string {
  const today = hktDayKey(new Date());
  const tomorrow = hktDayKey(new Date(Date.now() + 86400000));
  if (key === today) return "今日";
  if (key === tomorrow) return "明日";
  return new Date(`${key}T00:00:00+08:00`).toLocaleDateString("ja-JP", {
    month: "long", day: "numeric", weekday: "short", timeZone: TZ,
  });
}
function countdownJa(e: CalEvent, now: number): string {
  const start = e.allDay ? new Date(`${e.startIso.slice(0, 10)}T00:00:00+08:00`).getTime() : new Date(e.startIso).getTime();
  const diff = start - now;
  if (diff <= 0) return "今やってるよ！";
  const mins = Math.round(diff / 60000);
  if (mins < 60) return `あと${mins}分`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return mins % 60 ? `あと${hrs}時間${mins % 60}分` : `あと${hrs}時間`;
  const days = Math.floor(hrs / 24);
  return days === 1 ? "明日だよ" : `あと${days}日`;
}
function countdownMsJa(targetMs: number, now: number): string {
  const diff = targetMs - now;
  if (diff <= 0) return "時間だよ！";
  const mins = Math.round(diff / 60000);
  if (mins < 60) return `あと${mins}分`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return mins % 60 ? `あと${hrs}時間${mins % 60}分` : `あと${hrs}時間`;
  const days = Math.floor(hrs / 24);
  return days === 1 ? "明日だよ" : `あと${days}日`;
}
function fmtReminderWhen(ms: number): string {
  return `${fmtDayJa(hktDayKey(new Date(ms)))} ${fmtTimeJa(new Date(ms).toISOString())}`;
}
function seasonJa(): string {
  const m = Number(new Date().toLocaleDateString("en-US", { month: "numeric", timeZone: TZ }));
  if (m === 12 || m <= 2) return "冬";
  if (m <= 5) return "春";
  if (m <= 8) return "夏";
  return "秋";
}

export function RabbitArt({ hopping, happy, mood = "main", equipped = DEFAULT_EQUIPPED, name = DEFAULT_PET_NAME }: {
  hopping: boolean; happy: boolean; mood?: RabbitMood; equipped?: Equipped; name?: string;
}) {
  return (
    <span className={`relative block h-full w-full ${hopping ? "rabbit-hop" : "rabbit-bob"} ${happy ? "rabbit-happy" : ""}`}>
      {(Object.keys(MOOD_ANGLE) as RabbitMood[]).map((m) => {
        // Stack order comes from each layer's slot + occlusion tag in
        // ./layers — no per-accessory ordering lives here.
        const stack = rabbitLayerStack(m, equipped);
        return (
          <span
            key={m}
            aria-hidden={m !== "main"}
            className="absolute inset-0 block transition-opacity duration-300"
            style={{ opacity: mood === m ? 1 : 0 }}
          >
            {stack.map((layer) => (
              <img
                key={layer.id}
                src={layer.src}
                data-layer-id={layer.id}
                data-layer-slot={layer.slot}
                data-occlusion={layer.occlusion}
                alt={layer.slot === "base" && m === "main" ? `${name}、白いうさぎ` : ""}
                draggable={false}
                style={{ zIndex: layer.z }}
                className="absolute inset-0 h-full w-full select-none object-contain"
              />
            ))}
          </span>
        );
      })}
    </span>
  );
}

interface Heart { id: number; left: number; emoji: string; delay: number }
interface ShortcutResult { title: string; lines: string[]; kind: "weather" | "traffic" | "lunch" }

export function App() {
  const queryClient = useQueryClient();
  const state = useQuery({ queryKey: ["state"], queryFn: () => api.getState({}) });
  const weather = useQuery({
    queryKey: ["weather"],
    queryFn: () => api.getWeather({}),
    staleTime: 10 * 60 * 1000,
    retry: 1,
  });
  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["state"] });

  const [tab, setTab] = useState<Tab>("home");

  // iOS rubber-band lock for EVERY tab: the page/body never scrolls or
  // bounces; only inner [data-scrollable] containers (calendar list, chat
  // log, reminder list, speech bubble, result sheet) scroll. Pin html/body
  // (position:fixed via .app-locked in theme.css) and swallow touchmove /
  // wheel everywhere else — including drags that start inside a container
  // that cannot scroll further in that direction (boundary bounce).
  useEffect(() => {
    window.scrollTo(0, 0);
    const root = document.documentElement;
    root.classList.add("app-locked");
    document.body.classList.add("app-locked");
    const scrollableOf = (e: Event): HTMLElement | null =>
      e.target instanceof Element
        ? e.target.closest<HTMLElement>('[data-scrollable="true"]')
        : null;
    const inField = (e: Event) =>
      e.target instanceof Element && e.target.closest("input, textarea, select") !== null;
    // dy > 0 = content should move up (scroll down). Block at the boundary.
    const blockedAtBoundary = (el: HTMLElement, dy: number) => {
      if (el.scrollHeight <= el.clientHeight + 1) return true;
      if (dy > 0) return el.scrollTop + el.clientHeight >= el.scrollHeight - 1;
      if (dy < 0) return el.scrollTop <= 0;
      return true;
    };
    let lastY: number | null = null;
    const onTouchStart = (e: TouchEvent) => {
      lastY = e.touches[0]?.clientY ?? null;
    };
    const blockTouch = (e: TouchEvent) => {
      if (e.touches.length > 1 || inField(e)) return;
      const el = scrollableOf(e);
      const y = e.touches[0]?.clientY;
      if (!el || y === undefined || lastY === null) { e.preventDefault(); return; }
      const dy = lastY - y;
      lastY = y;
      if (blockedAtBoundary(el, dy)) e.preventDefault();
    };
    const blockWheel = (e: WheelEvent) => {
      if (inField(e)) return;
      const el = scrollableOf(e);
      if (!el || blockedAtBoundary(el, e.deltaY)) e.preventDefault();
    };
    document.addEventListener("touchstart", onTouchStart, { passive: true });
    document.addEventListener("touchmove", blockTouch, { passive: false });
    document.addEventListener("wheel", blockWheel, { passive: false });
    return () => {
      document.removeEventListener("touchstart", onTouchStart);
      document.removeEventListener("touchmove", blockTouch);
      document.removeEventListener("wheel", blockWheel);
      root.classList.remove("app-locked");
      document.body.classList.remove("app-locked");
    };
  }, []);

  // Preload the Angle A layers (from the registry, so new accessories
  // are included automatically) so closet toggling swaps instantly.
  useEffect(() => {
    if (tab !== "closet") return;
    for (const src of angleLayerSrcs("a")) {
      const img = new Image();
      img.src = src;
    }
  }, [tab]);

  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 30000);
    return () => clearInterval(t);
  }, []);

  const [bubble, setBubble] = useState<string | null>(null);
  const [result, setResult] = useState<ShortcutResult | null>(null);
  const [mood, setMood] = useState<RabbitMood>("main");
  const moodTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [hopping, setHopping] = useState(false);
  const [happy, setHappy] = useState(false);
  const [hearts, setHearts] = useState<Heart[]>([]);
  const [draft, setDraft] = useState("");
  const [draftError, setDraftError] = useState("");
  const [notice, setNotice] = useState("");
  const [renaming, setRenaming] = useState(false);
  const [nameDraft, setNameDraft] = useState("");
  const [reminderText, setReminderText] = useState("");
  const [reminderWhen, setReminderWhen] = useState("");
  const [reminderError, setReminderError] = useState("");
  const [foodDraft, setFoodDraft] = useState("");
  const [foodError, setFoodError] = useState("");
  const heartId = useRef(0);
  const chatEndRef = useRef<HTMLDivElement>(null);

  const data = state.data;
  // Single source of truth for the pet's name on every surface.
  const petName = data?.pet.name ?? DEFAULT_PET_NAME;
  const upcoming = useMemo(
    () => (data?.events ?? []).filter((e) => eventEndMs(e) > now),
    [data, now],
  );
  const nextTimed = upcoming.find((e) => !e.allDay);
  const nextEvent = nextTimed ?? upcoming[0];
  const reminders = useMemo(
    () => [...(data?.reminders ?? [])].sort((a, b) =>
      Number(a.done) - Number(b.done) || a.remindAt - b.remindAt),
    [data],
  );
  const nextReminder = reminders.find((r) => !r.done);

  const defaultBubble = useMemo(() => {
    if (!data) return "ぴょんぴょん〜 起きてるよ… 🐰";
    const name = petName;
    const eventMs = nextEvent
      ? nextEvent.allDay
        ? new Date(`${nextEvent.startIso.slice(0, 10)}T00:00:00+08:00`).getTime()
        : new Date(nextEvent.startIso).getTime()
      : Number.POSITIVE_INFINITY;
    if (nextReminder && nextReminder.remindAt <= eventMs) {
      return nextReminder.remindAt <= now
        ? `ぴょん！お知らせの時間だよ〜 🔔「${nextReminder.text}」は ${fmtReminderWhen(nextReminder.remindAt)} だったよ。終わったら完了にしてね！🐰`
        : `ぴょん！お知らせだよ〜 🔔「${nextReminder.text}」は ${fmtReminderWhen(nextReminder.remindAt)}（${countdownMsJa(nextReminder.remindAt, now)}）。私が見てるね！🐰`;
    }
    if (!data.lastSyncAt) return `やっほー、私は${name}だよ！🐰暦タブで「暦確認」を押してね。予定を見に行くよ〜 🌸`;
    if (!nextEvent) return "ぴょん！お知らせだよ〜 これから7日間、予定はないよ。人参パーティー？🥕🎉";
    const when = nextEvent.allDay
      ? `${fmtDayJa(eventDayKey(nextEvent))}（終日）`
      : `${fmtDayJa(eventDayKey(nextEvent))} ${fmtTimeJa(nextEvent.startIso)}`;
    const place = nextEvent.location
      ? nextEvent.location.length <= 36
        ? `。場所は ${nextEvent.location} だよ`
        : "。場所は暦タブで見てね"
      : "";
    return `ぴょん！お知らせだよ〜 🌸「${nextEvent.title}」は ${when}（${countdownJa(nextEvent, now)}）${place}。私が見てるね！🐰`;
  }, [data, petName, nextEvent, nextReminder, now]);

  const prevMsgCount = useRef<number | null>(null);
  useEffect(() => {
    const count = data?.messages.length;
    if (count === undefined) return;
    if (prevMsgCount.current !== null && count > prevMsgCount.current) {
      const log = chatEndRef.current?.parentElement;
      log?.scrollTo({ top: log.scrollHeight, behavior: "smooth" });
    }
    prevMsgCount.current = count;
  }, [data?.messages.length]);

  function showMood(next: RabbitMood, holdMs = 2800) {
    setMood(next);
    if (moodTimer.current) clearTimeout(moodTimer.current);
    if (next !== "main") {
      moodTimer.current = setTimeout(() => setMood("main"), holdMs);
    }
  }

  function celebrate(emoji: string, nextMood: RabbitMood = "main") {
    showMood(nextMood);
    setHopping(true);
    setHappy(true);
    const burst: Heart[] = Array.from({ length: 6 }, (_, i) => ({
      id: ++heartId.current,
      left: 30 + Math.random() * 40,
      emoji: i % 3 === 0 ? "💗" : emoji,
      delay: i * 0.09,
    }));
    setHearts((h) => [...h, ...burst]);
    setTimeout(() => setHopping(false), 780);
    setTimeout(() => setHappy(false), 1600);
    setTimeout(() => setHearts((h) => h.filter((x) => !burst.includes(x))), 1900);
  }

  const interact = useMutation({
    mutationFn: () => api.interact({ kind: "pet" }),
    // Optimistic affection: bump the cached pet immediately and take the
    // server's pet from the response — no full getState refetch per tap.
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: ["state"] });
      const prev = queryClient.getQueryData<State>(["state"]);
      if (prev) {
        const affection = prev.pet.affection + 1;
        queryClient.setQueryData<State>(["state"], {
          ...prev,
          pet: {
            ...prev.pet,
            affection,
            pats: prev.pet.pats + 1,
            level: Math.floor(affection / 20) + 1,
          },
        });
      }
      return { prev };
    },
    onSuccess: ({ pet, reply }) => {
      const prev = queryClient.getQueryData<State>(["state"]);
      if (prev) queryClient.setQueryData<State>(["state"], { ...prev, pet });
      setBubble(reply);
      celebrate("💗", "pet");
    },
    onError: (e, _args, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(["state"], ctx.prev);
      setNotice(e instanceof Error ? e.message : `${petName} got shy — try again.`);
    },
  });

  const refresh = useMutation({
    mutationFn: () => api.refreshCalendar({}),
    onSuccess: ({ note }) => {
      setNotice(note);
      setBubble("ぴょんぴょん！暦を見に行くね〜 📅🐰 ちょっと待っててね。全部お知らせするよ！");
      celebrate("🌸", "reminder");
      setTimeout(invalidate, 15000);
      setTimeout(invalidate, 35000);
    },
    onError: (e) => setNotice(e instanceof Error ? e.message : "Couldn't check the calendar."),
  });

  const refreshUsage = useMutation({
    mutationFn: () => api.refreshUsage({}),
    onSuccess: ({ started, note }) => {
      setNotice(note);
      if (started) {
        setBubble("ぴょんぴょん！使用量を見に行くね〜 🪙🐰 ちょっと待っててね。");
        celebrate("🪙", "reminder");
        setTimeout(invalidate, 10000);
        setTimeout(invalidate, 25000);
        setTimeout(invalidate, 45000);
      }
    },
    onError: (e) => setNotice(e instanceof Error ? e.message : "使用量を確認できなかったよ。もう一回押してね 🐰"),
  });

  const shortcut = useMutation({
    mutationFn: async (kind: "weather" | "traffic") =>
      kind === "weather" ? await api.getWeather({}) : await api.getTraffic({}),
    onSuccess: (res, kind) => {
      setBubble(res.reply);
      setResult({
        title: kind === "weather" ? "🌦 天気" : "🚌 交通",
        lines: res.lines,
        kind,
      });
      celebrate(kind === "traffic" ? "🚌" : "🌦", "reminder");
      if (kind === "weather") queryClient.invalidateQueries({ queryKey: ["weather"] });
    },
    onError: () => setBubble("ぴょん… 取れなかったよ。少し待って、もう一回押してね 🐰"),
  });

  // Lunch is the Google Maps food search only: no menu service, no
  // config. The pill just opens the panel with the food input.
  function openLunch() {
    setFoodError("");
    setBubble("ぴょん！何が食べたい？🍚 書いてくれたら、地図でお店を探すよ〜 🗺🐰");
    setResult({ title: "🍚 昼食", lines: [], kind: "lunch" });
    celebrate("🍚", "reminder");
  }

  const ask = useMutation({
    mutationFn: (message: string) => {
      showMood("reminder", 8000);
      return api.askRabbit({ message });
    },
    onSuccess: ({ reply }) => {
      setBubble(reply);
      celebrate("💬", "reminder");
      invalidate();
    },
    onError: (e) => setNotice(e instanceof Error ? e.message : `${petName} didn't hear that — try again.`),
  });

  const rename = useMutation({
    mutationFn: (name: string) => api.renamePet({ name }),
    onMutate: async (name) => {
      await queryClient.cancelQueries({ queryKey: ["state"] });
      const prev = queryClient.getQueryData<State>(["state"]);
      if (prev) {
        queryClient.setQueryData<State>(["state"], {
          ...prev,
          pet: { ...prev.pet, name },
        });
      }
      setBubble(null);
      return { prev };
    },
    onSuccess: () => { setRenaming(false); },
    onError: (e, _name, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(["state"], ctx.prev);
      setNotice(e instanceof Error ? e.message : "Couldn't rename.");
    },
    onSettled: () => invalidate(),
  });

  const addReminder = useMutation({
    mutationFn: (args: { text: string; remindAt: number }) => api.addReminder(args),
    onSuccess: ({ reminder }) => {
      setReminderText("");
      setReminderWhen("");
      setReminderError("");
      setBubble(`ぴょん！覚えたよ〜 🔔「${reminder.text}」は ${fmtReminderWhen(reminder.remindAt)}（${countdownMsJa(reminder.remindAt, Date.now())}）。お知らせするね！🐰`);
      celebrate("🔔", "reminder");
      invalidate();
    },
    onError: (e) => setReminderError(e instanceof Error ? e.message : "保存できなかったよ。もう一回試してね 🐰"),
  });

  const setReminderDone = useMutation({
    mutationFn: (args: { id: number; done: boolean }) => api.setReminderDone(args),
    onSuccess: (_res, args) => {
      if (args.done) {
        setBubble("ぴょん！完了だね、お疲れさま〜 🌸🐰");
        celebrate("🌸", "reminder");
      }
      invalidate();
    },
    onError: (e) => setNotice(e instanceof Error ? e.message : "更新できなかったよ。もう一回試してね 🐰"),
  });

  const deleteReminder = useMutation({
    mutationFn: (id: number) => api.deleteReminder({ id }),
    onSuccess: () => invalidate(),
    onError: (e) => setNotice(e instanceof Error ? e.message : "削除できなかったよ。もう一回試してね 🐰"),
  });

  const setAccessory = useMutation({
    mutationFn: (args: { part: "head" | "body"; item: HeadItem | BodyItem | null }) => api.setAccessory(args),
    onMutate: async (args) => {
      await queryClient.cancelQueries({ queryKey: ["state"] });
      const prev = queryClient.getQueryData<State>(["state"]);
      if (prev) {
        queryClient.setQueryData<State>(["state"], {
          ...prev,
          pet: { ...prev.pet, [args.part]: args.item },
        });
      }
      return { prev };
    },
    onSuccess: ({ reply }) => { setBubble(reply); celebrate("💗", "main"); },
    onError: (e, _args, ctx) => {
      if (ctx?.prev) queryClient.setQueryData(["state"], ctx.prev);
      setNotice(e instanceof Error ? e.message : "つけられなかったよ。もう一回試してね 🐰");
    },
    onSettled: () => invalidate(),
  });

  function toggleAccessory(part: "head" | "body", item: HeadItem | BodyItem | null) {
    const current = part === "head" ? equipped.head : equipped.body;
    setAccessory.mutate({ part, item: item !== null && current === item ? null : item });
  }

  function submitReminder(ev: FormEvent) {
    ev.preventDefault();
    const text = reminderText.trim();
    if (!text) { setReminderError("お知らせの内容を書いてね〜 🔔"); return; }
    const remindAt = reminderWhen ? new Date(reminderWhen).getTime() : NaN;
    if (!Number.isFinite(remindAt)) { setReminderError("日時を選んでね〜 📅"); return; }
    setReminderError("");
    addReminder.mutate({ text, remindAt });
  }

  // Public lunch feature: type a food, open a Google Maps search for it.
  // Public Maps URL scheme — no API key, no location permission asked by
  // the app, and the query is exactly what the user typed.
  const foodQuery = foodDraft.trim();
  const foodMapsUrl = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(foodQuery)}`;
  function submitFoodMap(ev: FormEvent) {
    ev.preventDefault();
    if (!foodQuery) { setFoodError("食べたいものを書いてね〜 🍚"); return; }
    setFoodError("");
    window.open(foodMapsUrl, "_blank", "noopener,noreferrer");
  }

  function submitAsk(ev: FormEvent) {
    ev.preventDefault();
    const msg = draft.trim();
    if (!msg) { setDraftError(`${petName}に何か書いてね〜`); return; }
    setDraftError("");
    setDraft("");
    ask.mutate(msg);
  }

  const groups = useMemo(() => {
    const map = new Map<string, CalEvent[]>();
    for (const e of upcoming) {
      const key = eventDayKey(e);
      const arr = map.get(key) ?? [];
      arr.push(e);
      map.set(key, arr);
    }
    return [...map.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [upcoming]);

  const pet = data?.pet;
  const equipped: Equipped = pet ? { head: pet.head, body: pet.body } : DEFAULT_EQUIPPED;
  const equippedCount = (equipped.head ? 1 : 0) + (equipped.body ? 1 : 0);
  const affectionInLevel = pet ? pet.affection % 20 : 0;
  const usage = data?.usage;
  const weeklyPct = usage?.weeklyPct ?? null;
  const extraPct = usage?.extraPct ?? null;
  const fmtUsageWhen = (ms: number | null | undefined) =>
    ms ? new Date(ms).toLocaleString("ja-JP", { month: "long", day: "numeric", hour: "numeric", minute: "2-digit", hour12: true, timeZone: TZ }) : "—";
  const condition = weather.data?.ok ? weather.data.condition : "";
  const tempC = weather.data?.ok ? weather.data.tempC : null;
  const season = seasonJa();

  const shortcutBtn =
    "flex items-center gap-1.5 rounded-full bg-[#fff7e8]/95 px-3.5 py-2 font-display text-[15px] font-bold text-[#7a4a2b] shadow-[0_3px_10px_rgba(150,90,50,0.25)] border border-white/80 active:translate-y-0.5 disabled:opacity-60";

  const eventRow = (e: CalEvent) => (
    <li key={e.id} className="flex items-start gap-3 rounded-2xl bg-[var(--bg)] px-3 py-2.5">
      <span aria-hidden className="mt-0.5 text-lg">{e.allDay ? "🌸" : "🕐"}</span>
      <div className="min-w-0 flex-1">
        <p className="font-semibold leading-snug">{e.title}</p>
        <p className="text-sm text-[var(--dim)]">
          {e.allDay ? "終日" : `${fmtTimeJa(e.startIso)} – ${fmtTimeJa(e.endIso)}`}
          {e.calendarName ? ` · ${e.calendarName}` : ""}
        </p>
        {e.location && <p className="truncate text-sm text-[var(--dim)]">📍 {e.location}</p>}
      </div>
      {!e.allDay && (
        <span className="shrink-0 rounded-full bg-[#ffe3ee] px-2.5 py-0.5 text-xs font-bold text-[#a03d5c] dark:bg-[#55303f] dark:text-[#ffc2d1]">
          {countdownJa(e, now)}
        </span>
      )}
    </li>
  );

  const calendarSection = (
    <section aria-label="暦" className="flex min-h-0 flex-1 flex-col rounded-[24px] border-2 border-[var(--border)] bg-[var(--surface)] p-4">
      <div className="flex shrink-0 flex-wrap items-center gap-2">
        <h2 className="font-display text-lg font-bold">📅 暦</h2>
        <span className="text-xs font-semibold text-[var(--dim)]">
          {data?.lastSyncAt
            ? `確認 ${new Date(data.lastSyncAt).toLocaleString("ja-JP", { month: "long", day: "numeric", hour: "numeric", minute: "2-digit", hour12: true, timeZone: TZ })}`
            : "まだ確認してないよ"}
        </span>
        <button type="button" aria-label="暦確認" disabled={refresh.isPending}
          onClick={() => refresh.mutate()}
          className="ml-auto rounded-full bg-[var(--mint)] px-4 py-2 font-display text-sm font-bold text-[#14532d] shadow-[0_3px_0_rgba(0,0,0,0.12)] active:translate-y-0.5 disabled:opacity-60">
          {refresh.isPending ? "ぴょんぴょん…" : "🔄 暦確認"}
        </button>
      </div>
      <div data-scrollable="true" className="mt-1 min-h-0 flex-1 touch-pan-y overflow-y-auto overscroll-contain pr-1">
      {notice && <p role="status" className="mt-2 text-sm font-medium text-[var(--dim)]">{notice}</p>}
      {state.isPending && <p className="mt-3 text-sm text-[var(--dim)]">{petName}を起こしてるよ… 🐰</p>}
      {state.isError && <p className="mt-3 text-sm font-semibold text-[var(--pink-deep)]">読み込めなかったよ。少し待ってね。</p>}
      {data && upcoming.length === 0 && (
        <p className="mt-3 text-[15px] text-[var(--dim)]">
          {data.lastSyncAt
            ? "これから7日間、予定はないよ。ぴょん〜 広い野原みたい！🌼"
            : "まだ予定を見てないよ。「暦確認」を押してね。7日分見に行くよ 🌸"}
        </p>
      )}
      <div className="mt-2 flex flex-col gap-4 pb-1">
        {groups.map(([key, evts]) => (
          <div key={key}>
            <h3 className="font-display text-sm font-bold tracking-wide text-[var(--pink-deep)]">{fmtDayJa(key)}</h3>
            <ul className="mt-1.5 flex flex-col gap-1.5">{evts.map(eventRow)}</ul>
          </div>
        ))}
      </div>
      </div>
    </section>
  );

  return (
    <div className={`fixed inset-0 h-[100dvh] overflow-hidden overscroll-none bg-[var(--bg)] text-[var(--text)] ${tab === "home" ? "touch-none select-none [-webkit-touch-callout:none]" : ""}`}>
      <SafeAreaTopScrim backgroundColor="var(--bg)" />
      <main className="mx-auto flex h-full w-full max-w-2xl flex-col overflow-hidden px-3 pb-[calc(70px+var(--twsa-safe-area-inset-bottom,0px))] pt-2">
        {tab === "home" && (
          <div className="relative flex min-h-0 flex-1 flex-col gap-2">
            {/* Room scene — flexes to fill the one-screen home; no page scroll */}
            <section aria-label={`${petName}の部屋`} className="relative min-h-0 flex-1 overflow-hidden rounded-[28px] border-2 border-white/70 shadow-[0_12px_34px_rgba(200,130,90,0.30)]">
              <img src={roomBg} alt="" aria-hidden draggable={false}
                className="absolute inset-0 h-full w-full select-none object-cover object-top" />
              <div className="relative flex h-full flex-col px-4 pb-3 pt-2">
                {/* top row: wordmark + real affection/level pills */}
                <div className="flex items-start justify-between gap-2">
                  <p className="pt-0.5 text-[10px] font-extrabold tracking-[0.2em] text-[#d96a85] [text-shadow:0_1px_0_rgba(255,255,255,0.9)]">
                    🌸 {petName.toUpperCase()} DAILY 🌸
                  </p>
                  <div className="flex gap-1.5">
                    <span className="rounded-full bg-[#a5714f]/85 px-2.5 py-0.5 text-[13px] font-bold text-[#fff3e2] shadow">
                      💗 {pet?.affection ?? 0}
                    </span>
                    <span className="rounded-full bg-[#8a5a44]/85 px-2.5 py-0.5 text-[13px] font-bold text-[#fff3e2] shadow">
                      ⭐ Lv.{pet?.level ?? 1}
                    </span>
                  </div>
                </div>

                <h1 className="title-outline max-w-full truncate font-display text-[28px] font-extrabold leading-none text-[#f2768f]">
                  {petName}日常 <span aria-hidden className="text-base align-top">✨</span>
                </h1>
                <p className="mt-0.5 text-xs font-bold leading-snug text-[#8a5a44] [text-shadow:0_1px_0_rgba(255,255,255,0.85)]">
                  一緒に、毎日をやさしく過ごそう 💗
                </p>

                <div className="mt-1 flex items-start justify-between gap-2">
                  <span className="whitespace-nowrap rounded-full bg-white/75 px-2.5 py-0.5 text-xs font-bold text-[#7a4a2b] shadow-sm backdrop-blur-[2px]">
                    ☀️ {season}{condition ? `・${condition}` : ""}{tempC !== null ? ` ${tempC}°C` : ""}
                  </span>
                  {/* Pet card */}
                  <div className="rounded-2xl bg-[#fff7e8]/95 px-3 py-1 shadow-[0_4px_14px_rgba(150,90,50,0.22)]">
                    <p className="font-display text-[15px] font-extrabold leading-tight text-[#5b3a2a]">
                      🐾 {petName} 💙💛
                    </p>
                    <p className="max-w-[130px] truncate text-xs font-bold leading-tight text-[#a5714f]">{petName} ♡♡</p>
                    <p className="whitespace-nowrap text-[11px] font-semibold leading-tight text-[#8a5a44]">カレンダーうさぎ・Lv.{pet?.level ?? 1}</p>
                  </div>
                </div>


                {/* speech bubble + rabbit */}
                <div className="relative mt-1 flex-1">
                  <span aria-hidden className="absolute right-[30%] top-6 text-xl">💗</span>
                  <span aria-hidden className="absolute right-[22%] top-14 text-base">💗</span>


                  {/* right shortcut pills */}
                  <div className="absolute bottom-6 right-0 z-10 flex flex-col items-end gap-1.5">
                    <button type="button" aria-label="天気" disabled={shortcut.isPending}
                      onClick={() => shortcut.mutate("weather")} className={shortcutBtn}>
                      🌦 天気
                    </button>
                    <button type="button" aria-label="交通" disabled={shortcut.isPending}
                      onClick={() => shortcut.mutate("traffic")} className={shortcutBtn}>
                      🚌 交通
                    </button>
                    <button type="button" aria-label="昼食"
                      onClick={openLunch} className={shortcutBtn}>
                      🍚 昼食
                    </button>
                  </div>

                  <p className="absolute -bottom-1 right-0 whitespace-nowrap text-[10px] font-bold text-white [text-shadow:0_1px_4px_rgba(120,60,40,0.8)]">
                    🤍 {petName}をタップして撫でてね
                  </p>
                </div>
              </div>
              {/* Rabbit centre: 24% from left, 20% from bottom of the scene */}
                <button
                  type="button"
                  aria-label={`${petName}を撫でる`}
                  onClick={() => interact.mutate()}
                  style={{ transform: "translate(-50%, 50%)" }}
                  className="absolute bottom-[23%] left-[24%] z-10 aspect-[512/768] w-[min(38vw,180px,23dvh)] cursor-pointer outline-none"
                >
                  <RabbitArt hopping={hopping} happy={happy} mood={mood} equipped={equipped} name={petName} />
                  {hearts.map((h) => (
                    <span key={h.id} aria-hidden className="heart-float pointer-events-none absolute bottom-[42%] text-2xl"
                      style={{ left: `${h.left}%`, animationDelay: `${h.delay}s` }}>{h.emoji}</span>
                  ))}
                </button>
                <div key={bubble ?? defaultBubble} data-scrollable="true"
                  className="bubble-pop absolute bottom-[calc(23%+min(22vw,104px,14dvh)+8px)] left-[36%] z-10 max-h-[36%] w-[58%] max-w-[270px] touch-pan-y overflow-y-auto overscroll-contain rounded-[24px] border-2 border-[#f7c3cf] bg-white/95 px-3.5 py-2.5 shadow-[0_6px_18px_rgba(200,110,140,0.22)]">
                  <p className="text-[13px] font-semibold leading-snug text-[#6b4242]" role="status">
                    {bubble ?? defaultBubble}
                  </p>
                  <span aria-hidden className="absolute -bottom-[9px] left-[10%] h-4 w-4 rotate-45 border-b-2 border-r-2 border-[#f7c3cf] bg-white/95" />
                </div>
            </section>

            {/* shortcut result — overlay sheet, scrolls internally so home never scrolls */}
            {result && (
              <section aria-label={result.title} data-scrollable="true" className="fixed inset-x-3 bottom-[calc(78px+var(--twsa-safe-area-inset-bottom,0px))] z-30 mx-auto max-h-[64dvh] w-auto max-w-[calc(42rem-1.5rem)] touch-pan-y overflow-y-auto overscroll-contain rounded-[24px] border-2 border-[var(--border)] bg-[var(--surface)] p-4 shadow-[0_18px_44px_rgba(120,60,80,0.35)]">
                <div className="flex items-center gap-2">
                  <h2 className="font-display text-lg font-bold">{result.title}</h2>
                  <button type="button" aria-label="閉じる" onClick={() => setResult(null)}
                    className="ml-auto rounded-full border-2 border-[var(--border)] px-3 py-0.5 text-sm font-bold">✕</button>
                </div>
                {result.kind === "lunch" && (
                  <form onSubmit={submitFoodMap} className="mt-3 rounded-2xl bg-[var(--bg)] p-3">
                    <label htmlFor="food-map-input" className="font-display text-sm font-bold">🗺 食べたいものをお店で探す</label>
                    <div className="mt-2 flex gap-2">
                      <input id="food-map-input" value={foodDraft} maxLength={80}
                        onChange={(e) => { setFoodDraft(e.target.value); setFoodError(""); }}
                        placeholder="例：ラーメン、寿司、ramen"
                        aria-label="食べたいもの"
                        className="min-w-0 flex-1 rounded-full border-2 border-[var(--border)] bg-[var(--surface)] px-4 py-2.5" />
                      <a
                        href={foodQuery ? foodMapsUrl : undefined}
                        target="_blank"
                        rel="noreferrer"
                        role="button"
                        aria-label="Googleマップで探す"
                        onClick={(e) => {
                          if (!foodQuery) { e.preventDefault(); setFoodError("食べたいものを書いてね〜 🍚"); }
                          else setFoodError("");
                        }}
                        className="flex shrink-0 items-center rounded-full bg-[var(--mint)] px-4 py-2.5 font-display text-sm font-bold text-[#14532d] shadow-[0_3px_0_rgba(0,0,0,0.12)] active:translate-y-0.5"
                      >
                        地図で探す ↗
                      </a>
                    </div>
                    {foodError && <p role="alert" className="mt-1.5 text-sm font-semibold text-[var(--pink-deep)]">{foodError}</p>}
                    <p className="mt-1.5 text-xs font-semibold text-[var(--dim)]">Googleマップで、書いた食べ物のお店を探すよ 🐰</p>
                  </form>
                )}
                {result.lines.length ? (
                  <ul className="mt-2 flex flex-col gap-1.5">
                    {result.lines.map((l, i) => (
                      <li key={i} className="rounded-xl bg-[var(--bg)] px-3 py-2 text-[15px] font-medium">{l}</li>
                    ))}
                  </ul>
                ) : result.kind === "lunch" ? null : (
                  <p className="mt-2 text-sm text-[var(--dim)]">情報が取れなかったよ。少し待ってね 🐰</p>
                )}
                {result.kind === "traffic" && (
                  <p className="mt-2.5 rounded-xl bg-[var(--bg)] px-3 py-2 text-sm font-semibold text-[var(--dim)]">
                    🚌 ここでは上のライブ情報を見てね。駅や停留所は自分のルートに合わせて設定してね 🐰
                  </p>
                )}
              </section>
            )}
            {notice && !result && (
              <p role="status" className="pointer-events-none absolute inset-x-4 bottom-[88px] z-20 rounded-full bg-[#5b3a2a]/90 px-4 py-1.5 text-center text-xs font-bold text-[#ffeedd] shadow">
                {notice}
              </p>
            )}

            {/* 使用量 panel — stored snapshot; 🔄 asks the agent to re-check subscription usage */}
            <section aria-label="使用量" className="shrink-0 rounded-[20px] bg-gradient-to-b from-[#5a382a] to-[#40271d] px-3.5 py-2 text-[#ffeedd] shadow-[0_10px_26px_rgba(90,50,30,0.35)]">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-display text-base font-extrabold leading-tight">🌸 使用量 ✨</h2>
                <span className="text-[10px] font-semibold text-[#e8c4a8]">
                  {refreshUsage.isPending ? "確認中…" : `最終確認 ${fmtUsageWhen(usage?.checkedAt)}`}
                </span>
                <button type="button" aria-label="使用量を更新" disabled={refreshUsage.isPending}
                  onClick={() => refreshUsage.mutate()}
                  className="shrink-0 rounded-full bg-[#fff7e8]/95 px-3 py-1 font-display text-[13px] font-bold text-[#7a4a2b] shadow-[0_3px_0_rgba(0,0,0,0.18)] active:translate-y-0.5 disabled:opacity-60">
                  {refreshUsage.isPending ? "ぴょん…" : "🔄 更新"}
                </button>
              </div>
              <div className="mt-1 flex items-center gap-2">
                <p className="w-[108px] shrink-0 whitespace-nowrap text-[13px] font-bold leading-tight">📅 週間上限</p>
                <div className="h-2 min-w-0 flex-1 overflow-hidden rounded-full bg-black/35" role="progressbar"
                  aria-valuenow={weeklyPct ?? 0} aria-valuemin={0} aria-valuemax={100} aria-label="週間上限の使用率">
                  <div className="h-full rounded-full bg-gradient-to-r from-[#ff8fa3] to-[#f2768f] transition-all duration-500"
                    style={{ width: `${Math.min(100, Math.max(0, weeklyPct ?? 0))}%` }} />
                </div>
                <p className="shrink-0 text-right font-display text-lg font-extrabold leading-none">{weeklyPct === null ? "—" : `${Math.round(weeklyPct)}%`}</p>
                <p className="w-[102px] shrink-0 whitespace-nowrap text-right text-[10px] font-semibold leading-tight text-[#e8c4a8]">更新 {fmtUsageWhen(usage?.resetAt)}</p>
              </div>
              <div className="mt-1 flex items-center gap-2">
                <p className="w-[108px] shrink-0 whitespace-nowrap text-[13px] font-bold leading-tight">🪙 追加トークン</p>
                <div className="h-2 min-w-0 flex-1 overflow-hidden rounded-full bg-black/35" role="progressbar"
                  aria-valuenow={extraPct ?? 0} aria-valuemin={0} aria-valuemax={100} aria-label="追加トークンの使用率">
                  <div className="h-full rounded-full bg-[#8fb8d8] transition-all duration-500"
                    style={{ width: `${Math.min(100, Math.max(0, extraPct ?? 0))}%` }} />
                </div>
                <p className="shrink-0 text-right font-display text-lg font-extrabold leading-none">{extraPct === null ? "—" : <>{Math.round(extraPct)}%<span className="text-[10px]">使用</span></>}</p>
                <p className="w-[102px] shrink-0 whitespace-nowrap text-right text-[10px] font-semibold leading-tight text-[#e8c4a8]">{usage?.extraRemaining ? `残り ${usage.extraRemaining}` : "残り —"}</p>
              </div>
            </section>
          </div>
        )}

        {tab === "calendar" && (
          <div className="flex min-h-0 flex-1 flex-col gap-3">
            <h1 className="title-outline px-1 font-display text-3xl font-extrabold text-[#f2768f]">📅 暦</h1>
            {calendarSection}
          </div>
        )}

        {tab === "notice" && (
          <div className="flex min-h-0 flex-1 flex-col gap-3">
            <h1 className="title-outline px-1 font-display text-3xl font-extrabold text-[#f2768f]">🔔 お知らせ</h1>
              {nextReminder ? (
                <section aria-label="次のお知らせ" className="flex shrink-0 items-center gap-3 rounded-[24px] border-2 border-dashed border-[var(--pink)] bg-[var(--surface)] p-4">
                  <span aria-hidden className="block aspect-[512/768] h-24 shrink-0 sm:h-32"><RabbitArt hopping={false} happy={false} mood="reminder" equipped={equipped} name={petName} /></span>
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-[var(--pink-deep)]">ぴょん！次のお知らせだよ〜 🔔</p>
                    <p className="font-display text-xl font-bold leading-tight">{nextReminder.text}</p>
                    <p className="text-sm text-[var(--dim)]">
                      {fmtReminderWhen(nextReminder.remindAt)}
                      {" · "}<span className="font-bold text-[var(--pink-deep)]">{countdownMsJa(nextReminder.remindAt, now)}</span>
                    </p>
                  </div>
                </section>
              ) : (
                <section aria-label="次のお知らせ" className="shrink-0 rounded-[24px] border-2 border-[var(--border)] bg-[var(--surface)] p-4">
                  <p className="text-xs font-bold text-[var(--pink-deep)]">🔔 私のお知らせ</p>
                  <p className="mt-1 text-[15px] text-[var(--dim)]">まだないよ。下で追加してね、{petName}が覚えるよ 🐰</p>
                </section>
              )}

            <section aria-label="お知らせを追加" className="flex min-h-0 flex-1 flex-col rounded-[24px] border-2 border-[var(--border)] bg-[var(--surface)] p-4">
              <h2 className="font-display text-lg font-bold">🔔 お知らせを追加</h2>
              <form onSubmit={submitReminder} className="mt-3 flex shrink-0 flex-col gap-2">
                <label className="sr-only" htmlFor="reminder-text">お知らせの内容</label>
                <input id="reminder-text" {...FIELDS.addReminder.text} value={reminderText}
                  onChange={(e) => setReminderText(e.target.value)}
                  placeholder="何をお知らせする？（例：薬を飲む）"
                  className="w-full rounded-2xl border-2 border-[var(--border)] bg-[var(--bg)] px-4 py-2.5" />
                <div className="flex gap-2">
                  <label className="sr-only" htmlFor="reminder-when">日時</label>
                  <input id="reminder-when" type="datetime-local" value={reminderWhen}
                    onChange={(e) => setReminderWhen(e.target.value)}
                    className="min-w-0 flex-1 rounded-2xl border-2 border-[var(--border)] bg-[var(--bg)] px-3 py-2.5" />
                  <button type="submit" disabled={addReminder.isPending} aria-label="お知らせを追加する"
                    className="shrink-0 rounded-full bg-[var(--accent)] px-5 py-2.5 font-display font-bold text-[var(--on-accent)] shadow-[0_3px_0_rgba(0,0,0,0.12)] active:translate-y-0.5 disabled:opacity-60">
                    {addReminder.isPending ? "ぴょん…" : "追加 🔔"}
                  </button>
                </div>
                {reminderError && <p role="alert" className="text-sm font-semibold text-[var(--pink-deep)]">{reminderError}</p>}
              </form>

              <h3 className="mt-3 shrink-0 font-display text-base font-bold">私のお知らせ</h3>
              {reminders.length === 0 ? (
                <p className="mt-1.5 text-sm text-[var(--dim)]">まだお知らせがないよ。追加したら、ここで見守るね 🐰</p>
              ) : (
                <ul data-scrollable="true" className="mt-2 flex min-h-0 flex-1 touch-pan-y flex-col gap-1.5 overflow-y-auto overscroll-contain pr-1">
                  {reminders.map((r: Reminder) => (
                    <li key={r.id} className={`flex items-center gap-2.5 rounded-2xl bg-[var(--bg)] px-3 py-2.5 ${nextReminder?.id === r.id ? "ring-2 ring-[var(--pink)]" : ""}`}>
                      <span aria-hidden className="text-lg">{r.done ? "✅" : "🔔"}</span>
                      <div className="min-w-0 flex-1">
                        <p className={`font-semibold leading-snug ${r.done ? "text-[var(--dim)] line-through" : ""}`}>
                          {r.text}
                          {nextReminder?.id === r.id && (
                            <span className="ml-2 rounded-full bg-[#ffe3ee] px-2 py-0.5 text-[11px] font-bold text-[#a03d5c] dark:bg-[#55303f] dark:text-[#ffc2d1]">次</span>
                          )}
                        </p>
                        <p className="text-sm text-[var(--dim)]">
                          {fmtReminderWhen(r.remindAt)}
                          {!r.done && <> · <span className="font-bold text-[var(--pink-deep)]">{countdownMsJa(r.remindAt, now)}</span></>}
                        </p>
                      </div>
                      <button type="button" disabled={setReminderDone.isPending}
                        aria-label={r.done ? `「${r.text}」を未完了に戻す` : `「${r.text}」を完了にする`}
                        onClick={() => setReminderDone.mutate({ id: r.id, done: !r.done })}
                        className="shrink-0 rounded-full bg-[var(--mint)] px-3 py-1.5 text-sm font-bold text-[#14532d] active:translate-y-0.5 disabled:opacity-60">
                        {r.done ? "戻す" : "完了"}
                      </button>
                      <button type="button" disabled={deleteReminder.isPending}
                        aria-label={`「${r.text}」を削除する`}
                        onClick={() => deleteReminder.mutate(r.id)}
                        className="shrink-0 rounded-full border-2 border-[var(--border)] px-3 py-1.5 text-sm font-bold active:translate-y-0.5 disabled:opacity-60">
                        削除
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              {notice && <p role="status" className="mt-2 text-sm font-medium text-[var(--dim)]">{notice}</p>}
            </section>
          </div>
        )}

        {tab === "mochi" && (
          <div className="flex min-h-0 flex-1 flex-col gap-3">
            <h1 className="title-outline px-1 font-display text-3xl font-extrabold text-[#f2768f]">🐾 {petName}</h1>
            <section aria-label={`${petName}の状態`} className="shrink-0 rounded-[24px] border-2 border-[var(--border)] bg-[var(--surface)] p-4">
              <div className="flex gap-3">
                <button type="button" aria-label={`${petName}を撫でる`} onClick={() => interact.mutate()}
                  className="relative aspect-[512/768] w-20 shrink-0 sm:w-28 cursor-pointer outline-none active:scale-95">
                  <RabbitArt hopping={hopping} happy={happy} mood={mood} equipped={equipped} name={petName} />
                  {hearts.map((h) => (
                    <span key={h.id} aria-hidden className="heart-float pointer-events-none absolute bottom-[42%] text-xl"
                      style={{ left: `${h.left}%`, animationDelay: `${h.delay}s` }}>{h.emoji}</span>
                  ))}
                </button>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="max-w-full truncate font-display text-2xl font-bold">{petName} <span aria-hidden className="text-base text-[var(--dim)]">♡</span></h2>
                    <span className="rounded-full bg-[var(--pink)] px-3 py-0.5 text-sm font-bold text-[#7a2e44]">Lv.{pet?.level ?? 1}</span>
                    <button type="button" className="ml-auto rounded-full border-2 border-[var(--border)] px-3 py-1 text-sm font-semibold"
                      aria-label="名前を変える"
                      onClick={() => { setNameDraft(petName); setRenaming((r) => !r); }}>
                      ✏️ 名前
                    </button>
                  </div>
                  <p role="status" className="mt-1 line-clamp-3 text-[14px] font-medium leading-relaxed text-[var(--dim)]">{bubble ?? defaultBubble}</p>
                </div>
              </div>
              {renaming && (
                <form className="mt-3 flex shrink-0 gap-2" onSubmit={(e) => { e.preventDefault(); if (!nameDraft.trim()) { setNotice("名前を書いてね〜 🐰"); return; } rename.mutate(nameDraft.trim()); }}>
                  <label className="sr-only" htmlFor="pet-name">うさぎの名前</label>
                  <input id="pet-name" {...FIELDS.renamePet.name} value={nameDraft} onChange={(e) => setNameDraft(e.target.value)}
                    className="min-w-0 flex-1 rounded-full border-2 border-[var(--border)] bg-[var(--bg)] px-4 py-2" placeholder="新しい名前…" />
                  <button type="submit" disabled={rename.isPending} className="rounded-full bg-[var(--accent)] px-4 py-2 font-bold text-[var(--on-accent)]">保存</button>
                </form>
              )}
              <div className="mt-3">
                <div className="flex justify-between text-xs font-semibold text-[var(--dim)]">
                  <span>💗 親密度 {pet?.affection ?? 0}</span>
                  <span>次のレベルまで {20 - affectionInLevel}</span>
                </div>
                <div className="mt-1 h-4 overflow-hidden rounded-full bg-[var(--border)]" role="progressbar"
                  aria-valuenow={affectionInLevel} aria-valuemin={0} aria-valuemax={20} aria-label="親密度">
                  <div className="h-full rounded-full transition-all duration-500"
                    style={{ width: `${(affectionInLevel / 20) * 100}%`, background: "repeating-linear-gradient(45deg,#ef7d9b 0 10px,#f7a8b8 10px 20px)" }} />
                </div>
              </div>
              <p className="mt-2 text-sm text-[var(--dim)]">
                🖐️ 撫でた {pet?.pats ?? 0}回
              </p>
              {notice && <p role="status" className="mt-2 text-sm font-medium text-[var(--dim)]">{notice}</p>}
            </section>

            <section aria-label={`${petName}と話す`} className="flex min-h-0 flex-1 flex-col rounded-[24px] border-2 border-[var(--border)] bg-[var(--surface)] p-4">
              <h2 className="font-display text-lg font-bold">💬 {petName}に聞く</h2>
              <div data-scrollable="true" className="mt-3 flex min-h-0 flex-1 touch-pan-y flex-col gap-2 overflow-y-auto overscroll-contain pr-1">
                {(data?.messages ?? []).length === 0 && (
                  <p className="text-sm text-[var(--dim)]">「こんにちは」って言ってね。予定も聞けるよ — {petName}がお知らせするね 🐰</p>
                )}
                {(data?.messages ?? []).map((m) => (
                  <div key={m.id} className={m.role === "user" ? "self-end" : "self-start"}>
                    <p className={`max-w-[85vw] rounded-3xl px-4 py-2 text-[15px] leading-relaxed sm:max-w-md ${
                      m.role === "user"
                        ? "rounded-br-md bg-[var(--accent)] text-[var(--on-accent)]"
                        : "rounded-bl-md bg-[#ffeef3] text-[#5b3a3a] dark:bg-[#4a2f3a] dark:text-[#ffe9e4]"
                    }`}>
                      {m.role === "rabbit" && <span aria-hidden>🐰 </span>}{m.text}
                    </p>
                  </div>
                ))}
                {ask.isPending && <p className="self-start rounded-3xl rounded-bl-md bg-[#ffeef3] px-4 py-2 text-[15px] text-[#a97c7c] dark:bg-[#4a2f3a]">🐰 考えてるよ… ぴょんぴょん</p>}
                <div ref={chatEndRef} />
              </div>
              <div className="mt-3 flex shrink-0 flex-wrap gap-2">
                {["今日の予定は？", "明日の予定は？", "次の予定は？", "今週は何がある？"].map((q) => (
                  <button key={q} type="button" aria-label={`聞く：${q}`} disabled={ask.isPending}
                    onClick={() => ask.mutate(q)}
                    className="rounded-full border-2 border-[var(--border)] bg-[var(--bg)] px-3 py-1.5 text-sm font-semibold">
                    {q}
                  </button>
                ))}
              </div>
              <form onSubmit={submitAsk} className="mt-3 flex shrink-0 gap-2">
                <label className="sr-only" htmlFor="ask-input">{petName}へのメッセージ</label>
                <input id="ask-input" {...FIELDS.askRabbit.message} value={draft} onChange={(e) => setDraft(e.target.value)}
                  placeholder={`${petName}に予定を聞いてね…`}
                  className="min-w-0 flex-1 rounded-full border-2 border-[var(--border)] bg-[var(--bg)] px-4 py-2.5" />
                <button type="submit" disabled={ask.isPending} aria-label="送信"
                  className="rounded-full bg-[var(--accent)] px-5 py-2.5 font-display font-bold text-[var(--on-accent)] shadow-[0_3px_0_rgba(0,0,0,0.12)] active:translate-y-0.5">
                  送信 🐾
                </button>
              </form>
              {draftError && <p className="mt-2 text-sm font-semibold text-[var(--pink-deep)]">{draftError}</p>}
            </section>
          </div>
        )}

        {tab === "closet" && (
          <div className="flex min-h-0 flex-1 flex-col gap-3">
            <div className="px-1">
              <h1 className="title-outline font-display text-3xl font-extrabold text-[#f2768f]">🌸 衣櫃</h1>
            </div>

            {/* 1 upper (preview 60%) + 2 bottom (頭 / 身 40%) — even gap-3 spacing, no bottom hint pill */}
            <div className="flex min-h-0 flex-1 flex-col gap-3">
              {/* preview */}
              <section aria-label={`${petName}のプレビュー`} className="relative flex min-h-0 flex-[60] basis-0 flex-col items-center justify-center overflow-hidden rounded-[24px] border-2 border-[#f6d9d2] p-3 dark:border-[#553a46]">
                {/* Cozy room scene (same as home) so she stands on the sakura rug */}
                <img src={roomBg} alt="" aria-hidden draggable={false}
                  className="absolute inset-0 h-full w-full select-none object-cover object-[50%_82%]" />
                <span aria-hidden className="absolute inset-0 bg-transparent dark:bg-[#2b1d24]/25" />
                <div className="relative z-10 aspect-[512/768] h-full max-w-full min-h-0">
                  <span aria-hidden className="absolute bottom-[1%] left-1/2 h-[7%] w-[115%] -translate-x-1/2 rounded-[50%] bg-[#7a4a3a]/30 blur-[3px]" />
                  <RabbitArt hopping={hopping} happy={happy} mood="main" equipped={equipped} name={petName} />
                </div>
                <p className="absolute bottom-3 left-3 z-10 whitespace-nowrap rounded-full bg-white/90 px-3 py-1 text-[13px] font-extrabold text-[#e14b73] shadow-sm dark:bg-[#55303f] dark:text-[#ffc2d1]">
                  装備中 ♡ {equippedCount}点
                </p>
              </section>

              {/* item sections — two equal blocks side by side, 40% height (freed pill space goes here) */}
              <div className="grid min-h-0 flex-[40] basis-0 grid-cols-2 items-stretch gap-3">
                {([
                  // Items come from the layer registry (./layers): a new
                  // tagged accessory appears here with no closet edit.
                  { part: "head" as const, icon: "🐰", title: "頭", sub: "ヘッド", items: ACCESSORY_CATALOG.head },
                  { part: "body" as const, icon: "🌸", title: "身", sub: "からだ", items: ACCESSORY_CATALOG.body },
                ]).map((section) => (
                  <section key={section.part} aria-label={`${section.title}のアイテム`} data-scrollable="true"
                    className="flex min-h-0 flex-col gap-2.5 overflow-y-auto rounded-[24px] border-2 border-[var(--border)] bg-[var(--surface)] p-3">
                    <h2 className="flex shrink-0 items-baseline gap-2 px-1 font-display text-lg font-extrabold">
                      <span aria-hidden>{section.icon}</span>{section.title}
                      <span className="text-xs font-bold text-[var(--dim)]">{section.sub}</span>
                    </h2>
                    {section.items.map((item) => {
                      const selected = equipped[section.part] === item.id;
                      return (
                        <button key={item.id} type="button" aria-pressed={selected}
                          data-accessory-id={item.id} data-occlusion={item.occlusion}
                          aria-label={`${item.name}${selected ? "（装備中、タップではずす）" : "をつける"}`}
                          onClick={() => toggleAccessory(section.part, item.id)}
                          className={`relative flex min-h-[56px] flex-1 items-center gap-2 rounded-[18px] border-2 p-2.5 text-left transition active:translate-y-0.5 ${
                            selected
                              ? "border-[#f7a8b8] bg-[#ffe3ee] dark:bg-[#55303f]"
                              : "border-[var(--border)] bg-[var(--bg)]"
                          }`}>
                          <span className="flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-[#ffeef3] dark:bg-[#4a2f3a]">
                            <img src={item.thumb} alt="" aria-hidden draggable={false}
                              className="max-h-full max-w-full select-none object-contain p-1" />
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="block whitespace-nowrap font-display text-[13px] font-extrabold leading-tight">{item.name}</span>
                            <span className="block whitespace-nowrap text-[11px] font-semibold text-[var(--dim)]">{item.sub}</span>
                          </span>
                          <span aria-hidden className={`absolute -right-1.5 -top-1.5 flex h-6 w-6 items-center justify-center rounded-full text-sm font-extrabold shadow-sm ${
                            selected ? "bg-[#f2496b] text-white" : "border-2 border-[#f2c4cf] bg-white/70 text-transparent dark:bg-transparent"
                          }`}>✓</span>
                        </button>
                      );
                    })}
                    <button type="button" aria-pressed={equipped[section.part] === null}
                      aria-label={`${section.title}は何もつけない`}
                      onClick={() => toggleAccessory(section.part, null)}
                      className={`relative flex min-h-[56px] flex-1 items-center gap-2 rounded-[18px] border-2 border-dashed p-2.5 text-left transition active:translate-y-0.5 ${
                        equipped[section.part] === null
                          ? "border-[#f7a8b8] bg-[#ffe3ee] dark:bg-[#55303f]"
                          : "border-[var(--border)] bg-[var(--bg)]"
                      }`}>
                      <span aria-hidden className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#ffeef3] text-xl dark:bg-[#4a2f3a]">🚫</span>
                      <span className="min-w-0 flex-1">
                        <span className="block font-display text-[13px] font-extrabold leading-tight">なし</span>
                        <span className="block text-xs font-semibold text-[var(--dim)]">はずす</span>
                      </span>
                      <span aria-hidden className={`absolute -right-1.5 -top-1.5 flex h-6 w-6 items-center justify-center rounded-full text-sm font-extrabold shadow-sm ${
                        equipped[section.part] === null ? "bg-[#f2496b] text-white" : "border-2 border-[#f2c4cf] bg-white/70 text-transparent dark:bg-transparent"
                      }`}>✓</span>
                    </button>
                  </section>
                ))}
              </div>
            </div>

            {notice && <p role="status" className="text-center text-sm font-medium text-[var(--dim)]">{notice}</p>}
          </div>
        )}

        {tab !== "home" && (
          <p className="mt-2 shrink-0 text-center text-xs text-[var(--dim)]">🌸 {petName}は毎日暦を見て、ここでお知らせするよ 🐰</p>
        )}
      </main>

      {/* Bottom nav */}
      <nav aria-label="メインナビ" className="fixed inset-x-0 bottom-0 z-20 border-t-2 border-[#f3d9c8] bg-[#fff7e8]/97 pb-safe shadow-[0_-6px_20px_rgba(180,120,80,0.18)] backdrop-blur dark:border-[#553a46] dark:bg-[#3a2731]/97">
        <div className="mx-auto grid w-full max-w-2xl grid-cols-5 px-2 pt-1">
          {([
            { id: "home", icon: "🏠", label: "家" },
            { id: "calendar", icon: "📅", label: "暦", badge: upcoming.length > 0 },
            { id: "mochi", icon: "🐾", label: petName },
            { id: "notice", icon: "🔔", label: "お知らせ", badge: Boolean(nextReminder) },
            { id: "closet", icon: "🧥", label: "衣櫃" },
          ] as { id: Tab; icon: string; label: string; badge?: boolean }[]).map((t) => (
            <button key={t.id} type="button" aria-label={t.label} aria-current={tab === t.id ? "page" : undefined}
              onClick={() => setTab(t.id)}
              className="relative flex flex-col items-center gap-0 rounded-2xl py-1">
              {t.id === "mochi" ? (
                <span aria-hidden className={`-mt-4 flex h-12 w-12 items-center justify-center rounded-full border-[3px] border-[#fff7e8] text-xl shadow-[0_6px_16px_rgba(220,110,140,0.4)] dark:border-[#3a2731] ${tab === "mochi" ? "bg-[#f2768f]" : "bg-[#f7a8b8]"}`}>
                  {t.icon}
                </span>
              ) : (
                <span aria-hidden className="relative text-[20px] leading-none">
                  {t.icon}
                  {t.badge && <span className="absolute -right-2 -top-1 h-2.5 w-2.5 rounded-full bg-[#f2496b] ring-2 ring-[#fff7e8] dark:ring-[#3a2731]" />}
                </span>
              )}
              <span className={`max-w-full truncate px-0.5 text-xs font-extrabold ${tab === t.id ? "text-[#e14b73]" : "text-[#a5714f] dark:text-[#c9a3ab]"}`}>
                {t.label}
              </span>
              {tab === t.id && t.id !== "mochi" && <span aria-hidden className="h-[3px] w-6 rounded-full bg-[#f2768f]" />}
            </button>
          ))}
        </div>
      </nav>
    </div>
  );
}
