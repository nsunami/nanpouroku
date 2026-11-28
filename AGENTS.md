# AGENTS.md

## Current scope
- Only `vol01` is fetched: 112 pages, 1,015 OCR lines.
- p009 has a `review` transcription and an `ai-draft` translation.
- No page is `proofread`; do not describe the text as verified.
- Volumes 2–10 are not fetched.

## Toolchain
- Run Python tooling through `make`; the host has no pip/Node. Do not run `pip`, `npm`, or `python tools/*.py` directly.
- `make setup` once builds the `nanpo-tools` image and clones `vendor/ndlkotenocr-lite`; it pins the commit in `meta/ocr-engine.json`.
- Main loop: `make fetch` → `make ocr` → `make build` → `make check`.
- `make build` rebuilds `dist/` from every fetched volume. `VOL` only affects `fetch`, `ocr`, and `report`.
- `make edit` serves both editors at http://localhost:8000 (127.0.0.1 only, no auth):
  - OCR: `/edit/vol01/p009`
  - Translation: `/edit-translation/vol01/p009`
- Editor saves do not rebuild the site; run `make build`.
- `make serve` serves `dist/` at http://localhost:8001.
- OCR dependencies in `requirements.txt` are pinned to tested versions; don’t upgrade casually.

## Generated vs source
- `dist/` is generated. `make build` deletes and rebuilds it; never edit it by hand.
- `ocr/` is machine output, `text/` is the human correction layer, `translations/` holds translations and the glossary, `site/` is the site source.
- Build merges OCR and corrections by page ID and line ID (`l0001`). Re-running `make ocr` can renumber line IDs and invalidate `text/` and `translations/`; back up and compare before re-OCR.
- `images/`, `ocr/**/raw/`, `ocr/**/masked/`, `vendor/`, and `dist/` are gitignored. A fresh clone needs `make setup && make fetch && make ocr && make build`.
- Page IDs run right page then left page per spread: `p001` = spread 1 right, `p002` = spread 1 left.

## OCR pipeline
- `make ocr` masks the archive label on right-hand pages (`meta/masks.json`: x ≥ 0.80, y ≥ 0.93), writes masked copies to `ocr/vol01/masked/`, and OCRs those. Display images keep the label.
- Do not mask the red manuscript seal inside the page; only the bottom-right white archive label.
- The label is 国立公文書館 (National Archives of Japan), not NDL. NDL is the OCR engine.
- `make ocr` needs the vendor tree mounted at `/app`; use the make target.
- `make fetch` rewrites `images/<vol>/pages.json` with only the selected pages. `START`/`LIMIT` can silently shrink the site; use the defaults for a full volume.
- `make setup`, `make fetch`, and `make font` need network access.

## Site and font
- The site is Python + Jinja2; there is no Node toolchain.
- Vertical text depends on the self-hosted `Nanpo Serif` subset (`site/static/fonts/nanpo-serif.woff2`). After adding Japanese text, run `make font`; missing glyphs fall back and can rotate on Linux.
- Do not remove the font stack or `text-orientation` from `.text-body`.
- For subpath deployment: `SITE_BASE=/repo make build`; the Makefile forwards it.
- `dist/` is ~85 MB, mostly images.

## Data and translation
- OCR: `ocr/vol01/vol01-p009.json`
- Correction: `text/vol01/vol01-p009.json`
- Translation: `translations/vol01/p009.json` — note the filename has no `vol01-` prefix.
- Source statuses are `ocr`, `review`, `proofread`. Translation statuses are `ai-draft`, `review`, `reviewed`; they are independent.
- The translation is independently written from the public-domain manuscript. Do not copy published translations (熊倉/水野/筒井 etc.). Keep AI text at `ai-draft` until reviewed.
- Proofread the source in `text/` before translating; the facsimile is authoritative. Follow `TRANSLATION.md`.
- The 10 physical books do not map 1:1 to the seven traditional chapters; `meta/toc.json` is still empty.

## Commits
- Use Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `chore:`), with a scope where useful: `feat(translation): add p009 pilot`.

## Validation
- There is no pytest suite. `make check` validates internal links, OCR/correction data, the search index, translation source line IDs, and glossary slugs.
- `make check` reads `dist/`; run `make build` first.
- `make report` prints CER by comparing `text/` with OCR; it includes `review` pages. p009 is currently 10.6% on one page, not the 10-page sample.
- For UI changes, check the browser: vertical text, line/bbox hover, `V`/`F`/arrow keys, search layer filter, and both editors. `make build`/`check` do not run browser tests.
- Read `PLAN.md` for design decisions, `TRANSLATION.md` for translation style, and `REPORT.md` for proofreading/CER status.
