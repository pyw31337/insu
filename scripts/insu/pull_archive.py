#!/usr/bin/env python3
"""insu-archive 브랜치의 약관 원문 텍스트를 로컬로 내려받는다 (다른 에이전트용 1회 명령).

배경
    main 브랜치에는 경량 색인(`data/insu_document_index.json`)만 있고, 원문 텍스트
    `data/insu/document_text/<sha256>.txt` 는 저장소 용량 때문에 `insu-archive` 브랜치에만
    있습니다. `.gitignore` 가 `data/insu/document_text/` 를 막고 있어서, main 만 클론한
    에이전트는 `data/insu/` 아래에서 원문을 찾지 못합니다. 이 스크립트가 그 간극을 메웁니다.

사용
    python3 scripts/insu/pull_archive.py              # 아카이브 텍스트를 로컬로 동기화
    python3 scripts/insu/pull_archive.py --verify     # 색인 ↔ 로컬 텍스트 대조만
    python3 scripts/insu/pull_archive.py --via-raw     # git 없이 raw URL 로 내려받기
    python3 scripts/insu/pull_archive.py --dest /tmp/insu_text   # 다른 위치로

동작 원칙
    - 기존 로컬 파일은 덮어쓰지 않는다(멱등·재개 가능).
    - 색인에 있는데 아카이브에도 없는 문서는 '원문 미보관'으로 정직하게 보고한다.
    - /tmp 가 작은 환경이 있어 작업 트리는 저장소 안 `work/`(gitignore)에 만든다.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
INDEX = DATA / "insu_document_index.json"
TEXT_DIR = DATA / "insu" / "document_text"
BRANCH = "insu-archive"
RAW_BASE = f"https://raw.githubusercontent.com/pyw31337/insu/{BRANCH}/insu/document_text"


def log(msg: str) -> None:
    print(msg, flush=True)


def run(cmd, cwd=None, check=True):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and p.returncode != 0:
        log((p.stdout or "")[-1500:])
        log((p.stderr or "")[-1500:])
        raise SystemExit(f"failed: {' '.join(cmd)}")
    return p


def load_index() -> list[dict]:
    try:
        return json.loads(INDEX.read_text(encoding="utf-8")).get("documents") or []
    except Exception:  # noqa: BLE001
        return []


def verify(dest: Path) -> int:
    docs = load_index()
    have = {p.stem for p in dest.glob("*.txt")} if dest.exists() else set()
    shas = [d.get("sha256") for d in docs if d.get("sha256")]
    missing = [s for s in shas if s not in have]
    log(json.dumps({
        "index_documents": len(shas),
        "local_texts": len(have),
        "missing": len(missing),
        "coverage_pct": round(100 * (len(shas) - len(missing)) / len(shas), 1) if shas else 0,
        "sample_missing": missing[:5],
        "text_dir": str(dest),
    }, ensure_ascii=False, indent=1))
    return 1 if missing else 0


def via_raw(dest: Path, workers: int = 8) -> int:
    """git 없이 raw.githubusercontent.com 에서 받는다(네트워크만 있으면 됨)."""
    import urllib.request

    dest.mkdir(parents=True, exist_ok=True)
    shas = [d["sha256"] for d in load_index() if d.get("sha256")]
    need = [s for s in shas if not (dest / f"{s}.txt").exists()]
    log(f"색인 {len(shas)}건 · 이미 있음 {len(shas) - len(need)}건 · 받을 파일 {len(need)}건")

    def one(sha: str) -> str:
        try:
            with urllib.request.urlopen(f"{RAW_BASE}/{sha}.txt", timeout=40) as r:
                (dest / f"{sha}.txt").write_bytes(r.read())
            return "ok"
        except Exception:  # noqa: BLE001
            return "fail"

    ok = fail = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, res in enumerate(pool.map(one, need), 1):
            ok += res == "ok"
            fail += res == "fail"
            if i % 100 == 0:
                log(f"  {i}/{len(need)} ok={ok} fail={fail}")
    log(f"완료: ok={ok} fail={fail}")
    return 0 if fail == 0 else 1


def via_worktree(dest: Path) -> int:
    run(["git", "fetch", "origin", BRANCH, "--depth=1"], check=False)
    work_parent = ROOT / "work"
    work_parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="insu-pull-", dir=work_parent))
    wt = tmp / "arch"
    try:
        run(["git", "worktree", "add", "--detach", str(wt), f"origin/{BRANCH}"], cwd=ROOT)
        src = wt / "insu" / "document_text"
        dest.mkdir(parents=True, exist_ok=True)
        have = {p.name for p in dest.glob("*.txt")}
        files = sorted(src.glob("*.txt"))
        new = [f for f in files if f.name not in have]
        log(f"아카이브 {len(files)}건 · 로컬 {len(have)}건 · 복사 {len(new)}건")
        for f in new:
            shutil.copy2(f, dest / f.name)
        return 0
    finally:
        run(["git", "worktree", "remove", "--force", str(wt)], cwd=ROOT, check=False)
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=str(TEXT_DIR))
    ap.add_argument("--verify", action="store_true", help="색인 ↔ 로컬 텍스트 대조만")
    ap.add_argument("--via-raw", action="store_true", help="git 없이 raw URL 로 받기")
    args = ap.parse_args()
    dest = Path(args.dest)
    if args.verify:
        return verify(dest)
    code = via_raw(dest) if args.via_raw else via_worktree(dest)
    verify(dest)
    return code


if __name__ == "__main__":
    sys.exit(main())
