"""Build the public frozen recipe index and query cohorts for the Android prototype."""

import argparse
import json
import struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np

from app.services.source_evidence import source_text
from research.cpu_distillation.data import read
from research.known_item.dataset import frozen_catalog

ROOT = Path(__file__).resolve().parents[1]
INSTRUCTION = (
    "Given a food craving, retrieve recipes that satisfy its ingredients, "
    "preparation and serving requirements."
)
DIMENSION = 1024


def embed(text):
    # The locally running, pinned Q8 server inserts the publisher's EOS token.
    request = Request(
        "http://127.0.0.1:18761/v1/embeddings",
        data=json.dumps({"input": text, "encoding_format": "float"}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=180) as response:
        data = json.load(response)
    vector = np.asarray(data["data"][0]["embedding"], dtype="<f4")
    if (
        vector.shape != (DIMENSION,)
        or not np.isfinite(vector).all()
        or not np.isclose(np.linalg.norm(vector), 1, atol=1e-4)
    ):
        raise ValueError("Unexpected embedding")
    return vector


def cases():
    broad = [(q["id"], q["query"]) for q in read(ROOT / "source_choices/fresh.json")]
    old = [
        (q["id"], q["text"])
        for q in read(ROOT / "dish_stage/results.json.gz")["rows"]
        if q["kind"] == "consumed"
    ]
    known = [
        (q["id"], q["text"]) for q in read(ROOT / "known_item/final-output.json.gz")["results"]
    ]
    assert len(broad) == 64 and len(old) == 48 and len(known) == 192
    rows = broad + old + known
    assert len({k for k, _ in rows}) == len(rows)
    return rows


def build(destination):
    destination.mkdir(exist_ok=True, parents=True)
    _, sha, recipes, ids = frozen_catalog()
    assert sha == read(ROOT / "source_choices/rankings.json.gz")["snapshot_sha256"]
    assert len(ids) == len(set(ids)) == 884
    docs = [source_text(recipes[i]) for i in ids]
    output = destination / "index.partial"
    with output.open("wb") as stream, ThreadPoolExecutor(max_workers=2) as pool:
        stream.write(struct.pack("<II", len(ids), DIMENSION))
        for n, (rid, vector) in enumerate(zip(ids, pool.map(embed, docs), strict=True), 1):
            stream.write(struct.pack("<I", rid) + vector.tobytes())
            if n % 100 == 0:
                print(f"{n}/{len(ids)} recipe vectors", flush=True)
    output.replace(destination / "index.bin")
    rows = cases()
    for name, pairs in (("names.tsv", [(i, recipes[i].name) for i in ids]), ("queries.tsv", rows)):
        assert all(not set("\r\n\t").intersection(str(x)) for row in pairs for x in row)
        (destination / name).write_bytes(
            "".join(f"{key}\t{text}\n" for key, text in pairs).encode()
        )
    # Only an OS/backend parity reference. Never use host measurements for handset performance.
    with ThreadPoolExecutor(max_workers=2) as pool:
        vectors = list(pool.map(embed, [f"Instruct: {INSTRUCTION}\nQuery: {q}" for _, q in rows]))
    np.save(destination / "host-query-vectors.npy", np.stack(vectors), allow_pickle=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
