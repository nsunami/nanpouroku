#!/usr/bin/env python3
"""Build a small facsimile + OCR smoke-test page for one volume."""

from __future__ import annotations

import argparse
import html
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volume", default="vol01")
    parser.add_argument("--start", type=int, default=1, help="1-based page number")
    parser.add_argument("--limit", type=int, default=5, help="number of pages to show")
    args = parser.parse_args()

    pages_path = ROOT / "images" / args.volume / "pages.json"
    if not pages_path.exists():
        raise SystemExit(f"missing {pages_path}; run `make fetch` first")

    data = load_json(pages_path)
    all_pages = data["pages"]
    start = max(1, args.start)
    end = len(all_pages) + 1 if args.limit <= 0 else min(len(all_pages) + 1, start + args.limit)
    pages = all_pages[start - 1 : end - 1]

    dist = ROOT / "dist"
    output_dir = dist / "smoke"
    output_dir.mkdir(parents=True, exist_ok=True)
    image_dir = dist / "images" / args.volume
    image_dir.mkdir(parents=True, exist_ok=True)

    cards: list[str] = []
    proofread_count = 0

    for page in pages:
        page_id = page["page_id"]
        webp = ROOT / page["webp"]["1600"]
        if webp.exists():
            shutil.copy2(webp, image_dir / webp.name)

        ocr_path = ROOT / "ocr" / args.volume / f"{page_id}.json"
        if ocr_path.exists():
            ocr = load_json(ocr_path)
            lines = ocr["lines"]
            average = (
                sum(line["confidence"] for line in lines) / len(lines) if lines else 0.0
            )
            meta = f"{len(lines)} lines · avg confidence {average:.3f}"
            text_html = "\n".join(
                f'<p class="line" title="confidence {line["confidence"]:.3f}">'
                f'{html.escape(line["text"])}</p>'
                for line in lines
            )
        else:
            meta = "OCR pending"
            text_html = '<p class="pending">OCR pending</p>'

        relative_image = f"../images/{args.volume}/{page_id}-{page['side']}-1600.webp"
        cards.append(
            f"""
      <article class="page" id="{page_id}">
        <header>
          <h2>{page_id} <small>spread {page['spread']} / {page['side']}</small></h2>
          <p class="meta">{meta}</p>
        </header>
        <div class="body">
          <a class="facsimile" href="{relative_image}" target="_blank" rel="noopener">
            <img src="{relative_image}" alt="{page_id} facsimile" loading="lazy">
          </a>
          <div class="text vertical">{text_html}</div>
        </div>
      </article>"""
        )

    document = f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>南方録 第一冊 — OCR smoke test</title>
<style>
  :root {{ color-scheme: light; --paper: #f6f1e7; --ink: #1e1a16; --muted: #6b5d4a; --line: #e2d6c2; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: "Hiragino Mincho ProN", "Yu Mincho", "Noto Serif JP", serif; background: var(--paper); color: var(--ink); }}
  header.top {{ padding: 2rem clamp(1rem, 4vw, 3rem); border-bottom: 1px solid var(--line); }}
  header.top h1 {{ margin: 0 0 .4rem; font-size: clamp(1.2rem, 3vw, 1.6rem); letter-spacing: .06em; }}
  header.top p {{ margin: 0; color: var(--muted); font: .9rem/1.6 system-ui, sans-serif; }}
  main {{ max-width: 1400px; margin: 0 auto; padding: 2rem clamp(1rem, 4vw, 3rem); display: grid; gap: 2rem; }}
  .page {{ background: #fffdf8; border: 1px solid var(--line); border-radius: 8px; padding: 1rem; }}
  .page h2 {{ margin: 0; font: 600 1rem/1.4 system-ui, sans-serif; }}
  .page h2 small {{ color: var(--muted); font-weight: 400; }}
  .meta {{ margin: .25rem 0 0; font: .8rem/1.4 system-ui, sans-serif; color: var(--muted); }}
  .body {{ display: grid; grid-template-columns: minmax(220px, 40%) 1fr; gap: 1.5rem; margin-top: 1rem; align-items: start; }}
  .facsimile img {{ display: block; width: 100%; height: auto; border: 1px solid var(--line); }}
  .text.vertical {{ writing-mode: vertical-rl; text-orientation: mixed; overflow-x: auto; overflow-y: visible; font-size: 1.05rem; line-height: 1.9; }}
  .text.vertical .line {{ margin: 0 0 0 .1rem; white-space: nowrap; }}
  .pending {{ color: #a33; font-family: system-ui, sans-serif; }}
  @media (max-width: 760px) {{
    main {{ padding: 1rem; }}
    .body {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
<header class="top">
  <h1>南方録 第一冊 — OCR smoke test</h1>
  <p>{len(pages)} pages · NDL古典籍OCR-Lite · unproofread draft · facsimile is authoritative</p>
</header>
<main>
{''.join(cards)}
</main>
</body>
</html>
"""
    output_path = output_dir / "index.html"
    output_path.write_text(document, encoding="utf-8")
    print(f"wrote {output_path.relative_to(ROOT)} ({len(pages)} pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
