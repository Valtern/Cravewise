"""Collect public, app-sandbox generation records and charging-device measurements."""

import argparse
import json
import os
import re
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

PACKAGE = "dev.cravewise.recipeqa"
ADB = Path(os.environ["LOCALAPPDATA"]) / "Android/sdk/platform-tools/adb.exe"
CASES = (
    "warm_dry",
    "warm_tin",
    "warm_bake",
    "warm_shopping",
    "warm_power",
    "conditional",
    "citation_check",
    "boundary_check",
    "layer_timing",
    "eggs_followup",
    "butter_amount",
    "timing",
    "preparation",
    "fit",
    "suitability",
    "texture",
    "shopping",
    "different_pantry",
    "unpriced",
    "diet",
    "gap",
    "question_guard",
    "source_guard",
)


def adb(*args, timeout=12):
    return subprocess.check_output([ADB, "-d", *args], timeout=timeout).decode("utf8", "replace")


def sensors():
    battery = adb("shell", "dumpsys battery")
    thermal = adb("shell", "dumpsys thermalservice")
    current = re.search(r"(?m)^Thermal Status:\s*(\d+)", thermal)
    return {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "battery_C": int(re.search(r"(?m)^\s*temperature:\s*(\d+)", battery)[1]) / 10,
        "level_pct": int(re.search(r"(?m)^\s*level:\s*(\d+)", battery)[1]),
        "powered": re.findall(r"(?m)^\s*(AC|USB|Wireless) powered: true", battery),
        "thermal_status": int(current[1]) if current else None,
    }


def measure(case):
    samples = [sensors()]
    child = subprocess.Popen(
        [
            ADB,
            "-d",
            "shell",
            "am",
            "instrument",
            "-w",
            "-e",
            "case",
            case,
            PACKAGE + "/.HandsetCheck",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    start = time.monotonic()
    try:
        while True:
            try:
                output, _ = child.communicate(timeout=3)
                break
            except subprocess.TimeoutExpired:
                sample = sensors()
                samples.append(sample)
                if (
                    sample["battery_C"] >= 43
                    or (sample["thermal_status"] or 0) >= 3
                    or time.monotonic() - start > (210 if case.startswith("warm_") else 125)
                ):
                    raise TimeoutError("Stopped at resource/time limit") from None
                pids = adb("shell", "pidof libcwanswer.so || true").strip()
                if pids.isdigit():
                    memory = adb("shell", "dumpsys", "meminfo", pids)
                    match = re.search(r"TOTAL PSS:\s*([\d,]+)", memory)
                    if match:
                        sample["native_pss_kib"] = int(match[1].replace(",", ""))
        result = output.decode("utf8").strip()
        record = re.search(r"(?m)^INSTRUMENTATION_RESULT: observation=(.+)$", result)
        if child.returncode or "INSTRUMENTATION_CODE: -1" not in result or not record:
            raise RuntimeError(result[:400])
        return {**json.loads(record[1]), "sensors": [*samples, sensors()]}
    finally:
        if child.poll() is None:
            adb("shell", "am", "force-stop", PACKAGE)
            child.kill()
            child.communicate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("cases", choices=CASES, nargs="+")
    args = parser.parse_args()
    with args.output.open("x", encoding="utf8") as file:
        for name in args.cases:
            row = measure(name)
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            for turn in row.get("turns", [row]):
                print(name, turn.get("raw"), "=>", turn["displayed"], flush=True)
