"""Run one bounded subprocess; the independent kernel lease survives CLI detach."""

import builtins
import os
import subprocess
import sys
import time

lease = builtins.cravewise_lease
stage = os.environ["CRAVEWISE_STAGE"]
lease.begin()
try:
    remaining = int(2700 - (time.monotonic() - lease.started) - 30)
    if remaining <= 0:
        raise RuntimeError("Insufficient lease remaining")
    environment = {
        **os.environ,
        "PYTHONPATH": "/content/cravewise-distillation",
        "USE_TF": "0",
        "USE_FLAX": "0",
        "TOKENIZERS_PARALLELISM": "false",
        "CUBLAS_WORKSPACE_CONFIG": ":4096:8",
    }
    subprocess.run(
        [sys.executable, "-m", "research.cpu_distillation.stages", stage],
        env=environment,
        check=True,
        timeout=remaining,
    )
finally:
    lease.end()
