#!/usr/bin/env python3
"""추출 텍스트를 insu-archive 브랜치로 올린다(원문 추적용).

- main 에는 경량 색인만 두고, 텍스트 원본은 insu-archive:insu/document_text/<sha>.txt 로 보관한다.
- 이미 있는 파일은 건너뛴다(멱등). 새 파일만 커밋·푸시한다.
- raw PDF(수십 MB)는 올리지 않는다 — 텍스트와 해시만 남긴다.

사용
    python3 scripts/insu/sync_archive.py            # 새 텍스트 업로드
    python3 scripts/insu/sync_archive.py --dry-run
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEXT_DIR = ROOT / "data" / "insu" / "document_text"
INDEX = ROOT / "data" / "insu_document_index.json"
BRANCH = "insu-archive"
# 주의: /tmp 가 작은 tmpfs 인 환경(128MB)에서는 worktree 복사가 디스크 부족으로 실패한다.
# 저장소 안 work/ (gitignore) 아래에 작업 트리를 만들어 쓴다.
WORK_PARENT = ROOT / "work"


def index_missing(have: set[str]) -> tuple[int, int]:
    """색인 문서 중 아카이브에 텍스트가 없는 건수와, 로컬에는 있는(복구 가능한) 건수."""
    try:
        docs = json.loads(INDEX.read_text(encoding="utf-8")).get("documents") or []
    except Exception:  # noqa: BLE001
        return 0, 0
    shas = {d["sha256"] for d in docs if d.get("sha256")}
    miss = shas - have
    local = {p.stem for p in TEXT_DIR.glob("*.txt")}
    return len(miss), len(miss & local)


def run(cmd, cwd=None, check=True):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and p.returncode != 0:
        print(p.stdout[-2000:], p.stderr[-2000:])
        raise SystemExit(f"failed: {' '.join(cmd)}")
    return p


def verify_archive() -> int:
    """푸시 후 원격 아카이브를 다시 읽어 색인 대조 결과를 남긴다(부분 푸시·이력 재작성 감지)."""
    run(["git", "fetch", "origin", f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}"], cwd=ROOT, check=False)
    p = run(["git", "ls-tree", "-r", "--name-only", f"origin/{BRANCH}"], cwd=ROOT, check=False)
    have = {x.split("/")[-1][:-4] for x in (p.stdout or "").splitlines() if x.endswith(".txt")}
    miss, recoverable = index_missing(have)
    print(f"아카이브 검증: 원격 텍스트 {len(have)}개 · 색인 누락 {miss}건(로컬 복구 가능 {recoverable}건)")
    return 0 if miss == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if not TEXT_DIR.exists():
        print("no text dir")
        return 0
    run(["git", "fetch", "origin", f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}"], cwd=ROOT, check=False)
    WORK_PARENT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="insu-arch-", dir=WORK_PARENT))
    wt = tmp / "arch"
    if wt.exists():
        run(["git", "worktree", "remove", "--force", str(wt)], cwd=ROOT, check=False)
        shutil.rmtree(wt, ignore_errors=True)
    run(["git", "worktree", "add", "--detach", str(wt), f"origin/{BRANCH}"], cwd=ROOT)
    try:
        dest = wt / "insu" / "document_text"
        dest.mkdir(parents=True, exist_ok=True)
        local = {p.name for p in TEXT_DIR.glob("*.txt")}
        have = {p.name for p in dest.glob("*.txt")}
        new = sorted(local - have)
        miss, recoverable = index_missing({x[:-4] for x in have})
        print(f"로컬 {len(local)} · 보관 {len(have)} · 새 파일 {len(new)} · "
              f"색인 문서 중 아카이브 누락 {miss}건(로컬 복구 가능 {recoverable}건)")
        if not new:
            return 0 if args.dry_run else verify_archive()
        for name in new:
            shutil.copy2(TEXT_DIR / name, dest / name)
        if args.dry_run:
            print("dry-run: 커밋하지 않음")
            return 0
        run(["git", "config", "user.name", "letsinsu-bot"], cwd=wt)
        run(["git", "config", "user.email", "bot@users.noreply.github.com"], cwd=wt)
        run(["git", "add", "insu/document_text"], cwd=wt)
        run(["git", "-c", "user.name=letsinsu-bot", "-c", "user.email=bot@users.noreply.github.com",
             "commit", "-qm", f"insu archive: +{len(new)} document texts"], cwd=wt)
        for attempt in range(3):
            p = run(["git", "push", "origin", f"HEAD:{BRANCH}"], cwd=wt, check=False)
            if p.returncode == 0:
                print(f"푸시 완료: +{len(new)} 텍스트")
                return verify_archive()
            print(f"푸시 재시도 {attempt+1}: {p.stderr.strip()[:160]}")
            # shallow graft 없이 받아 rebase 한다(깊이 제한 fetch 는 이력을 재작성해 원격을 밀어낸다).
            run(["git", "fetch", "origin", f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}"], cwd=wt, check=False)
            run(["git", "rebase", f"origin/{BRANCH}"], cwd=wt, check=False)
        print("푸시 실패 — 다음 실행에서 재시도")
        return 1
    finally:
        run(["git", "worktree", "remove", "--force", str(wt)], cwd=ROOT, check=False)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
