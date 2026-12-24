#!/usr/bin/env python3
"""대량 수집(bulk_fetch.py) 결과를 사이트 색인에 넣는다.

- 판매 중인 상품 가운데 요약서가 아직 없는 것만, 상품마다 가장 최근 판매분 1건을 고른다.
- --kind method: 요약서도 사업방법서도 없고 사이트에 가입연령이 비어 있는 상품에 사업방법서를 넣는다. 여러 상품이 한 문서를 같이 쓰면
  다른 상품의 가입연령이 붙을 수 있으므로 한 상품만 쓰는 문서로 제한한다.
- 텍스트는 data/insu/text_packs/<이름>.tar.xz 한 묶음으로 저장소에 둔다. R2 쓰기 열쇠가 없는 기기에서도
  재생성 작업이 읽을 수 있게 하기 위해서다(pull_archive.py 가 먼저 풀어 쓴다). PDF 는 저장소에 넣지 않는다.
- 여러 번 실행해도 이미 색인에 있는 문서는 다시 넣지 않는다.

사용  python3 scripts/insu/terms/import_bulk.py --store <bulk_fetch 의 --out 폴더> --name bulk-20261223 [--dry-run]
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import sys
import tarfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
from common import CATALOG_DIR, DATA  # noqa: E402
from extract_terms_docs import resolve, save_index  # noqa: E402
from text_quality import text_problem  # noqa: E402

INDEX = DATA / "insu_document_index.json"
PACKS = DATA / "insu" / "text_packs"
ORIGIN = "terms-bulk"
KINDS = {"summary": ("상품요약서", "product_summary"), "method": ("사업방법서", "business_method")}


def norm(s: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]", "", unicodedata.normalize("NFKC", s or "").lower())


def rows_of(path: Path):
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            yield json.loads(line)
        except ValueError:      # 끊겨서 잘린 마지막 줄
            continue


def read_text(folder: Path, sha: str) -> str:
    """--text-only 로 받은 문서는 .txt.gz 로 들어 있다."""
    plain = folder / f"{sha}.txt"
    if plain.exists():
        return plain.read_text(encoding="utf-8")
    return gzip.decompress((folder / f"{sha}.txt.gz").read_bytes()).decode("utf-8")


def pick(state_dir: Path, catalogs: Path, docs: list[dict], kind: str = "summary",
         skip: frozenset = frozenset()) -> list[tuple[dict, dict, dict]]:
    """[(카탈로그, 버전, 수집 기록)] — 해당 문서가 없는 판매 중 상품의 최신 문서."""
    covered = ("product_summary",) if kind == "summary" else ("product_summary", "business_method")
    shas = {d.get("sha256") for d in docs}
    has = {(d.get("insurer_id"), norm(d.get("product_name"))) for d in docs
           if d.get("doc_kind") in covered and not d.get("low_value")} | skip
    out, used = [], set()
    for f in sorted(state_dir.glob("insurer-*.jsonl")):
        cp = catalogs / f.name.replace(".jsonl", ".json")
        if not cp.exists():
            continue
        cat = json.loads(cp.read_text(encoding="utf-8"))
        ver = {v["id"]: v for v in cat["versions"]}
        best: dict[str, tuple[dict, dict]] = {}
        users: dict[str, set] = {}      # 문서 → 그 문서를 쓰는 상품(판매중지 포함)
        for r in rows_of(f):
            v = ver.get(r.get("id"))
            if not r.get("sha256") or r["kind"] != kind or not v:
                continue
            k = norm(v["product_name"])
            users.setdefault(r["sha256"], set()).add(k)
            if not v.get("on_sale"):
                continue
            if k not in best or (v.get("sale_start") or "") > (best[k][0].get("sale_start") or ""):
                best[k] = (v, r)
        for k, (v, r) in sorted(best.items()):
            if (cat["insurer_id"], k) in has or r["sha256"] in shas or r["sha256"] in used:
                continue
            if kind == "method" and len(users[r["sha256"]]) > 1:
                continue
            used.add(r["sha256"])
            out.append((cat, v, r))
    return out


def entry(cat: dict, v: dict, r: dict, text: str, pack: str) -> dict:
    sha = r["sha256"]
    label, dkind = KINDS[r["kind"]]
    url, _, _, fname = resolve((cat.get("base") or "").rstrip("/"), v["docs"][r["kind"]])
    return {
        "sha256": sha, "title": f"{v['product_name']} · {label} · {v.get('sale_start') or ''}",
        "file_name": fname, "format": "pdf", "extractor": "pdftotext", "text_chars": len(text), "truncated": False,
        "bytes": r["bytes"], "low_value": False, "document_kinds": [dkind],
        "insurer_id": cat["insurer_id"], "insurer": cat["insurer"], "product_name": v["product_name"],
        "product_code": v.get("product_code"), "product_group": "", "doc_kind": dkind,
        "sale_start": v.get("sale_start") or "", "sale_end": v.get("sale_end"), "version_status": "판매중",
        "source_url": url, "source_system": f"{cat['insurer']} 상품공시실", "fetched_at": r["at"],
        "indexed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "origin": ORIGIN,
        "text_path": f"insu/document_text/{sha}.txt", "text_pack": pack,
    }


def write_pack(path: Path, texts: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tarfile.open(tmp, "w:xz", preset=6) as tar:
        for sha, text in sorted(texts.items()):
            data = text.encode("utf-8")
            info = tarfile.TarInfo(f"{sha}.txt")    # 시각을 비워 같은 입력이면 같은 묶음이 되게
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    tmp.replace(path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--catalogs", type=Path, default=CATALOG_DIR)
    ap.add_argument("--kind", choices=list(KINDS), default="summary")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    pack = PACKS / f"{a.name}.tar.xz"
    if pack.exists():
        print(f"이미 있는 묶음 이름입니다: {pack.name}")
        return 1
    idx = json.loads(INDEX.read_text(encoding="utf-8"))
    skip = frozenset()
    if a.kind == "method":      # 이미 확인된 가입연령을 갱신 나이 등으로 바꾸지 않는다
        rows = json.loads((DATA / "site" / "list" / "all.json").read_text(encoding="utf-8"))
        skip = frozenset((x["i"], norm(x["n"])) for x in rows if x.get("age") or x["st"] != "판매중")
    texts, new, bad = {}, [], 0
    for cat, v, r in pick(a.store / "state", a.catalogs, idx["documents"], a.kind, skip):
        raw = a.store / "raw" / f"{r['sha256']}.pdf"
        if raw.exists() and hashlib.sha256(raw.read_bytes()).hexdigest() != r["sha256"]:
            print(f"원본 해시가 다름, 건너뜀: {r['sha256']}")
            bad += 1
            continue
        text = read_text(a.store / "text", r["sha256"])
        if len(text) < 200 or text_problem(text):
            bad += 1
            continue
        texts[r["sha256"]] = text
        new.append(entry(cat, v, r, text, pack.name))
    print(f"새 {KINDS[a.kind][0]} {len(new)}건 · 제외 {bad}건 · 텍스트 {sum(map(len, texts.values())):,}자")
    if a.dry_run or not new:
        return 0
    write_pack(pack, texts)
    idx["documents"] += new
    save_index(idx)
    print(f"묶음 {pack.stat().st_size / 1e6:.1f}MB · 색인 {idx['count']:,}건")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
