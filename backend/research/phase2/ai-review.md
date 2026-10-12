# AI-assisted relevance review — 12 October 2026

At the user's request, Codex reviewed the selected dense ranker's top five
recipes for every query: 24 queries and 120 query/recipe pairs. The reviewer read
the actual ingredient identities and authored methods from the frozen catalog,
including timing caveats. `ai_review.csv` records each rating and its reason.

Reviewer: Codex, the same AI engineering agent that implemented the feature.
This review was unblinded: ranking identities and earlier diagnostic results
were already visible. It is model-generated qualitative evidence, not human
judgment, independent review, an unbiased holdout or proof of customer relevance.
It was performed after selecting the ranker and was not used to tune weights.
The blank blinded human sheet remains available for a later independent researcher.

Rubric: 2 = strong plausible match for the major stated preferences supported
by recipe evidence; 1 = partial match or an important unsupported preference;
0 = unrelated or contradictory to a central preference. Subjective comfort,
lightness and satisfaction cannot be verified from text alone. A strong rating
does not certify nutrition, allergies, total readiness or eating quality.

The audit found **41 strong, 69 partial and 10 poor matches** among 120 results.
The first result was strong for 19/24 queries and partial for 5/24. These are
descriptive counts for one selected ranker; no AI-rated baseline comparison or
nDCG claim is made because the full feasible set was not AI-rated.

Notable findings:

- Crispy chicken wings have a cornmeal coating and deep-frying method; chilled
  noodle salads explicitly refrigerate pasta; mushroom penne contains both
  requested components. These are credible successful examples.
- All five creamy-chicken results match chicken but lack clear creamy texture.
  Chicken Soup with Cream and Lemon exists but ranks 11th. Its omission from the
  first page's leading results exposes attribute dilution.
- All five smoky-fire results contain beef but describe oven, pan or soup
  methods. A charcoal-grilled chicken with smoked paprika exists in the catalog.
  Broad protein similarity dominates the requested preparation method.
- A half-hour dinner query returns two source-timed meals first, but the fourth
  result requires 60 minutes of baking. Similarity does not compare numerical
  time reliably. Many records have no structured time, and some recorded times
  represent active preparation rather than readiness.
- Smooth orange soup places blended carrot soup third, behind two unblended
  chicken soups. Neither containing carrot nor having cream proves smoothness.
- The property proxy overstates some matches: green beans differ from the likely
  filling pulse intent; wheat bran is not oats; a cooled boiled salad is not
  necessarily crunchy; a thin crepe is not a fluffy pancake. The audit therefore
  yields 41 strong matches versus 56 full-property proxy hits. The two rubrics
  measure different things and must not be merged.
- The citrus-drink query ranks a 30-day fermented wine second. Its citrus appears
  in ingredients but not the authored addition steps. Alcohol and readiness were
  not requested restrictions; this is nevertheless a practical relevance caveat.

The current ranker is useful for broad discovery but imperfect for combinations,
specific texture, method and numerical time. Do not advertise it as reliably
understanding every attribute. The next experiment should collect independent
blinded ratings, add natural customer queries and assess evidence-grounded
descriptor/reranker alternatives against a fresh evaluation set. Avoid tuning
against the already inspected held-out queries.
