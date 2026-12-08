#!/usr/bin/env python3
"""보장내용 추출 일괄 실행기 — extract_coverages_one.py 를 문서 단위 프로세스로 돌린다.

왜 문서마다 프로세스를 띄우나
- 2026-12-09 표본 확대 작업에서 큰 PDF 하나가 PyMuPDF 안쪽에서 오래 걸리면 Pool 전체가
  그 문서를 기다려 실행이 끝나지 않았다(같은 실행을 두 번 겪었다). 문서마다 프로세스를
  띄우고 제한 시간이 지나면 SIGKILL 하면 한 문서 때문에 전체가 멈추지 않는다.
- 결과는 완료된 문서마다 모아 청크 단위로 원자적으로 document_coverages.json 에 기록한다.

사용
    python3 scripts/insu/extract_coverages_bulk.py --workers 4 --doc-timeout 120
    python3 scripts/insu/extract_coverages_bulk.py --salvage-only     # 항목 없는 문서 줄 구조 보정
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from extract_coverages import DATA, INDEX, OUT, TEXT_DIR, items_from_lines, load  # noqa: E402

ONE = Path(__file__).resolve().parent / "extract_coverages_one.py"


def flush(result: dict) -> None:
    payload = {"schema": "letsinsu.document_coverages.v1",
               "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "documents": result}
    tmp = OUT.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, OUT)


def build_tasks(refresh: bool, once: bool = False) -> list[dict]:
    index = load(INDEX, {})
    specs = load(DATA / "insu" / "document_specs.json", {}).get("documents") or {}
    prev = load(OUT, {}).get("documents") or {}
    tasks = []
    for d in index.get("documents") or []:
        if d.get("low_value") or d.get("doc_kind") != "product_summary":
            continue
        sha = d.get("sha256")
        if not sha:
            continue
        if not refresh and (prev.get(sha) or {}).get("items"):
            continue
        # once: 이미 한 번이라도 처리한 문서(항목이 비었더라도)는 다시 돌리지 않는다.
        # 여러 번에 나눠 돌릴 때 같은 문서를 반복하지 않기 위한 것.
        if once and sha in prev:
            continue
        sp = specs.get(sha) or {}
        tasks.append({"sha": sha, "doc_kind": "product_summary",
                      "insurer_id": sp.get("insurer_id") or d.get("insurer_id"),
                      "product_name": sp.get("product_name") or d.get("product_name"),
                      "sale_start": sp.get("sale_start") or d.get("sale_start"),
                      "source_url": d.get("source_url")})
    try:
        from build_site_v3 import classify  # noqa: PLC0415
    except Exception:  # noqa: BLE001
        classify = None  # type: ignore
    SKIP = {"indemnity_health", "auto", "annuity_saving", "travel_leisure", "pet_insurance"}

    def prio(t):
        cat = classify(t.get("product_name") or "") if classify else None
        return (2 if cat in SKIP else (0 if cat else 1), 0 if t.get("sale_start") else 1)

    tasks.sort(key=prio)
    return tasks


def run_one(task: dict, timeout: int) -> tuple[str, dict]:
    payload = json.dumps(task, ensure_ascii=False).encode("utf-8")
    t0 = time.time()
    try:
        proc = subprocess.run([sys.executable, str(ONE)], input=payload,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=timeout, cwd=str(ROOT))
        if proc.returncode == 0 and proc.stdout.strip():
            got = json.loads(proc.stdout.decode("utf-8", errors="ignore"))
            return got["sha"], got["row"]
        err = f"exit={proc.returncode}"
    except subprocess.TimeoutExpired:
        err = f"timeout>{timeout}s"
    except Exception as exc:  # noqa: BLE001
        err = str(exc)[:120]
    return task["sha"], {"doc_kind": task.get("doc_kind"), "insurer_id": task.get("insurer_id"),
                         "product_name": task.get("product_name"), "sale_start": task.get("sale_start"),
                         "source_url": task.get("source_url"), "pages": 0, "method": "",
                         "items": [], "error": err, "secs": round(time.time() - t0, 1)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--doc-timeout", type=int, default=120)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--once", action="store_true",
                    help="이미 처리한 문서는 항목이 비었어도 다시 돌리지 않는다(나눠 돌리기용)")
    ap.add_argument("--salvage-only", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    prev = load(OUT, {}).get("documents") or {}
    if args.salvage_only:
        filled = 0
        for sha, row in prev.items():
            if row.get("items"):
                continue
            try:
                text = (TEXT_DIR / f"{sha}.txt").read_text(encoding="utf-8", errors="ignore")
            except Exception:  # noqa: BLE001
                continue
            got = items_from_lines(text)
            if got:
                row["items"] = got
                row["method"] = "lines"
                filled += 1
        flush(prev)
        print(f"줄 구조로 채운 문서 {filled}건 · 전체 {len(prev)}건")
        return 0

    tasks = build_tasks(args.refresh, args.once)
    if args.limit:
        tasks = tasks[: args.limit]
    print(f"대상 {len(tasks):,}건 · 기존 {len(prev):,}건 · 워커 {args.workers} · 문서 제한 {args.doc_timeout}s",
          flush=True)
    result = dict(prev)
    t0 = time.time()
    done = got_items = fails = 0
    slow = 0
    idx = 0
    batch = max(args.workers * 8, 16)
    while idx < len(tasks):
        chunk = tasks[idx: idx + batch]
        idx += len(chunk)
        # 문서 하나씩 프로세스로 띄우되, 최대 workers 개를 동시에
        running: list[subprocess.Popen] = []
        queue = list(chunk)
        started: dict[int, tuple] = {}
        while queue or running:
            while queue and len(running) < args.workers:
                t = queue.pop(0)
                p = subprocess.Popen([sys.executable, str(ONE)],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, cwd=str(ROOT))
                p.stdin.write(json.dumps(t, ensure_ascii=False).encode("utf-8"))
                p.stdin.close()
                running.append(p)
                started[p.pid] = (t, time.time())
            time.sleep(0.05)
            for p in list(running):
                t, st = started[p.pid]
                rc = p.poll()
                if rc is None:
                    if time.time() - st > args.doc_timeout:
                        p.kill()
                        p.wait()
                        running.remove(p)
                        result[t["sha"]] = {"doc_kind": t.get("doc_kind"), "insurer_id": t.get("insurer_id"),
                                            "product_name": t.get("product_name"), "sale_start": t.get("sale_start"),
                                            "source_url": t.get("source_url"), "pages": 0, "method": "",
                                            "items": [], "error": f"timeout>{args.doc_timeout}s"}
                        done += 1
                        fails += 1
                        slow += 1
                    continue
                running.remove(p)
                raw = p.stdout.read()
                done += 1
                try:
                    got = json.loads(raw.decode("utf-8", errors="ignore"))
                    row = got["row"]
                    result[got["sha"]] = row
                    if row.get("items"):
                        got_items += 1
                    if row.get("error"):
                        fails += 1
                except Exception:  # noqa: BLE001
                    result[t["sha"]] = {"doc_kind": t.get("doc_kind"), "insurer_id": t.get("insurer_id"),
                                        "product_name": t.get("product_name"), "sale_start": t.get("sale_start"),
                                        "source_url": t.get("source_url"), "pages": 0, "method": "",
                                        "items": [], "error": f"bad output rc={rc}"}
                    fails += 1
        flush(result)
        el = time.time() - t0
        left = len(tasks) - idx
        print(f"  {idx}/{len(tasks)} · {el:.0f}s · 남은 ~{el / max(idx, 1) * left:.0f}s · "
              f"항목 {got_items} · 오류 {fails} · 시간초과 {slow}", flush=True)
    with_items = sum(1 for r in result.values() if r.get("items"))
    print(f"저장 {len(result)}건 · 항목 있음 {with_items} ({with_items / max(len(result), 1) * 100:.1f}%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
