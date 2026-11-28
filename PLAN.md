# 南方録 Full-Text Website — Pilot Plan

**Status (2026-11-29):** M0–M6 implemented. Volume 1 is fetched (112 pages) and OCRed; the static site and local editor are working. The National Archives scan label is masked out of OCR while remaining in the facsimile. A one-page 現代語訳 pilot (p009, 3 passages) is built with a separate translation reader, glossary, and local translation editor. M7 (10-page proofreading and accuracy report) and translation review are pending.
**Pilot volume:** 『南方録』第一冊 (NAJDA item `4350741`), 56 spreads / ~112 pages.
**Purpose:** validate image quality, OCR quality, reading UX, and the real cost of proofreading before committing to all 10 books.

---

## 1. Goals and non-goals

### Pilot goals

1. Build a reproducible pipeline from NAJDA IIIF images to per-page OCR data.
2. Build a static reading site with facsimile images and vertical Japanese text.
3. Build a local proofreading editor that saves corrections as Git-friendly JSON.
4. Measure OCR accuracy and proofreading time on 10 representative pages.
5. Produce a go/no-go report for the remaining nine volumes.

### Explicit non-goals for the pilot

- All 10 volumes (537 spreads / ~1,074 pages).
- Modern Japanese translation or modern orthography.
- Crowd editing, user accounts, or a hosted CMS.
- A perfect diplomatic transcription.
- Deep-zoom tiling or TEI export.

---

## 2. What has already been verified

### 2.1 The Wikimedia PDFs are not the best source

The 10 Commons PDFs are downsampled derivatives. Each PDF page is a two-page spread at 2,362 × 1,537 px, i.e. roughly 1,180 × 1,537 px per page.

NAJDA, the archive the PDFs came from, exposes a IIIF manifest per volume. The original scan is **6,300 × 4,100 px per spread**. The IIIF image service caps requests at 3,000 px on the long edge, but a half-spread request yields **2,305 × 3,000 px per page** — about 2.5× the PDF's per-page resolution.

| Source | Per spread | Per page |
|---|---|---|
| Wikimedia PDF | 2,362 × 1,537 | ~1,180 × 1,537 |
| NAJDA IIIF page crop | — | **2,305 × 3,000** |
| NAJDA original | **6,300 × 4,100** | ~3,150 × 4,100 |

IIIF manifest:

```
https://www.digital.archives.go.jp/api/iiif/4350741/manifest.json
```

Page-crop pattern (right half shown):

```
{image-service}/pct:50,0,50,100/3000,/0/native.jpg
```

### 2.2 Kuzushiji OCR works on CPU

NDL's **NDL古典籍OCR-Lite** (`ndl-lab/ndlkotenocr-lite`, CC BY 4.0) was tested on real pages from volume 1, running in Docker on this 2-core ARM VM with no GPU.

- Model size: ~79 MB (two ONNX models).
- Speed: **~2.0–2.3 seconds per page**.
- All 537 spreads would take roughly **40 minutes** of OCR compute.
- Output includes line bounding boxes, text, vertical/horizontal flag, and per-line confidence.
- Body-text lines on a clean page scored around 0.9 confidence; marginal glosses around 0.4.

Sample OCR from a dense cursive page (uncorrected):

```
子トセリ休居士ノ時ハ乱世素朴ノ趣ニテ草庵ノ他
而白色抔思ひシモスデニ治世ニ成テ誰〳〵モ世ノ快
楽には成様〳〵アク迄食シアタヽカニ衣テ倦興
```

This is readable but not publishable as-is. Spot-reading suggests roughly 80–90% character accuracy on clean pages, lower on the most cursive or damaged pages. The pilot will measure this properly rather than guess.

### 2.3 No existing full transcription was found

- NDL's next-generation digital library contains OCR text for ~80,000 classical items; no 南方録 text was found in that corpus.
- The みんなで翻刻 data repository contains no 南方録 transcription.
- Pre-war printed editions exist, but are partial or restricted:
  - 1917 智淵堂『南坊録 : 千利休点茶奥旨』vols 4–6 are PDM and online (woodblock cursive, not typeset).
  - 1936 奥田正造『南坊録 : 覚書』is PDM but only a 15-page typeset excerpt.
  - 1917 山本麻渓『南方録』上/下 is in-library only.

The pilot therefore assumes **manuscript-only proofreading**, with uncertain readings marked rather than guessed.

---

## 3. Source and provenance

### 3.1 Volume map

The 10 physical books are numbered 1–10 and do not map 1:1 to the seven traditional chapters (覚書・会・棚・書院・台子・墨引・滅後). The pilot will establish volume 1's chapter label and a TOC convention for the rest.

| Volume | NAJDA item | Spreads | Status |
|---|---|---:|---|
| 1 | 4350741 | 56 | pilot |
| 2 | 4350742 | 64 | later |
| 3 | 4350743 | 79 | later |
| 4 | 4351520 | 40 | later |
| 5 | 4351521 | 79 | later |
| 6 | 4351522 | 59 | later |
| 7 | 4351523 | 57 | later |
| 8 | 4351524 | 27 | later |
| 9 | 4351525 | 41 | later |
| 10 | 4351526 | 35 | later |
| **Total** | | **537** | |

### 3.2 Citation

Images: 国立公文書館デジタルアーカイブ, 請求番号 199-0313, item URL:

```
https://www.digital.archives.go.jp/item/4350741
```

OCR: NDL古典籍OCR-Lite (国立国会図書館), CC BY 4.0.

The manuscript itself is public domain.

---

## 4. Architecture

```
NAJDA IIIF
    │  fetch page crops (3,000 px)
    ▼
images/vol01/  ──►  NDL古典籍OCR-Lite (Docker)  ──►  ocr/vol01/*.json
                                                         │
                                                         ▼
                                              text/vol01/*.json  (human edits)
                                                         │
                                                         ▼
                                              build_site.py (Jinja2)
                                                         │
                                                         ▼
                                                      dist/
                                                         │
                                                         ▼
                                        GitHub Pages / Cloudflare Pages
```

### Stack

| Layer | Choice | Reason |
|---|---|---|
| Pipeline | Python 3.11 in Docker | Host has no pip; Docker is installed and reliable |
| OCR | NDL古典籍OCR-Lite | CPU-only, designed for kuzushiji, CC BY 4.0 |
| Site build | Python + Jinja2 | No Node toolchain; fully static output |
| Reader | Vanilla JS + CSS | Small, portable, no framework lock-in |
| Editor | Flask, localhost only | Direct filesystem writes, no auth needed |
| Search | Prebuilt JSON + client-side search | ~1 MB for the pilot; no server |
| Images | WebP via Pillow | Small files, responsive `srcset` |
| Hosting | GitHub Pages or Cloudflare Pages | Static, free, custom domain support |

This deliberately avoids Astro/Next for the pilot. The data layer is framework-independent; a Node-based front end can be added later without redoing OCR.

---

## 5. Repository layout

```
.
├── PLAN.md
├── Makefile
├── Dockerfile
├── requirements.txt
├── meta/
│   ├── volumes.json          # volume metadata, item IDs, spread counts
│   └── toc.json              # chapter/page mapping (manual)
├── images/
│   └── vol01/                # cached page crops + WebP derivatives
├── ocr/
│   └── vol01/                # raw OCR JSON, regenerable
├── text/
│   └── vol01/                # corrected lines, status, notes
├── site/
│   ├── templates/
│   ├── static/
│   └── content/              # intro, about, rights (Markdown)
├── tools/
│   ├── fetch_iiif.py
│   ├── run_ocr.py
│   ├── postprocess.py
│   ├── merge.py
│   ├── build_site.py
│   ├── edit_server.py
│   ├── validate.py
│   └── check_links.py
├── vendor/
│   └── ndlkotenocr-lite/     # pinned submodule or downloaded at setup
├── dist/                     # generated site (not hand-edited)
└── REPORT.md                 # pilot accuracy/time report
```

`ocr/` is immutable machine output. `text/` is the human-edited layer. This separation lets OCR be re-run without losing proofreading work.

---

## 6. Data model

### 6.1 `meta/volumes.json`

```json
{
  "volumes": [
    {
      "id": "vol01",
      "label": "第一冊",
      "title": "南方録 一",
      "item_id": "4350741",
      "manifest": "https://www.digital.archives.go.jp/api/iiif/4350741/manifest.json",
      "spreads": 56,
      "pages": 112,
      "chapters": ["覚書"]
    }
  ]
}
```

### 6.2 `ocr/vol01/p001.json`

```json
{
  "page_id": "vol01-p001",
  "volume": "vol01",
  "spread": 1,
  "side": "right",
  "source": {
    "archive": "国立公文書館デジタルアーカイブ",
    "item_id": "4350741",
    "canvas_id": "C102559304800",
    "canvas_index": 1,
    "image_url": "https://www.digital.archives.go.jp/api/content/item/.../full/max/0/native.jpg",
    "license": "PD"
  },
  "engine": {
    "name": "NDL古典籍OCR-Lite",
    "version": "pinned commit",
    "license": "CC BY 4.0"
  },
  "image": { "width": 2305, "height": 3000 },
  "lines": [
    {
      "id": "l0001",
      "bbox": [[x1, y1], [x2, y2], [x3, y3], [x4, y4]],
      "text": "…",
      "confidence": 0.907,
      "vertical": true,
      "type": "body"
    }
  ],
  "raw_text": "…"
}
```

`type` is one of `body`, `heading`, `gloss`, `marginalia`, `seal`, `blank`. The OCR engine does not provide this; it is assigned by the editor, with a default of `body`.

### 6.3 `text/vol01/p001.json`

```json
{
  "page_id": "vol01-p001",
  "status": "proofread",
  "lines": [
    {
      "id": "l0001",
      "text": "…",
      "type": "body",
      "note": ""
    }
  ],
  "page_note": "",
  "proofreader": "",
  "updated_at": "2026-11-28T00:00:00Z"
}
```

`status` is `ocr`, `review`, or `proofread`.

Merged view used by the site:

- `text` if present, otherwise OCR `text`
- OCR confidence retained for display
- page status from `text/`
- line type from `text/`, defaulting to `body`

### 6.4 Page IDs and order

Pages are flattened in Japanese reading order: spread 1 right, spread 1 left, spread 2 right, …

```
vol01-p001 = spread 1, right
vol01-p002 = spread 1, left
vol01-p003 = spread 2, right
…
```

`spread` and `side` remain in the metadata for provenance.

---

## 7. Pipeline

### 7.1 Fetch

`tools/fetch_iiif.py`

- Read the manifest.
- For each canvas, request the left and right halves at 3,000 px.
- Save the source JPEG to `images/vol01/src/`.
- Generate WebP at 800, 1600, and 2400 px into `images/vol01/`.
- Write `images/vol01/manifest.json` mapping page IDs to files and source metadata.
- Throttle requests (e.g., 2–4 concurrent), retry with backoff, skip existing files.
- Validate that each image is 2,305 × 3,000 ± a few pixels.

Expected pilot size: ~112 pages × ~650 KB JPEG = ~70 MB source; ~25–45 MB WebP derivatives.

### 7.2 OCR

`tools/run_ocr.py`

- Ensure the output directory exists (the upstream `ocr.py` requires it).
- Run the pinned NDL古典籍OCR-Lite in Docker over `images/vol01/src/`.
- Copy/rename outputs to `ocr/vol01/pNNN.json`.
- Record engine version, model hashes, and run timestamp.
- Skip pages already processed.
- Log failures separately; do not silently drop pages.

Proposed command:

```bash
docker run --rm \
  -v "$PWD":/work \
  -v "$PWD/vendor/ndlkotenocr-lite/src":/app \
  -w /app \
  nanpo-ocr \
  python ocr.py \
    --sourcedir /work/images/vol01/src \
    --output /work/ocr/vol01/raw
```

### 7.3 Post-process

`tools/postprocess.py`

- Flatten the engine's block structure into a single line list.
- Sort lines in reading order:
  - vertical lines: right-to-left by x, then top-to-bottom by y
  - horizontal lines: top-to-bottom by y, then left-to-right by x
- Normalize whitespace and stray control characters.
- Keep the raw text unchanged in `raw_text`.
- Flag lines with confidence below a threshold (e.g. 0.5) as `review`.
- Do **not** auto-correct characters.

### 7.4 Build

`tools/build_site.py`

- Load `meta/`, `ocr/`, `text/`.
- Merge OCR and corrections.
- Build:
  - volume index pages
  - per-page HTML
  - search index
  - progress data
  - sitemap
- Copy static assets and optimized images into `dist/`.
- Fail the build on missing pages, invalid JSON, or broken internal links.

`make build` runs validation, merge, render, and link check.

### 7.5 Local commands

Proposed `Makefile` targets:

```bash
make setup          # build Docker image, fetch OCR models
make fetch V=vol01  # fetch images
make ocr V=vol01    # run OCR
make build          # build static site
make edit           # start local editor on :8000
make serve          # preview dist/ on :8001
make check          # JSON schema + link checks
```

---

## 8. Website

### 8.1 Information architecture

```
/                     Home: what this is, provenance, start reading
/about/               About the project and the text
/volumes/             All 10 volumes, with progress
/vol01/               Volume 1: TOC, page grid, status
/vol01/p001/          Page reader
/search/              Full-text search
/progress/            Proofreading progress
/rights/              Sources, licenses, citation, accuracy disclaimer
```

### 8.2 Reader

Layout:

- One page at a time.
- Facsimile on the left (or top on mobile).
- Vertical text on the right (or below on mobile).
- Sticky page controls.

Features:

- **Line sync:** hovering/focusing a text line highlights its bounding box on the image; clicking pins it.
- **Zoom/pan:** CSS transform on the image; double-click to zoom; reset button.
- **Fullscreen facsimile:** opens the page image alone.
- **Vertical/horizontal toggle:** `writing-mode: vertical-rl` by default; horizontal for accessibility.
- **Status badge:** `OCR未校正` / `要確認` / `校正済`.
- **Confidence display:** on hover or in a details panel, not dominating the reading view.
- **Line types:** glosses/marginalia can be hidden or shown smaller.
- **Keyboard navigation:** `←` next page, `→` previous page (right-to-left reading), `Home`/`End` for volume bounds, `f` fullscreen, `v` toggle orientation.
- **Deep links:** `#l0001` focuses a line.
- **Page URL state:** orientation and gloss visibility stored in query params.
- **Download:** plain text and JSON per page; volume text later.

Rendering approach:

- Each OCR line is a block element inside a `writing-mode: vertical-rl` container, preserving line breaks.
- Bounding boxes are converted to percentage positions, so they scale with the image.
- The image uses `srcset` and `loading="lazy"`.

### 8.3 Search

- Build `search-index.json`: page ID, volume, page label, merged text, status.
- Normalize queries with NFKC, katakana→hiragana, punctuation removal.
- Substring match first; optional fuzzy fallback.
- Results show a snippet, volume/page, and status.
- Filters: volume, `校正済` only.
- Search index is sharded by volume if it grows beyond ~2 MB.

### 8.4 Progress

- Per-volume page counts and proofread percentage.
- Per-page status grid.
- Average OCR confidence per page, as a rough triage signal.
- No charts library; CSS bars are enough.

### 8.5 Rights and disclaimer

The rights page must state:

- Source archive and item ID.
- That the manuscript is public domain.
- That OCR was produced with NDL古典籍OCR-Lite (CC BY 4.0).
- That OCR text is unproofread unless marked, and may contain errors.
- The license of the transcription.
- How to cite the site.

---

## 9. Local editor

`tools/edit_server.py`, Flask, bound to `127.0.0.1` only.

### Workflow

1. Open a page from the volume grid.
2. See the facsimile with bounding boxes and the OCR line list.
3. Edit each line; mark type (`body`, `heading`, `gloss`, `marginalia`).
4. Merge/split lines when OCR segmentation is wrong.
5. Add notes for uncertain readings.
6. Mark the page `proofread` or `review`.
7. Save to `text/vol01/pNNN.json` atomically.

### Features

- Page list with status and confidence.
- Image zoom/pan.
- Hover/focus sync between line list and image.
- Raw OCR vs current text per line.
- Revert line / revert page.
- Keyboard shortcuts:
  - `Tab` / `Shift+Tab`: next/previous line
  - `Ctrl+S` / `Cmd+S`: save
  - `Alt+↑` / `Alt+↓`: merge with previous/next line
  - `Alt+Enter`: split at cursor
  - `1`–`5`: set line type
- Vertical preview panel.
- Export page as plain text.
- Git-friendly JSON formatting (stable key order).

The editor is not deployed. It writes to the working tree, and the user commits changes normally.

---

## 10. Transcription conventions

The pilot must be consistent, or later volumes will be expensive to reconcile.

- Preserve historical kana and kanji; do not modernize.
- Preserve line breaks from the manuscript.
- Do not add punctuation unless it is in the source.
- `□` = illegible character.
- `〔…〕` = editorial supplement, not in the source.
- `（？）` = uncertain reading.
- `〳〵` and similar iteration marks: preserve if present; normalize only if the OCR encoding is broken.
- Interlinear glosses: separate line type `gloss`, not merged into body text.
- Marginal notes: `marginalia`.
- Seals and blank lines: `seal` / `blank`, excluded from reading text.
- Record all non-obvious decisions in `note`.
- OCR normalizes 変体仮名 and 異体字; the transcription is orthographic, not glyph-level. The facsimile remains the authority.

---

## 11. Accuracy evaluation

### Sample

Ten pages from volume 1, chosen deliberately:

| # | Page type |
|---|---|
| 1 | clean body text |
| 2 | clean body text |
| 3 | dense cursive |
| 4 | dense cursive |
| 5 | interlinear glosses |
| 6 | interlinear glosses |
| 7 | damaged/faded |
| 8 | damaged/faded |
| 9 | chapter/volume opening |
| 10 | page with marginalia |

### Metrics

- Character error rate (CER): Levenshtein distance between OCR and corrected text, divided by corrected length.
- Edits per 100 characters.
- Time per page (stopwatch, including image inspection).
- Count of `□` and `（？）` markings.
- Count of line segmentation errors (merge/split operations).

### Report template

`REPORT.md`:

```
# Pilot accuracy report

| Page | Type | Chars | Edits | CER | Time | Uncertain |
|---|---|---:|---:|---:|---:|---:|
| p010 | dense | 412 | 38 | 9.2% | 8m | 3 |
...

Aggregate CER:
Median CER:
Median time/page:
Projected volume 1 proofreading:
Projected all-volume proofreading:
Recommendation:
```

### Decision thresholds

- **CER ≤ 10%:** proceed with full OCR and phased proofreading.
- **10–20%:** proceed, but budget 10–15 minutes/page; prioritize searchable draft over verified text.
- **> 20%:** reconsider. Options: full NDL古典籍OCR on a GPU machine, better source images, crowd transcription, or a smaller scope.

These are planning thresholds, not promises.

---

## 12. Milestones

| Milestone | Deliverable | Estimate |
|---|---|---|
| M0 | Repo scaffold, Docker image, 5-page smoke test | 0.5 session |
| M1 | All 112 volume-1 images fetched and validated | 0.5 session |
| M2 | OCR JSON for all 112 pages | 0.5 session |
| M3 | Merged data + static site skeleton + volume index | 0.5 session |
| M4 | Reader with image/text sync, vertical toggle, keyboard nav | 1 session |
| M5 | Search, progress page, rights page | 0.5 session |
| M6 | Local editor with save/reload and line operations | 1 session |
| M7 | 10-page proofread + `REPORT.md` | 1 session + proofreading time |
| M8 | Review and go/no-go for volumes 2–10 | 0.5 session |

Total: roughly 5 working sessions, plus the proofreading sample.

OCR compute for volume 1: ~5 minutes.

---

## 13. Acceptance criteria

The pilot is done when:

- [ ] All 112 volume-1 pages have a source image, WebP derivatives, and OCR JSON.
- [ ] Every page renders with no missing image or broken link.
- [ ] The reader works on desktop Chrome/Safari/Firefox and a 375 px mobile viewport.
- [ ] Vertical text is the default; horizontal toggle preserves line order.
- [ ] Hovering a line highlights the correct region on the facsimile.
- [ ] Search returns relevant results and links to the correct page.
- [ ] The editor saves, reloads, and round-trips without data loss.
- [ ] `make check` passes JSON schema and link validation.
- [ ] 10 pages are proofread; `REPORT.md` contains CER and time data.
- [ ] Rights/citation page is present.
- [ ] No implementation begins on volumes 2–10 until the go/no-go decision.

---

## 14. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| OCR accuracy lower than expected | Medium | High | Measure early; mark uncertain text; budget more proofreading; consider GPU model |
| Cursive passages genuinely unreadable | High | Medium | Use `□`/`（？）`; do not guess; add notes; consult printed editions privately later |
| IIIF rate limits or transient errors | Low | Medium | Cache, throttle, retry with backoff, resumable fetch |
| Page-crop alignment cuts text | Low | Medium | Validate images; fall back to full-spread image for affected pages |
| Vertical text CSS bugs | Medium | Medium | Test Safari/iOS early; horizontal fallback |
| Scope creep into all 10 volumes | High | High | Hard stop after pilot; explicit go/no-go |
| Image hosting size | Low | Medium | WebP derivatives; external storage later if needed |
| Chapter mapping unclear | High | Low | Manual TOC; label physical books first |
| Licensing mistake | Low | High | Rights page; cite NAJDA and NDL; use PD source |

---

## 15. Rights and licensing

- **Manuscript and scans:** public domain. Cite 国立公文書館デジタルアーカイブ, 請求番号 199-0313.
- **OCR engine:** NDL古典籍OCR-Lite, CC BY 4.0. Credit 国立国会図書館.
- **OCR output:** mechanical reproduction of a PD work; treat as PD, with attribution to the tool.
- **Our transcription:** to be decided. Recommendation: CC BY-SA 4.0, so corrections remain open. CC0 is the alternative if maximum reuse is preferred.
- **Site code:** MIT or CC BY 4.0.
- **Disclaimer:** OCR text is a draft until marked `校正済`; the facsimile is authoritative.

---

## 16. Open decisions

1. **Site name and domain.** Temporary name can be `南方録 全文` with a placeholder domain.
2. **Transcription license:** CC BY-SA 4.0 (recommended) or CC0.
3. **Default reading view:** one page at a time (recommended) or full spread, with the other as a toggle.
4. **UI language:** Japanese only, or Japanese with an English introduction.
5. **Publish OCR draft publicly before proofreading?** Recommendation: yes, clearly labelled, so the site is useful immediately.
6. **Image hosting:** commit WebP to the repo for the pilot; external storage (R2) only if the full set grows too large.

---

## 17. Future phases (after the pilot)

1. **Full OCR:** all 537 spreads / ~1,074 pages, ~40 minutes compute.
2. **Proofreading:** phased by volume, starting with 覚書; progress dashboard.
3. **Collation:** compare against 1917 printed vols 4–6 and 1936 覚書 where useful.
4. **Text layers:** modern orthography/punctuation, modern Japanese translation, glossary, person/place index.
5. **Scholarly features:** TEI export, IIIF deep zoom, annotations, variant readings.
6. **Community:** optional accounts and a review queue if volunteers join.

---

## 18. Immediate next step (after approval)

1. Scaffold the repo and Docker image.
2. Fetch five test pages and verify image dimensions.
3. Run OCR on those five pages end-to-end.
4. Build a one-page reader prototype.
5. Stop and review before fetching all 112 pages.

No code or data will be created until this plan is approved.
