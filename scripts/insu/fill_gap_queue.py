#!/usr/bin/env python3
"""렛츠인슈 일일 갭 큐 보강 스크립트 (매일 04:00 KST).

허브가 발행하는 소유자별 미해결 큐:
  https://pyw31337.github.io/lets-sdk/data/gap-queue/by-owner/insu.json

동작:
  1. 큐 파일이 아직 없으면(HTTP 404 등) 아무것도 건드리지 않고 성공(exit 0)으로 건너뛴다.
  2. 큐가 있으면 현재 ledger/name-shards/로 먼저 대조해 이미 해결된 건을 분리한다.
  3. 미해결 항목(상위 --limit건)에 대해 기존 공식 원천 수집기(금감원·생명보험협회·손해보험협회)를
     best-effort로 실행해 보강을 시도한다(외부 읽기 실패 시 직전 스냅샷 유지).
  4. build_ledger.py로 ledger/index.json 및 256-버킷 이름 샤드를 재생성하고,
     결과 요약을 data/gap_fill_status.json에 기록한다.
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import subprocess
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_ledger  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))
DEFAULT_QUEUE_URL = "https://pyw31337.github.io/lets-sdk/data/gap-queue/by-owner/insu.json"

KIND_TO_SHARD_DIR = {
    "insu_product": "product",
    "insu_insurer": "insurer",
    "insu_scene": "scene",
}


def fetch_queue(queue_url: str | None, queue_file: pathlib.Path | None) -> tuple[dict | list | None, str]:
    if queue_file is not None:
        if not queue_file.exists():
            return None, f"missing_file:{queue_file}"
        return json.loads(queue_file.read_text(encoding="utf-8")), "ok"
    assert queue_url is not None
    req = urllib.request.Request(queue_url, headers={"User-Agent": "letsinsu-gap-fill/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8")), "ok"
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, "http_404"
        return None, f"http_{e.code}"
    except Exception as e:
        return None, f"fetch_error:{type(e).__name__}"


def lookup_in_ledger(root: pathlib.Path, kind: str, name: str) -> list[dict]:
    sub = KIND_TO_SHARD_DIR.get(kind)
    if not sub:
        return []
    key = build_ledger.normalize_name(name)
    if not key:
        return []
    sh = build_ledger.shard_of(key)
    shard_path = root / "ledger" / "name-shards" / sub / f"{sh}.json"
    if not shard_path.exists():
        return []
    table = json.loads(shard_path.read_text(encoding="utf-8"))
    return table.get(key) or []


def run_official_collectors(root: pathlib.Path, kinds_needed: set[str]) -> list[dict]:
    """금감원·생명보험협회·손해보험협회 기존 수집기를 best-effort로 실행."""
    runs: list[dict] = []
    cmds: list[tuple[str, list[str]]] = []

    if kinds_needed & {"insu_product", "insu_insurer"}:
        # 생명·손해보험협회 공시실 + 보험다모아 비교공시
        pub_script = root / "scripts" / "insu" / "collect_compare_public.py"
        if pub_script.exists():
            cmds.append((
                "klia_knia_compare_public",
                [sys.executable, str(pub_script), "--out", str(root / "data" / "insu" / "compare_public")],
            ))

    if kinds_needed & {"insu_product", "insu_insurer", "insu_scene"}:
        # 금융감독원 보도자료·분쟁조정·판례 라이브 수집기
        fss_script = root / "scripts" / "collect_korean_insu_live.py"
        if fss_script.exists():
            cmds.append((
                "fss_live_collector",
                [sys.executable, str(fss_script)],
            ))

    for label, cmd in cmds:
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=300,
            )
            runs.append({
                "collector": label,
                "exit_code": proc.returncode,
                "ok": proc.returncode == 0,
                "tail": (proc.stdout or proc.stderr or "").strip()[-300:],
            })
        except Exception as e:
            runs.append({
                "collector": label,
                "exit_code": -1,
                "ok": False,
                "tail": str(e)[:300],
            })
    return runs


def process_gap_queue(
    root: pathlib.Path,
    queue_url: str | None = DEFAULT_QUEUE_URL,
    queue_file: pathlib.Path | None = None,
    limit: int = 100,
    collect: bool = False,
) -> dict:
    payload, status = fetch_queue(queue_url, queue_file)
    if payload is None:
        print(f"[gap-fill] 큐 없음 또는 접근 불가 ({status}) — 건너뜀")
        return {"skipped": True, "reason": status}

    raw_items = payload.get("items", []) if isinstance(payload, dict) else payload
    if not isinstance(raw_items, list):
        raw_items = []

    relevant = [
        it for it in raw_items
        if isinstance(it, dict)
        and (it.get("owner") in (None, "insu"))
        and (it.get("entity_kind") in KIND_TO_SHARD_DIR)
        and str(it.get("name") or "").strip()
    ]
    relevant.sort(key=lambda x: int(x.get("count") or 0), reverse=True)
    batch = relevant[:limit]

    already_resolved = []
    unresolved_before = []
    for it in batch:
        kind = str(it["entity_kind"])
        name = str(it["name"]).strip()
        hits = lookup_in_ledger(root, kind, name)
        if len(hits) == 1:
            already_resolved.append({"kind": kind, "name": name, "id": hits[0]["id"]})
        else:
            unresolved_before.append(it)

    collector_runs: list[dict] = []
    if unresolved_before and collect:
        kinds_needed = {str(it["entity_kind"]) for it in unresolved_before}
        collector_runs = run_official_collectors(root, kinds_needed)
        build_ledger.build_all(root)

    newly_resolved = []
    pending = []
    for it in unresolved_before:
        kind = str(it["entity_kind"])
        name = str(it["name"]).strip()
        hits = lookup_in_ledger(root, kind, name)
        if len(hits) == 1:
            newly_resolved.append({"kind": kind, "name": name, "id": hits[0]["id"]})
        else:
            pending.append({
                "kind": kind,
                "name": name,
                "count": int(it.get("count") or 0),
                "source_service": it.get("source_service") or "",
                "candidates": len(hits),
                "reason": "ambiguous_multiple" if len(hits) > 1 else "not_found_in_official_sources",
            })

    now = datetime.datetime.now(KST).replace(microsecond=0).isoformat()
    report = {
        "schema": "insu.gap_fill_status.v1",
        "updated_at": now,
        "queue_source": str(queue_file) if queue_file else queue_url,
        "counts": {
            "total_in_queue": len(relevant),
            "processed": len(batch),
            "already_resolved": len(already_resolved),
            "newly_resolved": len(newly_resolved),
            "pending": len(pending),
        },
        "collector_runs": collector_runs,
        "newly_resolved": newly_resolved[:50],
        "pending_top": pending[:50],
    }

    status_path = root / "data" / "gap_fill_status.json"
    status_path.parent.mkdir(parents=True, exist_ok=True)
    status_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[gap-fill] 처리 완료: {json.dumps(report['counts'], ensure_ascii=False)}")
    return {"skipped": False, "report": report}


def main() -> None:
    parser = argparse.ArgumentParser(description="렛츠인슈 일일 갭 큐 보강 (04:00 KST)")
    parser.add_argument("--root", type=pathlib.Path, default=ROOT)
    parser.add_argument("--queue-url", default=DEFAULT_QUEUE_URL)
    parser.add_argument("--queue-file", type=pathlib.Path, default=None)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--collect", action="store_true", help="공식 원천 수집기(금감원·생손보협회) 실행")
    args = parser.parse_args()
    process_gap_queue(
        root=args.root,
        queue_url=args.queue_url,
        queue_file=args.queue_file,
        limit=args.limit,
        collect=args.collect,
    )


if __name__ == "__main__":
    main()
