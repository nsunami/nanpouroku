# 南方録 全文サイト

Static full-text site for 『南方録』, built from the National Archives of Japan
(NAJDA) IIIF scans and NDL's kuzushiji OCR, with a local proofreading editor.

## Current status

- **Volume 1:** 112 pages fetched at 2,305 × 3,000 px and OCRed with NDL古典籍OCR-Lite.
- **Site:** home, volume index, page reader, search, progress, about, rights.
- **Reader:** vertical text by default, horizontal toggle, image/text hover sync, zoom, fullscreen, keyboard navigation.
- **Editor:** local Flask editor with line editing, merge, delete, notes, status, and JSON save.
- **Proofreading:** 0 pages verified so far; every page is labelled `OCR未校正`.
- **現代語訳:** p009 pilot (3 passages), AI下訳, linked to the facsimile; human review pending.
- **Volumes 2–10:** not fetched yet.

The pilot stops after volume 1. See [`PLAN.md`](PLAN.md) and [`REPORT.md`](REPORT.md).

## Quick start

```bash
make setup     # build Docker image, vendor the OCR engine
make fetch     # fetch volume 1 from NAJDA (safe to re-run; cached)
make ocr       # run OCR and normalize output
make build     # build the static site into dist/
make serve     # preview at http://localhost:8001/
```

Open <http://localhost:8001/>.

## Proofreading

```bash
make edit      # local editor at http://localhost:8000/
```

Select a page, edit the OCR lines, mark uncertain readings, set the page status,
and save. Corrections are written to:

```
text/vol01/vol01-pNNN.json
```

Rebuild the site to see them:

```bash
make build
```

`ocr/` is immutable machine output; `text/` is the human layer. The build merges
them at render time. Pages marked `校正済` show a green status badge; pages with
unresolved questions can be marked `要確認`.

## 現代語訳

A passage-based modern Japanese translation reader lives at:

```
/translation/                 translation index
/translation/vol01/           volume index
/translation/vol01/p009/      p009 pilot
/glossary/                    term glossary
```

The pilot covers p009 (集雲庵と宗啓) in three passages. Each passage shows:

- the original text, visible by default and collapsible;
- a readable である調 translation;
- inline 訳注 linked to the glossary;
- a link back to the facsimile page and source line.

Statuses are separate for the source and the translation:

- 原文: `OCR未校正` / `要確認` / `校正済`
- 訳: `AI下訳` / `要確認` / `校正済`

The translation editor is local:

```bash
make edit
# http://localhost:8000/edit-translation/vol01/p009
```

It edits `translations/vol01/p009.json`; the glossary is
`translations/glossary.json`. Rebuild after saving:

```bash
make build
```

If new translation text introduces characters missing from the display font,
regenerate the subset:

```bash
make font
```

The translation is independently written from the public-domain manuscript.
Do not copy existing published translations. See
[`TRANSLATION.md`](TRANSLATION.md) for the style guide.

## Commands

| Command | Purpose |
|---|---|
| `make setup` | Build the Docker image and vendor NDL古典籍OCR-Lite |
| `make fetch VOL=vol01 START=1 LIMIT=0` | Fetch pages from NAJDA IIIF |
| `make ocr VOL=vol01` | Run OCR and write normalized JSON |
| `make build` | Build the full static site |
| `make smoke` | Build the small M0 smoke-test page |
| `make edit` | Start the local proofreading editor |
| `make serve` | Serve `dist/` on port 8001 |
| `make check` | Validate links, page data, and the search index |
| `make report` | Compute CER from corrected pages |
| `make font` | Regenerate the Noto Serif JP subset from current text |
| `make clean` | Remove `dist/` |

## Layout

```
meta/           volume registry, scan-label mask, OCR engine metadata
images/         cached IIIF page crops and WebP derivatives
ocr/            normalized OCR JSON (regenerable)
text/           proofreading JSON (human-edited)
translations/   modern translations, glossary
site/           templates, CSS, JS, content, fonts
tools/          fetch, OCR, build, editor, validation, CER
dist/           generated static site
vendor/         vendored OCR engine (ignored by Git)
```

## Data model

- OCR file: `ocr/vol01/vol01-p009.json`
  - source canvas, image dimensions, lines with `bbox`, `text`, `confidence`, `vertical`
- Correction file: `text/vol01/vol01-p009.json`
  - `status`: `ocr` | `review` | `proofread`
  - `lines`: `id`, `text`, `type`, `note`, `deleted`
  - `page_note`
- Page IDs run in Japanese reading order: spread 1 right (`p001`), spread 1 left (`p002`), …
- Translation file: `translations/vol01/p009.json`
  - `status`: `ai-draft` | `review` | `reviewed`
  - `passages`: `title`, `original`, `modern`, `notes`, `source.ranges`
  - each passage links back to page/line IDs in the OCR data

## Scan label

Every right-hand page carries the National Archives of Japan label at the
bottom right (`国立公文書館 / National Archives of Japan`). It is not manuscript
text.

- A fixed mask in `meta/masks.json` is applied to the OCR input only.
- Any residual line in that region is dropped during post-processing.
- The label remains visible in the facsimile; display images are never modified.
- The first OCR run produced 316 label fragments; the masked OCR now has 1,015 text lines.

Masked OCR copies are written to `ocr/vol01/masked/` and are gitignored.

## OCR quality

OCR is a draft, not an edition. On clean body pages it is readable and often
around 0.9 line confidence; on dense cursive, damaged pages, or marginalia it is
much weaker. The facsimile is authoritative. The reader marks low-confidence
lines in a lighter colour, and the editor exposes the original OCR text beside
each correction.

Transcription conventions:

- Preserve historical kana and kanji.
- Keep manuscript line breaks.
- `□` = illegible character.
- `〔…〕` = editorial supplement.
- `（？）` = uncertain reading.
- Use line types `body`, `heading`, `gloss`, `marginalia`, `seal`.

## Sources and licensing

- Images: 国立公文書館デジタルアーカイブ, 請求番号 199-0313. Public domain.
  Item URLs are in [`site/content/about.md`](site/content/about.md).
- OCR: [NDL古典籍OCR-Lite](https://github.com/ndl-lab/ndlkotenocr-lite),
  国立国会図書館, CC BY 4.0.
- Site text and proofreading data: CC BY-SA 4.0.
- Modern translations and glossary: CC BY-SA 4.0, independently written; AI-assisted drafts are labelled.
- Display font: Noto Serif JP subset, SIL Open Font License 1.1.
  See `site/static/fonts/OFL.txt`.

## Deployment

`dist/` is self-contained and is published to GitHub Pages from the
`gh-pages` branch. To rebuild and publish the current tree:

```bash
make deploy
```

The target builds with `SITE_BASE=/nanpouroku` (override with
`PAGES_BASE=/other make deploy`) and force-pushes `dist/` as a single commit,
so the page images do not pile up in history. GitHub Pages serves the branch
root; `dist/.nojekyll` stops Jekyll from touching the output.

If the site is served under a different subpath, set `SITE_BASE` at build time:

```bash
SITE_BASE=/nanpouroku make build
```

Images account for most of `dist/` (~85 MB for volume 1). For the full ten
volumes, serve images from object storage or a separate asset host.
