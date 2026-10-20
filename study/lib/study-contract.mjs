export const CONSENT_VERSION = "cravewise-human-study-2026-10-20-v1";
export const DEFAULT_PREFERENCES = {
  budget: null,
  recipe_scope: "all",
  cook_now: false,
  available_ingredients: [],
  excluded_ingredients: [],
  restrictions: [],
};
export const RESTRICTIONS = [
  "pork",
  "beef",
  "chicken",
  "seafood",
  "dairy",
  "egg",
  "peanut",
  "soy",
  "gluten",
  "vegetarian",
  "vegan",
];
export const SCOPES = [
  "all",
  "meals",
  "main",
  "breakfast",
  "side",
  "snack",
  "dessert",
  "beverage",
  "component",
];
export const SESSION_IDLE_MS = 10 * 60 * 1000;
export const SESSION_MAX_MS = 60 * 60 * 1000;
export class StudyValidationError extends Error {}

export function validatePreferences(value) {
  if (!value || typeof value !== "object" || Array.isArray(value))
    throw new StudyValidationError("Invalid preferences");
  if (Object.keys(value).some((k) => !Object.hasOwn(DEFAULT_PREFERENCES, k)))
    throw new StudyValidationError("Unknown preference");
  const p = { ...DEFAULT_PREFERENCES, ...value };
  if (
    p.budget !== null &&
    (typeof p.budget !== "number" ||
      !Number.isFinite(p.budget) ||
      p.budget < 0 ||
      p.budget > 99999999.99 ||
      Math.round(p.budget * 100) / 100 !== p.budget)
  )
    throw new StudyValidationError(
      "Budget needs a nonnegative TWD amount with at most two decimal places",
    );
  if (!SCOPES.includes(p.recipe_scope) || typeof p.cook_now !== "boolean")
    throw new StudyValidationError("Invalid recipe scope or pantry mode");
  for (const k of [
    "available_ingredients",
    "excluded_ingredients",
    "restrictions",
  ]) {
    if (
      !Array.isArray(p[k]) ||
      p[k].length > (k === "restrictions" ? 20 : 200) ||
      p[k].some((s) => typeof s !== "string" || s.length < 1 || s.length > 120)
    )
      throw new StudyValidationError("Invalid ingredient or restriction list");
  }
  if (p.restrictions.some((s) => !RESTRICTIONS.includes(s)))
    throw new StudyValidationError("Unknown dietary restriction");
  return p;
}

export function validateNotes(value, limit = 2000) {
  if (typeof value !== "string" || value.length > limit)
    throw new StudyValidationError(
      `Notes must contain at most ${limit} characters`,
    );
  return value; // Deliberately retain whitespace, punctuation and the participant's wording.
}

export function validateOrder(order, expected) {
  if (
    !Array.isArray(order) ||
    order.length !== expected.length ||
    new Set(order).size !== order.length ||
    order.some((id) => !Number.isInteger(id) || !expected.includes(id))
  )
    throw new StudyValidationError("Retrieval changed feasible membership");
  return order;
}

export function selectedResult(
  ranking,
  delivered,
  judgments,
  selectedId,
  outcome,
) {
  if (outcome === "none") {
    if (selectedId !== null)
      throw new StudyValidationError(
        "A no-match answer cannot contain a selection",
      );
    return { selectedId: null, rank: null, outcome: "none" };
  }
  if (
    !["complete", "partial"].includes(outcome) ||
    !Number.isInteger(selectedId)
  )
    throw new StudyValidationError(
      "Choose a complete/partial match or no match",
    );
  const rank = ranking.indexOf(selectedId) + 1;
  if (!rank || !delivered.includes(selectedId))
    throw new StudyValidationError("Selected recipe was not presented");
  if (!judgments.some((j) => j.recipeId === selectedId && j.grade === outcome))
    throw new StudyValidationError("Save a matching recipe judgment first");
  return { selectedId, rank, outcome };
}

export function armSystem(firstOrder, ordinal, position) {
  const first = (firstOrder + ordinal) % 2 === 0 ? "minilm" : "gpu";
  return position === 0 ? first : first === "minilm" ? "gpu" : "minilm";
}

export function summarizeSearches(searches, arms, judgments = []) {
  const systems = {
    minilm: {
      completed: 0,
      topFive: 0,
      complete: 0,
      anyReviewed: 0,
      selectedRanks: [],
      reviewed: [],
    },
    gpu: {
      completed: 0,
      topFive: 0,
      complete: 0,
      anyReviewed: 0,
      selectedRanks: [],
      reviewed: [],
    },
  };
  let pairs = 0,
    bothFail = 0,
    minilmOnly = 0,
    gpuOnly = 0,
    bothSucceed = 0,
    incomplete = 0,
    failed = 0,
    preparing = 0,
    guarded = 0;
  for (const s of searches) {
    if (s.state === "failed") {
      failed++;
      continue;
    }
    if (["starting", "preparing"].includes(s.state)) {
      preparing++;
      continue;
    }
    const pair = arms.filter((a) => a.search_id === s.id);
    if (!["semantic", "weak_match"].includes(s.status)) {
      guarded++;
      continue;
    }
    for (const a of pair.filter((a) => a.submitted)) {
      const m = systems[a.system];
      m.completed++;
      m.reviewed.push(JSON.parse(a.delivered).length);
      if (a.selected_rank !== null) {
        m.anyReviewed++;
        m.selectedRanks.push(a.selected_rank);
        if (a.selected_rank <= 5) m.topFive++;
      }
      if (a.outcome === "complete") m.complete++;
    }
    if (pair.length !== 2 || pair.some((a) => !a.submitted)) {
      incomplete++;
      continue;
    }
    pairs++;
    const b = pair.find((a) => a.system === "minilm"),
      g = pair.find((a) => a.system === "gpu");
    const bs = b.selected_rank !== null && b.selected_rank <= 5,
      gs = g.selected_rank !== null && g.selected_rank <= 5;
    if (bs && gs) bothSucceed++;
    else if (bs) minilmOnly++;
    else if (gs) gpuOnly++;
    else bothFail++;
  }
  const explicit = {};
  for (const system of ["minilm", "gpu"]) {
    const eligible = arms.filter(
      (a) =>
        a.system === system &&
        searches.some(
          (s) =>
            s.id === a.search_id &&
            ["semantic", "weak_match"].includes(s.status),
        ),
    );
    const rows = judgments.filter(
      (j) => eligible.some((a) => a.id === j.arm_id) && j.grade !== "unjudged",
    );
    const top = rows.filter((j) => j.rank <= 5),
      positive = top.filter((j) => ["complete", "partial"].includes(j.grade));
    explicit[system] = {
      judgedRecipes: rows.length,
      judgedTopFiveRecipes: top.length,
      usefulJudgedTopFiveRecipes: positive.length,
      listsWithExplicitUsefulTopFive: new Set(positive.map((j) => j.arm_id))
        .size,
      listsWithExplicitCompleteTopFive: new Set(
        top.filter((j) => j.grade === "complete").map((j) => j.arm_id),
      ).size,
    };
  }
  return {
    systems,
    explicit,
    pairedTopFive: { pairs, bothSucceed, minilmOnly, gpuOnly, bothFail },
    incomplete,
    failed,
    preparing,
    guarded,
    interpretation:
      "Selected success is a lower bound from explicit selections; unselected recipes are unjudged. One participant is qualitative evidence, not population accuracy.",
  };
}
