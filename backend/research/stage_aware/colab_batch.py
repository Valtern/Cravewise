"""Package public frozen inputs for an ephemeral Colab CLI run, or decode its log."""

import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
MARKER = "CRAVEWISE_RESULT_B64:"
JOB = """import base64,gzip,json,subprocess,sys
from pathlib import Path
root=Path('/content/cravewise_stage')
files=json.loads(gzip.decompress(base64.b64decode(PACKED)))
for name,text in files.items():
    target=root/name
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(base64.b64decode(text)) if name.endswith('.gz') else target.write_text(text)
subprocess.run([sys.executable,'-m','pip','install','-q','transformers==4.57.6','httpx'],check=True)
sys.path.insert(0,str(root))
import torch
assert 'A100' in torch.cuda.get_device_name(),torch.cuda.get_device_name()
from app.data.prepare_reranker import acquire
from research.stage_aware.run_confirmation import run
acquire(root/'model')
acquire(root/'plan-model',planner=True)
run(root/'input.json.gz',root/'selection.json',root,root/'output.json.gz')
print('CRAVEWISE_RESULT_B64:'+base64.b64encode((root/'output.json.gz').read_bytes()).decode(),flush=True)
"""


def package(input_path, selection_path, job_path):
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    files = {}
    for name, expected in selection["source_hashes"].items():
        source = (BACKEND / name).resolve()
        if not source.is_relative_to(BACKEND) or source.suffix != ".py":
            raise ValueError("Only frozen project Python sources may be packaged")
        text = source.read_text(encoding="utf-8")
        if hashlib.sha256(text.encode()).hexdigest() != expected:
            raise ValueError(f"Changed frozen source: {name}")
        files[name] = text
    files["selection.json"] = selection_path.read_text(encoding="utf-8")
    files["input.json.gz"] = base64.b64encode(input_path.read_bytes()).decode()
    packed = base64.b64encode(gzip.compress(json.dumps(files).encode(), mtime=0)).decode()
    job_path.write_text(JOB.replace("PACKED", repr(packed)), encoding="utf-8")


def decode(log_path, output_path):
    raw = log_path.read_text(encoding="utf-8", errors="replace")
    if MARKER not in raw:
        raise ValueError("Colab log contains no completed output")
    encoded = raw.split(MARKER, 1)[1].splitlines()[0].strip()
    data = base64.b64decode(encoded, validate=True)
    json.loads(gzip.decompress(data))
    output_path.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["input", "selection", "job", "decode", "output"]:
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if args.decode and args.output:
        decode(args.decode, args.output)
    elif args.input and args.selection and args.job:
        package(args.input, args.selection, args.job)
    else:
        parser.error("Use --input/--selection/--job or --decode/--output")
