#!/usr/bin/env python3
"""생보협회(klia) 상품 귀속 정정 — 상품코드의 회원코드(L01~L78)를 판매사로 삼는다.

왜 필요한가
  pub.insure.or.kr 상품비교공시 HTML 은 보험사 칸이 rowspan 으로 묶여 있어,
  파서가 상품명(l_prodNm_)과 회원명(l_memberNm_)을 짝지을 때 한 칸씩 밀린다.
  그래서 흥국생명 상품이 교보생명 파일에, 한화생명 상품이 ABL생명 파일에 들어가는
  식의 오귀속이 생긴다(목록에 다른 회사 로고가 붙는 원인).

무엇을 근거로 정정하나
  klia 상품코드의 앞 3자리가 곧 회원코드다(L01 한화생명 · L04 흥국생명 …).
  회원코드가 회원명과 일치하는 행들로 코드→보험사 표를 만들고(다수결 + 상품명 접두 교차확인),
  각 상품을 그 표에 따라 제자리 파일로 옮긴다. 표에 없는 코드는 손대지 않고 남긴다.

출력
  data/insu/klia_member_map.json   코드→보험사 표(근거·표본 수 포함)
  data/insu/attribution_fixes.json 정정 내역(이동 전/후, 근거)
  data/insu_products/*.json        상품 파일 재배치(멱등)

사용
  python3 scripts/insu/fix_klia_attribution.py [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
PRODUCTS = DATA / "insu_products"
CACHE = DATA / "insu" / "source_cache" / "klia_pub.json"
MAP_OUT = DATA / "insu" / "klia_member_map.json"
REPORT = DATA / "insu" / "attribution_fixes.json"
KST = timezone(timedelta(hours=9))

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harvest import insurer_id_for  # noqa: E402


def log(msg: str) -> None:
    print(msg, flush=True)


def build_map(cache_products: list[dict], catalog: dict) -> tuple[dict, list[dict]]:
    """코드 3자리 → (insurer_id, insurer). 회원코드 일치 행과 상품명 접두를 교차 확인한다."""
    trusted: dict[str, Counter] = defaultdict(Counter)   # prefix -> 회원명
    mismatch: dict[str, Counter] = defaultdict(Counter)  # prefix -> 다른 회원명(참고)
    for p in cache_products:
        code = (p.get("code") or "")
        if len(code) < 3:
            continue
        pre, cd, member = code[:3], (p.get("member_cd") or ""), (p.get("member") or "")
        if not member:
            continue
        if cd == pre:
            trusted[pre][member] += 1
        else:
            mismatch[pre][member] += 1

    mapping, rows = {}, []
    for pre in sorted(set(trusted) | set(mismatch)):
        votes = trusted.get(pre, Counter())
        if not votes:
            rows.append({"code": pre, "status": "unverified", "reason": "회원코드 일치 표본 없음",
                         "seen": dict(mismatch.get(pre, {}))})
            continue
        member, n = votes.most_common(1)[0]
        total = sum(votes.values())
        iid, name = insurer_id_for(member, catalog)
        row = {"code": pre, "member": member, "insurer_id": iid, "insurer": name,
               "votes": n, "sample": total, "agreement": round(n / total, 3),
               "conflicting": dict(mismatch.get(pre, {}))}
        if iid and n >= 3 and n / total >= 0.8:
            mapping[pre] = {"insurer_id": iid, "insurer": name, "member": member, "votes": n}
            row["status"] = "ok"
        else:
            row["status"] = "unverified"
            row["reason"] = "표본 부족 또는 카탈로그에 없는 보험사"
        rows.append(row)
    return mapping, rows


def name_prefix_evidence(products: list[dict], catalog: dict) -> dict[str, Counter]:
    """상품명이 '삼성', '흥국생명' 처럼 특정 보험사 이름으로 시작하는지 세어 교차확인에 쓴다."""
    names = [p["insurer"] for p in catalog.get("providers", [])]
    ev: dict[str, Counter] = defaultdict(Counter)
    for prod in products:
        code = prod.get("code") or ""
        if not code.startswith("klia:") or len(code) < 8:
            continue
        shown = prod.get("display_name") or prod.get("name") or ""
        for nm in names:
            base = nm.replace("생명", "").replace("손해보험", "").replace("화재", "")
            for cand in {nm, base}:
                if cand and shown.startswith(cand):
                    ev[code[5:8]][nm] += 1
                    break
    return ev


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    catalog = json.loads((DATA / "provider_catalog.json").read_text(encoding="utf-8"))
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {"products": []}
    mapping, map_rows = build_map(cache.get("products") or [], catalog)
    log(f"[귀속] 회원코드 표: 확정 {len(mapping)}개 / 미확정 {len(map_rows) - len(mapping)}개")

    files = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(PRODUCTS.glob("insurer-*.json"))}
    all_products = [p for f in files.values() for p in f["products"]]
    evidence = name_prefix_evidence(all_products, catalog)

    # 상품명 근거가 코드 표와 어긋나는 코드는 표를 신뢰하되 리포트에 남긴다
    warnings = []
    for pre, info in mapping.items():
        ev = evidence.get(pre, Counter())
        if ev and ev.most_common(1)[0][0] != info["member"]:
            warnings.append({"code": pre, "map_member": info["member"],
                             "name_prefix_member": ev.most_common(1)[0][0],
                             "count": ev.most_common(1)[0][1]})

    moves, kept_unverified, unmapped = [], [], []
    for src_id, f in files.items():
        keep = []
        for prod in f["products"]:
            code = prod.get("code") or ""
            if not code.startswith("klia:") or len(code) < 8:
                keep.append(prod)
                continue
            pre = code[5:8]
            info = mapping.get(pre)
            if not info:
                # 회원코드는 읽히지만 카탈로그에 없는 보험사(예: L52 AIA생명, L43 교보라이프플래닛생명).
                # 판매사를 확인할 수 없으니 사이트에 올리지 않고 보류 목록으로 모은다.
                known = next((r for r in map_rows if r["code"] == pre), {})
                if known.get("member"):
                    unmapped.append({"code": code, "name": prod.get("display_name") or prod.get("name"),
                                     "file": src_id, "prefix": pre, "member": known["member"],
                                     "reason": "공시 회원코드는 확인되나 카탈로그에 없는 보험사"})
                    continue
                kept_unverified.append({"code": code, "name": prod.get("name"),
                                        "file": src_id, "prefix": pre})
                keep.append(prod)
                continue
            if info["insurer_id"] == src_id:
                keep.append(prod)
                continue
            moves.append({
                "code": code, "name": prod.get("display_name") or prod.get("name"),
                "from_id": src_id, "from_name": f["insurer"],
                "to_id": info["insurer_id"], "to_name": info["insurer"],
                "basis": f"klia 상품코드 회원코드 {pre} = {info['member']} (표본 {info['votes']}건 일치)",
            })
            target = files.get(info["insurer_id"])
            if target is None:
                log(f"! 대상 보험사 파일 없음: {info['insurer_id']} {info['insurer']} — 이동 보류 {prod.get('name')}")
                keep.append(prod)
                moves.pop()
                continue
            target["products"].append(prod)
        f["products"] = keep

    moved_by = Counter((m["from_name"], m["to_name"]) for m in moves)
    for k, v in moved_by.most_common():
        log(f"  {k[0]} → {k[1]}: {v}건")

    # counts 재계산
    for iid, f in files.items():
        vers = sum(len(p.get("versions") or []) for p in f["products"])
        docs = sum(len(v.get("docs") or []) for p in f["products"] for v in (p.get("versions") or []))
        docs += len(f.get("documents") or [])
        f["counts"] = {"products": len(f["products"]), "versions": vers, "documents": docs}
        f["attribution"] = {
            "method": "klia 상품코드 회원코드(L01~L78) 기준",
            "fixed_at": datetime.now(KST).isoformat(timespec="seconds"),
            "moved_out": sum(1 for m in moves if m["from_id"] == iid),
            "moved_in": sum(1 for m in moves if m["to_id"] == iid),
        }

    report = {
        "schema": "letsinsu.attribution_fixes.v1",
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "total_moved": len(moves),
        "kept_unverified": len(kept_unverified),
        "held_unmapped": len(unmapped),
        "moved_by_pair": [{"from": k[0], "to": k[1], "count": v} for k, v in moved_by.most_common()],
        "code_map_warnings": warnings,
        "moves": sorted(moves, key=lambda m: (m["from_name"], m["to_name"], m["name"] or "")),
        "unverified_sample": kept_unverified[:40],
        "unmapped": unmapped,
    }
    log(f"[귀속] 이동 {len(moves)}건 · 보류(카탈로그 밖 회사) {len(unmapped)}건 · 근거 보류 {len(kept_unverified)}건 · 코드표 경고 {len(warnings)}건")

    if args.dry_run:
        log("[dry-run] 파일을 쓰지 않았습니다.")
        return 0

    (DATA / "insu").mkdir(parents=True, exist_ok=True)
    MAP_OUT.write_text(json.dumps({
        "schema": "letsinsu.klia_member_map.v1",
        "note": "생명보험협회 상품비교공시 상품코드 앞 3자리(회원코드) → 판매 보험사. "
                "회원코드 일치 표본 다수결 + 상품명 접두 교차확인.",
        "codes": map_rows,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    for iid, f in files.items():
        (PRODUCTS / f"{iid}.json").write_text(
            json.dumps(f, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    if unmapped:
        (PRODUCTS / "_unmapped.json").write_text(json.dumps({
            "schema": "letsinsu.products.unmapped.v1",
            "note": "공시 상품코드의 회원코드는 확인되나 보험사 카탈로그에 없어 사이트에 올리지 않은 상품. "
                    "판매사가 확인되면 해당 보험사 파일로 옮긴다.",
            "counts": {"products": len(unmapped)},
            "products": unmapped,
        }, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"[귀속] 저장: {MAP_OUT.relative_to(ROOT)} · {REPORT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
