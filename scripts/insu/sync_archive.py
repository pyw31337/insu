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
import time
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


def _git_dir() -> Path:
    p = run(["git", "rev-parse", "--git-dir"], cwd=ROOT, check=False)
    gd = Path((p.stdout or "").strip() or ".git")
    return gd if gd.is_absolute() else ROOT / gd


def unstick_locks(max_age_s: int = 300) -> list[str]:
    """중단된 실행이 남긴 ref 잠금 파일을 지운다.

    2026-12-11 이후 300초 시간초과로 죽은 실행이 .git/refs/remotes/origin/insu-archive.lock 을 남겼고,
    그 뒤로 fetch 가 'unable to update local ref' 로 조용히 실패해(check=False) origin/insu-archive 가
    낡은 재로 박혀 푸시가 계속 non-fast-forward 로 거절됐다.
    """
    gdir = _git_dir()
    removed: list[str] = []
    for rel in (f"refs/remotes/origin/{BRANCH}.lock", "packed-refs.lock", "shallow.lock", "HEAD.lock"):
        p = gdir / rel
        try:
            if p.exists() and (time.time() - p.stat().st_mtime) > max_age_s:
                p.unlink()
                removed.append(rel)
        except OSError:
            pass
    return removed


def fetch_archive(cwd=None) -> bool:
    """origin/{BRANCH} 를 받아온다. 실패하면 잠금을 풀고 다시 시도한다."""
    refspec = f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}"
    for attempt in range(3):
        p = run(["git", "fetch", "origin", refspec], cwd=cwd or ROOT, check=False)
        if p.returncode == 0:
            return True
        err = (p.stderr or "").strip()
        print(f"아카이브 fetch 실패 {attempt + 1}/3: {err[:200]}")
        if "unable to update local ref" in err or ".lock" in err:
            gone = unstick_locks()
            print(f"잠금 파일 정리: {', '.join(gone) or '없음'}")
        time.sleep(2)
    return False


def remote_archive_head(cwd=None) -> str:
    p = run(["git", "ls-remote", "origin", f"refs/heads/{BRANCH}"], cwd=cwd or ROOT, check=False)
    line = (p.stdout or "").strip().splitlines()
    return line[0].split("\t")[0] if line else ""


def verify_archive() -> int:
    """푸시 후 원격 아카이브를 다시 읽어 색인 대조 결과를 남긴다(부분 푸시·이력 재작성 감지)."""
    fetch_archive()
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
    run(["git", "worktree", "prune"], cwd=ROOT, check=False)  # 시간초과로 죽은 실행의 작업 트리 정리
    if not fetch_archive():
        print("::error::아카이브 원격을 받지 못했습니다 — 잠금/네트워크 확인 필요")
        return 1
    local_head = (run(["git", "rev-parse", f"origin/{BRANCH}"], cwd=ROOT, check=False).stdout or "").strip()
    remote_head = remote_archive_head()
    if remote_head and local_head != remote_head:
        print(f"::error::origin/{BRANCH} 가 원격과 달랐습니다(로컬 {local_head[:8]} · 원격 {remote_head[:8]})")
        return 1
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
            # fetch 가 잠금으로 실패하면 origin/{BRANCH} 가 낡은 재로 박혀 계속 non-fast-forward 가 난다.
            if not fetch_archive(wt):
                print("::warning::아카이브 fetch 실패 — 푸시를 이어갈 수 없습니다")
                break
            rb = run(["git", "rebase", f"origin/{BRANCH}"], cwd=wt, check=False)
            if rb.returncode != 0:
                print(f"::warning::rebase 실패: {(rb.stderr or '').strip()[:200]}")
                run(["git", "rebase", "--abort"], cwd=wt, check=False)
                break
        print("푸시 실패 — 다음 실행에서 재시도")
        return 1
    finally:
        run(["git", "worktree", "remove", "--force", str(wt)], cwd=ROOT, check=False)
        shutil.rmtree(tmp, ignore_errors=True)
        run(["git", "worktree", "prune"], cwd=ROOT, check=False)


if __name__ == "__main__":
    sys.exit(main())
