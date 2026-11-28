# 現代語訳の作業方針

This is the working style guide for the 現代語訳 layer. It is intentionally
short and practical; update it as the pilot develops.

## Source

- Translate from the corrected transcription in `text/`, not from raw OCR.
- The facsimile is authoritative. Mark uncertain readings with `（？）` or a
  note; do not silently invent a reading.
- Do not copy existing published translations. Use them privately for
  terminology checks only, if at all.

## Tone

- Readable modern Japanese, **である調**.
- Keep the register of a tea text: restrained, concrete, not casual.
- Prefer short sentences. Break long classical periods where necessary.
- Do not over-explain in the translation itself; put context in 訳注.

## Terminology

- Keep established tea terms: 台子、露地、書院、草庵、墨引、曲尺割、名物.
- Give readings and short definitions in `translations/glossary.json`.
- Use the same term consistently across passages.
- For names, use the form in the source (利休、宗啓、沢庵) and explain variants
  in notes.

## Notes

- Each note has a `term` and `text`.
- If the term exists in the glossary, the site links it automatically.
- Notes should explain:
  - historical persons and places;
  - tea-ceremony terms;
  - uncertain readings;
  - passages that are incomplete or corrupt.
- Do not use notes to smuggle in a different translation.

## Status

Translation status is independent of source status.

| Status | Meaning |
|---|---|
| `ai-draft` | AI下訳; not checked |
| `review` | 要確認; a human has looked at it but questions remain |
| `reviewed` | 校正済; checked against the source |

The source page has its own status (`ocr`, `review`, `proofread`). Both are shown
on the translation page.

## Workflow

1. Proofread the source passage in the OCR editor.
2. Segment it into 2–5 passages with line ranges.
3. Draft the translation in `modern`; add 訳注.
4. Save through the translation editor.
5. Review the rendered page and mark `reviewed` only when checked.

## File format

`translations/vol01/p009.json`:

```json
{
  "version": 1,
  "volume": "vol01",
  "page_id": "vol01-p009",
  "title": "集雲庵と宗啓",
  "status": "ai-draft",
  "note": "AIによる下訳。",
  "translator": "",
  "passages": [
    {
      "id": "vol01-p009-001",
      "title": "集雲庵の再興",
      "original": "…",
      "modern": "…",
      "notes": [{"term": "集雲庵", "text": "…"}],
      "source": {
        "ranges": [{"page": "vol01-p009", "lines": ["l0001", "l0002"]}]
      },
      "status": "ai-draft"
    }
  ]
}
```

`source.ranges` is used for the "原本を見る" link and for validation. The
`original` field is the exact passage text used for translation; it may start
or end mid-line.
