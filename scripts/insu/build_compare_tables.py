#!/usr/bin/env python3
"""같은 종류의 보험을 보험사·상품별로 비교하는 표(data/insu/compare_tables/*.json → data/site/cmptable/*.json).

표의 값은 요약서를 사람이 읽고 옮긴 것이다. 원문 문구(q)가 지금 색인된 원문에 그대로 있을 때만 내보내고,
없으면 그 칸을 비운다. 판매가 끝난 상품은 표에서 뺀다.
사용  python3 scripts/insu/build_compare_tables.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import quoted, squeeze  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "data"


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def check(entry: dict, text: str) -> tuple[dict, list[str]]:
    """원문에서 확인된 값만 남긴다. (남은 값, 떨어진 항목)"""
    sq, bad = squeeze(text), []

    def ok(q: str, name: str) -> bool:
        hit = quoted(q, sq, entry.get("terms", ""))
        if not hit:
            bad.append(name)
        return hit

    out = {"kind": entry["kind"],
           "prices": [{k: v for k, v in p.items() if k != "q"} for p in entry["prices"] if ok(p["q"], p["v"])],
           "cells": {k: c[:2] for k, c in entry["cells"].items() if ok(c[2], k)}}
    for k in ("who", "term", "pay", "refund"):
        if entry.get(k) and ok(entry[k][1], k):
            out[k] = entry[k][0]
    return out, bad


def main() -> int:
    docs = {d["sha256"]: d for d in load(DATA / "insu_document_index.json")["documents"]}
    out_dir = DATA / "site" / "cmptable"
    out_dir.mkdir(parents=True, exist_ok=True)
    for src in sorted((DATA / "insu" / "compare_tables").glob("*.json")):
        t = load(src)
        rows, dropped = [], 0
        for k, entry in t["products"].items():
            page, cmp_ = DATA / "site" / "product" / f"{k}.json", DATA / "site" / "compare" / f"{k}.json"
            if not page.exists() or not cmp_.exists():
                print(f"{src.stem}: {k} 상품 없음")
                continue
            p, doc = load(page), (load(cmp_)["self"].get("doc") or {})
            sha = Path(doc.get("t") or "").stem
            f = DATA / "insu" / "document_text" / f"{sha}.txt"
            if p["status"] != "판매중" or sha not in docs or not f.exists():
                print(f"{src.stem}: {p['in']} {p['n']} — 판매 종료이거나 요약서 없음")
                continue
            row, bad = check(entry, f.read_text(encoding="utf-8", errors="ignore"))
            if bad:
                dropped += len(bad)
                print(f"{src.stem}: {p['in']} {p['n']} 원문에서 못 찾아 비움 {bad}")
            idx = (load(cmp_)["self"].get("price") or {}).get("idx") or {}
            if idx:
                row["idx"] = idx
            rows.append({"k": k, "i": p["i"], "in": p["in"], "n": p["n"], "date": doc.get("s"), "url": doc.get("u"),
                         **({"pdf": f"data/insu/manual_pdf/{sha}.pdf"} if (DATA / "insu" / "manual_pdf" / f"{sha}.pdf").exists() else {}), **row})
        rest = [load(DATA / "site" / "product" / f"{k}.json") for k in t["no_text"]
                if (DATA / "site" / "product" / f"{k}.json").exists()]
        out = {"title": t["title"], "rows": t["rows"], "products": rows,
               "no_text": [{"k": p["k"], "in": p["in"], "n": p["n"]} for p in rest if p["status"] == "판매중"]}
        (out_dir / src.name).write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(json.dumps({"표": t["title"], "상품": len(rows), "보험사": len({r["i"] for r in rows}),
                          "보험료 예시": sum(len(r["prices"]) for r in rows),
                          "확인된 칸": sum(len(r["cells"]) for r in rows), "비운 칸": dropped}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
