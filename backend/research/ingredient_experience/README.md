# Ingredient experience evidence

See [the implementation and findings](../../../docs/ingredient-experience.md).

- `audit.py` / `audit.json`: frozen identity, usage and binary co-occurrence audit.
- `presentation-review.json`: primary editorial decisions, source-backed search
  terms, explicit common staples, unresolved identities and four bounded herb rules.
- `category-review.json`: every canonical name assigned exactly once; records 61
  reviewed changes and the unsuccessful AGY review status.
- `build.py`: deterministic evidence extraction and runtime metadata build.
- `transformation.json`: source hashes, original expressions, display provenance
  and every admitted search-term evidence record.
- `build_font.py`: optional offline font subsetting tool; FontTools is a separate
  authoring dependency, not part of API serving. See `assets/fonts/README.md`.
- `verification.json`: engineering checks, reproduction and document preservation.

Run the two audit/build modules from `backend/`. Source and output JSON use UTF-8
and LF. Review inputs are deliberate decisions; the builder never infers mergers,
aliases for hard matching, purchase quantities or substitution eligibility.

No customer rows, credentials, personal pantry records, model weights, full font
sources or temporary build environments belong in these artifacts.
