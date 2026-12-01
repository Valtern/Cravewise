import { env } from "cloudflare:workers";
import {
  body,
  database,
  now,
  one,
  parse,
  secureEqual,
  StudyError,
  uid,
  run,
} from "./study-runtime";
import { savePair } from "./study-search";

// Only the local inference process holds this independent credential.
export function workerAuthorized(request: Request) {
  return (
    !!env.STUDY_WORKER_KEY &&
    secureEqual(
      request.headers.get("authorization") || "",
      "Bearer " + env.STUDY_WORKER_KEY,
    )
  );
}

export async function workerRoute(request: Request, path: string[]) {
  if (!workerAuthorized(request))
    throw new StudyError(401, "Worker authorization required");
  if (request.method !== "POST") throw new StudyError(405, "Use POST");
  const value = await body(request, 16 * 1024 * 1024);
  if (path[0] === "heartbeat") {
    if (
      typeof value.ready !== "boolean" ||
      !Array.isArray(value.ingredients) ||
      value.ingredients.length > 3000 ||
      !value.metadata?.catalog_sha256
    )
      throw new StudyError(422, "Invalid worker heartbeat");
    const status = {
      at: Date.now(),
      ready: value.ready,
      ingredients: value.ingredients,
      metadata: value.metadata,
    };
    await run(
      "INSERT INTO study_controls(name,value) VALUES('worker_status',?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",
      JSON.stringify(status),
    );
    return { ok: true };
  }
  if (path[0] === "claim") {
    const lease = uid(),
      time = Date.now();
    const s = await one(
      "UPDATE study_searches SET state='preparing',job=?,deadline=? WHERE id=(SELECT id FROM study_searches WHERE state='starting' AND deadline>? ORDER BY created LIMIT 1) AND NOT EXISTS(SELECT 1 FROM study_searches WHERE state='preparing' AND deadline>?) RETURNING id,craving,preferences",
      lease,
      time + 600000,
      time,
      time,
    );
    return s
      ? {
          id: s.id,
          lease,
          constraints: {
            ...parse(s.preferences),
            craving: s.craving,
            limit: 5,
          },
        }
      : { idle: true };
  }
  if (["complete", "failed"].includes(path[0])) {
    const s = await one(
      "SELECT * FROM study_searches WHERE id=? AND job=?",
      value.id,
      value.lease,
    );
    if (!s) throw new StudyError(410, "Job no longer exists");
    if (s.state === "ready") return { saved: true }; // Retry after a lost HTTP response.
    if (s.state !== "preparing" || s.deadline < Date.now())
      throw new StudyError(409, "Job lease expired");
    if (path[0] === "failed") {
      await run(
        "UPDATE study_searches SET state='failed',error=? WHERE id=?",
        "Live model inference failed; no substitute list was created",
        s.id,
      );
      return { saved: true };
    }
    await savePair(s, value.result);
    return { saved: true, at: now() };
  }
  throw new StudyError(404, "Unknown worker operation");
}
