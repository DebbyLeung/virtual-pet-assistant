import { useQuery } from "@tanstack/react-query";
import { widgetId } from "./spaceTarget";
import { Glance, WidgetFrame, useWidgetSize } from "./widget-kit";
import { api } from "./api";
import { RabbitArt, DEFAULT_EQUIPPED, DEFAULT_PET_NAME } from "./App";

export function Widget() {
  const size = useWidgetSize();
  const state = useQuery({ queryKey: ["widget-state"], queryFn: () => api.getWidgetState({}) });
  const data = state.data;
  const now = Date.now();
  const upcoming = (data?.events ?? []).filter((e) => {
    const end = e.allDay ? new Date(`${e.endIso.slice(0, 10)}T00:00:00+08:00`).getTime() : new Date(e.endIso).getTime();
    return end > now;
  });
  const next = upcoming.find((e) => !e.allDay) ?? upcoming[0];
  const name = data?.pet.name ?? DEFAULT_PET_NAME;
  const equipped = data ? { head: data.pet.head, body: data.pet.body } : DEFAULT_EQUIPPED;

  let caption = "タップして挨拶してね 🐰";
  let value = "ぴょん！";
  if (data && next) {
    value = next.title;
    caption = next.allDay
      ? `${name}からのお知らせ：${new Date(`${next.startIso.slice(0, 10)}T00:00:00+08:00`).toLocaleDateString("ja-JP", { month: "long", day: "numeric", weekday: "short", timeZone: "Asia/Hong_Kong" })} 終日 🌸`
      : `${name}からのお知らせ：${new Date(next.startIso).toLocaleString("ja-JP", { month: "long", day: "numeric", weekday: "short", hour: "numeric", minute: "2-digit", hour12: true, timeZone: "Asia/Hong_Kong" })} 🌸`;
  } else if (data?.lastSyncAt) {
    value = "予定なし 🌼";
    caption = `${name}が見たよ。何もないよ、ぴょん〜`;
  }

  return (
    <WidgetFrame>
      <div data-widget={widgetId ?? "default"} style={{ display: "contents" }}>
        {size === "small" || size === "watch" || size === "watch_round" ? (
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", height: "100%", padding: 8, textAlign: "center" }}>
            <div style={{ width: 60, height: 90 }}><RabbitArt hopping={false} happy={false} mood="main" equipped={equipped} name={name} /></div>
            <div style={{ fontWeight: 800, fontSize: 15, lineHeight: 1.2, marginTop: 2 }}>{value}</div>
            <div style={{ fontSize: 11, opacity: 0.75, lineHeight: 1.3 }}>{caption}</div>
          </div>
        ) : (
          <div style={{ display: "flex", alignItems: "center", gap: 10, height: "100%", padding: "6px 10px" }}>
            <div style={{ width: size === "large" ? 118 : 82, height: size === "large" ? 177 : 123, flexShrink: 0 }}>
              <RabbitArt hopping={false} happy={false} mood="main" equipped={equipped} name={name} />
            </div>
            <div style={{ minWidth: 0 }}>
              <Glance label={next ? `${name} · 次のお知らせ` : `${name} · あなたのうさぎ`} value={value} caption={caption} />
              {size === "large" && upcoming.length > 1 && (
                <div style={{ marginTop: 8, fontSize: 12, lineHeight: 1.5, opacity: 0.85 }}>
                  {upcoming.slice(1, 4).map((e) => (
                    <div key={e.id}>🌸 {e.title}{e.allDay ? "" : ` · ${new Date(e.startIso).toLocaleString("ja-JP", { month: "long", day: "numeric", weekday: "short", hour: "numeric", minute: "2-digit", hour12: true, timeZone: "Asia/Hong_Kong" })}`}</div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </WidgetFrame>
  );
}
