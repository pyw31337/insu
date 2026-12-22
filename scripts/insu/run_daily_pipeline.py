#!/usr/bin/env python3
"""렛츠인슈 일일 원본 수집 파이프라인 (단일 실행).

순서: 상품·약관 카탈로그 수집 → 원본 PDF 내려받기·텍스트 추출 → 협회·감독당국 콘텐츠
      → 색인 재구축 → 보종별 커버리지 재계산 → insu-archive 텍스트 업로드
      → 정합성 검사 → 실행 기록

- 로컬 우선(RULE #79): PDF는 로컬에만, 텍스트는 R2(letsinsu-text), main에는 경량 색인.
- 초기 1회는 --backfill 로 최대한 많이 받고, 이후 일일 실행은 증분(신규·갱신·변경분만)
  이다. fetch_docs.py 가 체크포인트(URL·해시)로 이미 받은 문서를 건너뛴다.
- 실패해도 다음 단계로 넘어가며, 마지막에 요약 JSON 한 줄을 남긴다(스케줄러가 판정에 사용).
- 검사(정합성) 실패 시 종료코드 1.

사용
    python3 scripts/insu/run_daily_pipeline.py                  # 일일 증분
    python3 scripts/insu/run_daily_pipeline.py --backfill --budget 1200   # 초기 대량 1회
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
        "type_coverage_docs": sum(c.get("documents", 0) for c in (load("insu_type_coverage.json").get("categories") or [])),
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
    ap.add_argument("--mirror-github-archive", action="store_true",
                    help="R2 업로드 뒤 insu-archive 브랜치에도 미러(레거시, 기본 꺼짐)")
    ap.add_argument("--backfill", action="store_true",
                    help="초기 대량 수집 1회: 할당량 4배·보험사 상한 4배로 미수집 문서를 최대한 받는다")
    ap.add_argument("--recheck", type=int, default=40,
                    help="이미 받은 문서 N건을 HEAD 로 재확인해 바뀐 것만 재수집(0이면 끔)")
    ap.add_argument("--coverage-limit", type=int, default=int(os.environ.get("INSU_COVERAGE_BUDGET", "200")),
                    help="하루에 담보 표를 읽을 신규 요약서 상한(0이면 끔)")
    ap.add_argument("--publish", action="store_true", help="data/ 변경을 main 에 커밋·푸시(Pages 배포)")
    ap.add_argument("--summary-limit", type=int, default=int(os.environ.get("INSU_SUMMARY_BUDGET", "400")),
                    help="하루에 구조화할 새 요약서 상한")
    ap.add_argument("--summary-workers", type=int, default=int(os.environ.get("INSU_SUMMARY_WORKERS", "4")),
                    help="요약 구조화 병렬 프로세스 수")
    ap.add_argument("--reextract", type=int, default=int(os.environ.get("INSU_REEXTRACT_BUDGET", "60")),
                    help="하루에 다시 추출할 잘린·깨진 원문 상한(0이면 끔)")
    args = ap.parse_args()

    before = snapshot()
    steps = []
    if not args.skip_harvest:
        steps.append(step("카탈로그 수집", [sys.executable, "-u", "scripts/insu/harvest.py"], timeout=1800))
    fetch_cmd = [sys.executable, "-u", "scripts/insu/fetch_docs.py", "--budget", str(args.budget),
                 "--recheck", str(args.recheck)]
    if args.backfill:
        fetch_cmd.append("--backfill")
    steps.append(step("원본 수집·텍스트 추출", fetch_cmd, timeout=2400))
    steps.append(step("협회·감독당국 콘텐츠 수집",
                      [sys.executable, "-u", "scripts/insu/collect_associations.py"], timeout=1200))
    steps.append(step("판매실적 통계 수집(생명보험협회)",
                      [sys.executable, "-u", "scripts/insu/collect_sales_stats.py"], timeout=600))
    steps.append(step("색인 재구축", [sys.executable, "scripts/insu/build_index.py"], timeout=600))
    # 15만 자에서 잘렸거나 글자가 깨진 원문을 하루 할당만큼 다시 추출한다(2026-12-22).
    if args.reextract:
        steps.append(step("잘린·깨진 원문 재추출",
                          [sys.executable, "-u", "scripts/insu/reextract_truncated.py",
                           "--limit", str(args.reextract)], timeout=1500))
    # 새로 색인된 상품요약서에서 담보 표를 읽어 비교표 표본을 매일 늘린다(2026-12-09).
    # --once: 이미 처리한 문서는 건너뛰고 새 문서만. 문서마다 제한 시간이 있어 큰 PDF 하나가
    # 파이프라인 전체를 멈추지 않는다(2026-12-09에 Pool 방식이 그렇게 멈춘 적이 있다).
    if args.coverage_limit:
        steps.append(step("보장(담보) 표 추출 — 새 문서",
                          [sys.executable, "-u", "scripts/insu/extract_coverages_bulk.py",
                           "--once", "--limit", str(args.coverage_limit),
                           "--workers", "4", "--doc-timeout", "90"],
                          timeout=1500))
    # 상품 요약본(요약서 구조화) — 새로 색인된 요약서만 계산하고, 상품 요약 JSON을 다시 만든다.
    # 2026-12-18 신설: 이 단계 뒤에 build_site_v3 가 돌아야 발췌·스펙이 구조화 요약을 쓴다.
    steps.append(step("상품 요약 구조화(새 요약서)",
                      [sys.executable, "-u", "scripts/insu/build_product_summaries.py",
                       "--once", "--for-products", "--limit", str(args.summary_limit),
                       "--workers", str(args.summary_workers)],
                      timeout=1500))
    # v3 화면(data/site)도 같은 원천에서 매일 다시 만든다. 원문 텍스트가 있는 로컬(맥)에서만 실행한다.
    steps.append(step("v3 사이트 데이터 재생성",
                      [sys.executable, "-u", "scripts/insu/build_site_v3.py"], timeout=1200))
    # type_coverage는 화면 상품 모집단 기준이라 v3 사이트 데이터 뒤에 실행한다.
    # 홈 타일 원천 cats.json·meta.json과 어긋나면 빌더가 실패한다.
    steps.append(step("보종별 커버리지 재집계(화면 상품)",
                      [sys.executable, "-u", "scripts/insu/build_type_coverage.py"], timeout=600))
    steps.append(step("판매실적 순위 데이터 재생성",
                      [sys.executable, "-u", "scripts/insu/build_sales_rankings.py"], timeout=600))
    if not args.skip_archive:
        # 2026-12-18: 원문 텍스트 본 저장소가 R2(letsinsu-text)로 바뀌었다.
        # insu-archive 브랜치는 동결된 레거시 사본 — 미러가 필요하면 --mirror-github-archive.
        archive_cmd = [sys.executable, "scripts/insu/sync_archive.py"]
        if args.mirror_github_archive:
            archive_cmd.append("--legacy-github")
        steps.append(step("아카이브 텍스트 업로드(R2)", archive_cmd, timeout=1200))
    steps.append(step("정합성 검사", [sys.executable, "scripts/insu/check_consistency.py"], timeout=300))
    # 수집 실측 원장(data/observability/latest.json)을 이 수집 실행 직후에 다시 쓴다.
    # 지금까지는 GitHub 워크플로(daily_ingest.yml)만 원장을 썼고, 그 스케줄은 지연이 커서
    # 하루 로컬 수집이 끝나도 허브의 원장 신선도가 12~16시간 늘어졌다(2026-12-14).
    # 원장 수치는 이 시점의 실제 파일(문서 색인·상품 원장·live intel)에서 다시 센다.
    steps.append(step("관측 원장 기록", [sys.executable, "scripts/record_observability.py"], timeout=300))
    if args.publish:
        steps.append(step("배포(main 커밋·푸시)", ["git", "add", "data", "product"], timeout=300))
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
