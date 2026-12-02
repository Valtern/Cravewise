"""Collect timings and memory while the isolated APK draws its fixed query batch."""

import argparse
import json
import re
import subprocess
import time
from pathlib import Path

PACKAGE = "dev.cravewise.mobilebench"
DIRECTORY = f"/sdcard/Android/data/{PACKAGE}/files"


def capture(adb, serial, output, cold):
    def device(*args, check=True):
        return subprocess.run(
            [adb, "-s", serial, *args],
            check=check,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        ).stdout

    def results():
        return set(re.findall(r"bench-[a-z0-9-]+\.jsonl", device("shell", "ls", DIRECTORY)))

    previous = results()
    device("shell", "am", "force-stop", PACKAGE)
    args = ["shell", "am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity", "--ez", "batch", "true"]
    if cold:
        args += ["--ez", "cold", "true"]
    device(*args)
    samples = []
    deadline = time.monotonic() + 400
    while time.monotonic() < deadline:
        new = results() - previous
        if len(new) == 1:
            destination = output / ("cold.jsonl" if cold else "handset.jsonl")
            device("pull", DIRECTORY + "/" + new.pop(), str(destination))
            if not cold:
                log = device("shell", "run-as", PACKAGE, "cat", "files/engine-stderr.log")
                (output / "engine-resources.txt").write_text(
                    "\n".join(line for line in log.splitlines() if line.startswith("CW_RESOURCE "))
                    + "\n",
                    "ascii",
                )
                (output / "sensors.json").write_text(json.dumps(samples), "utf-8")
            return
        ps = device("shell", "ps", "-A", "-o", "PID,PPID,NAME")
        parent = re.search(r"(?m)^\s*(\d+)\s+\d+\s+dev\.cravewise\.mobilebench$", ps)
        child = (
            re.search(r"(?m)^\s*(\d+)\s+" + parent[1] + r"\s+libcwsearch\.so$", ps)
            if parent
            else None
        )
        if child and not cold:
            raw = device(
                "shell",
                f"dumpsys meminfo {parent[1]} | grep 'TOTAL PSS:'; "
                f"dumpsys meminfo {child[1]} | grep 'TOTAL PSS:'; "
                "cat /sys/class/kgsl/kgsl-3d0/gpu_busy_percentage; "
                "dumpsys thermalservice | grep '^Thermal Status:'; "
                f"wc -c {DIRECTORY}/bench*.partial 2>/dev/null",
                check=False,
            )
            samples.append({"raw": raw})
        time.sleep(1)
    raise TimeoutError(
        "The batch did not complete. Read the isolated app's screen and private stderr."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("adb")
    parser.add_argument("serial")
    parser.add_argument("output", type=Path)
    parser.add_argument("--cold", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    capture(**vars(args))
