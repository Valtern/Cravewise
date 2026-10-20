"use client";
import { useEffect, useRef, useState } from "react";
type Data = Record<string, any>;
type API = (path: string, method?: string, value?: Data) => Promise<Data>;

export function RecipeList({
  search,
  api,
  onSubmit,
  onError,
}: {
  search: Data;
  api: API;
  onSubmit: (s: Data) => void;
  onError: (s: string) => void;
}) {
  const [recipes, setRecipes] = useState<Data[]>([]),
    [drafts, setDrafts] = useState<Record<string, Data>>({});
  const [selected, setSelected] = useState<number | null>(null),
    [none, setNone] = useState(false),
    [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false),
    [loading, setLoading] = useState(true),
    [notesSaved, setNotesSaved] = useState(true),
    [saved, setSaved] = useState<Record<string, boolean>>({});
  const queues = useRef<Record<string, Promise<any>>>({}),
    notesQueue = useRef<Promise<any>>(Promise.resolve()),
    notesRef = useRef(notes),
    lastSent = useRef<Record<string, string>>({}),
    draftRef = useRef(drafts);
  const arm = search.activeArm;
  draftRef.current = drafts;
  notesRef.current = notes;
  function update(id: number, changes: Data) {
    setSaved((s) => ({ ...s, [id]: false }));
    setDrafts((d) => ({
      ...d,
      [id]: { ...(d[id] || { grade: "unjudged", notes: "" }), ...changes },
    }));
    if (changes.grade === "not_match" && selected === id) setSelected(null);
  }
  function save(id: string, draft: Data) {
    const value = {
      recipeId: Number(id),
      grade: draft.grade,
      notes: draft.notes,
    };
    lastSent.current[id] = JSON.stringify(draft);
    const next = (queues.current[id] || Promise.resolve())
      .catch(() => {})
      .then(() => api(`arms/${arm.id}/judgment`, "PUT", value))
      .then(() =>
        setSaved((s) => ({
          ...s,
          [id]: JSON.stringify(draftRef.current[id]) === JSON.stringify(draft),
        })),
      );
    queues.current[id] = next;
    return next;
  }
  async function loadMore() {
    setLoading(true);
    try {
      const result = await api(`arms/${arm.id}?offset=${recipes.length}`);
      if (!recipes.length) setNotes(result.notes || "");
      setRecipes((r) => [
        ...r,
        ...result.recipes.filter(
          (next: Data) => !r.some((old) => old.id === next.id),
        ),
      ]);
      setDrafts((d) => {
        const next = { ...d };
        for (const row of result.judgments)
          if (!next[row.recipeId]) {
            next[row.recipeId] = { grade: row.grade, notes: row.notes };
            lastSent.current[row.recipeId] = JSON.stringify(next[row.recipeId]);
          }
        return next;
      });
    } catch (e) {
      onError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    void loadMore();
  }, []);
  useEffect(() => {
    if (loading || busy) return;
    const timer = setTimeout(() => {
      notesQueue.current = notesQueue.current
        .catch(() => {})
        .then(async () => {
          await api(`arms/${arm.id}/notes`, "PUT", { notes });
          setNotesSaved(notesRef.current === notes);
        });
      void notesQueue.current.catch((e) => onError(e.message));
    }, 600);
    return () => clearTimeout(timer);
  }, [notes, loading, busy]);
  useEffect(() => {
    if (busy) return;
    const timer = setTimeout(() => {
      for (const [id, draft] of Object.entries(drafts))
        if (lastSent.current[id] !== JSON.stringify(draft))
          void save(id, draft).catch((e) => onError(e.message));
    }, 600);
    return () => clearTimeout(timer);
  }, [drafts, busy]);
  async function submit() {
    setBusy(true);
    try {
      await notesQueue.current.catch(() => {});
      await Promise.all(
        Object.values(queues.current).map((p) => p.catch(() => {})),
      );
      for (const [id, draft] of Object.entries(drafts)) await save(id, draft);
      const outcome = none ? "none" : drafts[selected!]?.grade;
      onSubmit(
        await api(`arms/${arm.id}/finish`, "POST", {
          selectedId: none ? null : selected,
          outcome,
          notes,
        }),
      );
    } catch (e) {
      onError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const canSelect =
    selected !== null &&
    ["complete", "partial"].includes(drafts[selected]?.grade);
  return (
    <section className="stack">
      <div className="results-header">
        <p className="eyebrow">Same craving · same preferences</p>
        <h1>Your {arm.position === 0 ? "first" : "second"} recipe list.</h1>
        <p className="query-quote">“{search.craving}”</p>
        <p>
          Open a recipe to check its ingredients and method. Rate any recipes
          you want, then choose one that works—or tell us none of those you
          reviewed did.
        </p>
        <span className="badge">
          List {arm.position + 1} of 2 · {search.total} feasible recipes
        </span>
      </div>
      {!["semantic", "weak_match"].includes(search.status) && (
        <p className="notice">
          {search.status === "no_candidates"
            ? "No recipes meet these food constraints. You can report no match, then change your preferences in another search."
            : "This wording triggered the existing query guidance, so semantic refinement wasn’t applied. Use the dietary controls for exclusions. This is recorded separately from model-quality comparisons."}
        </p>
      )}
      {recipes.map((recipe) => {
        const draft = drafts[recipe.id] || { grade: "unjudged", notes: "" };
        const sourceAt = recipe.instructions.search(
          /\n\n(?:Source:|Adapted from Wikibooks contributors:)/,
        );
        const method =
          sourceAt < 0
            ? recipe.instructions
            : recipe.instructions.slice(0, sourceAt);
        const sourceNotes =
          sourceAt < 0 ? "" : recipe.instructions.slice(sourceAt + 2);
        return (
          <article
            key={recipe.id}
            className={"recipe " + (selected === recipe.id ? "chosen" : "")}
          >
            <div className="recipe-head">
              <span className="rank" aria-label={`Rank ${recipe.rank}`}>
                {String(recipe.rank).padStart(2, "0")}
              </span>
              <div className="grow">
                <h2>{recipe.name}</h2>
                <p className="small muted">
                  {recipe.recipe_kind && <>{recipe.recipe_kind} · </>}
                  {recipe.prep_minutes ? `${recipe.prep_minutes} min · ` : ""}
                  {recipe.estimated_additional_cost === null
                    ? "Full cost unavailable"
                    : `About NT$${recipe.estimated_additional_cost} additional`}
                </p>
              </div>
              {selected === recipe.id && (
                <span className="selection-marker">Selected</span>
              )}
            </div>
            <details
              onToggle={(e) => {
                if (e.currentTarget.open)
                  void api(`arms/${arm.id}/detail`, "POST", {
                    recipeId: recipe.id,
                  }).catch((e) => onError(e.message));
              }}
            >
              <summary>Ingredients & cooking instructions</summary>
              <div className="recipe-body">
                <h3>Ingredients</h3>
                <ul className="ingredient-list">
                  {recipe.all_ingredients.map((i: Data, index: number) => (
                    <li key={index}>
                      {i.source_measure ||
                        [i.quantity, i.unit, i.name].filter(Boolean).join(" ")}
                      {i.source_measure &&
                        !i.source_measure
                          .toLowerCase()
                          .includes(i.name.toLowerCase()) && <> ({i.name})</>}
                      {i.optional && <span className="muted"> · optional</span>}
                    </li>
                  ))}
                </ul>
                <h3>Method</h3>
                <div className="instructions">{method}</div>
                {recipe.attribution && (
                  <p className="small muted">
                    {recipe.attribution.credit} ·{" "}
                    <a
                      href={recipe.attribution.source_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Original source
                    </a>{" "}
                    · {recipe.attribution.license_name}
                  </p>
                )}
                {sourceNotes && (
                  <details>
                    <summary>Source and ingredient notes</summary>
                    <div className="instructions small muted">
                      {sourceNotes}
                    </div>
                  </details>
                )}
              </div>
            </details>
            <fieldset disabled={busy}>
              <legend>How well does this recipe fit?</legend>
              <div className="judge-options">
                {[
                  ["complete", "Complete match"],
                  ["partial", "Partial match"],
                  ["not_match", "Doesn’t match"],
                ].map(([grade, label]) => (
                  <button
                    key={grade}
                    type="button"
                    className={
                      "judgment " + (draft.grade === grade ? "selected" : "")
                    }
                    aria-pressed={draft.grade === grade}
                    onClick={() => update(recipe.id, { grade })}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <label className="field notes">
                A note about this recipe{" "}
                <span className="muted">(optional)</span>
                <textarea
                  className="input"
                  rows={2}
                  maxLength={2000}
                  value={draft.notes}
                  onChange={(e) => update(recipe.id, { notes: e.target.value })}
                  placeholder="What fits? What’s missing?"
                />
              </label>
              <div className="row">
                <span className="small muted" role="status">
                  {drafts[recipe.id]
                    ? saved[recipe.id] !== false
                      ? "Feedback saved"
                      : "Saving feedback…"
                    : "Nothing judged yet"}
                </span>
                <button
                  type="button"
                  className={
                    "button " + (selected === recipe.id ? "" : "secondary")
                  }
                  disabled={!["complete", "partial"].includes(draft.grade)}
                  onClick={() => {
                    setSelected(recipe.id);
                    setNone(false);
                  }}
                >
                  {selected === recipe.id ? "Chosen ✓" : "Choose this recipe"}
                </button>
              </div>
            </fieldset>
          </article>
        );
      })}
      {loading && (
        <div className="panel loading" role="status">
          Loading recipes…
          <div className="skeleton" />
        </div>
      )}
      {!loading && recipes.length < search.total && (
        <button
          className="button secondary"
          disabled={busy}
          onClick={() => void loadMore()}
        >
          Browse the next five · ranks {recipes.length + 1}–
          {Math.min(recipes.length + 5, search.total)}
        </button>
      )}
      <div className="panel stack">
        <p className="small muted">
          {recipes.length} of {search.total} feasible recipes presented. You
          don’t have to browse them all.
        </p>
        <label className="checkbox-line">
          <input
            type="checkbox"
            checked={none}
            disabled={busy || loading}
            onChange={(e) => {
              setNone(e.target.checked);
              if (e.target.checked) setSelected(null);
            }}
          />
          No suitable recipe among those I reviewed
        </label>
        <label className="field">
          Feedback on this list <span className="muted">(optional)</span>
          <textarea
            className="input"
            rows={3}
            maxLength={2000}
            disabled={busy || loading}
            value={notes}
            onChange={(e) => {
              setNotesSaved(false);
              setNotes(e.target.value);
            }}
            placeholder="What was missing or unexpected?"
          />
        </label>
        <p className="small muted" role="status">
          {notesSaved ? "List notes saved" : "Saving list notes…"} · Wait for
          saved confirmation before switching away.
        </p>
        <p className="small muted">
          Your answer locks before you see the other list. Unselected recipes
          remain unjudged.
        </p>
        <button
          className="button"
          disabled={busy || loading || (!none && !canSelect)}
          onClick={() => void submit()}
        >
          {busy
            ? "Saving your response…"
            : arm.position === 0
              ? "Save & see the second list →"
              : "Save this list →"}
        </button>
      </div>
    </section>
  );
}
