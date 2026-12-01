"""Summarize physical Android stage timings, thermal readings and unplugged charge."""

import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

from research.cpu_distillation.data import write
from research.mobile_context.trial import load_scores


def percentiles(values):
    return {
        "n": len(values),
        "p50": float(np.median(values)),
        "p95": float(np.percentile(values, 95)),
    }


def jsonl(path):
    return [json.loads(s) for s in path.read_text("utf-8-sig").splitlines() if s]


def process_samples(text):
    pattern = r"TOTAL PSS:\s+(\d+)\s+TOTAL RSS:\s+(\d+)\s+TOTAL SWAP PSS:\s+(\d+)"
    samples = []
    for sample in text.split("END_SAMPLE"):
        readings = [list(map(int, values)) for values in re.findall(pattern, sample)]
        if len(readings) == 3:
            samples.append(readings)
    if not samples:
        raise ValueError("No complete UI, embedding and classifier process memory samples")
    return samples


def prepare_device_records(directory):
    lines = (directory / "rank-gpu.log").read_text("utf-8-sig").splitlines()
    device = [line for line in lines if line.startswith("CW_VULKAN_DEVICE ")]
    offload = [line for line in lines if "offloaded " in line and "layers to GPU" in line]
    assert len(device) == len(offload) == 1
    (directory / "rank-gpu-device.txt").write_text("\n".join(device + offload) + "\n", "utf8")
    write(
        directory / "pss-samples.json",
        process_samples((directory / "combined-pss.txt").read_text("utf-8-sig")),
    )


def stage_data(directory, stage):
    file = directory / f"{stage}.jsonl"
    rows = load_scores(file, stage)
    times = defaultdict(float)
    for k, row in rows.items():
        q, _ = k.rsplit(":", 1)
        times[q] += row["ms"]
    assert len(rows) == 392 and len(times) == 49
    sensors = [
        list(map(int, line.split()))
        for line in (directory / f"{stage}-sensors.tsv").read_text().splitlines()
        if line and line[0].isdigit()
    ]
    assert sensors
    return {
        "document_ms": percentiles([v["ms"] for v in rows.values()]),
        "eight_documents_ms": percentiles(list(times.values())),
        "load_ms": [v["load_ms"] for v in jsonl(file) if v.get("ready")],
        "peak_native_rss_kib": max(v["rss_kib"] for v in rows.values()),
        "peak_sampled_pss_kib": max(v[4] for v in sensors),
        "temperature_range_c": [
            min(v[1] for v in sensors if v[1] >= 0) / 10,
            max(v[1] for v in sensors if v[1] >= 0) / 10,
        ],
        "maximum_thermal_status": max(v[2] for v in sensors),
        "mean_cpu_core_equivalents": sum(v["cpu_ms"] for v in rows.values())
        / sum(v["ms"] for v in rows.values()),
        "truncated": sum(v["body_truncated"] for v in rows.values()),
    }


def battery_data(path):
    rows = jsonl(path)
    power = {}
    for phase in ("idle", "rerank", "verifier", "combined"):
        points = [v for v in rows if v.get("phase") == phase]
        assert len(points) == (11 if phase == "idle" else 5) and all(
            v["plugged"] == 0 for v in points
        )
        assert [v["sample"] for v in points] == list(range(len(points)))
        delta = (points[0]["charge_uah"] - points[-1]["charge_uah"]) / 1000
        sec = (points[-1]["elapsed_ms"] - points[0]["elapsed_ms"]) / 1000
        volts = np.array([v["voltage_mv"] / 1000 for v in points])
        durations = np.diff([v["elapsed_ms"] for v in points])
        mean_voltage = float(np.average((volts[:-1] + volts[1:]) / 2, weights=durations))
        assert sec > 0 and delta >= 0 and mean_voltage > 0
        joules = delta * 3.6 * mean_voltage
        mode = {
            "elapsed_s": sec,
            "mah": delta,
            "estimated_whole_phone_w": joules / sec,
            "max_thermal_status": max(v["thermal_status"] for v in points),
            "max_temperature_c": max(v["temperature_deci_c"] for v in points) / 10,
        }
        if phase != "idle":
            results = [v for v in rows if v.get("mode") == phase]
            assert len(results) == 4 and all(len(set(v["ordered_ids"])) == 884 for v in results)
            mode["query_ids"] = [v["id"] for v in results]
            mode["submit_to_draw_ms"] = [v["submit_to_draw_ms"] for v in results]
            mode["context_stage_metrics"] = [v["stages"] for v in results]
            mode["estimated_j_per_query_over_idle"] = (
                joules - sec * power["idle"]["estimated_whole_phone_w"]
            ) / 4
        power[phase] = mode
    assert (
        power["rerank"]["query_ids"]
        == power["verifier"]["query_ids"]
        == power["combined"]["query_ids"]
    )
    return power


def summarize(directory):
    directory = Path(directory)
    samples = json.loads((directory / "pss-samples.json").read_text())
    gpu = load_scores(directory / "rank-gpu.jsonl", "rank")
    cpu = load_scores(directory / "rank.jsonl", "rank")
    return {
        "batch": {stage: stage_data(directory, stage) for stage in ("rank", "verify")},
        "unplugged": battery_data(directory / "power.jsonl"),
        "typed": json.loads((directory / "acceptance.json").read_text("utf-8-sig")),
        "typed_peak_sampled_three_process_pss_including_swap_kib": max(
            sum(p[0] for p in s) for s in samples
        ),
        "typed_three_process_samples": len(samples),
        "matched_gpu_probe": {
            k: {
                "cpu_ms": cpu[k]["ms"],
                "gpu_ms": row["ms"],
                "cpu_score": cpu[k]["score"],
                "gpu_score": row["score"],
            }
            for k, row in gpu.items()
        },
    }
