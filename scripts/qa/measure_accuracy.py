#!/usr/bin/env python3
"""상품 정보 정확도 측정 — 원문과 직접 대조한 정답 표본(data/qa/spec_gold.json)과 화면 데이터를 비교한다.

맞음   화면 값이 정답과 같다
틀림   화면에 값이 있는데 정답과 다르다 (가장 나쁜 경우)
빈칸   원문에는 있는데 화면에 없다
결과는 실제로 비교한 건수만 적는다(RULE #75).

  python3 scripts/qa/measure_accuracy.py [--write] [--min-precision 0.9]
"""
from __future__ import annotations
import argparse, collections, datetime, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "data/qa/spec_gold.json"
OUT = ROOT / "data/qa/spec_accuracy.json"


def judge_age(g: dict, age: list, note: str) -> str:
    lo, hi = (age + [0, 0])[:2] if age else (0, 0)
    shown = bool(hi) or bool(lo)
    if g["age"] == "range":
        if not shown:
            return "빈칸"
        return "맞음" if [lo, hi] in g["accept"] else "틀림"
    if g["age"] == "formula":  # 상한이 '연금개시나이-납입기간'처럼 계산식
        if hi:
            return "틀림"
        return "맞음" if note else "빈칸"
    if g["age"] == "free":
        return "틀림" if hi else ("맞음" if note else "빈칸")
    return "틀림" if shown else "맞음"  # 원문에 가입연령이 없다


def judge_renew(g: dict, value: str) -> str:
    if not value:
        return "빈칸"
    return "맞음" if value.startswith(g["renew"]) else "틀림"


def measure(gold: dict, root: Path = ROOT) -> dict:
    res = {"age": collections.Counter(), "renew": collections.Counter()}
    bad, missing = [], []
    for g in gold["rows"]:
        f = root / "data/site/product" / f"{g['key']}.json"
        if not f.exists():
            missing.append(g["key"])
            continue
        p = json.loads(f.read_text())
        v = judge_age(g, p.get("age") or [], p.get("age_note") or "")
        res["age"][v] += 1
        if v == "틀림":
            bad.append({"key": g["key"], "insurer": g["insurer"], "name": g["name"], "field": "가입연령",
                        "gold": g.get("accept") or g["age"], "got": p.get("age")})
        if g.get("renew"):
            v = judge_renew(g, p.get("renew") or "")
            res["renew"][v] += 1
            if v == "틀림":
                bad.append({"key": g["key"], "insurer": g["insurer"], "name": g["name"], "field": "갱신",
                            "gold": g["renew"], "got": p.get("renew")})
    out = {"measured_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "sample": len(gold["rows"]), "gone": len(missing), "fields": {}, "wrong": bad}
    for k, c in res.items():
        n, shown = sum(c.values()), c["맞음"] + c["틀림"]
        out["fields"][k] = {"compared": n, **{x: c[x] for x in ("맞음", "틀림", "빈칸")},
                            "precision": round(c["맞음"] / shown, 3) if shown else None,
                            "coverage": round(c["맞음"] / n, 3) if n else None}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--min-precision", type=float, default=0.0)
    a = ap.parse_args()
    r = measure(json.loads(GOLD.read_text()))
    for k, v in r["fields"].items():
        print(k, v)
    for b in r["wrong"]:
        print("  틀림", b["insurer"], b["name"][:40], b["field"], "정답", b["gold"], "화면", b["got"])
    print("사라진 표본", r["gone"])
    if a.write:
        OUT.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n")
    low = [k for k, v in r["fields"].items() if v["precision"] is not None and v["precision"] < a.min_precision]
    if low or not r["fields"]["age"]["compared"]:
        print("정확도 기준 미달:", low)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
