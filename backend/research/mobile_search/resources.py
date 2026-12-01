"""Summarize the physical handset's latency, memory, load and battery measurements."""

import argparse
import json
import re
from pathlib import Path

import numpy as np

from research.cpu_distillation.data import read, write

ROOT = Path(__file__).parent


def collect(directory):
    def lines(name):
        return [json.loads(s) for s in (directory / name).read_text("utf8").splitlines() if s]

    def observations(name):
        return [
            {k: v for k, v in row.items() if k not in ("ordered_ids", "engine_pid")}
            for row in lines(name)
        ]

    device = observations("handset.jsonl")
    cold = observations("cold.jsonl")
    power = observations("power.jsonl") if (directory / "power.jsonl").exists() else []
    counters = [
        list(map(int, line.split()[1:]))
        for line in (directory / "engine-resources.txt").read_text().splitlines()
    ]
    assert len(counters) == len(device) == 304 and len(cold) == 20
    samples = []
    for row in read(directory / "sensors.json"):
        mem = re.findall(r"TOTAL PSS:\s+(\d+)\s+TOTAL RSS:\s+(\d+)", row["raw"])
        gpu = re.search(r"(?m)^\s*(\d+)\s*%\s*$", row["raw"])
        if len(mem) == 2:
            samples.append(
                {
                    "app_pss_kib": int(mem[0][0]),
                    "engine_pss_kib": int(mem[1][0]),
                    "gpu_device_pct": int(gpu[1]) if gpu else None,
                    "in_batch": ".partial" in row["raw"],
                }
            )
    write(
        ROOT / "observations.json.gz",
        {"device": device, "cold": cold, "sampled": samples, "native": counters, "power": power},
    )


def latency(rows):
    data = [i["submit_to_draw_ms"] for i in rows]
    return {
        "n": len(data),
        "median_ms": float(np.median(data)),
        "p95_ms": float(np.percentile(data, 95)),
        "max_ms": max(data),
    }


def summarize(data):
    items, cold, counters, samples = data["device"], data["cold"], data["native"], data["sampled"]
    samples = [s for s in samples if s["in_batch"]]
    assert len(items) == 304 and len(cold) == 20 and all(v["cold_warm"] == "cold" for v in cold)
    gpu = [v["gpu_device_pct"] for v in samples if v["gpu_device_pct"] is not None]
    stats = {
        "warm": latency(items[1:]),
        "broad_warm": latency(items[1:64]),
        "cold": latency(cold),
        "first_warm30": latency(items[1:31]),
        "last_warm30": latency(items[-30:]),
        "max_native_rss_kib": max(r for r, _ in counters),
        "max_sampled_combined_pss_kib": max(
            x["app_pss_kib"] + x["engine_pss_kib"] for x in samples
        ),
        "cpu_core_equivalents": sum(t / 1000 for _, t in counters)
        / sum(q["engine_ms"] for q in items),
        "gpu_global_percent": [min(gpu), max(gpu)] if gpu else None,
        "concurrent_samples": len(samples),
        "temperature_c": [v["sensors"]["temperature_deci_c"] / 10 for v in (items[0], items[-1])],
        "max_thermal_status": max(v["sensors"]["thermal_status"] for v in items),
    }
    power = data["power"]
    if power:
        searches = [v for v in power if "cold_warm" in v]
        assert [v["id"] for v in searches] == [v["id"] for v in items[:20]]
        assert [v["cold_warm"] for v in searches] == ["cold"] + ["warm"] * 19
        phases = {}
        for name in ("idle", "active"):
            rows = [v for v in power if v.get("phase") == name]
            assert [v["sample"] for v in rows] == list(range(21)) and all(
                v["plugged"] == 0 for v in rows
            )
            start, end = rows[0], rows[-1]
            hours = (end["elapsed_ms"] - start["elapsed_ms"]) / 3600000
            assert hours > 0
            charge = [v["charge_uah"] for v in rows]
            delta = (
                (charge[0] - charge[-1]) / 1000
                if all(isinstance(x, int) and x > 0 for x in charge) and charge[0] > charge[-1]
                else None
            )
            volts = [v["voltage_mv"] / 1000 for v in rows]
            phases[name] = {
                "minutes": hours * 60,
                "mah": delta,
                "avg_device_watts": (
                    delta / 1000 * np.mean(volts) / hours
                    if delta is not None and min(volts) > 0
                    else None
                ),
                "soc_start_end": [start["percent"], end["percent"]],
                "temp_c_start_end": [
                    start["temperature_deci_c"] / 10,
                    end["temperature_deci_c"] / 10,
                ],
                "max_thermal_status": max(v["thermal_status"] for v in rows),
            }
        stats["power"] = phases
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path)
    args = parser.parse_args()
    if args.collect:
        collect(args.collect)
    result = summarize(read(ROOT / "observations.json.gz"))
    write(ROOT / "resources.json", result)
    print(json.dumps(result, indent=2))
