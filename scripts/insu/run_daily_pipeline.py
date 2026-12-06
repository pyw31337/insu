#!/usr/bin/env python3
"""렛츠인슈 일일 원본 수집 파이프라인 (단일 실행).

순서: 상품·약관 카탈로그 수집 → 원본 PDF 내려받기·텍스트 추출 → 색인 재구축
      → insu-archive 텍스트 업로드 → 정합성 검사 → 실행 기록

- 로컬 우선(RULE #79): PDF는 로컬에만, 텍스트는 archive 브랜치, main에는 경량 색인.
- 실패해도 다음 단계로 넘어가며, 마지막에 요약 JSON 한 줄을 남긴다(스케줄러가 판정에 사용).
- 검사(정합성) 실패 시 종료코드 1.

사용
    python3 scripts/insu/run_daily_pipeline.py
    python3 scripts/insu/run_daily_pipeline.py --budget 120 --skip-harvest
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
DATA = ROOT / "data"
RUNS = DATA / "insu_collection_runs.json"


def log(msg: str) -> None:
    print(msg, flush=True)


def step(name: str, cmd: list[str], timeout: int) -> dict:
    t0 = time.time()
    log(f"\n▶ {name}: {' '.join(cmd)}")
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        out = (p.stdout or "").strip().splitlines()[-6:]
        err = (p.stderr or "").strip().splitlines()[-4:]
        ok = p.returncode == 0
        log("\n".join(f"  {x}" for x in out))
        if err:
            log("\n".join(f"  ! {x}" for x in err))
        return {"step": name, "ok": ok, "code": p.returncode,
                "seconds": round(time.time() - t0), "tail": out[-3:]}
    except subprocess.TimeoutExpired:
        log(f"  ! {name} 시간 초과({timeout}s)")
        return {"step": name, "ok": False, "code": "timeout", "seconds": round(time.time() - t0)}
    except Exception as e:  # noqa: BLE001
        return {"step": name, "ok": False, "code": "error", "error": str(e)[:200],
                "seconds": round(time.time() - t0)}


def snapshot() -> dict:
    def load(name):
        p = DATA / name
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {}
    idx = load("insu_document_index.json")
    prod = load("insu_products_index.json")
    assoc = load("insu_associations.json")
    return {
        "documents": (idx.get("counts") or {}).get("documents", 0),
        "with_product": (idx.get("counts") or {}).get("with_product", 0),
        "by_insurer_docs": len([k for k in ((idx.get("counts") or {}).get("by_insurer") or {}) if k != "미상"]),
        "products": (prod.get("counts") or {}).get("products", 0),
        "versions": (prod.get("counts") or {}).get("versions", 0),
        "doc_links": (prod.get("counts") or {}).get("documents", 0),
        "product_insurers": (prod.get("counts") or {}).get("insurers", 0),
        "association_items": (assoc.get("counts") or {}).get("items", 0),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=int(os.environ.get("INSU_DOC_BUDGET", "150")))
    ap.add_argument("--skip-harvest", action="store_true")
    ap.add_argument("--skip-archive", action="store_true")
    ap.add_argument("--publish", action="store_true", help="data/ 변경을 main 에 커밋·푸시(Pages 배포)")
    args = ap.parse_args()

    before = snapshot()
    steps = []
    if not args.skip_harvest:
        steps.append(step("카탈로그 수집", [sys.executable, "-u", "scripts/insu/harvest.py"], timeout=1800))
    steps.append(step("원본 수집·텍스트 추출",
                      [sys.executable, "-u", "scripts/insu/fetch_docs.py", "--budget", str(args.budget)], timeout=2400))
    steps.append(step("협회·감독당국 콘텐츠 수집",
                      [sys.executable, "-u", "scripts/insu/collect_associations.py"], timeout=1200))
    steps.append(step("색인 재구축", [sys.executable, "scripts/insu/build_index.py"], timeout=600))
    if not args.skip_archive:
        steps.append(step("아카이브 텍스트 업로드",
                          [sys.executable, "scripts/insu/sync_archive.py"], timeout=900))
    steps.append(step("정합성 검사", [sys.executable, "scripts/insu/check_consistency.py"], timeout=300))
    if args.publish:
        steps.append(step("배포(main 커밋·푸시)", ["git", "add", "data"], timeout=300))
        msg = f"chore(insu): daily harvest {datetime.now(timezone.utc):%Y-%m-%d %H:%M}Z"
        steps.append(step("배포 커밋", ["sh", "-c",
                                        "git diff --cached --quiet || git -c user.name=letsinsu-bot "
                                        "-c user.email=bot@users.noreply.github.com commit -qm " + f"'{msg}'"],
                          timeout=120))
        steps.append(step("배포 푸시", ["git", "push", "origin", "HEAD:main"], timeout=600))
    after = snapshot()

    record = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "budget": args.budget,
        "before": before,
        "after": after,
        "delta": {k: (after.get(k, 0) - before.get(k, 0)) for k in after},
        "steps": steps,
        "ok": all(s["ok"] for s in steps),
    }
    history = []
    if RUNS.exists():
        try:
            history = json.loads(RUNS.read_text(encoding="utf-8")).get("runs", [])
        except Exception:  # noqa: BLE001
            history = []
    history = (history + [record])[-30:]
    RUNS.write_text(json.dumps({"updated_at": record["at"], "runs": history}, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")
    log("\n" + json.dumps({"ok": record["ok"], "before": before, "after": after, "delta": record["delta"]},
                          ensure_ascii=False))
    return 0 if record["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
