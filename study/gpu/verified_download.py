"""Bounded concurrent ranges for large pinned public files on slow connections."""

import hashlib
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx


def download(url, target: Path, size, expected, workers=6):
    if target.exists():
        with target.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() == expected:
                return
    cache = target.parent / (target.name + ".ranges")
    cache.mkdir(parents=True, exist_ok=True)
    block = 8 * 1024 * 1024
    # Reuse a contiguous prefix from an interrupted earlier download. The final
    # publisher hash still has to match before any model/wheel is accepted.
    old = target.with_suffix(target.suffix + ".part")
    seed = old if old.exists() else target
    if seed.exists():
        with seed.open("rb") as source:
            for start in range(0, seed.stat().st_size // block * block, block):
                chunk = cache / str(start)
                data = source.read(block)
                if not chunk.exists():
                    chunk.write_bytes(data)

    def part(start):
        end = min(start + block, size) - 1
        chunk = cache / str(start)
        if chunk.exists() and chunk.stat().st_size == end - start + 1:
            return
        for attempt in range(5):
            try:
                with httpx.Client(follow_redirects=True, timeout=120) as client:
                    response = client.get(
                        url, headers={"Range": f"bytes={start}-{end}"}
                    ).raise_for_status()
                if len(response.content) != end - start + 1:
                    raise ValueError("Unexpected byte range")
                if (
                    response.status_code == 206
                    and response.headers.get("content-range") != f"bytes {start}-{end}/{size}"
                ):
                    raise ValueError("Wrong response range")
                chunk.write_bytes(response.content)
                return
            except Exception:
                if attempt == 4:
                    raise
                time.sleep(min(2**attempt, 8))

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for index, _ in enumerate(pool.map(part, range(0, size, block)), 1):
            if index % 16 == 0:
                print(f"{target.name}: {min(index * block, size)}/{size}", flush=True)
    assembled = target.with_suffix(target.suffix + ".verified-part")
    with assembled.open("wb") as output:
        for start in range(0, size, block):
            with (cache / str(start)).open("rb") as source:
                shutil.copyfileobj(source, output)
    with assembled.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != expected:
            raise ValueError("Pinned publisher hash mismatch")
    assembled.replace(target)
    print(f"Verified {target.name}", flush=True)
