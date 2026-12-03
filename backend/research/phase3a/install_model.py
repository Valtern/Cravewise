"""Stream a GGUF into the debug app's private import slot over USB."""

import argparse
import os
import shutil
import subprocess
import uuid
from pathlib import Path


def install(model, adb):
    if model.stat().st_size not in {1_117_320_736, 2_497_281_120}:
        raise ValueError("Use one of the two pinned Recipe Lab GGUF files.")
    package = "dev.cravewise.recipeqa"
    partial = f"no_backup/import-{uuid.uuid4().hex}.partial"
    target = "no_backup/recipe-lab-model.incoming"
    run_as = [adb, "-d", "shell", "run-as", package]
    subprocess.run([*run_as, "mkdir", "-p", "no_backup"], check=True)
    try:
        with model.open("rb") as stream:
            subprocess.run(
                [adb, "-d", "exec-in", f"run-as {package} sh -c 'umask 077 && cat > {partial}'"],
                stdin=stream,
                check=True,
            )
            expected = os.fstat(stream.fileno()).st_size
        received = subprocess.check_output([*run_as, "stat", "-c", "%s", partial], text=True)
        if int(received) != expected:
            raise OSError("Incomplete USB transfer")
        subprocess.run([*run_as, "mv", partial, target], check=True)
    finally:
        subprocess.run([*run_as, "rm", "-f", partial], check=False)
    print("Model staged. Ask a question to verify and install it on the phone.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--adb", default=shutil.which("adb") or "adb")
    args = parser.parse_args()
    install(args.model, args.adb)
