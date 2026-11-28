#!/usr/bin/env python3
"""Build the static 南方録 site from OCR data and proofreading files."""

from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path
from typing import Any

import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = ROOT / "site"
TEMPLATE_DIR = SITE_DIR / "templates"
STATIC_DIR = SITE_DIR / "static"
CONTENT_DIR = SITE_DIR / "content"
DIST = ROOT / "dist"
BASE_PATH = os.environ.get("SITE_BASE", "").rstrip("/")

STATUS_LABELS = {
    "proofread": "校正済",
    "review": "要確認",
    "ocr": "OCR未校正",
}
STATUS_ORDER = ["proofread", "review", "ocr"]

TRANSLATION_DIR = ROOT / "translations"
TRANSLATION_STATUS_LABELS = {
    "ai-draft": "AI下訳",
    "review": "要確認",
    "reviewed": "校正済",
}


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_volumes() -> list[dict]:
    return load_json(ROOT / "meta" / "volumes.json")["volumes"]


def url(path: str) -> str:
    if path.startswith(("http://", "https://", "mailto:")):
        return path
    return f"{BASE_PATH}/{path.lstrip('/')}"


def page_slug(page_id: str) -> str:
    return page_id.split("-", 1)[1]


def load_markdown(name: str) -> Markup:
    path = CONTENT_DIR / name
    if not path.exists():
        return Markup("")
    text = path.read_text(encoding="utf-8")
    return Markup(markdown.markdown(text, extensions=["extra", "sane_lists"]))


def load_pages(volume: dict) -> list[dict]:
    path = ROOT / "images" / volume["id"] / "pages.json"
    if not path.exists():
        return []
    return load_json(path)["pages"]


def load_text_page(volume_id: str, page_id: str) -> dict | None:
    path = ROOT / "text" / volume_id / f"{page_id}.json"
    if not path.exists():
        return None
    return load_json(path)


def load_translations() -> list[dict]:
    if not TRANSLATION_DIR.exists():
        return []
    return [
        load_json(path)
        for path in sorted(TRANSLATION_DIR.glob("vol*/p*.json"))
    ]


def load_glossary() -> list[dict]:
    path = TRANSLATION_DIR / "glossary.json"
    if not path.exists():
        return []
    return load_json(path).get("terms", [])


def translation_status_label(status: str) -> str:
    return TRANSLATION_STATUS_LABELS.get(status, status)


def translation_url(volume_id: str, page_slug_value: str) -> str:
    return url(f"/translation/{volume_id}/{page_slug_value}/")


def build_translation_context(
    translation: dict,
    volume: dict,
    page: dict,
    glossary_by_term: dict[str, dict],
    source_status: str,
) -> dict:
    passages = []
    for passage in translation.get("passages", []):
        ranges = passage.get("source", {}).get("ranges", [])
        first = ranges[0] if ranges else {}
        first_page_id = first.get("page", page["page_id"])
        first_lines = first.get("lines", [])
        first_line = first_lines[0] if first_lines else ""
        source_url = url(f"/{volume['id']}/{page_slug(first_page_id)}/")
        if first_line:
            source_url += f"#{first_line}"

        source_labels = []
        for source_range in ranges:
            range_page = source_range.get("page", page["page_id"])
            lines = source_range.get("lines", [])
            label = page_slug(range_page)
            if lines:
                label += f" {lines[0]}–{lines[-1]}" if len(lines) > 1 else f" {lines[0]}"
            source_labels.append(label)

        notes = []
        for note in passage.get("notes", []):
            term = note.get("term", "")
            entry = glossary_by_term.get(term)
            notes.append(
                {
                    "term": term,
                    "text": note.get("text", ""),
                    "url": url(f"/glossary/#{entry['slug']}") if entry else "",
                }
            )

        passages.append(
            {
                **passage,
                "notes": notes,
                "source_url": source_url,
                "source_label": " / ".join(source_labels),
            }
        )

    status = translation.get("status", "ai-draft")
    slug = page_slug(translation["page_id"])
    return {
        "volume": volume,
        "page": page,
        "page_id": translation["page_id"],
        "slug": slug,
        "title": translation.get("title") or f"{volume['title']} {slug}",
        "status": status,
        "status_label": translation_status_label(status),
        "source_status": source_status,
        "source_status_label": STATUS_LABELS.get(source_status, source_status),
        "note": translation.get("note", ""),
        "passages": passages,
        "url": translation_url(volume["id"], slug),
        "facsimile_url": url(f"/{volume['id']}/{slug}/"),
        "glossary_url": url("/glossary/"),
    }


def bbox_style(line: dict, width: int, height: int) -> str:
    bbox = line.get("bbox")
    if not bbox:
        return ""
    xs = [point[0] for point in bbox]
    ys = [point[1] for point in bbox]
    left = min(xs) / width * 100
    top = min(ys) / height * 100
    box_width = (max(xs) - min(xs)) / width * 100
    box_height = (max(ys) - min(ys)) / height * 100
    return (
        f"left:{left:.3f}%;top:{top:.3f}%;"
        f"width:{box_width:.3f}%;height:{box_height:.3f}%"
    )


def merge_page(volume: dict, page: dict, text_page: dict | None) -> dict:
    width = page.get("width", 1)
    height = page.get("height", 1)
    ocr_path = ROOT / "ocr" / volume["id"] / f"{page['page_id']}.json"

    if not ocr_path.exists():
        return {
            "page_id": page["page_id"],
            "slug": page_slug(page["page_id"]),
            "spread": page["spread"],
            "side": page["side"],
            "lines": [],
            "status": "ocr",
            "status_label": STATUS_LABELS["ocr"],
            "avg_confidence": 0.0,
            "text": "",
            "page_note": "",
            "missing_ocr": True,
            "image": page["webp"],
            "width": width,
            "height": height,
        }

    ocr = load_json(ocr_path)
    corrections = (text_page or {}).get("lines", [])
    correction_by_id = {
        line["id"]: line for line in corrections if line.get("id")
    }

    merged: list[dict] = []
    for line in ocr["lines"]:
        correction = correction_by_id.get(line["id"], {})
        if correction.get("deleted"):
            continue
        merged.append(
            {
                "id": line["id"],
                "bbox": line.get("bbox"),
                "bbox_style": bbox_style(line, width, height),
                "text": correction.get("text", line["text"]),
                "ocr_text": line["text"],
                "type": correction.get("type", line.get("type", "body")),
                "note": correction.get("note", ""),
                "confidence": line.get("confidence"),
                "low_confidence": (line.get("confidence") or 0) < 0.5,
                "vertical": line.get("vertical", True),
                "is_extra": False,
            }
        )

    ocr_ids = {line["id"] for line in ocr["lines"]}
    for correction in corrections:
        if correction.get("id") in ocr_ids or correction.get("deleted"):
            continue
        if not correction.get("text"):
            continue
        merged.append(
            {
                "id": correction["id"],
                "bbox": correction.get("bbox"),
                "bbox_style": bbox_style(correction, width, height),
                "text": correction["text"],
                "ocr_text": "",
                "type": correction.get("type", "body"),
                "note": correction.get("note", ""),
                "confidence": None,
                "low_confidence": False,
                "vertical": True,
                "is_extra": True,
            }
        )

    confidences = [line["confidence"] for line in merged if line["confidence"] is not None]
    avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
    status = (text_page or {}).get("status", "ocr")
    if status not in STATUS_LABELS:
        status = "ocr"

    body_lines = [
        line for line in merged if line["type"] in ("body", "heading")
    ]
    return {
        "page_id": page["page_id"],
        "slug": page_slug(page["page_id"]),
        "spread": page["spread"],
        "side": page["side"],
        "lines": merged,
        "status": status,
        "status_label": STATUS_LABELS[status],
        "avg_confidence": round(avg_confidence, 3),
        "text": "\n".join(line["text"] for line in body_lines),
        "page_note": (text_page or {}).get("page_note", ""),
        "missing_ocr": False,
        "image": page["webp"],
        "width": width,
        "height": height,
    }


def page_url(volume: dict, page: dict) -> str:
    return url(f"/{volume['id']}/{page['slug']}/")


def build_page_context(
    volume: dict,
    page: dict,
    pages: list[dict],
    index: int,
    translation: dict | None = None,
) -> dict:
    image = {size: url(f"/{path}") for size, path in page["image"].items()}
    srcset = ", ".join(
        [
            f"{image['800']} 800w",
            f"{image['1600']} 1600w",
            f"{image['full']} {page['width']}w",
        ]
    )

    previous = pages[index - 1] if index > 0 else None
    following = pages[index + 1] if index + 1 < len(pages) else None

    return {
        "page": {
            **page,
            "label": f"{volume['label']} {page['slug']}",
            "title": f"{volume['title']} {page['slug']}",
            "url": page_url(volume, page),
            "image": image,
            "srcset": srcset,
            "side_label": "右" if page["side"] == "right" else "左",
            "prev_url": page_url(volume, previous) if previous else url(f"/{volume['id']}/"),
            "next_url": page_url(volume, following) if following else url(f"/{volume['id']}/"),
            "prev_label": previous["slug"] if previous else "目次",
            "next_label": following["slug"] if following else "目次",
            "translation_url": translation["url"] if translation else "",
            "translation_status_label": translation["status_label"] if translation else "",
        },
        "volume": volume,
        "volume_url": url(f"/{volume['id']}/"),
    }


def stats_for(pages: list[dict]) -> dict:
    counts = {status: 0 for status in STATUS_LABELS}
    confidences = []
    for page in pages:
        counts[page["status"]] = counts.get(page["status"], 0) + 1
        if page["avg_confidence"]:
            confidences.append(page["avg_confidence"])
    total = len(pages)
    return {
        "total": total,
        "counts": counts,
        "ocr": counts.get("ocr", 0),
        "review": counts.get("review", 0),
        "proofread": counts.get("proofread", 0),
        "average_confidence": round(sum(confidences) / len(confidences), 3)
        if confidences
        else 0.0,
        "proofread_percent": round(counts.get("proofread", 0) / total * 100, 1)
        if total
        else 0.0,
    }


def render(env: Environment, template: str, output: Path, **context: Any) -> None:
    document = env.get_template(template).render(**context)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(document, encoding="utf-8")


def copy_static() -> None:
    target = DIST / "static"
    target.mkdir(parents=True, exist_ok=True)
    for item in STATIC_DIR.rglob("*"):
        if item.is_file():
            relative = item.relative_to(STATIC_DIR)
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, destination)


def copy_images(volume: dict, pages: list[dict]) -> None:
    for page in pages:
        images = page.get("image") or page.get("webp") or {}
        for relative in images.values():
            source = ROOT / relative
            destination = DIST / relative
            if not source.exists():
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)


def write_search_index(
    all_pages: list[tuple[dict, dict]],
    translation_contexts: list[dict],
) -> None:
    entries = []
    for volume, page in all_pages:
        if not page["text"].strip():
            continue
        entries.append(
            {
                "id": page["page_id"],
                "volume": volume["id"],
                "volume_label": volume["label"],
                "label": f"{volume['label']} {page['slug']}",
                "url": page_url(volume, page),
                "status": page["status"],
                "status_label": page["status_label"],
                "layer": "original",
                "confidence": page["avg_confidence"],
                "text": page["text"],
            }
        )

    for translation in translation_contexts:
        parts: list[str] = []
        for passage in translation["passages"]:
            parts.append(passage.get("modern", ""))
            parts.append(passage.get("original", ""))
            parts.extend(note["text"] for note in passage.get("notes", []))
        text = "\n".join(part for part in parts if part).strip()
        if not text:
            continue
        entries.append(
            {
                "id": f"translation-{translation['page_id']}",
                "volume": translation["volume"]["id"],
                "volume_label": translation["volume"]["label"],
                "label": f"現代語訳 {translation['volume']['label']} {translation['slug']}",
                "url": translation["url"],
                "status": translation["status"],
                "status_label": translation["status_label"],
                "layer": "translation",
                "confidence": None,
                "text": text,
            }
        )

    payload = {"pages": entries}
    (DIST / "search-index.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volume", default="vol01")
    args = parser.parse_args()

    volumes = load_volumes()
    env = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.globals.update(
        url=url,
        site={
            "title": "南方録 全文",
            "description": "国立公文書館所蔵『南方録』の高精細画像とOCR全文を読む。",
        },
        status_labels=STATUS_LABELS,
    )
    env.filters["markdown"] = lambda text: Markup(
        markdown.markdown(text, extensions=["extra", "sane_lists"])
    )

    DIST.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir(parents=True, exist_ok=True)
    # GitHub Pages would otherwise run Jekyll and could drop files.
    (DIST / ".nojekyll").write_text("", encoding="utf-8")
    copy_static()

    volume_reports = []
    volume_contexts: dict[str, dict] = {}

    for volume in volumes:
        raw_pages = load_pages(volume)
        if not raw_pages:
            volume_reports.append(
                {
                    "volume": volume,
                    "stats": stats_for([]),
                    "url": None,
                    "fetched": False,
                }
            )
            continue

        merged_pages = [
            merge_page(volume, page, load_text_page(volume["id"], page["page_id"]))
            for page in raw_pages
        ]
        stats = stats_for(merged_pages)
        copy_images(volume, raw_pages)

        volume_url = url(f"/{volume['id']}/")
        volume_contexts[volume["id"]] = {
            "volume": volume,
            "pages": merged_pages,
            "stats": stats,
            "url": volume_url,
        }
        volume_reports.append(
            {
                "volume": volume,
                "stats": stats,
                "url": volume_url,
                "fetched": True,
            }
        )

    all_pages: list[tuple[dict, dict]] = []
    for volume in volumes:
        if volume["id"] not in volume_contexts:
            continue
        for page in volume_contexts[volume["id"]]["pages"]:
            all_pages.append((volume, page))

    glossary = load_glossary()
    glossary_by_term = {term["term"]: term for term in glossary}
    translation_contexts: list[dict] = []
    translation_by_page: dict[tuple[str, str], dict] = {}

    for translation in load_translations():
        volume = next((item for item in volumes if item["id"] == translation.get("volume")), None)
        if volume is None or volume["id"] not in volume_contexts:
            continue
        pages = volume_contexts[volume["id"]]["pages"]
        page = next(
            (item for item in pages if item["page_id"] == translation.get("page_id")),
            None,
        )
        if page is None:
            continue
        source_status = (
            load_text_page(volume["id"], page["page_id"]) or {}
        ).get("status", "ocr")
        context = build_translation_context(
            translation,
            volume,
            page,
            glossary_by_term,
            source_status,
        )
        translation_contexts.append(context)
        translation_by_page[(volume["id"], page["page_id"])] = context

    for volume in volumes:
        context = volume_contexts.get(volume["id"])
        if not context:
            continue
        pages = context["pages"]
        for index, page in enumerate(pages):
            translation = translation_by_page.get((volume["id"], page["page_id"]))
            page_context = build_page_context(
                volume,
                page,
                pages,
                index,
                translation=translation,
            )
            render(
                env,
                "page.html",
                DIST / volume["id"] / page["slug"] / "index.html",
                **page_context,
            )
        render(
            env,
            "volume.html",
            DIST / volume["id"] / "index.html",
            volume=volume,
            volume_url=context["url"],
            pages=pages,
            stats=context["stats"],
        )

    write_search_index(all_pages, translation_contexts)

    home_pages = [page for _, page in all_pages if page["text"].strip()]
    featured_candidates = [
        page
        for page in home_pages
        if len(page["lines"]) >= 8 and "□" not in page["text"]
    ]
    pool = featured_candidates or home_pages
    featured = (
        max(
            pool,
            key=lambda page: (
                page["status"] == "proofread",
                page["avg_confidence"],
                len(page["lines"]),
            ),
        )
        if pool
        else None
    )
    if featured:
        featured_volume = next(
            volume for volume, page in all_pages if page["page_id"] == featured["page_id"]
        )
        featured_pages = volume_contexts[featured_volume["id"]]["pages"]
        featured_index = next(
            index
            for index, page in enumerate(featured_pages)
            if page["page_id"] == featured["page_id"]
        )
        featured_context = build_page_context(
            featured_volume,
            featured,
            featured_pages,
            featured_index,
            translation=translation_by_page.get(
                (featured_volume["id"], featured["page_id"])
            ),
        )
    else:
        featured_context = None

    home_stats = stats_for([page for _, page in all_pages])

    render(
        env,
        "home.html",
        DIST / "index.html",
        home_html=load_markdown("home.md"),
        featured=featured_context,
        stats=home_stats,
        volumes=volume_reports,
    )
    render(
        env,
        "volumes.html",
        DIST / "volumes" / "index.html",
        volumes=volume_reports,
        stats=home_stats,
    )
    render(
        env,
        "search.html",
        DIST / "search" / "index.html",
        stats=home_stats,
    )
    render(
        env,
        "progress.html",
        DIST / "progress" / "index.html",
        volumes=volume_reports,
        stats=home_stats,
    )
    render(
        env,
        "about.html",
        DIST / "about" / "index.html",
        about_html=load_markdown("about.md"),
    )
    render(
        env,
        "rights.html",
        DIST / "rights" / "index.html",
        rights_html=load_markdown("rights.md"),
    )

    translation_groups = []
    for volume in volumes:
        items = [
            context
            for context in translation_contexts
            if context["volume"]["id"] == volume["id"]
        ]
        if items:
            translation_groups.append({"volume": volume, "pages": items})

    render(
        env,
        "translation_index.html",
        DIST / "translation" / "index.html",
        groups=translation_groups,
        heading="現代語訳",
        intro="AIによる下訳です。原文と照らして読み、必要に応じて校正してください。",
    )
    for group in translation_groups:
        render(
            env,
            "translation_index.html",
            DIST / "translation" / group["volume"]["id"] / "index.html",
            groups=[group],
            heading=f"{group['volume']['title']} 現代語訳",
            intro="AIによる下訳です。原文と照らして読み、必要に応じて校正してください。",
        )
        for item in group["pages"]:
            render(
                env,
                "translation.html",
                DIST / "translation" / group["volume"]["id"] / item["slug"] / "index.html",
                translation=item,
                glossary=glossary,
            )

    render(
        env,
        "glossary.html",
        DIST / "glossary" / "index.html",
        terms=glossary,
    )

    print(
        f"built {len(all_pages)} pages, {len(translation_contexts)} translation page(s) "
        f"across {len(volume_contexts)} volume(s) -> {DIST.relative_to(ROOT)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
