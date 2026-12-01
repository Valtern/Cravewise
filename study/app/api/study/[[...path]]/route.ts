import {
  CONSENT_VERSION,
  DEFAULT_PREFERENCES,
  selectedResult,
  validateNotes,
  StudyValidationError,
} from "@/lib/study-contract.mjs";
import { adminRoute, exportData } from "@/lib/study-admin";
import {
  all,
  body,
  database,
  json,
  login,
  now,
  one,
  parse,
  participant,
  requireParticipant,
  run,
  sameOrigin,
  session,
  StudyError,
  uid,
  workerStatus,
} from "@/lib/study-runtime";
import { workerAuthorized, workerRoute } from "@/lib/study-worker";
import {
  ownArm,
  ownSearch,
  page,
  searchState,
  startSearch,
} from "@/lib/study-search";

export const dynamic = "force-dynamic";

async function dispatch(request: Request, path: string[]) {
  const url = new URL(request.url),
    method = request.method;
  if (path[0] === "admin")
    return json(await adminRoute(request, path.slice(1)));
  if (path[0] === "worker")
    return json(await workerRoute(request, path.slice(1)));
  if (method === "POST" && path[0] === "login")
    return json(await login(request));
  if (method !== "GET") sameOrigin(request);
  if (method === "POST" && path[0] === "logout") {
    const s = await session(request);
    await run("DELETE FROM study_sessions WHERE hash=?", s.hash);
    return json({ signedOut: true });
  }
  if (method === "GET" && path[0] === "state") {
    const s = await session(request),
      p = await participant(s.key_id);
    if (!p) return json({ consented: false, consentVersion: CONSENT_VERSION });
    const current = await one(
      "SELECT * FROM study_searches WHERE participant_id=? AND completed IS NULL AND state NOT IN ('abandoned','failed') ORDER BY created DESC LIMIT 1",
      p.id,
    );
    return json({
      consented: true,
      participantId: p.id,
      trainingConsent: !!p.training_consent,
      preferences: parse(p.preferences, DEFAULT_PREFERENCES),
      current: current ? await searchState(current) : null,
      history: await all(
        "SELECT id,craving,status,state,created,completed FROM study_searches WHERE participant_id=? ORDER BY created DESC LIMIT 20",
        p.id,
      ),
    });
  }
  if (method === "POST" && path[0] === "consent") {
    const s = await session(request),
      value = await body(request);
    if (
      value.version !== CONSENT_VERSION ||
      value.research !== true ||
      typeof value.training !== "boolean"
    )
      throw new StudyError(
        422,
        "Please confirm research consent; training consent is optional",
      );
    await run(
      "INSERT OR IGNORE INTO study_participants(id,key_id,created,consent_version,training_consent,first_order,preferences) VALUES(?,?,?,?,?,?,?)",
      uid(),
      s.key_id,
      now(),
      CONSENT_VERSION,
      value.training ? 1 : 0,
      crypto.getRandomValues(new Uint8Array(1))[0] % 2,
      JSON.stringify(DEFAULT_PREFERENCES),
    );
    return json({ consented: true });
  }
  if (method === "GET" && path[0] === "metadata") {
    await session(request);
    const result = await workerStatus();
    if (!result.metadata)
      throw new StudyError(
        503,
        "The researcher needs to start the retrieval laptop once before this study opens.",
      );
    return json({
      ingredients: result.ingredients,
      catalog: result.metadata.catalog_captured_at,
      priceContext: result.metadata.price_context,
      online: result.ready && result.at > Date.now() - 90000,
    });
  }
  const { s, p } = await requireParticipant(request);
  if (method === "POST" && path[0] === "searches" && !path[1])
    return json(await startSearch(p, await body(request)));
  if (method === "GET" && path[0] === "searches" && path[1])
    return json(await searchState(await ownSearch(path[1], p.id)));
  if (method === "PUT" && path[0] === "searches" && path[2] === "notes") {
    const search = await ownSearch(path[1], p.id),
      value = await body(request);
    const result = await run(
      "UPDATE study_searches SET overall_notes=? WHERE id=? AND completed IS NULL",
      validateNotes(value.notes),
      search.id,
    );
    if (!result.meta.changes)
      throw new StudyError(409, "Submitted comparison is locked");
    return json({ saved: true });
  }
  if (method === "POST" && path[0] === "searches" && path[2] === "finish") {
    const search = await ownSearch(path[1], p.id),
      value = await body(request),
      notes = validateNotes(value.notes);
    const pending = await one(
      "SELECT count(*) AS n FROM study_arms WHERE search_id=? AND submitted IS NULL",
      search.id,
    );
    if (search.state !== "ready" || pending!.n)
      throw new StudyError(409, "Submit both lists first");
    if (search.completed && search.overall_notes !== notes)
      throw new StudyError(409, "Submitted feedback is locked");
    await run(
      "UPDATE study_searches SET overall_notes=?,completed=COALESCE(completed,?) WHERE id=?",
      notes,
      now(),
      search.id,
    );
    return json({ completed: true });
  }
  if (path[0] === "arms" && path[1]) {
    const arm = await ownArm(path[1], p.id),
      ranking = parse(arm.ranking, []) as number[],
      delivered = parse(arm.delivered, []) as number[];
    if (method === "GET")
      return json(await page(arm, Number(url.searchParams.get("offset") || 0)));
    const value = await body(request);
    if (arm.submitted) {
      if (
        path[2] === "finish" &&
        method === "POST" &&
        arm.selected_id === (value.selectedId ?? null) &&
        arm.outcome === value.outcome &&
        arm.notes === validateNotes(value.notes)
      )
        return json(await searchState(await ownSearch(arm.search_id, p.id)));
      throw new StudyError(
        409,
        "This list's feedback has already been submitted and is locked",
      );
    }
    if (path[2] === "notes" && method === "PUT") {
      const result = await run(
        "UPDATE study_arms SET notes=? WHERE id=? AND submitted IS NULL",
        validateNotes(value.notes),
        arm.id,
      );
      if (!result.meta.changes)
        throw new StudyError(409, "Submitted list is locked");
      return json({ saved: true });
    }
    if (path[2] === "judgment" && method === "PUT") {
      const id = value.recipeId;
      if (
        !Number.isInteger(id) ||
        !delivered.includes(id) ||
        !["complete", "partial", "not_match", "unjudged"].includes(value.grade)
      )
        throw new StudyError(422, "Judge a presented recipe");
      const notes = validateNotes(value.notes);
      const saved = await run(
        "INSERT INTO study_judgments(arm_id,recipe_id,rank,grade,notes,updated) SELECT ?,?,?,?,?,? WHERE EXISTS(SELECT 1 FROM study_arms WHERE id=? AND submitted IS NULL) ON CONFLICT(arm_id,recipe_id) DO UPDATE SET grade=excluded.grade,notes=excluded.notes,updated=excluded.updated WHERE EXISTS(SELECT 1 FROM study_arms WHERE id=? AND submitted IS NULL)",
        arm.id,
        id,
        ranking.indexOf(id) + 1,
        value.grade,
        notes,
        now(),
        arm.id,
        arm.id,
      );
      if (!saved.meta.changes)
        throw new StudyError(409, "This list's feedback is locked");
      return json({ saved: true });
    }
    if (path[2] === "detail" && method === "POST") {
      if (!delivered.includes(value.recipeId))
        throw new StudyError(422, "Recipe not presented");
      const details = parse(arm.details, []);
      if (!details.some((d: any) => d.recipeId === value.recipeId))
        details.push({
          recipeId: value.recipeId,
          rank: ranking.indexOf(value.recipeId) + 1,
          at: now(),
        });
      await run(
        "UPDATE study_arms SET details=? WHERE id=?",
        JSON.stringify(details),
        arm.id,
      );
      return json({ saved: true });
    }
    if (path[2] === "finish" && method === "POST") {
      if (delivered.length < Math.min(5, ranking.length))
        throw new StudyError(422, "Review the first recipes before submitting");
      const judgments = await all(
        "SELECT recipe_id AS recipeId,grade FROM study_judgments WHERE arm_id=?",
        arm.id,
      );
      const selected = selectedResult(
        ranking,
        delivered,
        judgments,
        value.selectedId ?? null,
        value.outcome,
      );
      const saved = await run(
        "UPDATE study_arms SET selected_id=?,selected_rank=?,outcome=?,notes=?,submitted=? WHERE id=? AND submitted IS NULL AND (? IS NULL OR EXISTS(SELECT 1 FROM study_judgments WHERE arm_id=? AND recipe_id=? AND grade=?))",
        selected.selectedId,
        selected.rank,
        selected.outcome,
        validateNotes(value.notes),
        now(),
        arm.id,
        selected.selectedId,
        arm.id,
        selected.selectedId,
        selected.outcome,
      );
      if (!saved.meta.changes)
        throw new StudyError(
          409,
          "Feedback changed during submission; review and submit again",
        );
      return json(await searchState(await ownSearch(arm.search_id, p.id)));
    }
  }
  if (method === "GET" && path[0] === "receipt")
    return json(await exportData(p.id, url.searchParams.get("searchId")));
  if (method === "POST" && path[0] === "withdraw") {
    const value = await body(request);
    if (value.confirm !== "DELETE")
      throw new StudyError(422, "Confirm withdrawal explicitly");
    await database().batch([
      database()
        .prepare(
          "INSERT OR IGNORE INTO study_withdrawals(participant_id,at) VALUES(?,?)",
        )
        .bind(p.id, now()),
      database()
        .prepare("DELETE FROM study_participants WHERE id=?")
        .bind(p.id),
      database()
        .prepare("DELETE FROM study_sessions WHERE key_id=?")
        .bind(s.key_id),
    ]);
    return json({
      withdrawn: true,
      participantId: p.id,
      message:
        "All your study searches and notes were deleted. An anonymous deletion marker remains for correcting prior exports.",
    });
  }
  throw new StudyError(404, "Unknown study operation");
}

async function handle(request: Request) {
  try {
    const path = new URL(request.url).pathname
      .replace(/^\/api\/study\/?/, "")
      .split("/")
      .filter(Boolean);
    if (request.body) {
      // Drain bounded bodies for the local gateway and reserve the larger
      // ingestion allowance for an authenticated worker.
      const limit =
        path[0] === "worker" && workerAuthorized(request)
          ? 16 * 1024 * 1024
          : 65536;
      const reader = request.body.getReader();
      let size = 0;
      const chunks: Uint8Array[] = [];
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        size += value.length;
        if (size > limit) {
          await reader.cancel();
          throw new StudyError(413, "Request is too large");
        }
        chunks.push(value);
      }
      const buffer = new Uint8Array(size);
      let offset = 0;
      for (const chunk of chunks) {
        buffer.set(chunk, offset);
        offset += chunk.length;
      }
      request = new Request(request.url, {
        method: request.method,
        headers: request.headers,
        body: buffer,
      });
    }
    return await dispatch(request, path);
  } catch (error) {
    if (error instanceof StudyError)
      return json({ error: error.message }, error.status);
    if (error instanceof StudyValidationError)
      return json({ error: error.message }, 422);
    console.error(
      "Study request failed",
      error instanceof Error ? error.name : "UnknownError",
    );
    return json(
      {
        error:
          "Study operation failed. Your previous saved feedback remains stored.",
      },
      500,
    );
  } finally {
    if (request.body && !request.bodyUsed)
      try {
        await request.body.cancel();
      } catch {
        /* Already closed by the runtime. */
      }
  }
}
export { handle as GET, handle as POST, handle as PUT, handle as DELETE };
