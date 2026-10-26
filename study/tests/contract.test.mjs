import test from "node:test";
import assert from "node:assert/strict";
import {
  driverMessageSchema,
  invocationSchema,
} from "../scripts/connector-preview/protocol.mjs";
import {
  armSystem,
  selectedResult,
  summarizeSearches,
  validateNotes,
  validateOrder,
  validatePreferences,
} from "../lib/study-contract.mjs";

test("connector envelopes preserve nested arguments and result objects with patched Zod", () => {
  const invocation = {
    connectorId: "example",
    actionName: "inspect",
    arguments: { count: 2, nested: { enabled: true }, items: ["one", null] },
  };
  assert.deepEqual(invocationSchema.parse(invocation), invocation);
  const response = {
    jsonrpc: "2.0",
    id: "a21bee8f-8211-4010-8f81-22f35c420bd7",
    result: { content: [{ type: "text", text: "public fixture" }] },
  };
  assert.deepEqual(driverMessageSchema.parse(response), response);
});

test("connector envelopes reject arrays and extra authority fields", () => {
  const invocation = { connectorId: "example", actionName: "inspect", arguments: {} };
  for (const invalid of [
    { ...invocation, arguments: [] },
    { ...invocation, accountId: "untrusted" },
    { ...invocation, toolName: "untrusted" },
  ]) {
    assert.equal(invocationSchema.safeParse(invalid).success, false);
  }
});

test("inference failures and pending jobs stay separate from query guards", () => {
  const result = summarizeSearches(
    [
      { id: "failure", state: "failed", status: null },
      { id: "pending", state: "preparing", status: null },
      { id: "guard", state: "ready", status: "restriction_guidance" },
    ],
    [],
  );
  assert.equal(result.failed, 1);
  assert.equal(result.preparing, 1);
  assert.equal(result.guarded, 1);
  assert.equal(result.pairedTopFive.pairs, 0);
});

test("notes retain exact multiline participant text", () => {
  const raw = "  I wanted CRISPY.\nNot a wet sauce 😕  ";
  assert.equal(validateNotes(raw), raw);
  assert.throws(() => validateNotes("x".repeat(2001)));
});
test("preferences preserve no-limit and explicit-zero distinction", () => {
  assert.equal(validatePreferences({ budget: null }).budget, null);
  assert.equal(validatePreferences({ budget: 0 }).budget, 0);
  assert.throws(() =>
    validatePreferences(JSON.parse('{"constructor":"unexpected"}')),
  );
  for (const p of [
    { budget: -1 },
    { budget: 1.001 },
    { restrictions: ["unknown"] },
    { extra: true },
  ])
    assert.throws(() => validatePreferences(p));
});
test("selection cannot fabricate or relabel a viewed rank", () => {
  const order = [8, 7, 6, 5, 4, 3];
  const delivered = [8, 7, 6, 5, 4, 3];
  assert.deepEqual(
    selectedResult(
      order,
      delivered,
      [{ recipeId: 3, grade: "partial" }],
      3,
      "partial",
    ),
    { selectedId: 3, rank: 6, outcome: "partial" },
  );
  assert.throws(() =>
    selectedResult(
      order,
      [8],
      [{ recipeId: 3, grade: "partial" }],
      3,
      "partial",
    ),
  );
  assert.throws(() => selectedResult(order, delivered, [], 3, "complete"));
  assert.throws(() =>
    selectedResult(
      order,
      delivered,
      [{ recipeId: 3, grade: "partial" }],
      3,
      "complete",
    ),
  );
  assert.throws(() => selectedResult(order, delivered, [], 8, "none"));
  assert.equal(selectedResult(order, delivered, [], null, "none").rank, null);
});
test("both systems retain all feasible ids, including tail", () => {
  assert.deepEqual(validateOrder([3, 1, 2], [1, 2, 3]), [3, 1, 2]);
  assert.throws(() => validateOrder([1, 1, 2], [1, 2, 3]));
  assert.throws(() => validateOrder([1, 2, 4], [1, 2, 3]));
});
test("order alternates without revealing a model", () => {
  assert.equal(armSystem(0, 0, 0), "minilm");
  assert.equal(armSystem(0, 0, 1), "gpu");
  assert.equal(armSystem(0, 1, 0), "gpu");
});
test("unselected and uncompleted lists never turn into relevance negatives", () => {
  const searches = [
    { id: "a", status: "semantic" },
    { id: "b", status: "restriction_guidance" },
    { id: "c", status: "semantic" },
  ];
  const arms = [
    {
      search_id: "a",
      system: "minilm",
      submitted: "now",
      selected_rank: 6,
      outcome: "partial",
      delivered: "[1,2,3,4,5,6]",
    },
    {
      search_id: "a",
      system: "gpu",
      submitted: "now",
      selected_rank: 1,
      outcome: "complete",
      delivered: "[1,2,3,4,5]",
    },
  ];
  const result = summarizeSearches(searches, arms);
  assert.equal(result.systems.minilm.topFive, 0);
  assert.equal(result.systems.minilm.anyReviewed, 1);
  assert.equal(result.pairedTopFive.gpuOnly, 1);
  assert.equal(result.incomplete, 1);
  assert.equal(result.guarded, 1);
});

test("explicit positive in top five counts even when a farther recipe was selected", () => {
  const result = summarizeSearches(
    [{ id: "s", status: "semantic" }],
    [
      {
        id: "a",
        search_id: "s",
        system: "gpu",
        submitted: "now",
        selected_rank: 7,
        outcome: "partial",
        delivered: "[1,2,3,4,5,6,7]",
      },
    ],
    [
      { arm_id: "a", rank: 2, grade: "complete" },
      { arm_id: "a", rank: 3, grade: "not_match" },
      { arm_id: "a", rank: 4, grade: "unjudged" },
      { arm_id: "a", rank: 7, grade: "partial" },
    ],
  );
  assert.equal(result.systems.gpu.topFive, 0);
  assert.equal(result.explicit.gpu.judgedTopFiveRecipes, 2);
  assert.equal(result.explicit.gpu.usefulJudgedTopFiveRecipes, 1);
  assert.equal(result.explicit.gpu.listsWithExplicitCompleteTopFive, 1);
});
