"""Explicit offline model acquisition and bounded CPU experiment encoders.

Customer code never imports this module or downloads research models. Public
publisher revisions and Git/LFS hashes are verified before local inference.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

import httpx
import numpy as np

MODELS = {
    "minilm_v1": {
        "repo": "sentence-transformers/all-MiniLM-L6-v2",
        "revision": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        "artifact": "onnx/model_quint8_avx2.onnx",
        "pooling": "mean",
        "query_prefix": "",
        "document_prefix": "",
        "max_length": 256,
    },
    "multilingual_e5": {
        "repo": "intfloat/multilingual-e5-small",
        "revision": "614241f622f53c4eeff9890bdc4f31cfecc418b3",
        "artifact": "onnx/model_qint8_avx512_vnni.onnx",
        "pooling": "mean",
        "query_prefix": "query: ",
        "document_prefix": "passage: ",
        "max_length": 256,
    },
    "bge_small_en": {
        "repo": "BAAI/bge-small-en-v1.5",
        "revision": "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a",
        "artifact": "onnx/model.onnx",
        "artifact_sha256": "828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35",
        "license": "mit",
        "pooling": "cls",
        # Publisher card: query-only instruction, first-token pooling and L2
        # normalization. The official repository publishes float ONNX only.
        # https://huggingface.co/BAAI/bge-small-en-v1.5/blob/5c38ec7c405ec4b44b94cc5a9bb96e735b38267a/README.md
        "query_prefix": "Represent this sentence for searching relevant passages: ",
        "document_prefix": "",
        "max_length": 256,
        "support_files": ["README.md", "1_Pooling/config.json", "tokenizer_config.json"],
    },
    "cross_encoder": {
        "repo": "cross-encoder/ms-marco-MiniLM-L6-v2",
        "revision": "233902d25c440f23af6f7d6e94d2946bac0bee0a",
        "artifact": "onnx/model_quint8_avx2.onnx",
        "pooling": "logit",
        "query_prefix": "",
        "document_prefix": "",
        "max_length": 256,
    },
}


def acquire(destination: Path, names=None):
    """Intentional developer command; downloads public files, never remote code."""
    with httpx.Client(follow_redirects=True, timeout=120) as client:
        for name, spec in MODELS.items():
            if names is not None and name not in names:
                continue
            directory = destination / name
            directory.mkdir(parents=True, exist_ok=True)
            response = client.get(
                f"https://huggingface.co/api/models/{spec['repo']}/revision/"
                f"{spec['revision']}?blobs=true"
            )
            response.raise_for_status()
            metadata = response.json()
            if metadata["sha"] != spec["revision"]:
                raise ValueError("Model publisher revision mismatch")
            if (
                spec.get("license")
                and metadata.get("cardData", {}).get("license") != spec["license"]
            ):
                raise ValueError("Model publisher license mismatch")
            siblings = {row["rfilename"]: row for row in metadata["siblings"]}
            manifest = {
                **spec,
                "published_license": metadata.get("cardData", {}).get("license"),
                "model_card_url": f"https://huggingface.co/{spec['repo']}/blob/{spec['revision']}/README.md",
                "files": {},
            }
            for source in [
                spec["artifact"],
                "tokenizer.json",
                "config.json",
                *spec.get("support_files", []),
            ]:
                entry = siblings[source]
                if not 0 < entry["size"] < 150_000_000:
                    raise ValueError("Unexpected research artifact size")
                # Preserve distinct publisher paths (config.json and the
                # pooling config are different artifacts).
                filename = (
                    source.replace("/", "-")
                    if source in spec.get("support_files", [])
                    else Path(source).name
                )
                target = directory / filename
                if not target.exists():
                    url = (
                        f"https://huggingface.co/{spec['repo']}/resolve/{spec['revision']}/{source}"
                    )
                    with client.stream("GET", url) as download, target.open("wb") as output:
                        download.raise_for_status()
                        size = 0
                        for chunk in download.iter_bytes():
                            size += len(chunk)
                            if size > entry["size"]:
                                raise ValueError("Download exceeds pinned artifact size")
                            output.write(chunk)
                raw = target.read_bytes()
                sha256 = hashlib.sha256(raw).hexdigest()
                blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
                expected = entry.get("lfs", {}).get("sha256")
                if source == spec["artifact"] and spec.get("artifact_sha256"):
                    if sha256 != spec["artifact_sha256"]:
                        raise ValueError("Pinned model artifact checksum mismatch")
                if len(raw) != entry["size"] or (
                    sha256 != expected if expected else blob != entry["blobId"]
                ):
                    raise ValueError("Model artifact hash mismatch")
                manifest["files"][target.name] = {
                    "source": source,
                    "bytes": len(raw),
                    "sha256": sha256,
                }
            (directory / "manifest.json").write_text(
                json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
            )
            print(json.dumps({"model": name, **manifest}))


class ResearchEncoder:
    def __init__(self, directory: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        for filename, spec in self.manifest["files"].items():
            if hashlib.sha256((directory / filename).read_bytes()).hexdigest() != spec["sha256"]:
                raise ValueError("Research artifact checksum mismatch")
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=self.manifest["max_length"])
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        started = time.perf_counter()
        self.session = ort.InferenceSession(
            str(directory / Path(self.manifest["artifact"]).name),
            options,
            providers=["CPUExecutionProvider"],
        )
        self.load_ms = (time.perf_counter() - started) * 1000
        self.inputs = {value.name for value in self.session.get_inputs()}

    def encode(self, texts: list[str], *, query: bool = False):
        if self.manifest["pooling"] == "logit":
            raise ValueError("A cross-encoder does not produce retrieval embeddings")
        prefix = self.manifest["query_prefix" if query else "document_prefix"]
        return self._run([prefix + text for text in texts])

    def rerank(self, query: str, documents: list[str]):
        if self.manifest["pooling"] != "logit":
            raise ValueError("Embedding model cannot produce cross-encoder logits")
        return self._run([(query, document) for document in documents])

    def _run(self, texts):
        encoded = self.tokenizer.encode_batch(texts)
        inputs = {
            "input_ids": np.array([row.ids for row in encoded], dtype=np.int64),
            "attention_mask": np.array([row.attention_mask for row in encoded], dtype=np.int64),
            "token_type_ids": np.array([row.type_ids for row in encoded], dtype=np.int64),
        }
        output = self.session.run(None, {k: v for k, v in inputs.items() if k in self.inputs})[0]
        if self.manifest["pooling"] == "logit":
            result = output.reshape(len(texts))
        else:
            if self.manifest["pooling"] == "cls":
                pooled = output[:, 0]
            elif self.manifest["pooling"] == "mean":
                mask = inputs["attention_mask"][..., None]
                pooled = (output * mask).sum(axis=1) / mask.sum(axis=1).clip(min=1)
            else:
                raise ValueError("Unsupported research pooling policy")
            result = pooled / np.linalg.norm(pooled, axis=1, keepdims=True).clip(min=1e-9)
        if not np.isfinite(result).all():
            raise ValueError("Non-finite research model output")
        return result.astype(np.float32)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", required=True)
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--models", nargs="+", choices=list(MODELS))
    args = parser.parse_args()
    acquire(args.destination, args.models)
