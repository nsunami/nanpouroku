#!/usr/bin/env python3
"""Run NDL古典籍OCR-Lite with optional scan-label masking, then normalize."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OCR_APP = Path("/app")  # vendor/ndlkotenocr-lite/src mounted by the Makefile


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def engine_metadata() -> dict:
    path = ROOT / "meta" / "ocr-engine.json"
    metadata = load_json(path) if path.exists() else {}
    commit = metadata.get("commit")
    if not commit:
        commit_file = ROOT / "vendor" / "ndlkotenocr-lite" / "COMMIT.txt"
        if commit_file.exists():
            commit = commit_file.read_text(encoding="utf-8").strip()
    return {
        "name": metadata.get("name", "NDL古典籍OCR-Lite"),
        "version": commit or "unknown",
        "license": metadata.get("license", "CC BY 4.0"),
    }


def load_mask(volume_id: str) -> dict | None:
    path = ROOT / "meta" / "masks.json"
    if not path.exists():
        return None
    masks = load_json(path)
    return masks.get(volume_id, {}).get("stamp")


def median_fill(image: Image.Image, box: tuple[int, int, int, int]) -> tuple[int, int, int]:
    region = image.crop(box)
    if region.width < 1 or region.height < 1:
        return (200, 198, 192)
    pixels = list(region.getdata())
    return tuple(
        int(statistics.median(pixel[channel] for pixel in pixels))
        for channel in range(3)
    )


def mask_stamp(source: Path, destination: Path, mask: dict) -> tuple[int, int, int]:
    """Fill the configured bottom-right region and save an OCR-only copy."""
    with Image.open(source) as image:
        image = image.convert("RGB")
        width, height = image.size
        left = int(width * mask["x_min"])
        top = int(height * mask["y_min"])

        # Sample the margin immediately above the label so the fill blends in.
        sample_height = max(8, int(height * 0.03))
        sample_top = max(0, top - sample_height)
        sample_left = max(0, left - int(width * 0.08))
        fill = median_fill(image, (sample_left, sample_top, width, top))

        ImageDraw.Draw(image).rectangle((left, top, width - 1, height - 1), fill=fill)
        destination.parent.mkdir(parents=True, exist_ok=True)
        image.save(destination, "JPEG", quality=95)
        return fill


def build_masked_dir(
    pages: list[dict],
    masked_dir: Path,
    mask: dict | None,
) -> int:
    shutil.rmtree(masked_dir, ignore_errors=True)
    masked_dir.mkdir(parents=True, exist_ok=True)
    masked_count = 0

    for page in pages:
        source = ROOT / page["source_file"]
        if not source.exists():
            raise FileNotFoundError(source)
        destination = masked_dir / f"{page['page_id']}-{page['side']}.jpg"

        if mask and page["side"] in mask.get("sides", []):
            mask_stamp(source, destination, mask)
            masked_count += 1
        else:
            shutil.copy2(source, destination)

    return masked_count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volume", default="vol01")
    args = parser.parse_args()

    volume_dir = ROOT / "images" / args.volume
    pages_path = volume_dir / "pages.json"
    if not pages_path.exists():
        print(f"missing {pages_path}; run `make fetch` first", file=sys.stderr)
        return 2

    data = load_json(pages_path)
    pages = data["pages"]
    ocr_root = ROOT / "ocr" / args.volume
    masked_dir = ocr_root / "masked"
    raw_dir = ocr_root / "raw"

    if not (OCR_APP / "ocr.py").exists():
        print(
            "OCR engine not found at /app. Run through the Makefile so that "
            "vendor/ndlkotenocr-lite/src is mounted.",
            file=sys.stderr,
        )
        return 2

    mask = load_mask(args.volume)
    masked_count = build_masked_dir(pages, masked_dir, mask)
    if mask:
        print(
            f"stamp mask: sides={mask.get('sides')} "
            f"x>={mask['x_min']} y>={mask['y_min']} "
            f"({masked_count} pages masked)"
        )
    else:
        print("stamp mask: none")

    shutil.rmtree(raw_dir, ignore_errors=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    command = [
        sys.executable,
        str(OCR_APP / "ocr.py"),
        "--sourcedir",
        str(masked_dir),
        "--output",
        str(raw_dir),
    ]
    print("running:", " ".join(command))
    subprocess.run(command, cwd=OCR_APP, check=True)

    engine = engine_metadata()

    sys.path.insert(0, str(ROOT / "tools"))
    from postprocess import normalize  # noqa: PLC0415 - path set above

    failed: list[str] = []
    normalized_count = 0
    discarded_total = 0

    for page in pages:
        raw_path = raw_dir / f"{page['page_id']}-{page['side']}.json"
        if not raw_path.exists():
            failed.append(page["page_id"])
            print(f"  missing raw OCR: {raw_path.relative_to(ROOT)}", file=sys.stderr)
            continue

        raw = load_json(raw_path)
        normalized = normalize(raw, page, engine, mask=mask)
        discarded_total += normalized["preprocessing"]["discarded_lines"]
        output_path = ocr_root / f"{page['page_id']}.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(normalized, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        normalized_count += 1
        print(f"  {page['page_id']}: {len(normalized['lines'])} lines")

    run_record = {
        "volume": args.volume,
        "ran_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "engine": engine,
        "pages": len(pages),
        "normalized": normalized_count,
        "failed": failed,
        "stamp_mask": mask,
        "masked_pages": masked_count,
        "discarded_stamp_lines": discarded_total,
    }
    run_path = ocr_root / "run.json"
    run_path.write_text(
        json.dumps(run_record, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    if failed:
        print(f"OCR failed for: {', '.join(failed)}", file=sys.stderr)
        return 1

    print(
        f"normalized {normalized_count} pages -> {run_path.relative_to(ROOT)} "
        f"(stamp lines discarded: {discarded_total})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
