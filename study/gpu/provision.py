"""Resumable public weight provisioning; every file is pinned and hash checked."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from verified_download import download

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "backend"))


def provision(planner):
    import httpx

    from app.services import craving_plan, craving_reranker

    module = craving_plan if planner else craving_reranker
    directory = ROOT / ".sites-runtime/models" / ("verifier" if planner else "reranker")
    directory.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=90, follow_redirects=True) as client:
        records = (
            client.get(
                f"https://huggingface.co/api/models/{module.MODEL_ID}/revision/{module.MODEL_REVISION}?blobs=true"
            )
            .raise_for_status()
            .json()
        )
        if records["sha"] != module.MODEL_REVISION:
            raise ValueError("Unexpected revision")
        sizes = {r["rfilename"]: r["size"] for r in records["siblings"]}
        for name, expected in module.MODEL_FILES.items():
            target = directory / name
            download(
                f"https://huggingface.co/{module.MODEL_ID}/resolve/{module.MODEL_REVISION}/{name}?download=true",
                target,
                sizes[name],
                expected,
            )
    print(f"{directory.name}: all pinned files verified", flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(provision, [False, True]))
