"""Outgoing HTTPS queue worker. No tunnel, listener, production DB or notes."""

import argparse
import ctypes
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "admin"), str(ROOT.parent / "backend")]
os.environ.update(
    {
        "SEMANTIC_VERIFIER_ENABLED": "false",
        "SEMANTIC_MODEL_DIR": str(ROOT.parent / "backend/.semantic-model"),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "TOKENIZERS_PARALLELISM": "false",
    }
)

from config import load_config  # noqa: E402 - local paths and offline env must precede imports
from local_pipeline import load, rank  # noqa: E402

from research.human_study.engine import (  # noqa: E402
    complete_pair,
    ingredient_options,
    metadata,
    prepare_search,
)


def parent_alive(pid):
    if not pid:
        return True
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x100000, False, pid)
    if not handle:
        return False
    try:
        return kernel.WaitForSingleObject(handle, 0) == 258
    finally:
        kernel.CloseHandle(handle)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=int)
    args = parser.parse_args()
    config = load_config()

    def post(path, value):
        request = urllib.request.Request(
            config["url"].rstrip("/") + "/api/study/worker/" + path,
            data=json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode(),
            headers={
                "Authorization": "Bearer " + config["worker"],
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "CraveWise-Study-Worker/1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.loads(response.read())

    heartbeat = {"ready": False, "ingredients": ingredient_options(), "metadata": metadata()}
    post("heartbeat", heartbeat)
    print("Loading pinned local CUDA models…", flush=True)
    pipeline = load(ROOT / ".sites-runtime/models")
    heartbeat["ready"] = True
    stop = threading.Event()

    def pulse():
        while not stop.is_set():
            try:
                post("heartbeat", heartbeat)
            except Exception:
                print("Heartbeat unavailable; retrying without recording request data.", flush=True)
            stop.wait(15)

    thread = threading.Thread(target=pulse, daemon=True)
    thread.start()
    started = last_job = time.monotonic()
    print("Live retrieval ready. Auto-stop: 30 minutes idle / 4 hours total.", flush=True)
    try:
        while (
            parent_alive(args.parent)
            and time.monotonic() - started < 14400
            and time.monotonic() - last_job < 1800
        ):
            try:
                job = post("claim", {})
                if job.get("idle"):
                    stop.wait(3)
                    continue
                last_job = time.monotonic()
                try:
                    prepared = prepare_search(job["constraints"])
                    gpu = rank(pipeline, prepared["gpu_input"]) if prepared["gpu_input"] else None
                    result = complete_pair(prepared, gpu)
                    result.pop("gpu_input", None)
                    # Retrying an identical completed lease is safe server-side.
                    for attempt in range(3):
                        try:
                            post(
                                "complete",
                                {"id": job["id"], "lease": job["lease"], "result": result},
                            )
                            break
                        except urllib.error.HTTPError as error:
                            if error.code in (409, 410):
                                break
                            if error.code < 500 and error.code != 429:
                                raise
                            if attempt == 2:
                                raise
                            stop.wait(2)
                except Exception as error:
                    status = (
                        f" HTTP {error.code}" if isinstance(error, urllib.error.HTTPError) else ""
                    )
                    print("Comparison failed: " + type(error).__name__ + status, flush=True)
                    try:
                        post("failed", {"id": job["id"], "lease": job["lease"]})
                    except Exception:
                        pass
                last_job = time.monotonic()
            except Exception:
                print("Study connection unavailable; retrying.", flush=True)
                stop.wait(10)
    finally:
        heartbeat["ready"] = False
        stop.set()
        thread.join(timeout=20)
        try:
            post("heartbeat", heartbeat)
        except Exception:
            pass
        print("Retrieval stopped; CUDA memory is released when this process exits.", flush=True)


if __name__ == "__main__":
    main()
