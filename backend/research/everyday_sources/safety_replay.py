"""Replay the Phase 1 safety bundle on the evaluated catalog in in-memory SQLite."""

import argparse
import gzip
import hashlib
import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.data.promote_phase1_safety import DATA, promote_phase1_safety
from research.culinary_cards.catalog_replay import meal_counts, seed_public, snapshot_database
from research.phase1.snapshot import encoded, load


def replay(baseline):
    if len(baseline["recipes"]) != 927:
        raise ValueError("Expected the evaluated 927-recipe Phase 1 catalog")
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            originals = seed_public(session, baseline)
            preview = promote_phase1_safety(session)
            apply = promote_phase1_safety(session, dry_run=False)
            retry = promote_phase1_safety(session, dry_run=False)
            assert preview == apply and retry == {"recipes_updated": 0, "required_water_rows": 0}
            clock = datetime.fromisoformat(baseline["captured_at"])
            counts = meal_counts(session, clock)
            snapshot = snapshot_database(session, baseline)
            snapshot["environment"] = "isolated-phase1-catalog-safety-replay"
            assert len(originals) == len(snapshot["recipes"]) == 927
    finally:
        engine.dispose()
    return snapshot, {"preview": preview, "apply": apply, "retry": retry, "scenarios": counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    if len({p.resolve() for p in (args.baseline, args.snapshot, args.report)}) != 3:
        parser.error("Use separate paths for the baseline and both outputs")
    baseline, before_hash = load(args.baseline)
    snapshot, report = replay(baseline)
    raw = json.dumps(snapshot, default=encoded, sort_keys=True, ensure_ascii=False).encode()
    report = {
        "before_sha256": before_hash,
        "after_sha256": hashlib.sha256(raw).hexdigest(),
        "safety_bundle_sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
        "price_clock": baseline["captured_at"],
        **report,
    }
    with args.snapshot.open("xb") as stream:
        stream.write(gzip.compress(raw, mtime=0))
    with args.report.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
