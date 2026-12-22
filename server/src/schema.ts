import { integer, real, sqliteTable, text } from "drizzle-orm/sqlite-core";

export const petState = sqliteTable("pet_state", {
  id: integer("id").primaryKey(),
  name: text("name").notNull().default("Mochi"),
  affection: integer("affection").notNull().default(0),
  pats: integer("pats").notNull().default(0),
  carrots: integer("carrots").notNull().default(0),
  plays: integer("plays").notNull().default(0),
  headItem: text("head_item", { enum: ["santa", "lace"] }).default("santa"),
  bodyItem: text("body_item", { enum: ["scarf", "carrot"] }).default("scarf"),
  updatedAt: integer("updated_at").notNull().default(0),
});

export const calendarEvents = sqliteTable("calendar_events", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  title: text("title").notNull(),
  startIso: text("start_iso").notNull(),
  endIso: text("end_iso").notNull(),
  allDay: integer("all_day").notNull().default(0),
  location: text("location").notNull().default(""),
  calendarName: text("calendar_name").notNull().default(""),
  sortMs: integer("sort_ms").notNull().default(0),
});

export const syncState = sqliteTable("sync_state", {
  id: integer("id").primaryKey(),
  lastSyncAt: integer("last_sync_at"),
  lastError: text("last_error"),
});

export const userReminders = sqliteTable("user_reminders", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  text: text("text").notNull(),
  remindAt: integer("remind_at").notNull(),
  done: integer("done").notNull().default(0),
  createdAt: integer("created_at").notNull(),
});

export const usageState = sqliteTable("usage_state", {
  id: integer("id").primaryKey(),
  weeklyPct: real("weekly_pct"),
  extraPct: real("extra_pct"),
  extraRemaining: text("extra_remaining").notNull().default(""),
  resetAt: integer("reset_at"),
  checkedAt: integer("checked_at"),
  lastError: text("last_error"),
});

export const chatMessages = sqliteTable("chat_messages", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  role: text("role", { enum: ["user", "rabbit"] }).notNull(),
  text: text("text").notNull(),
  createdAt: integer("created_at").notNull(),
});
