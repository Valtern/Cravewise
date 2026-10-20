import {
  index,
  integer,
  primaryKey,
  sqliteTable,
  text,
  uniqueIndex,
} from "drizzle-orm/sqlite-core";

export const accessKeys = sqliteTable(
  "study_access_keys",
  {
    id: text("id").primaryKey(),
    hash: text("hash").notNull(),
    prefix: text("prefix").notNull(),
    label: text("label").notNull(),
    created: text("created").notNull(),
    revoked: text("revoked"),
    uses: integer("uses").notNull().default(0),
    lastUsed: text("last_used"),
  },
  (table) => [uniqueIndex("study_key_hash").on(table.hash)],
);

export const participants = sqliteTable(
  "study_participants",
  {
    id: text("id").primaryKey(),
    keyId: text("key_id")
      .notNull()
      .references(() => accessKeys.id),
    created: text("created").notNull(),
    consentVersion: text("consent_version").notNull(),
    trainingConsent: integer("training_consent").notNull().default(0),
    firstOrder: integer("first_order").notNull(),
    preferences: text("preferences").notNull().default("{}"),
  },
  (table) => [uniqueIndex("study_participant_key").on(table.keyId)],
);

export const sessions = sqliteTable("study_sessions", {
  hash: text("hash").primaryKey(),
  keyId: text("key_id")
    .notNull()
    .references(() => accessKeys.id),
  created: integer("created").notNull(),
  touched: integer("touched").notNull(),
  expires: integer("expires").notNull(),
});

export const searches = sqliteTable(
  "study_searches",
  {
    id: text("id").primaryKey(),
    participantId: text("participant_id")
      .notNull()
      .references(() => participants.id, { onDelete: "cascade" }),
    requestId: text("request_id").notNull(),
    created: text("created").notNull(),
    craving: text("craving").notNull(),
    preferences: text("preferences").notNull(),
    ordinal: integer("ordinal").notNull(),
    state: text("state").notNull(),
    status: text("status"),
    metadata: text("metadata").notNull().default("{}"),
    job: text("job"),
    deadline: integer("deadline"),
    error: text("error"),
    overallNotes: text("overall_notes"),
    completed: text("completed"),
  },
  (table) => [
    uniqueIndex("study_request_identity").on(
      table.participantId,
      table.requestId,
    ),
    index("study_participant_searches").on(table.participantId),
  ],
);

export const arms = sqliteTable(
  "study_arms",
  {
    id: text("id").primaryKey(),
    searchId: text("search_id")
      .notNull()
      .references(() => searches.id, { onDelete: "cascade" }),
    position: integer("position").notNull(),
    system: text("system").notNull(),
    ranking: text("ranking").notNull(),
    metadata: text("metadata").notNull().default("{}"),
    delivered: text("delivered").notNull().default("[]"),
    details: text("details").notNull().default("[]"),
    selectedId: integer("selected_id"),
    selectedRank: integer("selected_rank"),
    outcome: text("outcome"),
    notes: text("notes"),
    submitted: text("submitted"),
  },
  (table) => [
    uniqueIndex("study_arm_position").on(table.searchId, table.position),
  ],
);

export const recipeChunks = sqliteTable(
  "study_recipe_chunks",
  {
    searchId: text("search_id")
      .notNull()
      .references(() => searches.id, { onDelete: "cascade" }),
    chunk: integer("chunk").notNull(),
    documents: text("documents").notNull(),
  },
  (table) => [primaryKey({ columns: [table.searchId, table.chunk] })],
);

export const judgments = sqliteTable(
  "study_judgments",
  {
    armId: text("arm_id")
      .notNull()
      .references(() => arms.id, { onDelete: "cascade" }),
    recipeId: integer("recipe_id").notNull(),
    rank: integer("rank").notNull(),
    grade: text("grade").notNull(),
    notes: text("notes").notNull().default(""),
    updated: text("updated").notNull(),
  },
  (table) => [primaryKey({ columns: [table.armId, table.recipeId] })],
);

export const withdrawals = sqliteTable("study_withdrawals", {
  participantId: text("participant_id").primaryKey(),
  at: text("at").notNull(),
  reason: text("reason").notNull().default("participant_withdrawal"),
});

export const authLimits = sqliteTable("study_auth_limits", {
  minute: integer("minute").primaryKey(),
  attempts: integer("attempts").notNull(),
});

export const controls = sqliteTable("study_controls", {
  name: text("name").primaryKey(),
  value: text("value").notNull(),
});
