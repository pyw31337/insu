#!/usr/bin/env python3
"""대량 수집분의 텍스트와 수집 기록을 볼트로 옮겨 적는다(VAULT_POLICY.md 를 따른다).

- 텍스트와 '주소·해시·수집 시각' 기록만 복사한다. 원본 PDF 는 --raw 를 줄 때만, 정한 용량까지만 복사한다.
- 다른 컴퓨터가 15분 안에 볼트를 쓰고 있으면 시작하지 않는다. 여유가 max(15%, 20GB) 아래면 쓰지 않는다.
- 이미 있는 파일은 덮어쓰지 않는다. 새로 쓴 파일은 다시 읽어 해시를 맞춰 본다. 오류가 1건이라도 나면 멈춘다.
- 로컬 원본은 지우지 않는다.

사용  python3 scripts/insu/terms/bulk_to_vault.py --store <폴더> [--raw --raw-cap-gb 10]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CATALOG_DIR, vault_root  # noqa: E402
from extract_terms_docs import resolve  # noqa: E402


def other_owner(cluster: Path, now: float, host: str) -> str | None:
    """15분 안에 갱신된 다른 컴퓨터의 토큰 이름."""
    for f in [*cluster.glob("*.json"), *(cluster / "locks").glob("*")]:
        if now - f.stat().st_mtime < 900 and host.split(".")[0].lower() not in (f.name + f.read_text(errors="ignore")).lower():
            return f.name
    return None


def low_space(path: Path) -> bool:
    u = shutil.disk_usage(path)
    return u.free < max(u.total * 0.15, 20e9)


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def copy_new(files: list[Path], dest: Path, cap: float = float("inf")) -> tuple[int, int, int]:
    """(새로 복사, 이미 있음, 바이트). 임시 이름으로 쓰고 다시 읽어 확인한 뒤 이름을 바꾼다."""
    dest.mkdir(parents=True, exist_ok=True)
    n = same = size = 0
    for i, f in enumerate(files):
        t = dest / f.name
        if t.exists():
            same += 1
            continue
        if i % 200 == 0 and low_space(dest):
            raise SystemExit("볼트 여유 공간이 기준보다 적어 멈춤")
        b = f.stat().st_size
        if size + b > cap:
            break
        tmp = dest / f".{f.name}.part"
        shutil.copyfile(f, tmp)
        if digest(tmp) != digest(f):
            tmp.unlink()
            raise SystemExit(f"복사한 내용이 다름, 멈춤: {f.name}")
        os.replace(tmp, t)
        n += 1
        size += b
    return n, same, size


def manifest_rows(state: Path, catalogs: Path):
    for f in sorted(state.glob("insurer-*.jsonl")):
        cat = json.loads((catalogs / f"{f.stem}.json").read_text(encoding="utf-8"))
        ver = {v["id"]: v for v in cat["versions"]}
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("sha256") and r["id"] in ver:
                url = resolve((cat.get("base") or "").rstrip("/"), ver[r["id"]]["docs"][r["kind"]])[0]
                yield {"insurer_id": f.stem, "id": r["id"], "kind": r["kind"], "url": url, "sha256": r["sha256"],
                       "bytes": r["bytes"], "pages": r.get("pages"), "at": r["at"],
                       **({"pdf_kept": False} if r.get("pdf_kept") is False else {})}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--catalogs", type=Path, default=CATALOG_DIR)
    ap.add_argument("--raw", action="store_true")
    ap.add_argument("--raw-cap-gb", type=float, default=10)
    a = ap.parse_args()
    root = vault_root()
    if root is None:
        print("볼트가 연결돼 있지 않음")
        return 1
    who = other_owner(root / "cluster_state", time.time(), socket.gethostname())
    if who:
        print(f"다른 컴퓨터가 볼트를 쓰는 중({who}) — 시작하지 않음")
        return 1
    work = root / "services" / "insu" / "data" / "terms_work"
    n, same, size = copy_new(sorted((a.store / "text").glob("*.txt*")), work / "text")
    print(f"텍스트: 새로 {n:,} · 이미 있음 {same:,} · {size / 1e9:.2f}GB")
    if a.raw:
        n, same, size = copy_new(sorted((a.store / "raw").glob("*.pdf")), work / "raw", a.raw_cap_gb * 1e9)
        print(f"원본 PDF: 새로 {n:,} · 이미 있음 {same:,} · {size / 1e9:.2f}GB")
    out = root / "manifests" / "insu_terms_bulk.jsonl"
    tmp = out.with_name(out.name + ".part")
    rows = list(manifest_rows(a.store / "state", a.catalogs))
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    os.replace(tmp, out)
    print(f"수집 기록 {len(rows):,}건 → {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
