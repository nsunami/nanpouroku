#!/usr/bin/env python3
"""Regenerate the site's Noto Serif JP subset from all current text."""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "site" / "static" / "fonts" / "nanpo-serif.woff2"
FONT_URL = (
    "https://github.com/notofonts/noto-cjk/raw/main/"
    "Serif/SubsetOTF/JP/NotoSerifJP-Regular.otf"
)
FONT_CACHE = Path("/tmp/NotoSerifJP-Regular.otf")
CHARS_PATH = Path("/tmp/nanpo-font-chars.txt")
EXTRA = (
    "南方録全文第一冊現代語訳原文用語集校正状況検索目次冊子一覧"
    "このサイトについて利用と出典読む頁丁右左前次画像本文注記"
    "信頼度低未確認済横書き縦書き全画面拡大縮小リセット表示行"
    "触対応位置強調原本底本国立公文書館デジタルアーカイブ請求番号"
    "公開平均OCR校正済要確認未取得訳注節AI下訳"
    "、。．，・「」『』【】（）()［］[]｛｝{}〈〉《》〔〕"
    "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    " !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"
)


def walk_strings(value: object, chars: set[str]) -> None:
    if isinstance(value, str):
        chars.update(value)
    elif isinstance(value, dict):
        for item in value.values():
            walk_strings(item, chars)
    elif isinstance(value, list):
        for item in value:
            walk_strings(item, chars)


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def collect_chars() -> set[str]:
    chars: set[str] = set(EXTRA)

    for path in ROOT.glob("ocr/**/*.json"):
        data = load_json(path)
        for line in data.get("lines", []):
            chars.update(line.get("text", ""))
        chars.update(data.get("raw_text", ""))

    for path in ROOT.glob("text/**/*.json"):
        data = load_json(path)
        for line in data.get("lines", []):
            chars.update(line.get("text", ""))
            chars.update(line.get("note", ""))
        chars.update(data.get("page_note", ""))

    for path in ROOT.glob("translations/**/*.json"):
        walk_strings(load_json(path), chars)

    for pattern in ("site/content/*.md", "site/templates/*.html"):
        for path in ROOT.glob(pattern):
            chars.update(path.read_text(encoding="utf-8"))

    for pattern in ("site/static/*.js", "site/static/*.css"):
        for path in ROOT.glob(pattern):
            chars.update(path.read_text(encoding="utf-8"))

    return chars


def download_font() -> Path:
    if FONT_CACHE.exists() and FONT_CACHE.stat().st_size > 1_000_000:
        return FONT_CACHE
    print(f"downloading {FONT_URL}")
    request = urllib.request.Request(
        FONT_URL,
        headers={"User-Agent": "nanpouroku-font-builder/0.1"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        FONT_CACHE.write_bytes(response.read())
    return FONT_CACHE


def main() -> int:
    chars = collect_chars()
    CHARS_PATH.write_text("".join(sorted(chars)), encoding="utf-8")
    print(f"unique characters: {len(chars)}")

    font = download_font()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    before = OUTPUT.stat().st_size if OUTPUT.exists() else 0

    command = [
        "pyftsubset",
        str(font),
        f"--text-file={CHARS_PATH}",
        f"--output-file={OUTPUT}",
        "--flavor=woff2",
        "--layout-features=*",
        "--no-hinting",
    ]
    print("running:", " ".join(command))
    try:
        subprocess.run(command, check=True)
    except FileNotFoundError:
        print(
            "pyftsubset not found. Run `make font`, which installs fonttools "
            "and brotli in a temporary container.",
            file=sys.stderr,
        )
        return 2

    after = OUTPUT.stat().st_size
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({before} -> {after} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
