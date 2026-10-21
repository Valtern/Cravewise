import { env } from "cloudflare:workers";
import { SESSION_IDLE_MS, SESSION_MAX_MS } from "./study-contract.mjs";

export class StudyError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export type Row = Record<string, any>;
export function database() {
  if (!env.DB) throw new StudyError(503, "Study storage is unavailable");
  return env.DB;
}
export async function one(sql: string, ...args: any[]): Promise<Row | null> {
  return database()
    .prepare(sql)
    .bind(...args)
    .first<Row>();
}
export async function all(sql: string, ...args: any[]): Promise<Row[]> {
  return (
    await database()
      .prepare(sql)
      .bind(...args)
      .all<Row>()
  ).results;
}
export async function run(sql: string, ...args: any[]) {
  return database()
    .prepare(sql)
    .bind(...args)
    .run();
}
export const now = () => new Date().toISOString();
export const parse = (v: any, fallback: any = null) =>
  v ? JSON.parse(v) : fallback;
export const uid = () => crypto.randomUUID();
export function randomKey() {
  return [...crypto.getRandomValues(new Uint8Array(32))]
    .map((v) => v.toString(16).padStart(2, "0"))
    .join("");
}
export async function hash(value: string) {
  return [
    ...new Uint8Array(
      await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value)),
    ),
  ]
    .map((v) => v.toString(16).padStart(2, "0"))
    .join("");
}
export function secureEqual(a: string, b: string) {
  let d = a.length ^ b.length;
  for (let i = 0; i < Math.max(a.length, b.length); i++)
    d |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return d === 0;
}

export function sameOrigin(request: Request) {
  if (request.headers.get("origin") !== new URL(request.url).origin)
    throw new StudyError(403, "Open this form on the study website");
}
export async function body(request: Request, maxBytes = 65536) {
  if (!request.headers.get("content-type")?.startsWith("application/json"))
    throw new StudyError(415, "Use JSON requests");
  const text = await request.text();
  if (new TextEncoder().encode(text).length > maxBytes)
    throw new StudyError(413, "Request is too large");
  try {
    const value = JSON.parse(text);
    if (!value || typeof value !== "object" || Array.isArray(value))
      throw new StudyError(422, "Use a JSON object");
    return value;
  } catch (error) {
    if (error instanceof StudyError) throw error;
    throw new StudyError(400, "Invalid JSON");
  }
}
export function json(value: any, status = 200) {
  return Response.json(value, {
    status,
    headers: {
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "no-referrer",
    },
  });
}

export async function admin(request: Request) {
  if (
    !env.STUDY_ADMIN_KEY ||
    !secureEqual(
      request.headers.get("authorization") || "",
      "Bearer " + env.STUDY_ADMIN_KEY,
    )
  )
    throw new StudyError(401, "Local administrator authorization required");
}
export async function session(request: Request) {
  const token =
    request.headers.get("authorization")?.replace(/^Bearer /, "") || "";
  if (!/^[a-f0-9]{64}$/.test(token))
    throw new StudyError(401, "Enter your study key again");
  const row = await one(
    "SELECT s.*,k.revoked FROM study_sessions s JOIN study_access_keys k ON k.id=s.key_id WHERE s.hash=?",
    await hash(token),
  );
  const time = Date.now();
  if (
    !row ||
    row.revoked ||
    row.expires <= time ||
    row.touched + SESSION_IDLE_MS <= time
  )
    throw new StudyError(401, "Session ended. Enter your study key again.");
  await run("UPDATE study_sessions SET touched=? WHERE hash=?", time, row.hash);
  return row;
}
export async function login(request: Request) {
  sameOrigin(request);
  const value = await body(request);
  if (typeof value.key !== "string" || value.key.length > 100)
    throw new StudyError(401, "That study key is not valid");
  const minute = Math.floor(Date.now() / 60000);
  const counter = await one(
    "INSERT INTO study_auth_limits(minute,attempts) VALUES(?,1) ON CONFLICT(minute) DO UPDATE SET attempts=attempts+1 RETURNING attempts",
    minute,
  );
  if (counter!.attempts > 60)
    throw new StudyError(
      429,
      "Too many sign-in attempts. Try again in a minute.",
    );
  const key = await one(
    "SELECT * FROM study_access_keys WHERE hash=? AND revoked IS NULL",
    await hash(value.key.trim()),
  );
  if (!key)
    throw new StudyError(
      401,
      "That study key is not valid or has been revoked",
    );
  const token = randomKey(),
    time = Date.now();
  await database().batch([
    database()
      .prepare("DELETE FROM study_sessions WHERE key_id=? OR expires<?")
      .bind(key.id, time),
    database()
      .prepare(
        "INSERT INTO study_sessions(hash,key_id,created,touched,expires) VALUES(?,?,?,?,?)",
      )
      .bind(await hash(token), key.id, time, time, time + SESSION_MAX_MS),
    database()
      .prepare(
        "UPDATE study_access_keys SET uses=uses+1,last_used=? WHERE id=?",
      )
      .bind(now(), key.id),
    database()
      .prepare("DELETE FROM study_auth_limits WHERE minute<?")
      .bind(minute - 120),
  ]);
  return { token, idleMinutes: 10, maximumMinutes: 60 };
}

export async function participant(keyId: string) {
  return one("SELECT * FROM study_participants WHERE key_id=?", keyId);
}
export async function requireParticipant(request: Request) {
  const s = await session(request),
    p = await participant(s.key_id);
  if (!p)
    throw new StudyError(403, "Please consent before submitting a craving");
  return { s, p };
}
export async function workerStatus() {
  const row = await one(
    "SELECT value FROM study_controls WHERE name='worker_status'",
  );
  return parse(row?.value, {});
}
