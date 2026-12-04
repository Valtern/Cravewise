"""Build the Phase 3D.2 review GGUF entirely from pinned local inputs."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEIGHTS_SHA = "dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee"
CORPUS_SHA = "3d94d778db82d65cbc0e864f88ae67a35fbaf73743f0eed218dd0f9d54f30347"
BASE_FILES = {
    "model.safetensors": WEIGHTS_SHA,
    "config.json": "98d2ff8cc47488d08a2b0b3acf4eb99ef210779b42bd48605f6b8e36acdbf670",
    "generation_config.json": "e558847a8b4402616f1273797b015104dc266fe4b520056fca88823ba8f8ebe6",
    "tokenizer.json": "c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539",
    "tokenizer_config.json": "5b5d4f65d0acd3b2d56a35b56d374a36cbc1c8fa5cf3b3febbbfabf22f359583",
    "merges.txt": "599bab54075088774b1733fde865d5bd747cbcc7a547c5bc12610e874e26f5e3",
    "vocab.json": "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910",
    "LICENSE": "832dd9e00a68dd83b3c3fb9f5588dad7dcf337a0db50f7d9483f310cd292e92e",
}


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--converter", type=Path, required=True, help="b8860 convert_hf_to_gguf.py")
    parser.add_argument(
        "--llama-bin", type=Path, required=True, help="b8860 tools with CUDA backend"
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--quant", choices=("Q4_K_M", "Q3_K_M"), default="Q4_K_M")
    args = parser.parse_args()
    work = args.out.resolve()
    corpus = HERE / "calibration.txt"
    # Normalize checkout line endings before hashing and tokenizing the authored corpus.
    data = corpus.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != CORPUS_SHA:
        parser.error("Culinary data differs from the reviewed input")
    for name, expected in BASE_FILES.items():
        if digest(args.original / name) != expected:
            parser.error(f"Base checkpoint file differs from the reviewed input: {name}")
    work.mkdir(parents=True, exist_ok=False)
    calibration = work / "calibration.txt"
    calibration.write_bytes(data)
    merged, high, matrix, final = [
        work / n
        for n in ("merged", "culinary-bf16.gguf", "imatrix.gguf", f"culinary-{args.quant}.gguf")
    ]
    quant = args.llama_bin.resolve() / "llama-quantize"
    imatrix = args.llama_bin.resolve() / "llama-imatrix"
    if sys.platform == "win32":
        quant, imatrix = quant.with_suffix(".exe"), imatrix.with_suffix(".exe")

    commands = [
        (
            "fit",
            [sys.executable, HERE / "specialize.py", args.original.resolve(), calibration, merged],
        ),
        (
            "convert",
            [
                sys.executable,
                args.converter.resolve(),
                merged,
                "--outtype",
                "bf16",
                "--outfile",
                high,
            ],
        ),
        (
            "imatrix",
            [
                imatrix,
                "-m",
                high,
                "-f",
                calibration,
                "-o",
                matrix,
                "--output-format",
                "gguf",
                "--parse-special",
                "--no-ppl",
                "-c",
                "256",
                "-b",
                "256",
                "-ub",
                "256",
                "-t",
                "4",
                "-tb",
                "4",
                "-ngl",
                "all",
            ],
        ),
        (
            "quantize",
            [
                quant,
                "--imatrix",
                matrix,
                "--token-embedding-type",
                "q6_k",
                "--tensor-type",
                "^blk[.][0-9]+[.]attn_k[.]weight$=q4_k",
                "--tensor-type",
                "^blk[.][0-9]+[.]attn_v[.]weight$=q5_k",
                high,
                final,
                args.quant,
                "4",
            ],
        ),
    ]
    for name, command in commands:
        print(name, flush=True)
        with (work / f"{name}.log").open("wb") as log:
            subprocess.run(command, cwd=work, stdout=log, stderr=subprocess.STDOUT, check=True)
    write_manifest(work, merged, matrix, final)


def write_manifest(work, merged, matrix, final):
    record = dict(
        base_sha256=WEIGHTS_SHA,
        calibration_sha256=CORPUS_SHA,
        training=json.loads((merged / "culinary-training.json").read_text(encoding="utf8")),
        imatrix_sha256=digest(matrix),
        gguf_sha256=digest(final),
        gguf_bytes=final.stat().st_size,
    )
    (work / "manifest.json").write_text(json.dumps(record, indent=2), encoding="utf8")
    print(final, record["gguf_bytes"], record["gguf_sha256"], flush=True)


if __name__ == "__main__":
    main()
