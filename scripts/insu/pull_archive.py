#!/usr/bin/env python3
"""약관 원문 텍스트를 로컬로 내려받는다 (다른 에이전트용 1회 명령).

2026-12-18 이전
    main 브랜치에는 경량 색인(`data/insu_document_index.json`)만 있고 원문 텍스트
    `data/insu/document_text/<sha256>.txt` 는 `insu-archive` 브랜치에만 있었다. 텍스트가
    628MB/8,867건으로 커지며 `git fetch --depth 1` 조차 GitHub HTTP 413 으로 실패했고,
    아이맥·일일 파이프라인의 원문 동기화가 계속 막혔다.

2026-12-18 이후
    원문 텍스트의 본 저장소는 Cloudflare R2 `letsinsu-text` 버킷이다
    → 공개 URL `https://pub-20fe4e60828440bda576eb7483739b9a.r2.dev/archive/document_text/<sha>.txt`
    `insu-archive` 브랜치는 동결된 레거시 사본(읽기 전용)이고, 아래 세 경로로만 쓴다.

사용
    python3 scripts/insu/pull_archive.py              # R2 에서 색인 텍스트를 내려받는다(없는 것만)
    python3 scripts/insu/pull_archive.py --verify      # 색인 ↔ 로컬 텍스트 대조만
    python3 scripts/insu/pull_archive.py --via-legacy-git  # 예전처럼 insu-archive 브랜치에서
    python3 scripts/insu/pull_archive.py --dest /tmp/insu_text   # 다른 위치로

동작 원칙
    - 기존 로컬 파일은 덮어쓰지 않는다(멱등·재개 가능).
    - 색인에 있는데 R2 에도 없는 문서는 '원문 미보관'으로 정직하게 보고한다.
    - /tmp 가 작은 환경이 있어 작업 트리는 저장소 안 `work/`(gitignore)에 만든다(레거시 경로).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
INDEX = DATA / "insu_document_index.json"
TEXT_DIR = DATA / "insu" / "document_text"
BRANCH = "insu-archive"
R2_BASE = "https://pub-20fe4e60828440bda576eb7483739b9a.r2.dev/archive/document_text"
LEGACY_RAW_BASE = f"https://raw.githubusercontent.com/pyw31337/insu/{BRANCH}/insu/document_text"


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


def verify(dest: Path, max_missing: int = 0) -> int:
    docs = load_index()
    have = {p.stem for p in dest.glob("*.txt")} if dest.exists() else set()
    # text_chars 0 은 원문 추출에 실패한 문서 — 저장할 텍스트 자체가 없으므로 대조에서 뺀다.
    shas = [d.get("sha256") for d in docs if d.get("sha256") and d.get("text_chars")]
    missing = [s for s in shas if s not in have]
    log(json.dumps({
        "index_documents": len(shas),
        "local_texts": len(have),
        "missing": len(missing),
        "coverage_pct": round(100 * (len(shas) - len(missing)) / len(shas), 1) if shas else 0,
        "sample_missing": missing[:5],
        "text_dir": str(dest),
        "max_missing": max_missing,
    }, ensure_ascii=False, indent=1))
    return 1 if len(missing) > max_missing else 0


def _download(url: str, dest_file: Path, timeout: int = 60) -> bool:
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "letsinsu-pull/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            if not data:
                return False
            dest_file.write_bytes(data)
            return True
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return False
            time.sleep(1 + attempt)
        except Exception:  # noqa: BLE001
            time.sleep(1 + attempt)
    return False


def unpack_text_packs(dest: Path, packs: Path = DATA / "insu" / "text_packs") -> int:
    """저장소에 든 텍스트 묶음(import_bulk.py)을 푼다. 이름이 <sha256>.txt 인 일반 파일만 꺼낸다."""
    n = 0
    for pack in sorted(packs.glob("*.tar.xz")):
        with tarfile.open(pack, "r:xz") as tar:
            for m in tar:
                if m.isfile() and re.fullmatch(r"[0-9a-f]{64}\.txt", m.name) and not (dest / m.name).exists():
                    (dest / m.name).write_bytes(tar.extractfile(m).read())
                    n += 1
    return n


def via_r2(dest: Path, workers: int = 12) -> int:
    """R2 공개 URL 에서 색인 텍스트를 받는다(가장 빠르고 git 이 필요 없다)."""
    dest.mkdir(parents=True, exist_ok=True)
    for f in (DATA / "insu" / "manual_text").glob("*.txt"):      # 직접 받은 문서는 저장소에서 가져온다
        if not (dest / f.name).exists():
            shutil.copyfile(f, dest / f.name)
    log(f"텍스트 묶음에서 {unpack_text_packs(dest)}건")
    shas = [d["sha256"] for d in load_index() if d.get("sha256")]
    need = [s for s in shas if not (dest / f"{s}.txt").exists()]
    log(f"색인 {len(shas)}건 · 이미 있음 {len(shas) - len(need)}건 · R2 에서 받을 파일 {len(need)}건")
    ok = fail = 0

    def one(sha: str) -> bool:
        return _download(f"{R2_BASE}/{sha}.txt", dest / f"{sha}.txt")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, res in enumerate(pool.map(one, need), 1):
            ok += res
            fail += not res
            if i % 200 == 0:
                log(f"  {i}/{len(need)} ok={ok} fail={fail}")
    log(f"완료: ok={ok} fail={fail}")
    return 0 if fail == 0 else 1


def via_legacy_git(dest: Path) -> int:
    """(레거시) insu-archive 브랜치의 트리를 받아 텍스트를 꺼낸다 — 부분 클론으로 blob 만 지연 요청."""
    run(["git", "fetch", "--depth", "1", "--filter=blob:none", "origin", BRANCH], check=False)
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
    ap.add_argument("--max-missing", type=int, default=0, help="--verify 에서 허용할 누락 건수(원천이 빈 파일인 문서 용)")
    ap.add_argument("--via-legacy-git", action="store_true", help="(레거시) insu-archive 브랜치에서 받기")
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()
    dest = Path(args.dest)
    if args.verify:
        return verify(dest, args.max_missing)
    code = via_legacy_git(dest) if args.via_legacy_git else via_r2(dest, workers=args.workers)
    verify(dest)
    return code


if __name__ == "__main__":
    sys.exit(main())
