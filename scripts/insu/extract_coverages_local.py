#!/usr/bin/env python3
"""보장표 추출 로컬 실행기 — 한 프로세스가 여러 문서를 이어서 읽는다.

왜 필요한가 (2026-12-11 실측)
- 회사 맥미니는 nProtect(회사 보안) + Spotlight(mds_stores)가 상시 CPU를 잡는다.
  문서마다 `python3` 프로세스를 새로 띄우는 extract_coverages_bulk.py 는 그 스폰마다
  보안 검사를 다시 받아, 45초 제한의 60~78%가 시간초과로 버려졌다(100건에 약 17분).
- 같은 PDF를 한 프로세스 안에서 읽으면 문서당 2~6초면 끝난다(2026-12-11 실측: 5건 2.3~6.1초).
- 그래서 프로세스는 한 번만 띄우고, 문서별 감시는 SIGALRM 으로 한다. 병리적인 문서 하나가
  전체를 멈추지 않게 하고, 진행분은 문서마다 파트 파일에 남겨 중간에 끊겨도 이어진다.

사용
    python3 scripts/insu/extract_coverages_local.py --insurer insurer-008 --once \
        --shard 0/3 --time-budget 1200 --doc-timeout 90
    python3 scripts/insu/extract_coverages_local.py --merge      # 파트 → document_coverages.json

샤드(--shard i/n)는 문서를 i, i+n, i+2n … 으로 나눠 같은 저장소에서 병렬로 돌리기 위한 것이고,
각 샤드는 자기 파트 파일(work/covshard/<i>.json)에만 쓴다. 합치기는 --merge 가 한다.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from extract_coverages import doc_coverages, load, OUT  # noqa: E402
from extract_coverages_bulk import build_tasks  # noqa: E402

PART_DIR = ROOT / "work" / "covshard"


class DocTimeout(Exception):
    pass


def _on_alarm(signum, frame):  # noqa: ANN001
    raise DocTimeout()


def write_json_atomic(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)


def flush_merge() -> int:
    """파트 파일들을 document_coverages.json 에 합친다(파트가 이긴다).

    work/covshard* 폴더를 이름순으로 합치므로, 재시도 폴더(covshard_retry)가 나중에 와서
    이전 결과를 덮어쓴다.
    """
    prev = load(OUT, {}).get("documents") or {}
    merged = dict(prev)
    parts = sorted((ROOT / "work").glob("covshard*/*.json")) if (ROOT / "work").exists() else []
    for p in parts:
        try:
            rows = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        merged.update(rows)
    write_json_atomic(OUT, {"schema": "letsinsu.document_coverages.v1",
                            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "documents": merged})
    with_items = sum(1 for r in merged.values() if r.get("items"))
    print(f"merge: 파트 {len(parts)} · 전체 {len(merged)}건 · 항목 있음 {with_items}건")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--insurer", default="")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--once", action="store_true", default=True)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--doc-timeout", type=int, default=90)
    ap.add_argument("--time-budget", type=int, default=1200)
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--shas-file", default="",
                    help="이 sha256 목록(JSON 배열 또는 줄 단위)만 처리 — 시간초과·빈 문서 재시도용")
    ap.add_argument("--part-dir", default="",
                    help="파트 파일 폴더 이름(기본 work/covshard). 재시도는 다른 폴더를 쓴다")
    ap.add_argument("--save-every", type=int, default=1)
    args = ap.parse_args()

    if args.merge:
        return flush_merge()

    insurers = {x.strip() for x in args.insurer.split(",") if x.strip()} or None
    shard_i, shard_n = (int(x) for x in args.shard.split("/"))
    only_shas = None
    if args.shas_file:
        raw = Path(args.shas_file).read_text(encoding="utf-8")
        try:
            only_shas = set(json.loads(raw))
        except Exception:  # noqa: BLE001
            only_shas = {ln.strip() for ln in raw.splitlines() if ln.strip()}
    tasks = build_tasks(args.refresh, not args.refresh, False, None, insurers, only_shas)
    tasks = tasks[shard_i::shard_n]
    if args.limit:
        tasks = tasks[: args.limit]
    global PART_DIR
    if args.part_dir:
        PART_DIR = ROOT / "work" / args.part_dir
    PART_DIR.mkdir(parents=True, exist_ok=True)
    part_path = PART_DIR / f"{shard_i}.json"
    rows: dict = {}
    try:
        rows = json.loads(part_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        rows = {}
    # 이미 파트에 있는 문서(항목이 비었더라도 한 번 시도한 문서)는 건너뛴다.
    tasks = [t for t in tasks if t["sha"] not in rows]
    print(f"shard {shard_i}/{shard_n} · 남은 대상 {len(tasks):,}건 · 문서 제한 {args.doc_timeout}s", flush=True)

    signal.signal(signal.SIGALRM, _on_alarm)
    t0 = time.time()
    done = got = fails = 0
    for task in tasks:
        if time.time() - t0 > args.time_budget:
            print("time budget 도달 — 여기까지 저장", flush=True)
            break
        sha = task["sha"]
        signal.setitimer(signal.ITIMER_REAL, args.doc_timeout)
        try:
            sha, row = doc_coverages(task)
        except DocTimeout:
            row = {"doc_kind": task.get("doc_kind"), "insurer_id": task.get("insurer_id"),
                   "product_name": task.get("product_name"), "sale_start": task.get("sale_start"),
                   "source_url": task.get("source_url"), "pages": 0, "method": "",
                   "items": [], "error": f"timeout>{args.doc_timeout}s"}
        except Exception as exc:  # noqa: BLE001
            row = {"doc_kind": task.get("doc_kind"), "insurer_id": task.get("insurer_id"),
                   "product_name": task.get("product_name"), "sale_start": task.get("sale_start"),
                   "source_url": task.get("source_url"), "pages": 0, "method": "",
                   "items": [], "error": str(exc)[:160]}
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        rows[sha] = row
        done += 1
        if row.get("items"):
            got += 1
        if row.get("error"):
            fails += 1
        if done % args.save_every == 0:
            write_json_atomic(part_path, rows)
        if done % 20 == 0:
            el = time.time() - t0
            left = len(tasks) - done
            print(f"  {done}/{len(tasks)} · {el:.0f}s · {el / done:.1f}s/건 · 남은 ~{el / done * left:.0f}s "
                  f"· 항목 {got} · 오류 {fails}", flush=True)
    write_json_atomic(part_path, rows)
    print(f"shard {shard_i} 종료: {done}건 처리 · 항목 {got} · 오류 {fails} · 파트 {len(rows)}건", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
