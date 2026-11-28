#!/usr/bin/env python3
"""Fetch NAJDA IIIF page crops for one volume.

Each manifest canvas is a two-page opening. We request the right and left
halves separately at 3,000 px on the long edge, then generate WebP display
derivatives.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
USER_AGENT = "nanpouroku-pilot/0.1 (research; contact: local)"
MIN_BYTES = 10_000


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def http_get_json(url: str, retries: int = 5) -> dict:
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except Exception as error:  # noqa: BLE001 - network errors vary
            last_error = error
            if attempt == retries - 1:
                break
            time.sleep(2**attempt)
    raise RuntimeError(f"failed to fetch {url}: {last_error}")


def download(url: str, destination: Path, retries: int = 5, force: bool = False) -> bool:
    """Download url to destination. Returns True if a download happened."""
    if not force and destination.exists() and destination.stat().st_size >= MIN_BYTES:
        return False

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".part")
    last_error: Exception | None = None

    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=180) as response:
                payload = response.read()
            if len(payload) < MIN_BYTES:
                raise RuntimeError(f"short response ({len(payload)} bytes)")
            temporary.write_bytes(payload)
            temporary.replace(destination)
            return True
        except Exception as error:  # noqa: BLE001 - network errors vary
            last_error = error
            if temporary.exists():
                temporary.unlink()
            if attempt == retries - 1:
                break
            time.sleep(2**attempt)

    raise RuntimeError(f"failed to download {url}: {last_error}")


def canvas_service(canvas: dict) -> str:
    resource = canvas["images"][0]["resource"]
    service = resource.get("service")
    if isinstance(service, list):
        service = service[0]
    if isinstance(service, dict):
        value = service.get("@id") or service.get("id")
        if value:
            return value
    url = resource.get("@id") or resource.get("id")
    if not url:
        raise ValueError("canvas has no image resource")
    return url.split("/full/")[0]


def build_page_list(canvases: list[dict], volume: dict) -> list[dict]:
    pages: list[dict] = []
    for spread_index, canvas in enumerate(canvases, start=1):
        canvas_id = str(canvas.get("@id", "")).rstrip("/").rsplit("/", 1)[-1]
        service = canvas_service(canvas)
        for side, region in (("right", "pct:50,0,50,100"), ("left", "pct:0,0,50,100")):
            page_number = (spread_index - 1) * 2 + (1 if side == "right" else 2)
            page_id = f"{volume['id']}-p{page_number:03d}"
            pages.append(
                {
                    "page_id": page_id,
                    "volume": volume["id"],
                    "item_id": volume["item_id"],
                    "spread": spread_index,
                    "side": side,
                    "canvas_id": canvas_id,
                    "canvas_index": spread_index,
                    "source_url": f"{service}/{region}/3000,/0/native.jpg",
                    "source_file": f"images/{volume['id']}/src/{page_id}-{side}.jpg",
                    "webp": {
                        "800": f"images/{volume['id']}/{page_id}-{side}-800.webp",
                        "1600": f"images/{volume['id']}/{page_id}-{side}-1600.webp",
                        "full": f"images/{volume['id']}/{page_id}-{side}-full.webp",
                    },
                }
            )
    return pages


def write_webp_set(source: Path, page: dict, force: bool = False) -> None:
    targets = [("800", 800), ("1600", 1600), ("full", 100_000)]
    with Image.open(source) as image:
        image = image.convert("RGB")
        for label, width in targets:
            destination = ROOT / page["webp"][label]
            if not force and destination.exists():
                continue
            output = image
            if image.width > width:
                height = round(image.height * width / image.width)
                output = image.resize((width, height), Image.Resampling.LANCZOS)
            destination.parent.mkdir(parents=True, exist_ok=True)
            output.save(destination, "WEBP", quality=82, method=4)
            print(f"    webp {label}: {destination.relative_to(ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volume", default="vol01")
    parser.add_argument("--start", type=int, default=1, help="1-based page number")
    parser.add_argument("--limit", type=int, default=0, help="number of pages; 0 = all")
    parser.add_argument("--force", action="store_true", help="re-download and re-encode")
    args = parser.parse_args()

    registry = load_json(ROOT / "meta" / "volumes.json")
    volume = next((item for item in registry["volumes"] if item["id"] == args.volume), None)
    if volume is None:
        print(f"unknown volume: {args.volume}", file=sys.stderr)
        return 2

    manifest = http_get_json(volume["manifest"])
    canvases = manifest["sequences"][0]["canvases"]
    pages = build_page_list(canvases, volume)

    start = max(1, args.start)
    end = len(pages) + 1 if args.limit <= 0 else min(len(pages) + 1, start + args.limit)
    selected = pages[start - 1 : end - 1]

    print(
        f"{args.volume}: {len(canvases)} spreads, {len(pages)} pages; "
        f"fetching {len(selected)} (pages {start}-{end - 1})"
    )

    for page in selected:
        source = ROOT / page["source_file"]
        fetched = download(page["source_url"], source, force=args.force)
        state = "fetched" if fetched else "cached"
        print(f"  {state} {page['page_id']} ({page['side']})")

        with Image.open(source) as image:
            width, height = image.size
        page["width"] = width
        page["height"] = height

        write_webp_set(source, page, force=args.force)

        if not (1_800 <= width <= 2_800 and 2_500 <= height <= 3_400):
            print(f"    warning: unexpected page size {width}x{height}", file=sys.stderr)

        time.sleep(0.2)

    output = ROOT / "images" / args.volume / "pages.json"
    output.write_text(
        json.dumps(
            {
                "volume": args.volume,
                "label": volume.get("label"),
                "title": volume.get("title"),
                "item_id": volume["item_id"],
                "item_url": volume.get("item_url"),
                "manifest": volume["manifest"],
                "pages": selected,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"wrote {output.relative_to(ROOT)} ({len(selected)} pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
