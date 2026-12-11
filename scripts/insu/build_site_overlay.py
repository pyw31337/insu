#!/usr/bin/env python3
"""사이트 데이터를 한 보험사 분량만 갱신한다(다른 보험사 산출물은 그대로 유지).

배경: build_site_v3.py 전체 재생성은 원문 텍스트가 일부 없는 환경에서 다른 보험사의 원문 파생 값
(가입연령 등)을 바꿔 버린다. 이 스크립트는 빌더를 돌린 뒤 지정한 보험사의 상품 JSON·목록 항목만 남기고
나머지 변경은 git HEAD 로 되돌린다. meta.json·cats.json(집계)은 새 값을 쓴다.

사용
    python3 scripts/insu/build_site_overlay.py insurer-023
"""
from __future__ import annotations
import json, os, subprocess, sys
from pathlib import Path

R = Path(__file__).resolve().parents[2]


def sh(*a: str) -> str:
    return subprocess.check_output(a, cwd=R, text=True)


def head(f: str):
    try:
        return subprocess.check_output(["git", "show", f"HEAD:{f}"], cwd=R, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        return None


def changed() -> list[str]:
    out = []
    for line in sh("git", "status", "--short", "-uall", "data/site", "product").splitlines():
        out.append(line[3:])
    return out


def main(ins: str) -> int:
    subprocess.check_call([sys.executable, "scripts/insu/build_site_v3.py"], cwd=R, stdout=subprocess.DEVNULL)
    subprocess.check_call([sys.executable, "scripts/insu/build_product_pages.py"], cwd=R, stdout=subprocess.DEVNULL)
    keys: set[str] = set()
    for f in changed():
        p = R / f
        if f.startswith("data/site/product/") and p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("i") == ins:
                keys.add(d["k"]); continue
    kept = skipped = 0
    for f in changed():
        p = R / f
        if f.startswith("data/site/product/") and p.stem in keys:
            kept += 1; continue
        if f.startswith("product/") and p.stem in keys:
            kept += 1; continue
        if f.startswith("data/site/list/") and head(f) is not None and p.exists():
            old = {e["k"]: e for e in json.loads(head(f))}
            new = json.loads(p.read_text(encoding="utf-8"))
            merged = [e if e.get("i") == ins else old.get(e["k"], e) for e in new]
            p.write_text(json.dumps(merged, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            continue
        if f in ("data/site/meta.json", "data/site/cats.json"):
            continue
        old = head(f)
        if old is None:
            p.unlink(missing_ok=True)
        else:
            p.write_bytes(old)
        skipped += 1
    print(f"{ins}: 상품 {len(keys)}개 반영, 그 밖의 변경 {skipped}건은 되돌림")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
