import { summarizeSearches } from "./study-contract.mjs";
import {
  admin,
  all,
  body,
  database,
  hash,
  now,
  one,
  parse,
  randomKey,
  run,
  StudyError,
  uid,
} from "./study-runtime";

export async function exportData(
  participantId?: string,
  searchId?: string | null,
) {
  const participants = participantId
    ? await all(
        "SELECT id,created,consent_version,training_consent,first_order,preferences FROM study_participants WHERE id=?",
        participantId,
      )
    : await all(
        "SELECT id,created,consent_version,training_consent,first_order,preferences FROM study_participants",
      );
  if (!searchId)
    return {
      format: "cravewise-study-manifest-v1",
      exportedAt: now(),
      participants: participantId
        ? participants.map(({ first_order, ...p }) => p)
        : participants,
      searchIds: (participantId
        ? await all(
            "SELECT id FROM study_searches WHERE participant_id=? ORDER BY created",
            participantId,
          )
        : await all("SELECT id FROM study_searches ORDER BY created")
      ).map((s) => s.id),
      withdrawals: participantId
        ? []
        : await all("SELECT * FROM study_withdrawals"),
      instructions:
        "Fetch each searchId separately. Preserve this manifest with the search records. Apply withdrawals to prior exports; use only training_consent=1 for training. Delete retained exports within 90 days unless consent is renewed.",
    };
  const search = participantId
    ? await one(
        "SELECT * FROM study_searches WHERE id=? AND participant_id=?",
        searchId,
        participantId,
      )
    : await one("SELECT * FROM study_searches WHERE id=?", searchId);
  if (!search) throw new StudyError(404, "Search not found");
  const searches = [search];
  const arms = await all(
    "SELECT * FROM study_arms WHERE search_id=?",
    searchId,
  );
  const judgments = await all(
    "SELECT j.* FROM study_judgments j JOIN study_arms a ON a.id=j.arm_id WHERE a.search_id=?",
    searchId,
  );
  const recipeChunks = await all(
    "SELECT * FROM study_recipe_chunks WHERE search_id=?",
    searchId,
  );
  if (participantId) {
    const firstSubmitted = arms.some((a) => a.position === 0 && a.submitted);
    const visibleArms = arms.filter((a) => a.position === 0 || firstSubmitted);
    const visibleArmIds = new Set(visibleArms.map((a) => a.id));
    const deliveredIds = new Set(
      visibleArms.flatMap((a) => parse(a.delivered, [])),
    );
    return {
      format: "cravewise-participant-receipt-v1",
      exportedAt: now(),
      participants: participants.map(({ first_order, ...p }) => p),
      searches: searches.map(({ metadata, job, request_id, ...s }) => s),
      arms: visibleArms.map(({ system, metadata, ranking, ...a }) => ({
        ...a,
        ranking: a.delivered,
      })),
      judgments: judgments.filter((j) => visibleArmIds.has(j.arm_id)),
      recipeChunks: recipeChunks.map((c) => ({
        ...c,
        documents: JSON.stringify(
          JSON.parse(c.documents)
            .filter((r: Record<string, any>) => deliveredIds.has(r.id))
            .map(({ craving, description, ...r }: Record<string, any>) => r),
        ),
      })),
      instructions:
        "Your original responses and presented recipes only. Unseen rankings and model identities are withheld to preserve blinded comparisons. Unselected recipes remain unjudged.",
    };
  }
  return {
    format: "cravewise-human-study-v1",
    exportedAt: now(),
    participants,
    searches,
    arms,
    judgments,
    recipeChunks,
    withdrawals: participantId
      ? []
      : await all("SELECT * FROM study_withdrawals"),
    summary: summarizeSearches(searches, arms, judgments),
    instructions:
      "JSON columns preserve original notes and immutable rankings. Unselected is unjudged. Filter training_consent=1 for any training. Apply withdrawal IDs to all previous exports. Delete retained exports after 90 days unless consent and retention are renewed.",
  };
}

export async function adminRoute(request: Request, path: string[]) {
  await admin(request);
  if (request.method === "GET" && path[0] === "keys") {
    const keys = await all(
      "SELECT id,prefix,label,created,revoked,uses,last_used FROM study_access_keys ORDER BY created DESC",
    );
    const active = keys.filter((k) => !k.revoked).length;
    return {
      keys,
      active,
      limit: 50,
      available: 50 - active,
      intakeOpen:
        (await one("SELECT value FROM study_controls WHERE name='intake_open'"))
          ?.value !== "false",
    };
  }
  if (request.method === "POST" && path[0] === "keys") {
    const value = await body(request),
      count = value.count ?? 1;
    if (
      !Number.isInteger(count) ||
      count < 1 ||
      count > 20 ||
      typeof value.label !== "string" ||
      value.label.length > 80
    )
      throw new StudyError(422, "Generate 1–20 keys with a short label");
    const created = [];
    for (let i = 0; i < count; i++) {
      const key = "CW-" + randomKey().slice(0, 32),
        id = uid(),
        label = value.label + (count > 1 ? ` ${i + 1}` : "");
      const result = await run(
        "INSERT INTO study_access_keys(id,hash,prefix,label,created) SELECT ?,?,?,?,? WHERE (SELECT count(*) FROM study_access_keys WHERE revoked IS NULL)<50",
        id,
        await hash(key),
        key.slice(0, 10),
        label,
        now(),
      );
      if (result.meta.changes) created.push({ id, key, label });
    }
    if (!created.length)
      throw new StudyError(
        409,
        "All 50 active key slots are in use; revoke a key first",
      );
    return {
      created,
      message:
        "Copy keys now. Only their hashes are stored; they cannot be shown again.",
    };
  }
  if (request.method === "DELETE" && path[0] === "keys" && path[1]) {
    await database().batch([
      database()
        .prepare(
          "UPDATE study_access_keys SET revoked=? WHERE id=? AND revoked IS NULL",
        )
        .bind(now(), path[1]),
      database()
        .prepare("DELETE FROM study_sessions WHERE key_id=?")
        .bind(path[1]),
    ]);
    return { revoked: true };
  }
  if (request.method === "POST" && path[0] === "intake") {
    const value = await body(request);
    if (typeof value.open !== "boolean")
      throw new StudyError(422, "Use an explicit open/closed value");
    await run(
      "INSERT INTO study_controls(name,value) VALUES('intake_open',?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",
      String(value.open),
    );
    return { open: value.open };
  }
  if (request.method === "GET" && path[0] === "export")
    return exportData(
      undefined,
      new URL(request.url).searchParams.get("searchId"),
    );
  if (request.method === "GET" && path[0] === "summary") {
    const searches = await all("SELECT id,status FROM study_searches");
    const arms = await all(
      "SELECT id,search_id,system,submitted,selected_rank,outcome,delivered FROM study_arms",
    );
    const judgments = await all(
      "SELECT arm_id,rank,grade FROM study_judgments",
    );
    return {
      summary: summarizeSearches(searches, arms, judgments),
      inspectionScope:
        "Latest 50 searches and 500 individual judgments; export includes all records.",
      searches: await all(
        "SELECT id,participant_id,craving,created,state,status,overall_notes,completed FROM study_searches ORDER BY created DESC LIMIT 50",
      ),
      arms: await all(
        "SELECT id,search_id,position,system,outcome,selected_id,selected_rank,notes,submitted FROM study_arms WHERE search_id IN (SELECT id FROM study_searches ORDER BY created DESC LIMIT 50)",
      ),
      judgments: await all(
        "SELECT * FROM study_judgments ORDER BY updated DESC LIMIT 500",
      ),
      withdrawals: await all("SELECT * FROM study_withdrawals"),
    };
  }
  if (request.method === "POST" && path[0] === "purge-expired") {
    const expired = await all(
      "SELECT id FROM study_participants WHERE created<?",
      new Date(Date.now() - 90 * 86400000).toISOString(),
    );
    for (const p of expired)
      await database().batch([
        database()
          .prepare(
            "INSERT OR IGNORE INTO study_withdrawals(participant_id,at,reason) VALUES(?,?,'retention_expired')",
          )
          .bind(p.id, now()),
        database()
          .prepare("DELETE FROM study_participants WHERE id=?")
          .bind(p.id),
      ]);
    return { purged: expired.length };
  }
  if (request.method === "POST" && path[0] === "withdraw-participant") {
    const value = await body(request);
    if (
      value.confirm !== "DELETE" ||
      typeof value.participantId !== "string" ||
      !/^[a-f0-9-]{36}$/.test(value.participantId)
    )
      throw new StudyError(
        422,
        "Confirm the participant's withdrawal request explicitly",
      );
    const p = await one(
      "SELECT key_id FROM study_participants WHERE id=?",
      value.participantId,
    );
    if (p)
      await database().batch([
        database()
          .prepare(
            "INSERT OR IGNORE INTO study_withdrawals(participant_id,at,reason) VALUES(?,?,'participant_request')",
          )
          .bind(value.participantId, now()),
        database()
          .prepare("DELETE FROM study_participants WHERE id=?")
          .bind(value.participantId),
        database()
          .prepare("DELETE FROM study_sessions WHERE key_id=?")
          .bind(p.key_id),
      ]);
    return { withdrawn: true, participantId: value.participantId };
  }
  throw new StudyError(404, "Unknown admin operation");
}
