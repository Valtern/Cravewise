import {
  armSystem,
  validateOrder,
  validatePreferences,
} from "./study-contract.mjs";
import {
  all,
  database,
  now,
  one,
  parse,
  Row,
  run,
  StudyError,
  uid,
  workerStatus,
} from "./study-runtime";

export async function ownSearch(id: string, participantId: string) {
  const s = await one(
    "SELECT * FROM study_searches WHERE id=? AND participant_id=?",
    id,
    participantId,
  );
  if (!s) throw new StudyError(404, "Search not found");
  return s;
}

export async function searchState(s: Row) {
  if (["starting", "preparing"].includes(s.state) && s.deadline < Date.now()) {
    await run(
      "UPDATE study_searches SET state='failed',error=? WHERE id=? AND state IN ('starting','preparing')",
      "Live retrieval timed out; no substitute list was created",
      s.id,
    );
    s = await ownSearch(s.id, s.participant_id);
  }
  const arms = await all(
    "SELECT * FROM study_arms WHERE search_id=? ORDER BY position",
    s.id,
  );
  const active = arms.find((a) => !a.submitted);
  return {
    id: s.id,
    craving: s.craving,
    preferences: parse(s.preferences),
    state: s.state,
    status: s.status,
    error: s.error,
    completed: !!s.completed,
    overallNotes: s.overall_notes || "",
    total: arms[0] ? parse(arms[0].ranking, []).length : 0,
    activeArm: active
      ? {
          id: active.id,
          position: active.position,
          delivered: parse(active.delivered, []).length,
        }
      : null,
    submitted: arms
      .filter((a) => a.submitted)
      .map((a) => ({
        position: a.position,
        outcome: a.outcome,
        selectedRank: a.selected_rank,
      })),
    catalog: parse(s.metadata, {}).catalog_captured_at,
  };
}

export async function startSearch(p: Row, input: Row) {
  if (
    typeof input.craving !== "string" ||
    input.craving.trim().length < 3 ||
    input.craving.length > 300
  )
    throw new StudyError(422, "Describe your craving in 3–300 characters");
  if (
    typeof input.requestId !== "string" ||
    !/^[a-f0-9-]{36}$/.test(input.requestId)
  )
    throw new StudyError(422, "Invalid request identity");
  const preferences = validatePreferences(input.preferences);
  const existing = await one(
    "SELECT * FROM study_searches WHERE participant_id=? AND request_id=?",
    p.id,
    input.requestId,
  );
  if (existing) return searchState(existing);
  const pending = await one(
    "SELECT * FROM study_searches WHERE participant_id=? AND completed IS NULL AND state NOT IN ('failed','abandoned') ORDER BY created DESC LIMIT 1",
    p.id,
  );
  if (pending)
    throw new StudyError(
      409,
      "Finish your current comparison before starting another",
    );
  const closed = await one(
    "SELECT value FROM study_controls WHERE name='intake_open'",
  );
  if (closed?.value === "false")
    throw new StudyError(
      503,
      "The researcher has paused new searches. Existing feedback and withdrawal remain available.",
    );
  const status = await workerStatus();
  if (!status.ready || status.at < Date.now() - 90000)
    throw new StudyError(
      503,
      "The researcher's retrieval laptop is offline or warming up. Please try during an open study session.",
    );
  const count = await one(
    "SELECT count(*) AS n FROM study_searches WHERE participant_id=?",
    p.id,
  );
  const id = uid(),
    created = now(),
    ordinal = count!.n;
  const inserted = await run(
    "INSERT INTO study_searches(id,participant_id,request_id,created,craving,preferences,ordinal,state,deadline) SELECT ?,?,?,?,?,?,?,'starting',? WHERE (SELECT count(*) FROM study_searches WHERE created>=?)<50 AND NOT EXISTS(SELECT 1 FROM study_searches WHERE participant_id=? AND completed IS NULL AND state NOT IN ('failed','abandoned'))",
    id,
    p.id,
    input.requestId,
    created,
    input.craving,
    JSON.stringify(preferences),
    ordinal,
    Date.now() + 600000,
    new Date(Date.now() - 86400000).toISOString(),
    p.id,
  );
  if (!inserted.meta.changes)
    throw new StudyError(
      429,
      "The daily study allowance is reached or another comparison is already open.",
    );
  await run(
    "UPDATE study_participants SET preferences=? WHERE id=?",
    JSON.stringify(preferences),
    p.id,
  );
  return searchState((await ownSearch(id, p.id))!);
}

export async function savePair(s: Row, result: Row) {
  validateOrder(
    result.baseline_order,
    result.recipes.map((r: Row) => r.id),
  );
  validateOrder(result.gpu_order, result.baseline_order);
  if (
    result.metadata?.gpu_applied &&
    (!result.gpu_metadata?.live_inference ||
      !result.gpu_metadata?.device ||
      result.gpu_metadata?.policy !== "source-verified-top20-v1")
  )
    throw new StudyError(422, "Incomplete live GPU provenance");
  const p = await one(
    "SELECT first_order FROM study_participants WHERE id=?",
    s.participant_id,
  );
  if (!p) throw new StudyError(410, "Participant withdrew");
  const statements: D1PreparedStatement[] = [];
  let chunk: Row[] = [],
    size = 0,
    index = 0;
  const flush = () => {
    if (chunk.length) {
      statements.push(
        database()
          .prepare(
            "INSERT INTO study_recipe_chunks(search_id,chunk,documents) VALUES(?,?,?) ON CONFLICT(search_id,chunk) DO UPDATE SET documents=excluded.documents",
          )
          .bind(s.id, index++, JSON.stringify(chunk)),
      );
      chunk = [];
      size = 0;
    }
  };
  for (const recipe of result.recipes) {
    const bytes = new TextEncoder().encode(JSON.stringify(recipe)).length;
    if (size + bytes > 200000) flush();
    chunk.push(recipe);
    size += bytes;
  }
  flush();
  for (const position of [0, 1]) {
    const system = armSystem(p.first_order, s.ordinal, position);
    statements.push(
      database()
        .prepare(
          "INSERT INTO study_arms(id,search_id,position,system,ranking,metadata) VALUES(?,?,?,?,?,?) ON CONFLICT(search_id,position) DO NOTHING",
        )
        .bind(
          uid(),
          s.id,
          position,
          system,
          JSON.stringify(
            system === "gpu" ? result.gpu_order : result.baseline_order,
          ),
          JSON.stringify(
            system === "gpu" ? result.gpu_metadata : result.metadata,
          ),
        ),
    );
  }
  statements.push(
    database()
      .prepare(
        "UPDATE study_searches SET state='ready',status=?,metadata=?,error=NULL WHERE id=? AND state='preparing' AND job=?",
      )
      .bind(result.status, JSON.stringify(result.metadata), s.id, s.job),
  );
  // A complete pair is published in one transaction; neither arm can be seen early.
  await database().batch(statements);
}

export async function ownArm(armId: string, participantId: string) {
  const arm = await one(
    "SELECT a.* FROM study_arms a JOIN study_searches s ON s.id=a.search_id WHERE a.id=? AND s.participant_id=?",
    armId,
    participantId,
  );
  if (!arm) throw new StudyError(404, "Recipe list not found");
  const search = await ownSearch(arm.search_id, participantId);
  if (search.state !== "ready")
    throw new StudyError(409, "Wait for both recipe lists to finish preparing");
  if (
    arm.position === 1 &&
    !(await one(
      "SELECT id FROM study_arms WHERE search_id=? AND position=0 AND submitted IS NOT NULL",
      arm.search_id,
    ))
  )
    throw new StudyError(
      403,
      "Submit the first list before reviewing the second",
    );
  return arm;
}

export async function page(arm: Row, offset: number) {
  const ranking = parse(arm.ranking, []) as number[];
  if (
    !Number.isInteger(offset) ||
    offset < 0 ||
    offset % 5 !== 0 ||
    offset > ranking.length
  )
    throw new StudyError(422, "Invalid page");
  const previous = parse(arm.delivered, []) as number[];
  if (offset > previous.length)
    throw new StudyError(422, "Review lists in order");
  const ids = ranking.slice(offset, offset + 5);
  if (arm.submitted && ids.some((id) => !previous.includes(id)))
    throw new StudyError(409, "Submitted list is locked");
  const chunks = await all(
    "SELECT documents FROM study_recipe_chunks WHERE search_id=? ORDER BY chunk",
    arm.search_id,
  );
  const documents = chunks.flatMap((c) => parse(c.documents, [])) as Row[];
  const recipes = ids.map((id) => {
    const original = documents.find((r) => r.id === id);
    if (!original)
      throw new StudyError(503, "A saved recipe document is missing");
    const { craving, description, ...safe } = original;
    return { ...safe, rank: ranking.indexOf(id) + 1 };
  });
  const delivered = [...new Set([...previous, ...ids])];
  await run(
    "UPDATE study_arms SET delivered=? WHERE id=?",
    JSON.stringify(delivered),
    arm.id,
  );
  return {
    id: arm.id,
    position: arm.position,
    recipes,
    total: ranking.length,
    delivered: delivered.length,
    judgments: await all(
      "SELECT recipe_id AS recipeId,rank,grade,notes,updated FROM study_judgments WHERE arm_id=?",
      arm.id,
    ),
    submitted: !!arm.submitted,
    notes: arm.notes || "",
  };
}
