#!/usr/bin/env python3
"""data/site/product/*.json 의 발췌 텍스트에 조판용 문단 필드를 채운다.

- excerpt → excerpt_norm(공백 정리) + excerpt_paras(문단 배열)
- caveat  → caveat_paras
원본 필드(excerpt, caveat)는 지우지 않는다(검색·호환).
"""
from __future__ import annotations
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from text_layout import normalize, to_paragraphs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "site" / "product"


def main() -> int:
    n = 0
    for f in sorted(DIR.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        changed = False
        if d.get("excerpt"):
            norm = normalize(d["excerpt"])
            paras = to_paragraphs(norm)
            d["excerpt_norm"] = norm
            d["excerpt_paras"] = paras
            changed = True
        if d.get("caveat"):
            d["caveat_paras"] = to_paragraphs(d["caveat"])
            changed = True
        if changed:
            f.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            n += 1
    print(f"updated {n} product files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
