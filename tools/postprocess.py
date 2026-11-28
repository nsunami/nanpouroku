#!/usr/bin/env python3
"""Normalize NDL koten OCR JSON into the project page schema."""

from __future__ import annotations

from typing import Any


def flatten_lines(contents: Any) -> list[dict]:
    blocks = contents if isinstance(contents, list) else [contents]
    lines: list[dict] = []

    for block in blocks:
        if isinstance(block, dict):
            block = [block]
        if not isinstance(block, list):
            continue
        for item in block:
            if not isinstance(item, dict):
                continue
            if str(item.get("isTextline", "")).lower() != "true":
                continue
            text = item.get("text")
            bbox = item.get("boundingBox")
            if not text or not bbox:
                continue
            lines.append(
                {
                    "ocr_id": item.get("id"),
                    "bbox": bbox,
                    "text": text,
                    "confidence": float(item.get("confidence", 0.0) or 0.0),
                    "vertical": str(item.get("isVertical", "")).lower() == "true",
                }
            )
    return lines


def bbox_center(bbox: list[list[float]]) -> tuple[float, float]:
    xs = [point[0] for point in bbox]
    ys = [point[1] for point in bbox]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def is_in_mask(line: dict, page: dict, mask: dict | None) -> bool:
    if not mask:
        return False
    if page["side"] not in mask.get("sides", []):
        return False
    width = page.get("width", 0)
    height = page.get("height", 0)
    if not width or not height:
        return False
    center_x, center_y = bbox_center(line["bbox"])
    return (
        center_x >= mask["x_min"] * width
        and center_y >= mask["y_min"] * height
    )


def sort_lines(lines: list[dict]) -> list[dict]:
    if not lines:
        return lines

    vertical = sum(1 for line in lines if line["vertical"]) >= len(lines) / 2
    if vertical:
        # Vertical Japanese: columns run right to left. Bucket x coarsely so
        # lines in the same column stay together, then order top to bottom.
        return sorted(
            lines,
            key=lambda line: (
                -round(bbox_center(line["bbox"])[0] / 24),
                bbox_center(line["bbox"])[1],
            ),
        )

    return sorted(
        lines,
        key=lambda line: (
            round(bbox_center(line["bbox"])[1] / 24),
            bbox_center(line["bbox"])[0],
        ),
    )


def normalize(raw: dict, page: dict, engine: dict, mask: dict | None = None) -> dict:
    raw_lines = flatten_lines(raw.get("contents", []))
    kept: list[dict] = []
    discarded = 0
    for line in raw_lines:
        if is_in_mask(line, page, mask):
            discarded += 1
        else:
            kept.append(line)

    lines = sort_lines(kept)
    normalized: list[dict] = []

    for index, line in enumerate(lines, start=1):
        normalized.append(
            {
                "id": f"l{index:04d}",
                "ocr_id": line["ocr_id"],
                "bbox": line["bbox"],
                "text": line["text"],
                "confidence": round(line["confidence"], 4),
                "vertical": line["vertical"],
                "type": "body",
            }
        )

    return {
        "page_id": page["page_id"],
        "volume": page["volume"],
        "spread": page["spread"],
        "side": page["side"],
        "source": {
            "archive": "国立公文書館デジタルアーカイブ",
            "item_id": page.get("item_id"),
            "canvas_id": page["canvas_id"],
            "canvas_index": page["canvas_index"],
            "image_url": page["source_url"],
            "license": "PD",
        },
        "engine": engine,
        "image": {"width": page["width"], "height": page["height"]},
        "preprocessing": {
            "stamp_mask": mask,
            "discarded_lines": discarded,
        },
        "lines": normalized,
        "raw_text": "\n".join(line["text"] for line in normalized),
    }
