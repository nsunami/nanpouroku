#!/usr/bin/env python3
"""Local proofreading editor for 南方録.

Run through `make edit`; binds to localhost:8000 via Docker.
"""

from __future__ import annotations

import datetime as dt
import json
import mimetypes
import re
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request, send_from_directory

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = ROOT / "site" / "templates"
IMAGE_DIR = ROOT / "images"
TEXT_DIR = ROOT / "text"
TRANSLATION_DIR = ROOT / "translations"
PAGE_ID_RE = re.compile(r"^p\d{3}$")
VOLUME_ID_RE = re.compile(r"^vol\d{2}$")

app = Flask(__name__, template_folder=str(TEMPLATE_DIR))


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_volumes() -> list[dict]:
    return load_json(ROOT / "meta" / "volumes.json")["volumes"]


def get_volume(volume_id: str) -> dict:
    if not VOLUME_ID_RE.match(volume_id):
        abort(404)
    volume = next((item for item in load_volumes() if item["id"] == volume_id), None)
    if volume is None:
        abort(404)
    return volume


def load_pages(volume_id: str) -> list[dict]:
    path = IMAGE_DIR / volume_id / "pages.json"
    if not path.exists():
        return []
    return load_json(path)["pages"]


def get_page(volume_id: str, page_id: str) -> dict:
    if not PAGE_ID_RE.match(page_id):
        abort(404)
    page = next(
        (item for item in load_pages(volume_id) if item["page_id"] == f"{volume_id}-{page_id}"),
        None,
    )
    if page is None:
        abort(404)
    return page


def text_path(volume_id: str, page_id: str) -> Path:
    return TEXT_DIR / volume_id / f"{volume_id}-{page_id}.json"


def read_text_page(volume_id: str, page_id: str) -> dict | None:
    path = text_path(volume_id, page_id)
    if not path.exists():
        return None
    return load_json(path)


def translation_path(volume_id: str, page_id: str) -> Path:
    return TRANSLATION_DIR / volume_id / f"{page_id}.json"


def read_translation(volume_id: str, page_id: str) -> dict | None:
    path = translation_path(volume_id, page_id)
    if not path.exists():
        return None
    return load_json(path)


def source_lines(volume_id: str, page_id: str) -> list[dict]:
    text_page = read_text_page(volume_id, page_id)
    if text_page and text_page.get("lines"):
        return [
            {"id": line["id"], "text": line.get("text", "")}
            for line in text_page["lines"]
            if not line.get("deleted")
        ]
    ocr_file = ROOT / "ocr" / volume_id / f"{volume_id}-{page_id}.json"
    if ocr_file.exists():
        return [
            {"id": line["id"], "text": line.get("text", "")}
            for line in load_json(ocr_file)["lines"]
        ]
    return []


def load_glossary_terms() -> list[dict]:
    path = TRANSLATION_DIR / "glossary.json"
    if not path.exists():
        return []
    return load_json(path).get("terms", [])


def default_translation(volume: dict, page: dict) -> dict:
    page_id = page["page_id"]
    slug = page_id.split("-", 1)[1]
    lines = source_lines(volume["id"], page_id)
    line_ids = [line["id"] for line in lines]
    original = "".join(line["text"] for line in lines)
    return {
        "version": 1,
        "volume": volume["id"],
        "page_id": page_id,
        "title": f"{volume['title']} {slug}",
        "status": "ai-draft",
        "note": "AIによる下訳。原文と照合して校正してください。",
        "translator": "",
        "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "passages": [
            {
                "id": f"{page_id}-001",
                "title": "",
                "original": original,
                "modern": "",
                "notes": [],
                "source": {
                    "ranges": [{"page": page_id, "lines": line_ids}]
                },
                "status": "ai-draft",
            }
        ],
    }


def editor_lines(page: dict, ocr: dict | None, text_page: dict | None) -> list[dict]:
    corrections = {
        line["id"]: line for line in (text_page or {}).get("lines", []) if line.get("id")
    }
    lines: list[dict] = []

    for line in (ocr or {}).get("lines", []):
        correction = corrections.get(line["id"], {})
        lines.append(
            {
                "id": line["id"],
                "text": correction.get("text", line["text"]),
                "ocr_text": line["text"],
                "confidence": line.get("confidence"),
                "type": correction.get("type", line.get("type", "body")),
                "note": correction.get("note", ""),
                "deleted": bool(correction.get("deleted", False)),
                "bbox": line.get("bbox"),
            }
        )

    ocr_ids = {line["id"] for line in (ocr or {}).get("lines", [])}
    for correction in (text_page or {}).get("lines", []):
        if correction.get("id") in ocr_ids:
            continue
        lines.append(
            {
                "id": correction["id"],
                "text": correction.get("text", ""),
                "ocr_text": "",
                "confidence": None,
                "type": correction.get("type", "body"),
                "note": correction.get("note", ""),
                "deleted": bool(correction.get("deleted", False)),
                "bbox": correction.get("bbox"),
            }
        )

    return lines


@app.route("/")
def index():
    volumes = []
    for volume in load_volumes():
        pages = load_pages(volume["id"])
        if not pages:
            continue
        rows = []
        for page in pages:
            text_page = read_text_page(volume["id"], page["page_id"].split("-", 1)[1])
            status = (text_page or {}).get("status", "ocr")
            rows.append(
                {
                    "page": page,
                    "status": status,
                    "edited": text_page is not None,
                }
            )
        volumes.append({"volume": volume, "pages": rows})
    return render_template("editor_index.html", volumes=volumes)


@app.route("/edit/<volume_id>/<page_id>")
def edit(volume_id: str, page_id: str):
    volume = get_volume(volume_id)
    page = get_page(volume_id, page_id)
    pages = load_pages(volume_id)
    index = pages.index(page)
    return render_template(
        "editor.html",
        volume=volume,
        page=page,
        page_id=page_id,
        prev_page=pages[index - 1]["page_id"].split("-", 1)[1] if index > 0 else None,
        next_page=pages[index + 1]["page_id"].split("-", 1)[1] if index + 1 < len(pages) else None,
        site_url=f"/{volume_id}/{page_id}/",
    )


@app.route("/api/page/<volume_id>/<page_id>")
def api_get(volume_id: str, page_id: str):
    volume = get_volume(volume_id)
    page = get_page(volume_id, page_id)
    ocr_file = ROOT / "ocr" / volume_id / f"{volume_id}-{page_id}.json"
    ocr = load_json(ocr_file) if ocr_file.exists() else None
    text_page = read_text_page(volume_id, page_id)
    pages = load_pages(volume_id)
    index = pages.index(page)

    return jsonify(
        {
            "volume": volume,
            "page": page,
            "image_url": "/" + page["webp"]["1600"],
            "full_url": "/" + page["webp"]["full"],
            "status": (text_page or {}).get("status", "ocr"),
            "page_note": (text_page or {}).get("page_note", ""),
            "lines": editor_lines(page, ocr, text_page),
            "prev_page": pages[index - 1]["page_id"].split("-", 1)[1] if index > 0 else None,
            "next_page": pages[index + 1]["page_id"].split("-", 1)[1]
            if index + 1 < len(pages)
            else None,
            "site_url": f"/{volume_id}/{page_id}/",
            "has_ocr": ocr is not None,
        }
    )


@app.route("/api/page/<volume_id>/<page_id>", methods=["POST"])
def api_save(volume_id: str, page_id: str):
    get_volume(volume_id)
    get_page(volume_id, page_id)
    payload = request.get_json(force=True)
    if not isinstance(payload, dict):
        abort(400)

    status = payload.get("status", "ocr")
    if status not in ("ocr", "review", "proofread"):
        abort(400)

    lines = []
    for line in payload.get("lines", []):
        if not isinstance(line, dict) or not line.get("id"):
            continue
        lines.append(
            {
                "id": line["id"],
                "text": str(line.get("text", "")),
                "type": line.get("type", "body"),
                "note": str(line.get("note", "")),
                "deleted": bool(line.get("deleted", False)),
                "bbox": line.get("bbox"),
            }
        )

    record = {
        "page_id": f"{volume_id}-{page_id}",
        "status": status,
        "lines": lines,
        "page_note": str(payload.get("page_note", "")),
        "proofreader": str(payload.get("proofreader", "")),
        "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }

    path = text_path(volume_id, page_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(path)

    return jsonify({"ok": True, "updated_at": record["updated_at"], "path": str(path.relative_to(ROOT))})


@app.route("/edit-translation/<volume_id>/<page_id>")
def edit_translation(volume_id: str, page_id: str):
    volume = get_volume(volume_id)
    page = get_page(volume_id, page_id)
    return render_template(
        "editor_translation.html",
        volume=volume,
        page=page,
        page_id=page_id,
        site_url=f"/translation/{volume_id}/{page_id}/",
    )


@app.route("/api/translation/<volume_id>/<page_id>")
def api_translation_get(volume_id: str, page_id: str):
    volume = get_volume(volume_id)
    page = get_page(volume_id, page_id)
    translation = read_translation(volume_id, page_id) or default_translation(volume, page)
    return jsonify(
        {
            "volume": volume,
            "page": page,
            "page_id": page_id,
            "image_url": "/" + page["webp"]["1600"],
            "source_lines": source_lines(volume_id, page_id),
            "translation": translation,
            "glossary": load_glossary_terms(),
            "site_url": f"/translation/{volume_id}/{page_id}/",
            "ocr_edit_url": f"/edit/{volume_id}/{page_id}",
        }
    )


@app.route("/api/translation/<volume_id>/<page_id>", methods=["POST"])
def api_translation_save(volume_id: str, page_id: str):
    get_volume(volume_id)
    get_page(volume_id, page_id)
    payload = request.get_json(force=True)
    if not isinstance(payload, dict):
        abort(400)

    status = payload.get("status", "ai-draft")
    if status not in ("ai-draft", "review", "reviewed"):
        abort(400)

    passages = []
    for index, passage in enumerate(payload.get("passages", []), start=1):
        if not isinstance(passage, dict):
            continue
        passage_status = passage.get("status", "ai-draft")
        if passage_status not in ("ai-draft", "review", "reviewed"):
            passage_status = "ai-draft"

        notes = []
        for note in passage.get("notes", []):
            if not isinstance(note, dict):
                continue
            term = str(note.get("term", "")).strip()
            text = str(note.get("text", "")).strip()
            if term or text:
                notes.append({"term": term, "text": text})

        ranges = []
        for source_range in passage.get("source", {}).get("ranges", []):
            if not isinstance(source_range, dict):
                continue
            ranges.append(
                {
                    "page": str(source_range.get("page", "")),
                    "lines": [
                        str(line_id)
                        for line_id in source_range.get("lines", [])
                        if line_id
                    ],
                }
            )

        passages.append(
            {
                "id": str(
                    passage.get("id")
                    or f"{volume_id}-{page_id}-{index:03d}"
                ),
                "title": str(passage.get("title", "")),
                "original": str(passage.get("original", "")),
                "modern": str(passage.get("modern", "")),
                "notes": notes,
                "source": {"ranges": ranges},
                "status": passage_status,
            }
        )

    record = {
        "version": 1,
        "volume": volume_id,
        "page_id": f"{volume_id}-{page_id}",
        "title": str(payload.get("title", "")),
        "status": status,
        "note": str(payload.get("note", "")),
        "translator": str(payload.get("translator", "")),
        "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "passages": passages,
    }

    path = translation_path(volume_id, page_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)

    return jsonify(
        {
            "ok": True,
            "updated_at": record["updated_at"],
            "path": str(path.relative_to(ROOT)),
        }
    )


@app.route("/images/<path:filename>")
def images(filename: str):
    mimetype = mimetypes.guess_type(filename)[0]
    if filename.lower().endswith(".webp"):
        mimetype = "image/webp"
    return send_from_directory(IMAGE_DIR, filename, mimetype=mimetype)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)
