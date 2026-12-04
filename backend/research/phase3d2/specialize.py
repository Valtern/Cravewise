"""Screen whole blocks, distill the original local teacher, and merge a culinary LoRA.

All inputs and outputs are local. The input directory is the original BF16 Qwen
checkpoint, never a dequantized GGUF. No recipe or account data is collected.
"""

import argparse
import hashlib
import json
import random
import re
import shutil
import time
from pathlib import Path

import torch
import torch.nn.functional as F
from torch import nn
from transformers import AutoModelForCausalLM, AutoTokenizer


class LowRankUpdate(nn.Module):
    def __init__(self, layer, rank):
        super().__init__()
        self.layer = layer
        self.down = nn.Linear(layer.in_features, rank, bias=False, device=layer.weight.device)
        self.up = nn.Linear(rank, layer.out_features, bias=False, device=layer.weight.device)
        nn.init.zeros_(self.up.weight)
        self.scale = 2.0

    def forward(self, inputs):
        residual = self.up(self.down(inputs.float()))
        return self.layer(inputs) + (self.scale * residual).to(inputs.dtype)

    @torch.no_grad()
    def merge(self):
        weights = self.layer.weight
        weights.copy_(
            (weights.float() + self.scale * (self.up.weight @ self.down.weight)).to(weights.dtype)
        )
        return self.layer


def examples(path, tokenizer):
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    messages = re.compile(r"<\|im_start\|>(system|user|assistant)\n(.*?)<\|im_end\|>", re.S)
    rows, tokens, labels = [], [], []
    end = 0
    for match in messages.finditer(text):
        if text[end : match.start()].strip():
            raise ValueError("Unexpected content between ChatML messages")
        end = match.end()
        role, body = match.groups()
        if role == "system" and tokens:
            rows.append((tokens, labels))
            tokens, labels = [], []
        # Earlier turns provide context. Only the final answer has its complete
        # source frame in the replay, so it alone contributes to the loss.
        if role == "user":
            labels = [-100] * len(labels)
        header = tokenizer.encode("<|im_start|>" + role + "\n", add_special_tokens=False)
        content = tokenizer.encode(body + "<|im_end|>", add_special_tokens=False)
        newline = tokenizer.encode("\n", add_special_tokens=False)
        tokens.extend(header + content + newline)
        labels.extend(
            [-100] * len(header)
            + (content if role == "assistant" else [-100] * len(content))
            + [-100] * len(newline)
        )
    if tokens:
        rows.append((tokens, labels))
    if (
        text[end:].strip()
        or not rows
        or any(
            len(tokens) > 1024 or all(label == -100 for label in labels) for tokens, labels in rows
        )
    ):
        raise ValueError("Expected bounded conversations with supervised assistant tokens")
    return rows


def logits_for(model, row):
    tokens, labels = row
    positions = [i - 1 for i, label in enumerate(labels) if label != -100]
    inputs = torch.tensor([tokens], device="cuda")
    target = torch.tensor([labels[i + 1] for i in positions], device="cuda")
    output = model(
        input_ids=inputs, logits_to_keep=torch.tensor(positions, device="cuda"), use_cache=False
    )
    return output.logits[0].float(), target


def teacher_groups(logits):
    # Exact probabilities of the top 32 tokens and the pooled remaining mass.
    # This is a lower bound on full-vocabulary KL, not a full-distribution score.
    scores, indices = F.log_softmax(logits, dim=-1).topk(32)
    mass = scores.exp()
    tail = (1 - mass.sum(-1, keepdim=True)).clamp_min(1e-8)
    return indices, torch.cat([mass, tail], -1)


def grouped_kl(logits, target):
    indices, teacher = target
    selected = F.log_softmax(logits, dim=-1).gather(-1, indices)
    tail = (1 - selected.exp().sum(-1, keepdim=True)).clamp_min(1e-8)
    return F.kl_div(torch.cat([selected, tail.log()], -1), teacher, reduction="batchmean")


@torch.no_grad()
def select_blocks(model, data):
    blocks = list(model.model.layers)
    types = list(model.config.layer_types)
    if len(types) != len(blocks) or len(set(types)) != 1:
        raise ValueError("This pruning comparison requires homogeneous attention blocks")
    distance = [0.0] * len(blocks)

    def observe(index):
        def record(layer, args, output):
            x = args[0][0].float()
            distance[index] += (1 - F.cosine_similarity(x, output[0].float(), dim=-1)).mean().item()

        return record

    handles = [layer.register_forward_hook(observe(i)) for i, layer in enumerate(blocks)]
    teacher, baseline = [], []
    try:
        for row in data:
            logits, targets = logits_for(model, row)
            teacher.append(teacher_groups(logits))
            baseline.append(F.cross_entropy(logits, targets).item())
    finally:
        for hook in handles:
            hook.remove()

    def prune(removed):
        remaining = [b for i, b in enumerate(blocks) if i not in removed]
        model.model.layers = nn.ModuleList(remaining)
        model.config.num_hidden_layers = len(remaining)
        model.config.layer_types = [t for i, t in enumerate(types) if i not in removed]
        for i, layer in enumerate(remaining):
            layer.self_attn.layer_idx = i

    # First/last blocks are kept. Check the three least-changing interior blocks
    # against the teacher on six evenly spaced dialogues, before removing any.
    shortlist = sorted(range(2, len(blocks) - 2), key=distance.__getitem__)[:3]
    subset = sorted(set(round(i * (len(data) - 1) / 5) for i in range(6)))
    measurements = []

    def measure(removed):
        prune(removed)
        kl, delta = 0.0, 0.0
        for i in subset:
            logits, targets = logits_for(model, data[i])
            kl += grouped_kl(logits, teacher[i]).item()
            delta += F.cross_entropy(logits, targets).item() - baseline[i]
        result = dict(
            removed=sorted(removed), grouped_kl=kl / len(subset), delta_nll=delta / len(subset)
        )
        measurements.append(result)
        return result

    def admissible(trial):
        return trial["grouped_kl"] <= 0.12 and trial["delta_nll"] <= 0.15

    trials = sorted((measure([i]) for i in shortlist), key=lambda t: t["grouped_kl"])
    kept = []
    if admissible(trials[0]):
        kept = trials[0]["removed"]
        for trial in trials[1:]:
            if abs(trial["removed"][0] - kept[0]) > 1 and admissible(trial):
                pair = sorted(kept + trial["removed"])
                if admissible(measure(pair)):
                    kept = pair
                break
    prune(kept)
    return teacher, dict(
        shortlist=shortlist,
        probes=measurements,
        removed=kept,
        pre_adapter_nll=sum(baseline) / len(baseline),
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    if args.output.exists() or args.source.resolve() == args.output.resolve():
        ap.error("Use a fresh output directory")
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        ap.error("A local BF16-capable CUDA device is required")
    seed, rank, epochs, learning_rate = 31415, 8, 2, 0.00015
    random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    tokenizer = AutoTokenizer.from_pretrained(args.source, local_files_only=True)
    data = examples(args.corpus, tokenizer)
    model = AutoModelForCausalLM.from_pretrained(
        args.source, dtype=torch.bfloat16, local_files_only=True
    ).to("cuda")
    if model.config.model_type != "qwen2" or model.config.num_hidden_layers != 28:
        raise ValueError("Expected the pinned Qwen2.5 1.5B base")
    model.requires_grad_(False)
    started = time.monotonic()
    model.eval()
    teacher, pruning = select_blocks(model, data)
    print(json.dumps(pruning), flush=True)
    adapters = []
    for block in model.model.layers:
        for name in ("q_proj", "v_proj"):
            adapter = LowRankUpdate(getattr(block.self_attn, name), rank)
            setattr(block.self_attn, name, adapter)
            adapters.append((block.self_attn, name, adapter))
    trainable = [p for p in model.parameters() if p.requires_grad]
    optim = torch.optim.AdamW(trainable, lr=learning_rate, weight_decay=0)
    losses = []
    model.train()
    for epoch in range(epochs):
        indices = list(range(len(data)))
        random.shuffle(indices)
        total_loss, count = 0.0, 0
        for i in indices:
            logits, targets = logits_for(model, data[i])
            optim.zero_grad(set_to_none=True)
            loss = 0.65 * F.cross_entropy(logits, targets) + 0.35 * grouped_kl(logits, teacher[i])
            if not torch.isfinite(loss):
                raise RuntimeError("Non-finite loss; base weights have not been modified")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(trainable, 1.0)
            optim.step()
            n = targets.numel()
            total_loss += loss.item() * n
            count += n
        losses.append(total_loss / count)
        print(f"epoch {epoch + 1}: {losses[-1]:.4f}", flush=True)
    for attn, name, adapter in adapters:
        setattr(attn, name, adapter.merge())
    model.eval().save_pretrained(args.output)
    # Keep the publisher's tokenizer bytes and RoPE settings across transformers
    # versions. The only architecture change this experiment allows is depth.
    config = json.loads((args.source / "config.json").read_text(encoding="utf8"))
    config["num_hidden_layers"] = model.config.num_hidden_layers
    (args.output / "config.json").write_text(json.dumps(config, indent=2), encoding="utf8")
    for name in (
        "LICENSE",
        "generation_config.json",
        "tokenizer.json",
        "tokenizer_config.json",
        "merges.txt",
        "vocab.json",
    ):
        shutil.copyfile(args.source / name, args.output / name)
    stats = dict(
        pruning=pruning,
        seed=seed,
        rank=rank,
        alpha=rank * 2,
        epochs=epochs,
        learning_rate=learning_rate,
        examples=len(data),
        supervised_tokens_per_epoch=count,
        updates=len(data) * epochs,
        trainable_parameters=sum(p.numel() for p in trainable),
        train_loss=losses,
        elapsed_seconds=round(time.monotonic() - started, 2),
        peak_allocated_bytes=torch.cuda.max_memory_allocated(),
        gpu=torch.cuda.get_device_name(),
        corpus_sha256=hashlib.sha256(args.corpus.read_bytes()).hexdigest(),
    )
    print(json.dumps(stats), flush=True)
    (args.output / "culinary-training.json").write_text(
        json.dumps(stats, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    main()
