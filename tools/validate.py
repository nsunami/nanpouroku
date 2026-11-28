#!/usr/bin/env python3
"""Validate site links and OCR/correction data consistency."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
BASE_PATH = os.environ.get("SITE_BASE", "").rstrip("/")

LINK_RE = re.compile(r'(?:href|src)="([^"]+)"')
SKIP_PREFIXES = ("http://", "https://", "mailto:", "#", "data:", "javascript:")


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def check_links() -> list[tuple[str, str]]:
    missing: list[tuple[str, str]] = []
    for html in DIST.rglob("*.html"):
        text = html.read_text(encoding="utf-8", errors="ignore")
        for raw in LINK_RE.findall(text):
            if raw.startswith(SKIP_PREFIXES):
                continue
            path = raw.split("#", 1)[0].split("?", 1)[0]
            if not path:
                continue
            if path.startswith("/"):
                if BASE_PATH and path.startswith(BASE_PATH + "/"):
                    path = path[len(BASE_PATH) :]
                target = DIST / path.lstrip("/")
            else:
                target = (html.parent / path).resolve()
            if target.is_dir():
                target = target / "index.html"
            if not target.exists():
                missing.append((str(html.relative_to(ROOT)), raw))
    return missing


def check_pages(allow_missing_ocr: bool) -> list[str]:
    errors: list[str] = []
    volumes = load_json(ROOT / "meta" / "volumes.json")["volumes"]
    if len(volumes) != 10:
        errors.append(f"expected 10 volumes, found {len(volumes)}")

    for volume in volumes:
        pages_path = ROOT / "images" / volume["id"] / "pages.json"
        if not pages_path.exists():
            continue
        pages = load_json(pages_path)["pages"]
        expected = volume.get("pages")
        if expected and len(pages) != expected:
            errors.append(
                f"{volume['id']}: expected {expected} pages, found {len(pages)}"
            )

        for page in pages:
            page_id = page["page_id"]
            ocr_path = ROOT / "ocr" / volume["id"] / f"{page_id}.json"
            if not ocr_path.exists():
                if not allow_missing_ocr:
                    errors.append(f"{page_id}: missing OCR JSON")
                continue

            text_path = ROOT / "text" / volume["id"] / f"{page_id}.json"
            if not text_path.exists():
                continue
            ocr_ids = {line["id"] for line in load_json(ocr_path)["lines"]}
            text = load_json(text_path)
            for line in text.get("lines", []):
                if line.get("id") not in ocr_ids:
                    errors.append(
                        f"{page_id}: correction line {line.get('id')} has no OCR line"
                    )
            if text.get("status") not in ("ocr", "review", "proofread"):
                errors.append(f"{page_id}: invalid status {text.get('status')!r}")

    return errors


def check_search_index() -> list[str]:
    path = DIST / "search-index.json"
    if not path.exists():
        return ["missing dist/search-index.json"]
    errors: list[str] = []
    for entry in load_json(path).get("pages", []):
        url = entry.get("url", "")
        if not url:
            errors.append("search entry without URL")
            continue
        path_only = url.split("#", 1)[0]
        if BASE_PATH and path_only.startswith(BASE_PATH):
            path_only = path_only[len(BASE_PATH) :]
        target = DIST / path_only.lstrip("/") / "index.html"
        if not target.exists():
            errors.append(f"search URL has no page: {url}")
    return errors


def check_translations() -> list[str]:
    errors: list[str] = []
    base = ROOT / "translations"
    if not base.exists():
        return errors

    for path in sorted(base.glob("vol*/p*.json")):
        data = load_json(path)
        relative = path.relative_to(ROOT)
        volume_id = data.get("volume", "")
        page_id = data.get("page_id", "")
        if data.get("status") not in ("ai-draft", "review", "reviewed"):
            errors.append(f"{relative}: invalid translation status {data.get('status')!r}")

        pages_path = ROOT / "images" / volume_id / "pages.json"
        if not pages_path.exists():
            errors.append(f"{relative}: missing {pages_path.relative_to(ROOT)}")
            continue
        page_ids = {page["page_id"] for page in load_json(pages_path)["pages"]}
        if page_id not in page_ids:
            errors.append(f"{relative}: source page {page_id} not fetched")

        ocr_path = ROOT / "ocr" / volume_id / f"{page_id}.json"
        line_ids: set[str] = set()
        if ocr_path.exists():
            line_ids = {line["id"] for line in load_json(ocr_path)["lines"]}
        else:
            errors.append(f"{relative}: missing OCR for {page_id}")

        for passage in data.get("passages", []):
            if passage.get("status") not in ("ai-draft", "review", "reviewed"):
                errors.append(
                    f"{relative}: passage {passage.get('id')} has invalid status "
                    f"{passage.get('status')!r}"
                )
            if not passage.get("modern", "").strip():
                errors.append(f"{relative}: passage {passage.get('id')} has no modern text")
            for source_range in passage.get("source", {}).get("ranges", []):
                range_page = source_range.get("page", "")
                if range_page not in page_ids:
                    errors.append(
                        f"{relative}: passage {passage.get('id')} points to unfetched page "
                        f"{range_page}"
                    )
                    continue
                if range_page != page_id:
                    other_ocr = ROOT / "ocr" / volume_id / f"{range_page}.json"
                    other_ids = (
                        {line["id"] for line in load_json(other_ocr)["lines"]}
                        if other_ocr.exists()
                        else set()
                    )
                else:
                    other_ids = line_ids
                for line_id in source_range.get("lines", []):
                    if line_id not in other_ids:
                        errors.append(
                            f"{relative}: passage {passage.get('id')} has unknown line "
                            f"{range_page}/{line_id}"
                        )

    glossary_path = base / "glossary.json"
    if glossary_path.exists():
        slugs = []
        for term in load_json(glossary_path).get("terms", []):
            if not term.get("slug"):
                errors.append("glossary term without slug")
                continue
            if term["slug"] in slugs:
                errors.append(f"duplicate glossary slug: {term['slug']}")
            slugs.append(term["slug"])
            if not term.get("term"):
                errors.append(f"glossary slug {term['slug']} has no term")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-missing-ocr", action="store_true")
    args = parser.parse_args()

    if not DIST.exists():
        print("dist/ does not exist; run `make build` first", file=sys.stderr)
        return 2

    link_errors = check_links()
    page_errors = check_pages(args.allow_missing_ocr)
    search_errors = check_search_index()
    translation_errors = check_translations()

    for error in link_errors:
        print(f"LINK  {error[0]}: {error[1]}", file=sys.stderr)
    for error in page_errors:
        print(f"DATA  {error}", file=sys.stderr)
    for error in search_errors:
        print(f"SEARCH {error}", file=sys.stderr)
    for error in translation_errors:
        print(f"TRANS {error}", file=sys.stderr)

    total = (
        len(link_errors)
        + len(page_errors)
        + len(search_errors)
        + len(translation_errors)
    )
    if total:
        print(f"{total} problem(s) found", file=sys.stderr)
        return 1

    print("OK: links, page data, and search index are consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
