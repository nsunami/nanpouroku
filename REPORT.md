# Pilot Accuracy Report — 南方録 第一冊

**Status: pending human proofreading.**

The volume-1 pipeline is complete: 112 pages fetched, OCRed, built into the
site, and editable through the local editor. This report is intentionally a
template until ten representative pages have been proofread by a human.

## Method

1. Start the editor:

   ```bash
   make edit
   ```

2. Proofread ten pages chosen for variety:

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

3. Record wall-clock time per page, including image inspection.
4. Mark each page `校正済` or `要確認`.
5. Generate the error table:

   ```bash
   make report
   ```

6. Paste the table below and add observations.

## Results

### Preliminary single-page check (p009)

`make report` currently reports one corrected page, not the ten-page sample:

| Page | Status | Chars | Edits | CER | Time | Uncertain |
|---|---|---:|---:|---:|---:|---:|
| vol01-p009 | review | 170 | 18 | 10.6% | — | — |

This is the p009 transcription used for the translation pilot. It suggests a
character error rate of about 10–11% on this page, but one page is not a
reliable estimate for the volume.

### Ten-page sample

| Page | Type | Chars | Edits | CER | Time | Uncertain |
|---|---|---:|---:|---:|---:|---:|
|  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |

Aggregate CER:
Median CER:
Median time per page:
Projected volume-1 proofreading:
Projected all-volume proofreading:

## Decision

- **CER ≤ 10%:** proceed with the remaining volumes and phased proofreading.
- **10–20%:** proceed, but prioritize a searchable draft over a fully verified text.
- **> 20%:** reconsider the approach (GPU OCR model, crowd transcription, or a narrower scope).

## Observations

- Line segmentation:
- Marginalia and glosses:
- Unreadable passages:
- Common OCR errors:
