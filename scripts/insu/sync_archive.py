#!/usr/bin/env python3
"""추출 텍스트를 원문 아카이브에 올린다(원문 추적용).

2026-12-18 이전: 본 저장소는 `insu-archive` 브랜치(insu/document_text/<sha>.txt)였다.
  그런데 텍스트가 8,867건(628MB)으로 커지자 `git fetch --depth 1` 조차 GitHub HTTP 413으로
  거절됐고(이력 전체를 요구하던 예전 fetch 는 더 오래전부터 실패), 아이맥·일일 파이프라인이
  계속 막혔다.
2026-12-18 이후: 원문 텍스트의 본 저장소는 **Cloudflare R2 버킷 `letsinsu-text`** 의
  `archive/document_text/<sha256>.txt` 다(공개 읽기: `r2_archive.public_url(sha)`).
  GitHub `insu-archive` 브랜치는 레거시 읽기 전용으로 동결하고, 필요할 때만
  `--legacy-github` 로 같은 변경을 미러링한다. 미러링은 작업트리 전체를 꺼내지 않고
  트리(blob:none 부분 클론)만 받아 plumbing 으로 커밋·푸시한다(체크아웃 600MB 회피).

사용
    python3 scripts/insu/sync_archive.py             # R2 에 새 텍스트 업로드 + 검증
    python3 scripts/insu/sync_archive.py --dry-run
    python3 scripts/insu/sync_archive.py --legacy-github   # GitHub insu-archive 미러도 함께
"""
from __future__ import annotations

import argparse
import json
import os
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
WORK_PARENT = ROOT / "work"  # /tmp 가 작은 tmpfs 인 환경이 있다

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r2_archive as r2  # noqa: E402


def log(msg: str) -> None:
    print(msg, flush=True)


def run(cmd, cwd=None, check=True, env=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)
    if check and p.returncode != 0:
        log((p.stdout or "")[-2000:])
        log((p.stderr or "")[-2000:])
        raise SystemExit(f"failed: {' '.join(cmd)}")
    return p


def local_texts() -> dict[str, Path]:
    if not TEXT_DIR.exists():
        return {}
    return {p.stem: p for p in TEXT_DIR.glob("*.txt")}


def index_shas() -> set[str]:
    """색인 문서 중 '텍스트가 있는' 문서의 sha (text_chars 0 은 추출 실패라 대조에서 제외).

    직접 받은 문서(origin=manual)는 텍스트가 main 저장소 data/insu/manual_text/ 에 있어
    R2 가 아니라 GitHub raw 로 제공한다(pull_archive.py 와 같은 규칙). R2 누락 대조에서 뺀다.
    """
    try:
        docs = json.loads(INDEX.read_text(encoding="utf-8")).get("documents") or []
    except Exception:  # noqa: BLE001
        return set()
    return {d["sha256"] for d in docs
            if d.get("sha256") and d.get("text_chars") and d.get("origin") != "manual" and not d.get("text_pack")}


def index_missing(have: set[str], local: set[str] | None = None) -> tuple[int, int]:
    """색인 문서 중 아카이브에 텍스트가 없는 건수와, 로컬에는 있는(복구 가능한) 건수."""
    shas = index_shas()
    miss = shas - have
    local = local if local is not None else set(local_texts())
    return len(miss), len(miss & local)


# ---------------------------------------------------------------- Cloudflare R2 (본 저장소)
def sync_r2(local: dict[str, Path], dry_run: bool = False, workers: int = 6) -> int:
    if not r2.available():
        log("::warning::R2 자격 증명 없음(.cf_r2_token 또는 CF_R2_TOKEN) — R2 업로드를 건너뜁니다")
        return 1 if index_shas() else 0
    try:
        have = r2.list_keys()
    except Exception as e:  # noqa: BLE001
        log(f"::warning::R2 목록 조회 실패: {e}")
        return 1
    new = sorted(set(local) - set(have))
    miss, recoverable = index_missing(set(have), set(local))
    log(f"R2: 로컬 {len(local)} · 보관 {len(have)} · 새 파일 {len(new)} · "
        f"색인 문서 중 R2 누락 {miss}건(로컬 복구 가능 {recoverable}건)")
    if new and not dry_run:
        ok, failed = r2.upload_missing({s: local[s] for s in new}, workers=workers)
        log(f"R2 업로드 완료 {ok}/{len(new)}건 · 실패 {len(failed)}건")
        for s, err in failed[:5]:
            log(f"  실패 {s[:12]}: {err}")
        if failed:
            return 1
        try:
            have = r2.list_keys()
        except Exception as e:  # noqa: BLE001
            log(f"::warning::R2 재검증 목록 실패: {e}")
            return 1
        miss, recoverable = index_missing(set(have), set(local))
        log(f"R2 아카이브 검증: 원격 텍스트 {len(have)}개 · 색인 누락 {miss}건(로컬 복구 가능 {recoverable}건)")
    return 0 if miss == 0 else 1


# ---------------------------------------------------------------- GitHub insu-archive (레거시 미러)
def _git_dir() -> Path:
    p = run(["git", "rev-parse", "--git-dir"], cwd=ROOT, check=False)
    gd = Path((p.stdout or "").strip() or ".git")
    return gd if gd.is_absolute() else ROOT / gd


def unstick_locks(max_age_s: int = 300) -> list[str]:
    """중단된 실행이 남긴 ref 잠금 파일을 지운다."""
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
    """origin/insu-archive 의 최신 트리만 받는다.

    - `--depth 1`: 이력을 받지 않는다.
    - `--filter=blob:none`: 트리만 받는다(텍스트 628MB 를 받지 않아 GitHub HTTP 413 을 피한다).
    """
    refspec = f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}"
    for attempt in range(3):
        p = run(["git", "fetch", "--depth", "1", "--filter=blob:none", "--no-tags",
                 "origin", refspec], cwd=cwd or ROOT, check=False)
        if p.returncode == 0:
            return True
        err = (p.stderr or "").strip()
        log(f"아카이브 fetch 실패 {attempt + 1}/3: {err[:200]}")
        if "unable to update local ref" in err or ".lock" in err:
            gone = unstick_locks()
            log(f"잠금 파일 정리: {', '.join(gone) or '없음'}")
        time.sleep(2)
    return False


def remote_archive_head(cwd=None) -> str:
    p = run(["git", "ls-remote", "origin", f"refs/heads/{BRANCH}"], cwd=cwd or ROOT, check=False)
    line = (p.stdout or "").strip().splitlines()
    return line[0].split("\t")[0] if line else ""


def _archive_have(cwd=None) -> set[str]:
    """origin/insu-archive 트리에 있는 텍스트 파일의 sha 집합(blob 없이 트리만으로)."""
    p = run(["git", "ls-tree", "-r", "--name-only", f"origin/{BRANCH}", "--", "insu/document_text"],
            cwd=cwd or ROOT, check=False)
    return {x.split("/")[-1][:-4] for x in (p.stdout or "").splitlines() if x.endswith(".txt")}


def verify_archive_git() -> int:
    fetch_archive()
    have = _archive_have()
    miss, recoverable = index_missing(have)
    log(f"GitHub 아카이브 검증: 원격 텍스트 {len(have)}개 · 색인 누락 {miss}건(로컬 복구 가능 {recoverable}건)")
    return 0 if miss == 0 else 1


def _git_env(index_file: Path | None = None) -> dict:
    env = dict(os.environ)
    env["GIT_NO_LAZY_FETCH"] = "1"  # 부분 클론에서 빠진 blob 을 가져오려다 413 나는 것을 막는다
    if index_file is not None:
        env["GIT_INDEX_FILE"] = str(index_file)
    return env


def _push_commit_copy():
    return None


def sync_github_archive(local: dict[str, Path], dry_run: bool = False) -> int:
    """새 텍스트를 insu-archive 브랜치에 plumbing 으로 커밋·푸시한다(작업트리 체크아웃 없음)."""
    if not fetch_archive():
        log("::error::아카이브 원격을 받지 못했습니다 — 잠금/네트워크 확인 필요")
        return 1
    local_head = (run(["git", "rev-parse", f"origin/{BRANCH}"], cwd=ROOT, check=False).stdout or "").strip()
    remote_head = remote_archive_head()
    if remote_head and local_head != remote_head:
        log(f"::error::origin/{BRANCH} 가 원격과 달랐습니다(로컬 {local_head[:8]} · 원격 {remote_head[:8]})")
        if not fetch_archive():
            return 1
        local_head = (run(["git", "rev-parse", f"origin/{BRANCH}"], cwd=ROOT, check=False).stdout or "").strip()
        remote_head = remote_archive_head()
        if remote_head and local_head != remote_head:
            return 1

    have = _archive_have()
    new = sorted(set(local) - have)
    miss, recoverable = index_missing(have, set(local))
    log(f"GitHub 아카이브: 로컬 {len(local)} · 보관 {len(have)} · 새 파일 {len(new)} · "
        f"색인 문서 중 누락 {miss}건(로컬 복구 가능 {recoverable}건)")
    if not new:
        return 0 if dry_run else verify_archive_git()
    if dry_run:
        log("dry-run: 커밋하지 않음")
        return 0

    WORK_PARENT.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="insu-sync-", dir=WORK_PARENT))
    index_file = tmp_dir / "index"
    env = _git_env(index_file)
    try:
        run(["git", "read-tree", f"origin/{BRANCH}"], cwd=ROOT, env=env)
        for sha in new:
            f = local[sha]
            h = run(["git", "hash-object", "-w", str(f)], cwd=ROOT, env=env).stdout.strip()
            run(["git", "update-index", "--add", "--cacheinfo", f"100644,{h},insu/document_text/{sha}.txt"],
                cwd=ROOT, env=env)
        tree = run(["git", "write-tree", "--missing-ok"], cwd=ROOT, env=env).stdout.strip()
        tip = run(["git", "rev-parse", f"origin/{BRANCH}"], cwd=ROOT, env=env).stdout.strip()
        commit = run(["git", "-c", "user.name=letsinsu-bot", "-c", "user.email=bot@users.noreply.github.com",
                      "commit-tree", tree, "-p", tip, "-m", f"insu archive: +{len(new)} document texts"],
                     cwd=ROOT, env=env).stdout.strip()
        for attempt in range(3):
            p = run(["git", "push", "origin", f"{commit}:refs/heads/{BRANCH}"], cwd=ROOT, check=False, env=env)
            if p.returncode == 0:
                log(f"GitHub 아카이브 푸시 완료: +{len(new)} 텍스트")
                return verify_archive_git()
            log(f"푸시 재시도 {attempt + 1}: {(p.stderr or '').strip()[:160]}")
            if not fetch_archive():
                break
            # 원격이 앞서 갔으면 새 팁 위로 다시 커밋한다(같은 새 파일만 덧붙임).
            tip = run(["git", "rev-parse", f"origin/{BRANCH}"], cwd=ROOT, env=env).stdout.strip()
            commit = run(["git", "-c", "user.name=letsinsu-bot", "-c", "user.email=bot@users.noreply.github.com",
                          "commit-tree", tree, "-p", tip, "-m", f"insu archive: +{len(new)} document texts"],
                         cwd=ROOT, env=env).stdout.strip()
        log("GitHub 아카이브 푸시 실패 — 다음 실행에서 재시도")
        return 1
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-r2", action="store_true", help="R2 업로드를 건너뛴다")
    ap.add_argument("--legacy-github", action="store_true", help="insu-archive 브랜치에도 미러링한다")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    local = local_texts()
    if not local and not index_shas():
        log("no text dir, no index")
        return 0
    rc = 0
    if not args.skip_r2:
        rc = max(rc, sync_r2(local, dry_run=args.dry_run, workers=args.workers))
    if args.legacy_github:
        rc = max(rc, sync_github_archive(local, dry_run=args.dry_run))
    return rc


if __name__ == "__main__":
    sys.exit(main())
