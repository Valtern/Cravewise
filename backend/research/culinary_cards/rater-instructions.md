# Rater instructions

For each craving, consider the stated constraints and the original recipe evidence shown. Judge whether the finished dish would satisfy the craving, not whether the source repeats every adjective. Do not infer allergy, dietary or budget safety from a culinary description. The candidate list is a pooled sample, not the whole catalog.

- **2 — Complete:** fits the key expectations; you would happily cook it for this craving.
- **1 — Useful compromise:** helpful despite a minor difference or missing detail.
- **0 — Mismatch:** wrong dish, form, temperature, or another essential expectation.
- **Unresolved:** the evidence or craving is too ambiguous to judge; do not guess.

For each card also record source contradiction **yes / no / unknown** and a brief reason when contradicted or unresolved. Record elapsed review time. Work independently, without model names or another rater's answers. Keep the opaque card ID intact. A coordinator compares the preassigned overlapping cases, retains both original reviews, and adjudicates disagreements. A separate review of the full eligible catalog is needed before labeling a craving unanswerable; missing a complete item in this sample does not establish absence. A separate review is also needed for any clarification or no-match message.

Record locally as one row per card: `query_id, card_id, grade (0/1/2/unresolved), source_contradiction (yes/no/unknown), reason, reviewer, seconds`. Do not include identifying information in the packet or send it to an external service. The private ID mapping remains with the coordinator. The requested four-rater 15% overlap and time budget are planning targets, not completed measurements.

## Offline review support

The separate `backend/research/culinary_review_tool/` builds four blind, resumable local assignments. The demonstration packet is development-only and contains no human grades. Overlap is defined as the fraction of unique query–card pairs assigned to exactly two different reviewers; assignment counts and the preassigned overlap are recorded with the kit. Reviewers export independently using anonymous codes. A coordinator retains original records and separately adjudicates before converting numeric grades with the private mapping; unresolved or missing grades must not be silently converted. Review time is visible, focused time while the timer runs, including focused idle time; pause for breaks. Full-scope answerability and clarification review remain separate.
