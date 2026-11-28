#!/usr/bin/env python3
"""Compare OCR text with proofread text and report character error rate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def levenshtein(source: str, target: str) -> int:
    if source == target:
        return 0
    if not source:
        return len(target)
    if not target:
        return len(source)

    previous = list(range(len(target) + 1))
    for i, source_char in enumerate(source, start=1):
        current = [i]
        for j, target_char in enumerate(target, start=1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (source_char != target_char),
                )
            )
        previous = current
    return previous[-1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volume", default="vol01")
    args = parser.parse_args()

    text_dir = ROOT / "text" / args.volume
    if not text_dir.exists():
        print(f"no proofreading files in {text_dir.relative_to(ROOT)}")
        return 0

    rows = []
    total_edits = 0
    total_chars = 0

    for text_path in sorted(text_dir.glob("*.json")):
        text_page = load_json(text_path)
        page_id = text_page.get("page_id", text_path.stem)
        ocr_path = ROOT / "ocr" / args.volume / f"{page_id}.json"
        if not ocr_path.exists():
            print(f"skip {page_id}: no OCR file")
            continue

        ocr_by_id = {line["id"]: line["text"] for line in load_json(ocr_path)["lines"]}
        edits = 0
        chars = 0
        changed_lines = 0

        for line in text_page.get("lines", []):
            if line.get("deleted"):
                continue
            source = ocr_by_id.get(line["id"])
            if source is None:
                continue
            target = line.get("text", "")
            distance = levenshtein(source, target)
            edits += distance
            chars += len(target)
            if distance:
                changed_lines += 1

        cer = (edits / chars * 100) if chars else 0.0
        rows.append(
            {
                "page": page_id,
                "status": text_page.get("status", "ocr"),
                "chars": chars,
                "edits": edits,
                "changed_lines": changed_lines,
                "cer": cer,
            }
        )
        total_edits += edits
        total_chars += chars

    if not rows:
        print("no comparable pages found")
        return 0

    print("| page | status | chars | edits | changed lines | CER |")
    print("|---|---|---:|---:|---:|---:|")
    for row in rows:
        print(
            f"| {row['page']} | {row['status']} | {row['chars']} | {row['edits']} | "
            f"{row['changed_lines']} | {row['cer']:.1f}% |"
        )

    overall = (total_edits / total_chars * 100) if total_chars else 0.0
    print()
    print(f"Overall CER: {overall:.1f}% ({total_edits} edits / {total_chars} chars)")
    print(f"Pages compared: {len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
