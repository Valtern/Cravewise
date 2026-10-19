"""Reproduce source-word/order checks for reviewed offline instruction layouts."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from research.asian_catalog.format_methods import hansik_method, howtocook_method, without_images


def method_words(text: str) -> str:
    text = without_images(text)
    text = re.sub(r"(?m)^[ \t]*(?:\d+[.)]|[-*+])[ \t]+", "", text)
    text = re.sub(r"(?m)^#{1,6}[^\n]*$", "", text)
    text = re.sub(r"(?m)^Notes:$", "", text)
    return " ".join(text.split())


def audit(korea: list[dict], china: list[dict]) -> dict:
    rows = []

    def check(source: str, source_id: str, original: str, formatted: str):
        if method_words(original) != method_words(formatted):
            raise ValueError(f"Method words or preparation order changed: {source_id}")
        rows.append(
            {
                "source": source,
                "id": source_id,
                "actions": len(re.findall(r"(?m)^\d+\. ", formatted)),
                "sha256": hashlib.sha256(formatted.encode()).hexdigest(),
                "word_order_preserved": True,
            }
        )

    for candidate in korea:
        original = "\n".join(
            item for section in candidate["method_sections"] for item in section["items"]
        )
        check(
            "hansik",
            candidate["external_id"],
            original,
            hansik_method(candidate["method_sections"]),
        )
    for candidate in china:
        translated = candidate["reviewed_translation"]
        original = (
            "\n".join(group["markdown_en"] for group in translated["method_groups"])
            + "\n"
            + translated["notes_en"]
        )
        check(
            "howtocook",
            candidate["public_id"],
            original,
            howtocook_method(translated["method_groups"], translated["notes_en"]),
        )
    return {
        "policy": "source-boundary-method-formatting-v1",
        "methods": len(rows),
        "source_action_and_notes_words_preserved": True,
        "sources": {"hansik": len(korea), "howtocook": len(china)},
        "formatter_sha256": hashlib.sha256(
            Path(__file__).with_name("format_methods.py").read_bytes()
        ).hexdigest(),
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--korea", type=Path, required=True)
    parser.add_argument("--china", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(
        json.loads(args.korea.read_text("utf-8")),
        json.loads(args.china.read_text("utf-8"))["candidates"],
    )
    report["input_sha256"] = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (args.korea, args.china)
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n", "utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}))
