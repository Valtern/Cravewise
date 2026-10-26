"""Executed once by Colab CLI after uploading the public-only archive."""

import builtins
import hashlib
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path


def bootstrap():
    if hasattr(builtins, "cravewise_lease"):
        raise RuntimeError("An existing lease must not be reset or extended")
    root = Path("/content/cravewise-distillation")
    bundle = Path("/content/cravewise-public.zip")
    if hashlib.sha256(bundle.read_bytes()).hexdigest() != os.environ["CRAVEWISE_BUNDLE_SHA256"]:
        raise ValueError("Public bundle checksum mismatch")
    with zipfile.ZipFile(bundle) as archive:
        for name in archive.namelist():
            target = (root / name).resolve()
            if not target.is_relative_to(root) or name.startswith("/"):
                raise ValueError("Unsafe bundle member")
        archive.extractall(root)
    sys.path.insert(0, str(root))
    from google.colab.runtime import unassign

    from research.cpu_distillation.lifecycle import Lease

    builtins.cravewise_lease = Lease(unassign)
    builtins.cravewise_started = time.monotonic()
    lease = builtins.cravewise_lease
    lease.begin()
    try:
        import torch

        if not os.environ.get("TBE_RUNTIME_ADDR"):
            raise RuntimeError("Supported Colab runtime release service is unavailable")
        if not torch.cuda.is_available() or "A100" not in torch.cuda.get_device_name():
            raise RuntimeError("Owner requires A100; stop without inference")
        print(
            {
                "device": torch.cuda.get_device_name(),
                "torch": torch.__version__,
                "maximum_seconds": 2700,
                "idle_seconds": 600,
            },
            flush=True,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--quiet",
                "transformers==4.57.6",
                "tokenizers==0.22.2",
                "onnx==1.19.1",
                "onnxruntime==1.23.2",
            ],
            check=True,
            timeout=300,
        )
    finally:
        lease.end()


bootstrap()
