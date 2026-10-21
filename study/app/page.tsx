"use client";

import { useEffect, useRef, useState } from "react";
import { CONSENT_VERSION, DEFAULT_PREFERENCES } from "@/lib/study-contract.mjs";
import { Preferences } from "@/components/study/preferences";
import { RecipeList } from "@/components/study/recipe-list";
type Data = Record<string, any>;

export default function Study() {
  const [token, setToken] = useState(""),
    [key, setKey] = useState(""),
    [state, setState] = useState<Data | null>(null);
  const [preferences, setPreferences] = useState<Data>(DEFAULT_PREFERENCES),
    [search, setSearch] = useState<Data | null>(null);
  const [metadata, setMetadata] = useState<Data | null>(null),
    [craving, setCraving] = useState("");
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [research, setResearch] = useState(false),
    [training, setTraining] = useState(false),
    [overallSaved, setOverallSaved] = useState(true),
    [overall, setOverall] = useState("");
  const [privacy, setPrivacy] = useState(false),
    [withdraw, setWithdraw] = useState(false),
    [message, setMessage] = useState("");
  const lastInput = useRef(Date.now()),
    overallQueue = useRef<Promise<any>>(Promise.resolve()),
    overallRef = useRef(overall),
    tokenRef = useRef("");
  overallRef.current = overall;

  async function api(path: string, method = "GET", value?: Data, auth = token) {
    const response = await fetch("/api/study/" + path, {
      method,
      cache: "no-store",
      credentials: "omit",
      headers: {
        "Content-Type": "application/json",
        ...(auth ? { Authorization: "Bearer " + auth } : {}),
      },
      body: value ? JSON.stringify(value) : undefined,
    });
    const data = (await response.json()) as Data;
    if (!response.ok) {
      if (response.status === 401 && auth === tokenRef.current) lock(false);
      throw Error(data.error || "The study could not save that request");
    }
    return data;
  }
  function lock(notify = true) {
    const previous = tokenRef.current;
    tokenRef.current = "";
    setToken("");
    setState(null);
    setSearch(null);
    setKey("");
    setPrivacy(false);
    if (notify)
      setMessage(
        "Session locked. Enter your key to continue with your saved preferences and feedback.",
      );
    if (previous)
      void fetch("/api/study/logout", {
        method: "POST",
        credentials: "omit",
        keepalive: true,
        headers: {
          Authorization: "Bearer " + previous,
          "Content-Type": "application/json",
        },
        body: "{}",
      });
  }
  async function refresh(auth = token) {
    const data = await api("state", "GET", undefined, auth);
    setState(data);
    if (data.preferences) setPreferences(data.preferences);
    setSearch(data.current || null);
    if (data.current) setOverall(data.current.overallNotes || "");
  }
  async function action(task: () => Promise<void>) {
    setError("");
    setBusy(true);
    try {
      await task();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (!token) return;
    lastInput.current = Date.now();
    const touch = () => {
      lastInput.current = Date.now();
    };
    const hide = () => {
      if (document.visibilityState === "hidden") lock();
    };
    const leave = () => lock();
    for (const event of ["pointerdown", "keydown", "scroll"])
      window.addEventListener(event, touch, { passive: true });
    document.addEventListener("visibilitychange", hide);
    window.addEventListener("pagehide", leave);
    const timer = setInterval(() => {
      if (Date.now() - lastInput.current >= 10 * 60 * 1000) lock();
    }, 10000);
    return () => {
      clearInterval(timer);
      for (const event of ["pointerdown", "keydown", "scroll"])
        window.removeEventListener(event, touch);
      document.removeEventListener("visibilitychange", hide);
      window.removeEventListener("pagehide", leave);
    };
  }, [token]);
  useEffect(() => {
    if (!token || !state?.consented) return;
    const check = () =>
      void api("metadata")
        .then(setMetadata)
        .catch((e) => setError(e.message));
    check();
    const timer = setInterval(check, 30000);
    return () => clearInterval(timer);
  }, [token, state?.consented]);
  useEffect(() => {
    if (!token || !search || !["starting", "preparing"].includes(search.state))
      return;
    const timer = setTimeout(
      () =>
        void api("searches/" + search.id)
          .then(setSearch)
          .catch((e) => setError(e.message)),
      2500,
    );
    return () => clearTimeout(timer);
  }, [token, search]);
  useEffect(() => {
    if (
      !token ||
      busy ||
      !search ||
      search.activeArm ||
      search.completed ||
      search.state !== "ready"
    )
      return;
    const timer = setTimeout(() => {
      overallQueue.current = overallQueue.current
        .catch(() => {})
        .then(async () => {
          await api(`searches/${search.id}/notes`, "PUT", { notes: overall });
          setOverallSaved(overallRef.current === overall);
        });
      void overallQueue.current.catch((e) => setError(e.message));
    }, 600);
    return () => clearTimeout(timer);
  }, [
    token,
    search?.id,
    search?.activeArm?.id,
    search?.completed,
    overall,
    busy,
  ]);

  const progress = !token
    ? 0
    : !state?.consented
      ? 0
      : search?.activeArm
        ? search.activeArm.position + 2
        : search && !search.completed
          ? 4
          : 1;
  return (
    <main className="shell">
      <header className="masthead">
        <a className="brand" href="/" aria-label="CraveWise Taste Study home">
          <span className="brandmark" aria-hidden="true">
            c<span>↗</span>
          </span>
          <span>
            CraveWise<small>TASTE STUDY</small>
          </span>
        </a>
        {token && (
          <button className="link-button" onClick={() => lock()}>
            Lock session
          </button>
        )}
      </header>
      <nav className="progress" aria-label="Study progress">
        {["Your craving", "First list", "Second list"].map((text, i) => (
          <span
            key={text}
            className={
              "step " +
              (progress === i + 1 ? "active" : progress > i + 1 ? "done" : "")
            }
          >
            <span>{i + 1}</span>
            {text}
          </span>
        ))}
      </nav>
      {message && (
        <p className="notice" role="status">
          {message}
        </p>
      )}
      {error && (
        <div className="error" role="alert">
          {error}
          <button className="link-button" onClick={() => setError("")}>
            Dismiss
          </button>
        </div>
      )}

      {!token && (
        <section className="panel consent">
          <p className="eyebrow">A little taste test</p>
          <h1>
            Find what you’re
            <br />
            really craving.
          </h1>
          <p>
            Try two recipe lists, one at a time. Tell us what fits, what
            doesn’t, and what you hoped to find.
          </p>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              void action(async () => {
                const result = await api("login", "POST", { key }, "");
                tokenRef.current = result.token;
                setToken(result.token);
                setKey("");
                setMessage("");
                await refresh(result.token);
              });
            }}
          >
            <label className="field">
              Your study key
              <input
                className="input"
                type="password"
                autoComplete="off"
                spellCheck={false}
                value={key}
                onChange={(e) => setKey(e.target.value)}
                placeholder="CW-…"
                required
                maxLength={100}
              />
            </label>
            <button className="button" disabled={busy || !key}>
              {busy ? "Checking your key…" : "Enter the study →"}
            </button>
          </form>
          <p className="small muted">
            Ask the researcher for a key. Enter it on every visit or refresh.
            Switching away locks the session, too.
          </p>
        </section>
      )}

      {token && state && !state.consented && (
        <section className="panel consent">
          <p className="eyebrow">Before we begin</p>
          <h1>
            Your appetite.
            <br />
            Your honest opinion.
          </h1>
          <p>
            This is a voluntary recipe-search study. Both lists use the same
            craving and food constraints. Their identities stay hidden to help
            make the comparison fair.
          </p>
          <div className="privacy">
            <p>
              <strong>What we save</strong>
              <br />
              An anonymous ID, your craving and preferences, recipe rankings,
              choices and written feedback. Don’t include names, contact details
              or other sensitive information.
            </p>
            <p>
              <strong>Where it goes</strong>
              <br />
              Feedback is stored in this website’s separate research database.
              The researcher’s laptop processes your craving and preferences for
              live retrieval. Notes are saved in your own words.
            </p>
            <p>
              <strong>You stay in control</strong>
              <br />
              You can stop, download your data, or withdraw from “My data”
              below. Records are retained for up to 90 days. A deletion marker
              lets the researcher remove your rows from earlier exports.
            </p>
          </div>
          <label className="checkbox-line">
            <input
              type="checkbox"
              checked={research}
              onChange={(e) => setResearch(e.target.checked)}
            />
            I agree to take part and have my responses used for this research.
          </label>
          <label className="checkbox-line">
            <input
              type="checkbox"
              checked={training}
              onChange={(e) => setTraining(e.target.checked)}
            />
            Optional: my responses may also be used for future retrieval-model
            training.
          </label>
          <button
            className="button"
            disabled={!research || busy}
            onClick={() =>
              void action(async () => {
                await api("consent", "POST", {
                  version: CONSENT_VERSION,
                  research: true,
                  training,
                });
                await refresh();
              })
            }
          >
            {busy ? "Saving your choice…" : "I’m ready to begin →"}
          </button>
          <p className="small muted">
            Use your own key each time. Sharing a key combines responses into
            one anonymous record and signs out the other session.
          </p>
        </section>
      )}

      {token && state?.consented && !search && (
        <div className="two-column">
          <section className="panel stack">
            <p className="eyebrow">What sounds good?</p>
            <h1>Start with a craving.</h1>
            <p>
              Describe what you want to eat in your own words. Specific details
              are welcome.
            </p>
            <form
              className="stack"
              onSubmit={(e) => {
                e.preventDefault();
                void action(async () => {
                  const next = await api("searches", "POST", {
                    craving,
                    preferences,
                    requestId: crypto.randomUUID(),
                  });
                  setSearch(next);
                  setOverall("");
                });
              }}
            >
              <label className="field" htmlFor="craving">
                I’m in the mood for…
                <textarea
                  id="craving"
                  rows={5}
                  className="input craving-input"
                  maxLength={300}
                  minLength={3}
                  value={craving}
                  onChange={(e) => setCraving(e.target.value)}
                  placeholder="Use your own craving. What matters to you today?"
                  required
                />
              </label>
              <div className="row muted small">
                <span>Your own words, up to 300 characters</span>
                <span>{craving.length}/300</span>
              </div>
              <button
                className="button"
                disabled={
                  busy || craving.trim().length < 3 || !metadata?.online
                }
              >
                {busy
                  ? "Preparing your comparison…"
                  : !metadata
                    ? "Connecting to recipe search…"
                    : !metadata.online
                      ? "Study session currently offline"
                      : "Find my recipes →"}
              </button>
            </form>
            {metadata && !metadata.online && (
              <p className="notice">
                The researcher’s retrieval laptop is offline or starting. Please
                return during an open testing session. Your saved feedback
                remains available.
              </p>
            )}
            <p className="small muted">
              You’ll review five recipes first. You can browse farther if you
              need to.
            </p>
            {state.history?.length > 0 && (
              <details>
                <summary>Previous searches ({state.history.length})</summary>
                {state.history.map((h: Data) => (
                  <div className="history-item" key={h.id}>
                    <span>{h.craving}</span>
                    <span className="badge">
                      {h.completed
                        ? "Saved"
                        : h.state === "failed"
                          ? "Inference failed"
                          : "In progress"}
                    </span>
                  </div>
                ))}
              </details>
            )}
          </section>
          <Preferences
            value={preferences}
            onChange={setPreferences}
            ingredients={metadata?.ingredients || []}
            catalog={metadata?.catalog}
          />
        </div>
      )}

      {token && search && ["starting", "preparing"].includes(search.state) && (
        <section className="panel loading" aria-live="polite">
          <p className="eyebrow">Making a fair comparison</p>
          <h1>Finding your recipes.</h1>
          <p>
            We’re preparing both lists from the same craving and preferences
            before showing either one.
          </p>
          <div className="skeleton" />
          <div className="skeleton" />
          <div className="skeleton" />
          <p className="small muted">
            The first live search can take a few minutes while retrieval starts.
            Keep this page open; switching away requires your key again.
          </p>
          {error && (
            <button
              className="button secondary"
              onClick={() =>
                void action(async () =>
                  setSearch(await api("searches/" + search.id)),
                )
              }
            >
              Check again
            </button>
          )}
        </section>
      )}
      {token && search?.state === "failed" && (
        <section className="panel">
          <h1>This comparison couldn’t finish.</h1>
          <p>
            We couldn’t obtain both live lists. We haven’t substituted one list
            for the other.
          </p>
          <button
            className="button"
            onClick={() => {
              setSearch(null);
              setError("");
            }}
          >
            Try another search
          </button>
        </section>
      )}
      {token && search?.state === "ready" && search.activeArm && (
        <RecipeList
          key={search.activeArm.id}
          search={search}
          api={api}
          onSubmit={setSearch}
          onError={setError}
        />
      )}
      {token &&
        search?.state === "ready" &&
        !search.activeArm &&
        !search.completed && (
          <section className="panel consent stack">
            <p className="eyebrow">Both lists reviewed</p>
            <h1>Anything we missed?</h1>
            <p>
              What were you expecting? What qualities were missing, or what made
              a recipe work for you?
            </p>
            <label className="field">
              Overall search feedback <span className="muted">(optional)</span>
              <textarea
                className="input"
                value={overall}
                onChange={(e) => {
                  setOverallSaved(false);
                  setOverall(e.target.value);
                }}
                rows={5}
                maxLength={2000}
                placeholder="A short note is enough. Your original words will be saved."
              />
            </label>
            <p className="small muted" role="status">
              {overallSaved ? "Search notes saved" : "Saving search notes…"} ·
              Wait for saved confirmation before switching away.
            </p>
            <button
              className="button"
              disabled={busy}
              onClick={() =>
                void action(async () => {
                  await overallQueue.current.catch(() => {});
                  await api(`searches/${search.id}/finish`, "POST", {
                    notes: overall,
                  });
                  setSearch({ ...search, completed: true });
                })
              }
            >
              {busy ? "Saving…" : "Save this comparison →"}
            </button>
          </section>
        )}
      {token && search?.completed && (
        <section className="panel consent stack">
          <span className="badge">Comparison saved</span>
          <h1>Thanks for your taste.</h1>
          <p>
            Your choices and original feedback are saved. Try another craving;
            your pantry and preferences will stay selected.
          </p>
          <div className="stack">
            {search.submitted.map((a: Data) => (
              <div className="history-item" key={a.position}>
                <strong>List {a.position + 1}</strong>
                <span>
                  {a.outcome === "none"
                    ? "No suitable recipe among those reviewed"
                    : `${a.outcome === "complete" ? "Complete" : "Partial"} match at rank ${a.selectedRank}`}
                </span>
              </div>
            ))}
          </div>
          <button
            className="button"
            onClick={() => {
              setCraving("");
              setSearch(null);
              setOverall("");
              void refresh();
            }}
          >
            Try another craving →
          </button>
        </section>
      )}

      {token && state?.consented && (
        <footer className="study-footer">
          <button className="link-button" onClick={() => setPrivacy(!privacy)}>
            My data & privacy
          </button>
          <span className="small muted">
            Anonymous participant {state.participantId.slice(0, 8)}
          </span>
          {privacy && (
            <div className="panel stack">
              <h2>Your research data</h2>
              <p>
                Unselected recipes aren’t treated as dislikes. Only explicit
                judgments and notes are feedback. Food constraints rely on the
                catalog’s ingredient and dietary annotations.
              </p>
              <button
                className="button secondary"
                onClick={() =>
                  void action(async () => {
                    const manifest = await api("receipt");
                    const lines = [JSON.stringify(manifest) + "\n"];
                    for (const searchId of manifest.searchIds) {
                      lines.push(
                        JSON.stringify(
                          await api("receipt?searchId=" + searchId),
                        ) + "\n",
                      );
                    }
                    const link = document.createElement("a");
                    link.href = URL.createObjectURL(
                      new Blob(lines, { type: "application/x-ndjson" }),
                    );
                    link.download = "my-cravewise-study-data.jsonl";
                    link.click();
                    URL.revokeObjectURL(link.href);
                  })
                }
              >
                Download my data
              </button>
              <label className="checkbox-line">
                <input
                  type="checkbox"
                  checked={withdraw}
                  onChange={(e) => setWithdraw(e.target.checked)}
                />
                I want to withdraw and delete all my study searches and notes.
              </label>
              <button
                className="button danger"
                disabled={!withdraw || busy}
                onClick={() =>
                  void action(async () => {
                    const result = await api("withdraw", "POST", {
                      confirm: "DELETE",
                    });
                    lock(false);
                    setMessage(
                      `Withdrawn. Your study records were deleted. Deletion reference: ${result.participantId}`,
                    );
                  })
                }
              >
                Withdraw my data
              </button>
              <p className="small muted">
                Revoking a key and withdrawing data are separate. Ask the
                researcher to apply your deletion reference to copies already
                exported.
              </p>
            </div>
          )}
        </footer>
      )}
      <footer className="endnote">
        CraveWise · A temporary recipe retrieval study
        <br />
        <span>
          Recipes come from a fixed catalog. Estimated costs use reference
          prices.
        </span>
      </footer>
    </main>
  );
}
